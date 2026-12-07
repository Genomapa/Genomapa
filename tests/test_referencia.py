"""Camadas de referência (FUNAI, MMA, ANEEL, ANM) sem internet: os serviços são trocados por respostas falsas."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _quadrado(x, y, lado=0.1, **props):
    return dict(type="Feature", properties=props,
                geometry=dict(type="Polygon", coordinates=[[[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]]))


@pytest.fixture()
def falso(tmp_path, monkeypatch):
    """Serviços falsos: devolvem duas TIs e contam quantas vezes a internet foi chamada."""
    from app.geo import referencia as R
    monkeypatch.setattr(R, "CACHE", str(tmp_path / "cache"))
    R._contagens.clear()
    chamadas = []

    def baixar_fonte(f, caixa, contar=False):
        chamadas.append((f.get("camada") or f["url"], contar))
        feats = [_quadrado(-52.05, -27.05, terrai_nome="TI Alfa", fase_ti="Regularizada", etnia_nome="Povo A",
                           superficie_perimetro_ha=1234.5),
                 _quadrado(-51.6, -27.4, terrai_nome="TI Beta", fase_ti="Declarada"),
                 _quadrado(-40, -10, terrai_nome="TI longe")]        # fora da área: não entra
        return len(feats) if contar else feats
    monkeypatch.setattr(R, "_baixar_fonte", baixar_fonte)
    return R, chamadas


@pytest.fixture()
def projeto(tmp_path, monkeypatch):
    from app.projeto import armazenamento as A
    monkeypatch.setattr(A, "PASTA_PROJETOS", str(tmp_path / "projetos"))
    p = A.criar("Projeto de referência")
    p.meta["frame"] = [-52.2, -27.6, -51.4, -26.9]
    return p


def test_area_arredonda_e_recusa_area_enorme():
    from app.geo import referencia as R
    x0, y0, x1, y1 = R.area_baixar(-52.13, -27.61, -51.42, -26.93)
    assert x0 <= -52.13 and y0 <= -27.61 and x1 >= -51.42 and y1 >= -26.93
    assert all(abs(v / R.GRADE - round(v / R.GRADE)) < 1e-9 for v in (x0, y0, x1, y1))
    with pytest.raises(R.AreaGrande):
        R.area_baixar(-70, -30, -45, -5)


def test_baixa_uma_vez_e_usa_o_cache(falso):
    R, chamadas = falso
    caixa = R.area_baixar(-52.2, -27.6, -51.4, -26.9)
    g, info = R.baixar("ti", caixa)
    assert sorted(g.nome) == ["TI Alfa", "TI Beta"] and not info["do_cache"]
    atrib = json.loads(g[g.nome == "TI Alfa"].atributos.iat[0])
    assert atrib["Povo"] == "Povo A" and atrib["Fase"] == "Regularizada" and atrib["Área (ha)"] == "1.234"
    n = len(chamadas)
    g2, info2 = R.baixar("ti", caixa)                       # mesma área: sem internet
    menor = (caixa[0] + R.GRADE, caixa[1] + R.GRADE, caixa[2] - R.GRADE, caixa[3] - R.GRADE)
    g3, _ = R.baixar("ti", menor)                            # área contida na já baixada: também
    assert len(chamadas) == n and info2["do_cache"] and len(g2) == 2 and len(g3) >= 1
    assert R.estimar("ti", caixa)["guardada"]


def test_sem_internet_da_mensagem_clara(falso, projeto, monkeypatch):
    R, _ = falso

    def falha(f, caixa, contar=False):
        raise R.SemInternet("sem rede")
    monkeypatch.setattr(R, "_baixar_fonte", falha)
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post(f"/api/projetos/{projeto.id}/referencias/ti")
    assert r.status_code == 503 and "internet" in r.json()["detail"]
    r = c.get(f"/api/projetos/{projeto.id}/referencias/uc/estimativa")
    assert r.status_code == 503


def test_entra_como_camada_comum(falso, projeto):
    R, _ = falso
    from fastapi.testclient import TestClient
    from app.main import app
    from app.composicao.desenho import dados_do_mapa, extensao
    c = TestClient(app)
    u = f"/api/projetos/{projeto.id}"
    cat = c.get(u + "/referencias").json()
    assert cat["area"] and {i["id"] for i in cat["itens"]} >= {"ti", "uc", "hidreletricas", "mineracao"}
    assert all(i["no_projeto"] is None for i in cat["itens"])         # nada ligado por padrão
    est = c.get(u + "/referencias/ti/estimativa").json()
    assert est["n"] == 3 and est["kb"] > 0

    antes = extensao(projeto, dados_do_mapa(projeto), 1.4)
    r = c.post(u + "/referencias/ti").json()
    assert r["camada"] == "ref-ti" and r["n"] == 2 and r["kb_mapa"] < 50
    cam = {x["id"]: x for x in c.get(u + "/camadas").json()}["ref-ti"]
    assert "FUNAI" in cam["fonte"] and cam["visivel"] and cam["grupo"] == "Camadas de referência"

    # simbologia: colorir por Fase funciona como em qualquer camada
    campos = {x["rotulo"] for x in c.get(u + "/camadas/ref-ti/campos").json()}
    assert "Fase" in campos and "Povo" in campos
    c.patch(u + "/camadas/ref-ti", json=dict(estilo=dict(por_atributo=dict(campo="Fase", cores={"Declarada": "#ff0000"}))))
    gj = c.get(u + "/camadas/ref-ti/geojson")
    assert gj.headers["content-type"].startswith("application/json")
    cores = {f["properties"]["nome"]: f["properties"]["cor_area"] for f in gj.json()["features"]}
    assert cores["TI Beta"] == "#ff0000"
    assert not any(len(str(v).split(".")[-1]) > 5 for f in gj.json()["features"]
                   for v in f["geometry"]["coordinates"][0][0])        # coordenadas com no máximo 5 casas

    # a camada não mexe no enquadramento e a fonte vai para os créditos
    assert extensao(projeto, dados_do_mapa(projeto), 1.4) == antes
    from app.composicao.layout import montar_fontes
    assert any("FUNAI" in f for f in montar_fontes([], [f for f, _ in dados_do_mapa(projeto)["camadas"]]))

    # adicionar de novo troca as feições e mantém a cor escolhida
    c.post(u + "/referencias/ti")
    cam = [x for x in c.get(u + "/camadas").json() if x["id"] == "ref-ti"]
    assert len(cam) == 1 and "por_atributo" in cam[0]["estilo"]
    assert (projeto.feicoes.camada == "ref-ti").sum() == 2
    assert c.get(u + "/referencias").json()["itens"][0]["no_projeto"]["n"] == 2


def test_sem_lugares_nem_frame_pede_a_regiao(falso, projeto):
    from fastapi.testclient import TestClient
    from app.main import app
    projeto.meta["frame"] = None
    c = TestClient(app)
    cat = c.get(f"/api/projetos/{projeto.id}/referencias").json()
    assert cat["area"] is None and "região" in cat["problema"]
    assert c.post(f"/api/projetos/{projeto.id}/referencias/ti").status_code == 409
