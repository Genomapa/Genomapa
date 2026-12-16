import os

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..composicao.desenho import cores_decadas, dados_do_mapa, desenhar, estilo_decadas, rotulo_decada
from ..composicao.layout import proporcao_mapa, sugerir_titulo
from ..exportacao.exportar import exportar
from .comum import limpar, projeto

r = APIRouter(prefix="/api/projetos/{pid}")


class Frame(BaseModel):
    extensao: list[float] | None = None      # [oeste, sul, leste, norte] em graus


class Composicao(BaseModel):
    titulo: str | None = None
    subtitulo: str | None = None
    periodo: str | None = None
    regiao: str | None = None
    autor: str | None = None
    ano: int | None = None
    colaboracao: str | None = None
    fontes_extra: str | None = None
    observacoes: str | None = None
    folha: str | None = None
    fundo: str | None = None
    sistema: str | None = None              # auto, geo ou utm
    mostrar: dict | None = None


class Exportacao(BaseModel):
    formatos: list[str] = ["png", "pdf", "svg"]
    dados: bool = True


@r.get("/mapa")
def dados_mapa(pid: str):
    """Lugares (com pessoas por genealogia) e fluxos, em GeoJSON, para o mapa interativo."""
    p = projeto(pid)
    d = dados_do_mapa(p)
    cores = {g["id"]: g["cor"] for g in p.meta["genealogias"]}
    nomes_g = {g["id"]: g["nome"] for g in p.meta["genealogias"]}
    lg, cont = d["lugares"], d["contagem"]
    pts = []
    for lid, cg in cont.groupby("lugar"):
        r_ = lg.loc[lid]
        cg = cg.sort_values("pessoas", ascending=False)
        pts.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[float(r_.lon), float(r_.lat)]),
                        properties=dict(id=lid, nome=r_.rotulo, estado=r_.estado, pessoas=int(cg.pessoas.sum()),
                                        cor=cores.get(cg.genealogia.iat[0], "#333"),
                                        detalhe=[dict(genealogia=nomes_g.get(g, g), cor=cores.get(g), pessoas=int(n))
                                                 for g, n in zip(cg.genealogia, cg.pessoas)])))
    fl = []
    por_dec = "decada" in d["fluxos"].columns
    mostrar = p.meta["composicao"]["mostrar"]
    est_dec = estilo_decadas(d["resumo_fluxos"]["decadas"], mostrar) if por_dec else {}
    for x in d["fluxos"].itertuples():
        if x.origem in lg.index and x.destino in lg.index:
            a, b = lg.loc[x.origem], lg.loc[x.destino]
            fl.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[[a.lon, a.lat], [b.lon, b.lat]]),
                           properties=dict(origem=a.rotulo, destino=b.rotulo, pessoas=int(x.pessoas),
                                           cor=est_dec[x.decada][0] if por_dec else cores.get(x.genealogia, "#444"),
                                           fator=est_dec[x.decada][1] if por_dec else 1.0,
                                           decada=rotulo_decada(x.decada) if por_dec else None,
                                           genealogia=nomes_g.get(x.genealogia))))
    return limpar(dict(lugares=dict(type="FeatureCollection", features=pts),
                       fluxos=dict(type="FeatureCollection", features=fl),
                       espessura=p.meta["composicao"]["mostrar"].get("fluxos_espessura", "normal"),
                       resumo=dict(total=d["total_pessoas"], no_mapa=d["pessoas_no_mapa"], fluxos=d["resumo_fluxos"],
                                   # cor automática de cada década, para a Simbologia mostrar e permitir voltar a ela
                                   cores_decadas={str(k): v for k, v in cores_decadas(d["resumo_fluxos"]["decadas"]).items()})))


@r.put("/frame")
def frame(pid: str, f: Frame):
    p = projeto(pid)
    p.meta["frame"] = f.extensao
    p.salvar_meta()
    return dict(frame=f.extensao, proporcao=proporcao_mapa(p.meta["composicao"].get("folha")))


@r.get("/composicao")
def ler_composicao(pid: str):
    p = projeto(pid)
    cats = set(p.t["camadas"][p.t["camadas"].visivel].categoria)
    return limpar(dict(**p.meta["composicao"],
                       titulo_sugerido=sugerir_titulo(p.meta["genealogias"], p.meta["composicao"]["mostrar"], cats),
                       proporcao=proporcao_mapa(p.meta["composicao"].get("folha")), frame=p.meta.get("frame")))


@r.patch("/composicao")
def alterar_composicao(pid: str, c: Composicao):
    p = projeto(pid)
    for k, v in c.model_dump(exclude_none=True).items():
        if k == "mostrar":
            p.meta["composicao"]["mostrar"].update(v)
        else:
            p.meta["composicao"][k] = v
    p.salvar_meta()
    return ler_composicao(pid)


@r.get("/previa")
def previa(pid: str):
    p = projeto(pid)
    base = os.path.join(p.pasta_saidas, "previa")
    with p.trava:
        res = desenhar(p, base, ("png",), dpi=110)
    from urllib.parse import quote
    return FileResponse(res["arquivos"]["png"], media_type="image/png",
                        headers={"Cache-Control": "no-store", "X-Avisos": quote(" | ".join(res["avisos"])),
                                 "X-Sistema": quote(res["sistema"]["motivo"])})


@r.post("/exportar")
def exportar_(pid: str, e: Exportacao):
    p = projeto(pid)
    with p.trava:
        z = exportar(p, tuple(f for f in e.formatos if f in ("png", "pdf", "svg")), e.dados)
    return FileResponse(z, media_type="application/zip", filename=os.path.basename(z))


@r.get("/limites")
def limites(pid: str):
    """Países, estados e municípios (da área do projeto) para o mapa interativo, simplificados."""
    import json as _json

    from shapely.geometry import box as _box

    from ..composicao.layout import proporcao_mapa as _prop
    from ..geo import bases
    p = projeto(pid)
    bases.avisos.clear()
    d = dados_do_mapa(p)
    from ..composicao.desenho import extensao
    x0, y0, x1, y1 = extensao(p, d, _prop(p.meta["composicao"].get("folha")))
    caixa = _box(x0 - 1, y0 - 1, x1 + 1, y1 + 1)
    out = {}
    pz = bases.paises()
    if pz is not None:
        col = next((c for c in ("ADMIN", "NAME") if c in pz.columns), None)
        g = pz[pz.intersects(_box(-95, -60, -25, 15))][[col, "geometry"]].rename(columns={col: "nome"}) if col else None
        if g is not None:
            g["brasil"] = g.nome == "Brazil"
            br = bases.brasil()
            if br is not None:     # o Brasil do IBGE, que casa com estados e municípios
                g.loc[g.brasil, "geometry"] = br.geometry.iat[0].simplify(0.02)
            g["geometry"] = g.geometry.simplify(0.02)
            out["paises"] = _json.loads(g[["brasil", "geometry"]].to_crs("EPSG:4326").to_json())
    uf = bases.estados()
    if uf is not None:
        out["estados"] = _json.loads(uf[["geometry"]].assign(geometry=uf.geometry.simplify(0.005)).to_crs("EPSG:4326").to_json())
    if p.meta["composicao"]["mostrar"].get("municipios", False):
        mun = bases.municipios(bases.siglas_na_area(caixa))
        if mun is not None:
            m = mun[mun.intersects(caixa)][["geometry"]]
            out["municipios"] = _json.loads(m.assign(geometry=m.geometry.simplify(0.001)).to_crs("EPSG:4326").to_json())
    out["avisos"] = list(bases.avisos)
    return out
