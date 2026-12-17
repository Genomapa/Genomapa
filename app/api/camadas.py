import json
import re

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from pydantic import BaseModel

from ..associacao import servico as S
from ..simbologia import atributo as AT
from .comum import projeto, registros, salvar_upload

r = APIRouter(prefix="/api/projetos/{pid}")
ACEITOS = (".kmz", ".kml", ".zip", ".geojson", ".json", ".gpkg")


class DadosCamada(BaseModel):
    nome_legenda: str | None = None
    categoria: str | None = None
    fonte: str | None = None
    visivel: bool | None = None
    ordem: int | None = None
    estilo: dict | None = None


class DadosFeicao(BaseModel):
    nome: str | None = None
    f_tipo: str | None = None
    f_periodo: str | None = None
    f_proprietario: str | None = None
    f_genealogia: str | None = None
    f_fonte: str | None = None
    f_obs: str | None = None


# ícones dos pontos (os mesmos que o mapa final desenha) e limites do tamanho, relativo ao do arquivo (1 = médio)
MARCADORES = ("o", "s", "^", "D", "*", "P", "p")
ESCALA_MIN, ESCALA_MAX = 0.3, 4.0


def limpar_estilo(est: dict) -> dict:
    """Tira do estilo ícone ou tamanho que não existem, para o mapa nunca quebrar por um valor errado."""
    est = dict(est or {})
    if "marcador" in est and est["marcador"] not in MARCADORES:
        del est["marcador"]
    if "rotulos" in est:
        if est["rotulos"]:
            est["rotulos"] = True
        else:
            del est["rotulos"]
    if "escala" in est:
        try:
            est["escala"] = min(max(float(est["escala"]), ESCALA_MIN), ESCALA_MAX)
        except (TypeError, ValueError):
            del est["escala"]
    return est


@r.post("/camadas")
async def enviar(pid: str, arquivos: list[UploadFile] = File(...)):
    p = projeto(pid)
    out = []
    for f in arquivos:
        if not (f.filename or "").lower().endswith(ACEITOS):
            out.append(dict(arquivo=f.filename, erro="Formato não aceito (use KMZ, KML, shapefile em .zip, GeoJSON ou GeoPackage)."))
            continue
        try:
            out.append(S.importar_camadas(p, salvar_upload(f), f.filename))
        except Exception as e:  # arquivo corrompido ou formato inesperado
            out.append(dict(arquivo=f.filename, erro=f"Não consegui ler: {e}"))
    return out


@r.get("/camadas")
def listar(pid: str):
    p = projeto(pid)
    return registros(p.t["camadas"].sort_values("ordem"))


@r.patch("/camadas/{cid}")
def alterar(pid: str, cid: str, d: DadosCamada):
    p = projeto(pid)
    c = p.t["camadas"]
    i = c.index[c.id == cid]
    if not len(i):
        raise HTTPException(404, "Camada não encontrada.")
    for k, v in d.model_dump(exclude_none=True).items():
        c.at[i[0], k] = json.dumps(limpar_estilo(v)) if k == "estilo" else v
    p.salvar("camadas")
    return registros(c.loc[i])[0]


@r.post("/camadas/ordem")
def reordenar(pid: str, ids: list[str]):
    p = projeto(pid)
    c = p.t["camadas"]
    for n, cid in enumerate(ids):
        c.loc[c.id == cid, "ordem"] = n
    p.salvar("camadas")
    return dict(ok=True)


@r.delete("/camadas/{cid}")
def remover(pid: str, cid: str):
    S.remover_camada(projeto(pid), cid)
    return dict(ok=True)


_DECIMAIS = re.compile(r"(-?\d+\.\d{5})\d+")


def geojson_camada(p, cid: str) -> str:
    """Feições da camada para o mapa interativo, já com as cores. Camadas grandes vão simplificadas (na escala
    da tela não se nota) e as coordenadas vão com 5 casas (~1 m): o navegador recebe bem menos."""
    g = p.feicoes[p.feicoes.camada == cid]
    ficha = p.t["camadas"][p.t["camadas"].id == cid]
    est = json.loads(ficha.estilo.iat[0] or "{}") if len(ficha) and ficha.estilo.iat[0] else {}
    g = AT.aplicar(g[["id", "nome", "tipo", "cor_ponto", "marcador", "escala", "cor_linha", "largura", "cor_area",
                      "alfa_area", "f_tipo", "f_periodo", "f_proprietario", "f_genealogia", "f_fonte", "f_obs",
                      "atributos", "geometry"]].copy(), est).drop(columns=["atributos"])
    vazias = [c for c in g.columns if c.startswith("f_") and not g[c].fillna("").astype(str).str.strip().any()]
    g = g.drop(columns=vazias)          # campos vazios em todas as feições não vão (a janela de informações os ignora)
    if len(g):
        x0, y0, x1, y1 = g.total_bounds
        vertices = int(g.geometry.count_coordinates().sum())
        if len(g) > 150 or vertices > 20000:
            tol = 0.0004 if vertices <= 20000 else max(0.0004, max(x1 - x0, y1 - y0) / 4000)
            g["geometry"] = g.geometry.simplify(tol, preserve_topology=True)
    g = g.to_crs("EPSG:4326")
    return _DECIMAIS.sub(r"\1", g.to_json(na="null"))


@r.get("/camadas/{cid}/geojson")
def geojson(pid: str, cid: str):
    return Response(geojson_camada(projeto(pid), cid), media_type="application/json")


@r.get("/camadas/{cid}/campos")
def campos(pid: str, cid: str):
    """Campos que servem para colorir a camada por atributo."""
    p = projeto(pid)
    return AT.campos(p.feicoes[p.feicoes.camada == cid])


@r.get("/camadas/{cid}/valores")
def valores(pid: str, cid: str, campo: str):
    p = projeto(pid)
    return AT.contagem(p.feicoes[p.feicoes.camada == cid], campo)


@r.get("/camadas/{cid}/feicoes")
def feicoes(pid: str, cid: str):
    p = projeto(pid)
    g = p.feicoes[p.feicoes.camada == cid]
    cols = ["id", "nome", "tipo", "atributos", "f_tipo", "f_periodo", "f_proprietario", "f_genealogia", "f_fonte", "f_obs"]
    out = registros(g[cols])
    for o, (_, row) in zip(out, g.iterrows()):
        b = row.geometry.bounds
        o["caixa"] = [b[0], b[1], b[2], b[3]]
    return out


@r.patch("/feicoes/{fid}")
def alterar_feicao(pid: str, fid: int, d: DadosFeicao):
    p = projeto(pid)
    i = p.feicoes.index[p.feicoes.id == fid]
    if not len(i):
        raise HTTPException(404, "Feição não encontrada.")
    for k, v in d.model_dump(exclude_none=True).items():
        p.feicoes.at[i[0], k] = v
    p.salvar("feicoes")
    return dict(ok=True)
