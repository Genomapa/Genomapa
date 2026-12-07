import json

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from ..associacao import servico as S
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
        c.at[i[0], k] = json.dumps(v) if k == "estilo" else v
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


@r.get("/camadas/{cid}/geojson")
def geojson(pid: str, cid: str):
    """Feições da camada para o mapa interativo (simplificadas se a camada for grande)."""
    p = projeto(pid)
    g = p.feicoes[p.feicoes.camada == cid]
    ficha = p.t["camadas"][p.t["camadas"].id == cid]
    est = json.loads(ficha.estilo.iat[0] or "{}") if len(ficha) and ficha.estilo.iat[0] else {}
    g = g[["id", "nome", "tipo", "cor_ponto", "marcador", "cor_linha", "largura", "cor_area", "alfa_area",
           "f_tipo", "f_periodo", "f_proprietario", "f_genealogia", "f_fonte", "f_obs", "geometry"]].copy()
    for k, v in est.items():
        if k in g:
            g[k] = v
    if len(g) > 150:
        g["geometry"] = g.geometry.simplify(0.0004, preserve_topology=True)
    g = g.to_crs("EPSG:4326")
    return json.loads(g.to_json(na="null"))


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
