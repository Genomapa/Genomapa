"""Testes do núcleo com uma árvore sintética (rodam sem internet e sem arquivos externos).

    python -m pytest -q tests
"""
import os
import sys
import textwrap

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

XML = textwrap.dedent("""\
<?xml version="1.0" encoding="UTF-8"?>
<GenoPro>
  <Global><Display><Colors><Gender><Fill><Top Left="#FF0000" Right="#FF0000"/><Bottom Left="#FF0000" Right="#FF0000"/></Fill></Gender></Colors></Display></Global>
  <Individuals>
    <Individual ID="leg1"><Name><Display>Aldeia Alfa</Display></Name><Display><Colors><Gender><Fill Mask="15"><Top Left="#0000FF" Right="#0000FF"/><Bottom Left="#0000FF" Right="#0000FF"/></Fill></Gender></Colors></Display></Individual>
    <Individual ID="leg2"><Name><Display>Vila Beta</Display></Name><Display><Colors><Gender><Fill Mask="5"><Top Left="#00AA00"/><Bottom Left="#00AA00"/></Fill></Gender></Colors></Display></Individual>
    <Individual ID="leg3"><Name><Display>Sem identificação</Display></Name><Display><Colors><Gender><Fill Mask="1"><Top Left="#999999"/></Fill></Gender></Colors></Display></Individual>
    <Individual ID="pai"><Name><Display>João</Display></Name><Gender>M</Gender><Display><Colors><Gender><Fill Mask="15"><Top Left="#0000FF" Right="#0000FF"/><Bottom Left="#0000FF" Right="#0000FF"/></Fill></Gender></Colors></Display></Individual>
    <Individual ID="mae"><Name><Display>Maria</Display></Name><Gender>F</Gender><Display><Colors><Gender><Fill Mask="15"><Top Left="#0505FA" Right="#0505FA"/><Bottom Left="#0505FA" Right="#0505FA"/></Fill></Gender></Colors></Display></Individual>
    <Individual ID="filho"><Name><Display>Pedro</Display></Name><Gender>M</Gender><Display><Colors><Gender><Fill Mask="5"><Top Left="#00AA00"/><Bottom Left="#00AA00"/></Fill></Gender></Colors></Display><Birth><Place>pl1</Place></Birth></Individual>
    <Individual ID="neta"><Name><Display>Ana</Display></Name><Gender>F</Gender></Individual>
  </Individuals>
  <Families><Family ID="f1"><Relation>Marriage</Relation></Family><Family ID="f2"/></Families>
  <PedigreeLinks>
    <PedigreeLink PedigreeLink="Parent" Family="f1" Individual="pai"/>
    <PedigreeLink PedigreeLink="Parent" Family="f1" Individual="mae"/>
    <PedigreeLink PedigreeLink="Biological" Family="f1" Individual="filho"/>
    <PedigreeLink PedigreeLink="Parent" Family="f2" Individual="filho"/>
    <PedigreeLink PedigreeLink="Biological" Family="f2" Individual="neta"/>
  </PedigreeLinks>
  <Places><Place ID="pl1"><Name>Aldeia Alfa</Name></Place></Places>
</GenoPro>
""")

KML = textwrap.dedent("""\
<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Lugares</name>
<Style id="s"><IconStyle><color>ff0000ff</color></IconStyle><PolyStyle><color>5500ff00</color></PolyStyle></Style>
<Folder><name>Lugares de teste</name>
<Placemark><name>Aldeia Alfa</name><styleUrl>#s</styleUrl><Point><coordinates>-52.0,-27.0</coordinates></Point></Placemark>
<Placemark><name>Vila Beta</name><styleUrl>#s</styleUrl><Point><coordinates>-51.0,-28.0</coordinates></Point></Placemark>
<Placemark><name>Terra Gama</name><styleUrl>#s</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>-52,-27 -51.5,-27 -51.5,-27.5 -52,-27</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
</Folder></Document></kml>
""")


@pytest.fixture()
def arquivos(tmp_path):
    x = tmp_path / "arvore_teste.xml"
    x.write_text(XML, encoding="utf-8")
    k = tmp_path / "lugares.kml"
    k.write_text(KML, encoding="utf-8")
    return str(x), str(k)


@pytest.fixture()
def projeto(tmp_path, monkeypatch, arquivos):
    from app.geo import lugares as L
    from app.projeto import armazenamento as A
    monkeypatch.setattr(A, "PASTA_PROJETOS", str(tmp_path / "projetos"))
    A._abertos.clear()                      # cada teste começa sem projetos abertos de outro teste
    L._cache["mun"] = __import__("pandas").DataFrame(columns=["nome", "uf", "latitude", "longitude", "chave"])
    L._cache["funai"]["tis_pontos"] = None
    monkeypatch.setattr(L, "osm", lambda q, centro=None: [])
    return A.criar("Projeto de teste", autor="Teste")


def test_leitura_genopro(arquivos):
    from app.genealogia.genopro import ler_genopro
    t = ler_genopro(arquivos[0], "g")
    leg = t["legenda"].set_index("nome")
    assert set(leg.index) == {"Aldeia Alfa", "Vila Beta", "Sem identificação"}
    assert not leg.loc["Sem identificação", "eh_lugar"]            # não é lugar
    pes = t["pessoas"].set_index("id_genopro")
    assert pes.loc["pai", "geracao"] == 1 and pes.loc["filho", "geracao"] == 2 and pes.loc["neta", "geracao"] == 3
    assert pes.loc["mae", "geracao"] == 1
    pl = t["pessoa_lugar"]
    ref = pl[pl.papel == "referencia"].set_index("pessoa").lugar_nome
    assert ref["g:pai"] == "Aldeia Alfa" and ref["g:filho"] == "Vila Beta"
    assert ref["g:mae"] == "Aldeia Alfa"                          # tom parecido (#0505FA ≈ #0000FF)
    assert "g:neta" not in ref.index                              # sem cor = sem lugar
    assert ((pl.pessoa == "g:filho") & (pl.papel == "nascimento")).any()


def test_fluxo_de_ponta_a_ponta(projeto, arquivos, tmp_path):
    from app.associacao import servico as S
    from app.composicao.desenho import dados_do_mapa
    r = S.importar_genealogia(projeto, arquivos[0], "arvore_teste.xml")
    assert r["pessoas"] == 4 and r["cores"] == 2
    c = S.importar_camadas(projeto, arquivos[1], "lugares.kml")
    assert c["feicoes"] == 3
    b = S.buscar_lugares(projeto, internet=False)
    assert b["sugeridos"] == 2
    assert S.confirmar_lugares(projeto) == 2
    S.confirmar_todas_cores(projeto)
    d = dados_do_mapa(projeto)
    fl = d["fluxos"]
    assert len(fl) == 1 and fl.iloc[0].origem == "aldeia-alfa" and fl.iloc[0].destino == "vila-beta"
    assert fl.iloc[0].pessoas == 1
    # reabrir do disco preserva tudo
    from app.projeto import armazenamento as A
    A._abertos.clear()
    q = A.abrir(projeto.id)
    assert (q.t["lugares"].estado == "confirmada").sum() == 2
    assert len(q.feicoes) == 3 and len(q.t["camadas"]) == 1
    # reenviar o mesmo arquivo substitui, não duplica
    S.importar_camadas(q, arquivos[1], "lugares.kml")
    assert len(q.t["camadas"]) == 1 and len(q.feicoes) == 3


def test_cor_religada(projeto, arquivos):
    from app.associacao import servico as S
    S.importar_genealogia(projeto, arquivos[0], "arvore_teste.xml")
    gid = projeto.meta["genealogias"][0]["id"]
    beta = next(c for c in S.tabela_cores(projeto) if c["nome_legenda"] == "Vila Beta")
    novo = S.novo_lugar(projeto, "Lugar Delta")
    S.definir_cor(projeto, gid, beta["assinatura"], novo)
    pl = projeto.t["pessoa_lugar"]
    filho = pl[(pl.pessoa == f"{gid}:filho") & (pl.papel == "referencia")].iloc[0]
    assert filho.lugar == novo and filho.estado == "confirmada"


def test_frame_respeita_proporcao(projeto):
    from app.composicao.desenho import extensao
    projeto.meta["frame"] = [-53, -28, -52, -27]
    d = dict(lugares=None, contagem=None, camadas=[])
    x0, y0, x1, y1 = extensao(projeto, d, 1.5)
    import math
    kx = math.cos(math.radians((y0 + y1) / 2))
    assert abs((x1 - x0) * kx / (y1 - y0) - 1.5) < 1e-6
    assert x0 <= -53 and x1 >= -52 and y0 <= -28 and y1 >= -27   # o frame cabe inteiro


def test_url_ibge_codifica_mais():
    """O '+' de application/vnd.geo+json precisa ir como %2B (senão o IBGE devolve outro formato)."""
    import requests
    from app.geo.bases import fontes_municipios
    url, params = fontes_municipios("RS")[0]
    pronto = requests.Request("GET", url, params=params).prepare().url
    assert "/estados/43" in pronto and "vnd.geo%2Bjson" in pronto and "intrarregiao=municipio" in pronto


def test_fundo_no_mapa_final(projeto, arquivos, tmp_path, monkeypatch):
    """Com um fundo escolhido, a composição desenha os blocos e cita a fonte do fundo."""
    import io
    from PIL import Image
    from app.associacao import servico as S
    from app.composicao.desenho import desenhar
    from app.geo import bases, fundo
    for k in ("paises_natural_earth", "estados_ibge"):
        monkeypatch.setitem(bases._mem, k, None)
    monkeypatch.setattr(bases, "municipios", lambda ufs: None)
    pedidos = []

    def bloco(nome, z, x, y):
        pedidos.append((nome, z, x, y))
        b = io.BytesIO()
        Image.new("RGB", (256, 256), (200, 220, 200)).save(b, "PNG")
        return b.getvalue()
    monkeypatch.setattr(fundo, "baixar_bloco", bloco)
    S.importar_genealogia(projeto, arquivos[0], "arvore_teste.xml")
    S.importar_camadas(projeto, arquivos[1], "lugares.kml")
    S.buscar_lugares(projeto, internet=False)
    projeto.meta["composicao"]["fundo"] = "topo"
    r = desenhar(projeto, str(tmp_path / "m"), ("png",), dpi=60)
    assert pedidos and all(p[0] == "topo" for p in pedidos)
    assert not [a for a in r["avisos"] if "fundo" in a]
    assert (tmp_path / "m.png").exists()


def test_fluxos_por_decada():
    import pandas as pd
    from app.genealogia.fluxos import SEM_DATA, ano_de, fluxos_entre_geracoes
    assert ano_de("03 Nov 1921") == 1921 and ano_de("abt 1920") == 1920 and ano_de("05/03/1920") == 1920
    assert ano_de("") is None and ano_de(None) is None
    vinc = pd.DataFrame(dict(familia=["f", "f", "f", "f"], pessoa=["pai", "a", "b", "c"],
                             papel=["genitor", "filho", "filho", "filho"]))
    pl = pd.DataFrame(dict(pessoa=["pai", "a", "b", "c"], lugar=["x", "y", "y", "y"], papel="referencia",
                           estado="confirmada"))
    pes = pd.DataFrame(dict(id=["pai", "a", "b", "c"], genealogia="g", nascimento=["1900", "1951", "1972", ""]))
    fl, r = fluxos_entre_geracoes(vinc, pl, pes)
    assert len(fl) == 1 and fl.iloc[0].pessoas == 3                  # sem décadas: um fluxo só, como antes
    assert r["decadas"] == [1950, 1970] and r["com_data"] == 2 and r["com_deslocamento"] == 3
    fl, _ = fluxos_entre_geracoes(vinc, pl, pes, por_decada=True)
    assert dict(zip(fl.decada, fl.pessoas)) == {1950: 1, 1970: 1, SEM_DATA: 1}
    fl, _ = fluxos_entre_geracoes(vinc, pl, pes, de=1960, ate=1990)   # período: só 1970, sem os sem data
    assert len(fl) == 1 and fl.iloc[0].pessoas == 1
    # cor e espessura escolhidas para uma década; as outras seguem automáticas; valor inválido é ignorado
    from app.composicao.desenho import cores_decadas, estilo_decadas
    auto = cores_decadas([1950, 1970])
    est = estilo_decadas([1950, 1970], {"fluxos_estilo_decadas": {"1950": {"cor": "#112233", "largura": "grossa"},
                                                                  "1970": {"cor": "vermelho", "largura": "enorme"}}})
    assert est[1950] == ("#112233", 1.5) and est[1970] == (auto[1970], 1.0) and est[SEM_DATA][0] == auto[SEM_DATA]


def test_nome_no_mapa(projeto, arquivos):
    """Um nome curto só para o mapa: troca o rótulo sem mexer no nome da genealogia; vazio volta ao original."""
    from app.associacao import servico as S
    from app.composicao.desenho import dados_do_mapa
    from app.projeto import armazenamento as A
    S.importar_genealogia(projeto, arquivos[0], "arvore_teste.xml")
    S.importar_camadas(projeto, arquivos[1], "lugares.kml")
    S.buscar_lugares(projeto, internet=False)
    S.confirmar_lugares(projeto)
    S.definir_lugar(projeto, "aldeia-alfa", confirmar=None, nome_mapa="  Alfa  ")
    lg = projeto.t["lugares"].set_index("id")
    assert lg.at["aldeia-alfa", "nome"] == "Aldeia Alfa" and lg.at["aldeia-alfa", "estado"] == "confirmada"
    assert dados_do_mapa(projeto)["lugares"].at["aldeia-alfa", "rotulo"] == "Alfa"
    assert dados_do_mapa(projeto)["lugares"].at["vila-beta", "rotulo"] == "Vila Beta"
    A._abertos.clear()
    q = A.abrir(projeto.id)
    assert q.t["lugares"].set_index("id").at["aldeia-alfa", "nome_mapa"] == "Alfa"
    S.definir_lugar(q, "aldeia-alfa", confirmar=None, nome_mapa="")
    assert dados_do_mapa(q)["lugares"].at["aldeia-alfa", "rotulo"] == "Aldeia Alfa"


def test_icone_e_tamanho_dos_pontos(projeto, arquivos):
    """Ícone e tamanho escolhidos para a camada valem para todos os pontos; valores que não existem são ignorados."""
    import json
    from app.api import camadas as C
    from app.associacao import servico as S
    S.importar_camadas(projeto, arquivos[1], "lugares.kml")
    cam = projeto.t["camadas"]
    cid = cam[cam.tipos.astype(str).str.contains("ponto")].id.iat[0]
    assert C.limpar_estilo({"marcador": "x", "escala": "muito"}) == {}
    assert C.limpar_estilo({"marcador": "^", "escala": 9, "cor_ponto": "#123456"}) == {"marcador": "^", "escala": 4.0, "cor_ponto": "#123456"}
    C.alterar(projeto.id, cid, C.DadosCamada(nome_legenda="Pontos", estilo={"marcador": "s", "escala": 1.5}))
    pts = [f["properties"] for f in json.loads(C.geojson_camada(projeto, cid))["features"] if f["properties"]["tipo"] == "ponto"]
    assert pts and all(p["marcador"] == "s" and p["escala"] == 1.5 for p in pts)
    assert projeto.t["camadas"].set_index("id").at[cid, "nome_legenda"] == "Pontos"
    C.alterar(projeto.id, cid, C.DadosCamada(estilo={}))      # "Do arquivo": volta ao ícone do KML
    pts = [f["properties"] for f in json.loads(C.geojson_camada(projeto, cid))["features"] if f["properties"]["tipo"] == "ponto"]
    assert all(p["marcador"] == "o" for p in pts)


def test_nome_dos_pontos_no_mapa(projeto, arquivos, tmp_path):
    """O nome dos pontos da camada só vai para o mapa final quando a opção está ligada."""
    from app.api import camadas as C
    from app.associacao import servico as S
    from app.composicao import desenho as D
    S.importar_camadas(projeto, arquivos[1], "lugares.kml")
    cam = projeto.t["camadas"]
    cid = cam[cam.tipos.astype(str).str.contains("ponto")].id.iat[0]
    assert C.limpar_estilo({"rotulos": 0}) == {} and C.limpar_estilo({"rotulos": "sim"}) == {"rotulos": True}
    escritos = []
    original = D._desenhar_camadas
    D._desenhar_camadas = lambda *a: (lambda r: (escritos.append(r[2]), r)[1])(original(*a))
    try:
        D.desenhar(projeto, str(tmp_path / "sem"), ("png",), dpi=60)
        C.alterar(projeto.id, cid, C.DadosCamada(estilo={"rotulos": True}))
        D.desenhar(projeto, str(tmp_path / "com"), ("png",), dpi=60)
    finally:
        D._desenhar_camadas = original
    assert escritos[0] == []
    assert {n for _, _, n in escritos[1]} >= {"Aldeia Alfa"}


def test_nome_na_legenda_por_valor():
    """Na legenda, o valor colorido aparece com o nome escrito pela pessoa; sem nome, com o próprio valor."""
    import pandas as pd
    from app.simbologia import atributo as AT
    g = pd.DataFrame({"f_tipo": ["pari", "pari", "acampamento"]})
    est = {"por_atributo": {"campo": "f_tipo", "cores": {"pari": "#111111", "acampamento": "#222222"},
                            "rotulos": {"pari": "Armadilha de pesca (pari)", "acampamento": "  "}}}
    assert AT.itens_legenda(g, est) == [("Armadilha de pesca (pari)", "#111111"), ("acampamento", "#222222")]
