"""Exportação: mapa (PNG/PDF/SVG) e dados processados (GeoPackage + CSV), num .zip."""
from __future__ import annotations

import datetime as dt
import os
import zipfile

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point

from ..composicao.desenho import dados_do_mapa, desenhar
from ..texto import slug


def gpkg_dados(p, caminho: str):
    """Camadas classificadas, lugares (com pessoas por genealogia), fluxos como linhas e tabelas da genealogia."""
    if os.path.exists(caminho):
        os.remove(caminho)
    d = dados_do_mapa(p)
    lg = d["lugares"]
    piv = (d["contagem"].pivot_table(index="lugar", columns="genealogia", values="pessoas", aggfunc="sum", fill_value=0)
           if len(d["contagem"]) else pd.DataFrame())
    lug = p.t["lugares"].drop(columns=["candidatos", "chave"]).set_index("id").join(piv).reset_index()
    geo = [Point(o, a) if pd.notna(a) else None for a, o in zip(lug.lat, lug.lon)]
    gpd.GeoDataFrame(lug.astype({c: "float" for c in lug.columns if str(lug[c].dtype) == "Int64"}),
                     geometry=geo, crs="EPSG:4674").to_file(caminho, layer="lugares", driver="GPKG")
    fl = d["fluxos"]
    if len(fl):
        linhas = [LineString([(lg.loc[o].lon, lg.loc[o].lat), (lg.loc[t].lon, lg.loc[t].lat)]) for o, t in zip(fl.origem, fl.destino)]
        gpd.GeoDataFrame(fl, geometry=linhas, crs="EPSG:4674").to_file(caminho, layer="fluxos_entre_geracoes", driver="GPKG")
    cam = p.t["camadas"].set_index("id")
    if len(p.feicoes):
        f = p.feicoes.copy()
        f["camada_legenda"] = f.camada.map(cam.nome_legenda)
        f["categoria"] = f.camada.map(cam.categoria)
        f.to_file(caminho, layer="feicoes", driver="GPKG", geometry_type="Unknown")
    import pyogrio
    for nome in ("pessoas", "familias", "vinculos", "pessoa_lugar", "camadas", "associacoes"):
        df = p.t[nome].copy()
        for c in df.columns:
            if str(df[c].dtype) == "Int64":
                df[c] = df[c].astype(float)
        if len(df):
            pyogrio.write_dataframe(df, caminho, layer=nome, driver="GPKG")


def exportar(p, formatos=("png", "pdf", "svg"), dados=True) -> str:
    """Gera tudo numa pasta com data e hora e devolve o caminho do .zip."""
    carimbo = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    pasta = os.path.join(p.pasta_saidas, carimbo)
    os.makedirs(pasta, exist_ok=True)
    nome = slug(p.meta.get("nome", "mapa"))
    r = desenhar(p, os.path.join(pasta, nome), formatos, dpi=300)
    if dados:
        gpkg_dados(p, os.path.join(pasta, f"{nome}_dados.gpkg"))
        lg = p.t["lugares"].drop(columns=["candidatos", "chave"])
        lg.to_csv(os.path.join(pasta, f"{nome}_lugares.csv"), index=False, encoding="utf-8-sig")
        pes = p.t["pessoas"][~p.t["pessoas"].eh_legenda].drop(columns=["eh_legenda"])
        pl = p.t["pessoa_lugar"].merge(p.t["lugares"][["id", "nome"]].rename(columns={"id": "lugar", "nome": "lugar_nome"}),
                                       on="lugar", how="left")
        pes.merge(pl[pl.papel == "referencia"][["pessoa", "lugar_nome", "estado"]], left_on="id", right_on="pessoa",
                  how="left").drop(columns="pessoa").to_csv(os.path.join(pasta, f"{nome}_pessoas.csv"), index=False,
                                                            encoding="utf-8-sig")
    zip_ = os.path.join(p.pasta_saidas, f"{nome}_{carimbo}.zip")
    with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(pasta)):
            z.write(os.path.join(pasta, f), f)
    return zip_
