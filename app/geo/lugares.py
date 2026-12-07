"""Onde fica cada lugar citado na genealogia.

Nenhuma lista de lugares fica no código. As sugestões vêm, nesta ordem de confiança:
coordenada já confirmada no projeto → feições com o mesmo nome nos arquivos do usuário →
Terras Indígenas da FUNAI → municípios do IBGE → feições com nome parecido → OpenStreetMap.
Tudo sai como *sugestão*; quem confirma é o usuário.
"""
from __future__ import annotations

import io
import math
import re
import time

import numpy as np
import pandas as pd
import requests

from ..texto import chave

URL_MUN = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
URL_UF = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/estados.csv"
FUNAI_WFS = "https://geoserver.funai.gov.br/geoserver/Funai/ows"
AGENTE = {"User-Agent": "GenoMapa/0.1 (pesquisa genealogica)"}

_cache: dict = {"mun": None, "funai": {}, "osm": {}}
PREFIXOS = r"^(TI|T\.I\.|Terra Ind[ií]gena|Aldeia|Tekoa|Tekoha|Toldo|Fazenda|Acampamento|Retomada|Comunidade|Vila|Distrito)\s+"


def km(a, b) -> float:
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def variantes(nome: str) -> list[str]:
    """'Pinhal (TI Rio das Cobras)' → ['Pinhal (TI Rio das Cobras)', 'TI Rio das Cobras', 'Rio das Cobras', 'Pinhal']"""
    out = [nome] + re.findall(r"\(([^)]*)\)", nome)
    fora = re.sub(r"\([^)]*\)", "", nome).strip()
    out += [fora] + [p.strip() for p in re.split(r"[/;]", fora) if p.strip()]
    limpo = []
    for v in out:
        for x in (v.strip(), re.sub(PREFIXOS, "", v.strip(), flags=re.I)):
            if len(chave(x)) >= 3 and x not in limpo:
                limpo.append(x)
    return limpo


def municipios() -> pd.DataFrame:
    if _cache["mun"] is None:
        try:
            m = pd.read_csv(URL_MUN, encoding="utf-8-sig")
            u = pd.read_csv(URL_UF, encoding="utf-8-sig")
            mun = m.merge(u[["codigo_uf", "uf"]], on="codigo_uf")
            mun["chave"] = mun.nome.map(chave)
            _cache["mun"] = mun
        except Exception:
            _cache["mun"] = pd.DataFrame(columns=["nome", "uf", "latitude", "longitude", "chave"])
    return _cache["mun"]


def funai(camada="tis_pontos"):
    if camada not in _cache["funai"]:
        try:
            import geopandas as gpd
            r = requests.get(FUNAI_WFS, timeout=90, headers=AGENTE,
                             params=dict(service="WFS", version="1.0.0", request="GetFeature",
                                         typeName=f"Funai:{camada}", outputFormat="application/json"))
            r.raise_for_status()
            g = gpd.read_file(io.BytesIO(r.content))
            g = (g.set_crs("EPSG:4674") if g.crs is None else g).to_crs("EPSG:4674")
            col = next((c for c in g.columns if c.lower() == "terrai_nome"), None)
            g["nome"] = g[col].astype(str) if col else ""
            g["chave"] = g.nome.map(chave)
            _cache["funai"][camada] = g
        except Exception:
            _cache["funai"][camada] = None
    return _cache["funai"][camada]


def osm(q: str, centro=None):
    k = (q, centro)
    if k in _cache["osm"]:
        return _cache["osm"][k]
    par = {"q": q, "format": "json", "limit": 5, "countrycodes": "br,ar,py,uy"}
    if centro:
        par["viewbox"] = f"{centro[1]-6},{centro[0]+6},{centro[1]+6},{centro[0]-6}"
    try:
        time.sleep(1.1)                                  # regra de uso do Nominatim: 1 consulta por segundo
        r = requests.get("https://nominatim.openstreetmap.org/search", params=par, headers=AGENTE, timeout=20).json()
        res = [(float(x["lat"]), float(x["lon"]), x.get("display_name", "")) for x in r]
    except Exception:
        res = []
    _cache["osm"][k] = res
    return res


def tabela_feicoes(feicoes, camadas) -> pd.DataFrame:
    """Pontos e áreas com nome nos arquivos do usuário (nome, chave, lat, lon, origem, feicao)."""
    if feicoes is None or not len(feicoes):
        return pd.DataFrame(columns=["nome", "chave", "lat", "lon", "origem", "feicao"])
    g = feicoes[feicoes.tipo.isin(["ponto", "area"]) & (feicoes.nome.fillna("").str.len() > 0)]
    nomes_cam = camadas.set_index("id").nome_legenda.to_dict() if len(camadas) else {}
    p = g.geometry.representative_point()
    return pd.DataFrame(dict(nome=g.nome.values, chave=g.nome.map(chave).values, lat=p.y.values, lon=p.x.values,
                             origem=[f"{a}: {nomes_cam.get(c, c)}" for a, c in zip(g.arquivo, g.camada)],
                             feicao=g.id.values))


def centro(nomes, confirmados: dict, tab: pd.DataFrame):
    pts, mun = [], municipios()
    for n in nomes:
        for v in variantes(n):
            k = chave(v)
            if k in confirmados:
                pts.append(confirmados[k]); break
            a = tab[tab.chave == k]
            if len(a):
                pts.append((a.lat.iat[0], a.lon.iat[0])); break
            m = mun[mun.chave == k]
            if len(m) == 1:
                pts.append((m.latitude.iat[0], m.longitude.iat[0])); break
    if len(pts) < 2:
        return None
    return float(np.median([p[0] for p in pts])), float(np.median([p[1] for p in pts]))


def sugestoes(nome: str, tab: pd.DataFrame, centro_regiao=None, raio_km=700, internet=True, confirmados=None):
    """Até 8 candidatos [{lat, lon, rotulo, fonte, prio, dist, feicao}], do mais confiável ao menos."""
    cands = []

    def add(lat, lon, rotulo, fonte, prio, feicao=None):
        if lat is None or lat != lat:
            return
        d = km(centro_regiao, (lat, lon)) if centro_regiao else 0.0
        cands.append(dict(lat=float(lat), lon=float(lon), rotulo=rotulo, fonte=fonte, prio=prio,
                          dist=round(d, 1), feicao=None if feicao is None else int(feicao)))

    chaves = list(dict.fromkeys(chave(v) for v in variantes(nome)))
    for k in chaves:
        if confirmados and k in confirmados:
            add(*confirmados[k], f"{nome} — já confirmado em outro projeto", "confirmado antes", 0)
    for k in chaves:
        for r in tab[tab.chave == k].head(3).itertuples():
            add(r.lat, r.lon, f"{r.nome} — {r.origem}", f"seu arquivo ({r.origem})", 1, r.feicao)
    tp = funai("tis_pontos") if internet else None
    if tp is not None:
        for k in chaves:
            if len(k) < 4:
                continue
            for _, r in tp[tp.chave == k].head(2).iterrows():
                q = r.geometry.representative_point()
                extra = ", ".join(str(r.get(c)) for c in ("etnia_nome", "municipio_nome", "uf_sigla") if r.get(c))
                add(q.y, q.x, f"Terra Indígena {r['nome']} ({extra}) — FUNAI", "FUNAI", 2)
    mun = municipios()
    for k in chaves:
        for r in mun[mun.chave == k].itertuples():
            add(r.latitude, r.longitude, f"Município {r.nome}/{r.uf} — IBGE", f"IBGE (município {r.nome}/{r.uf})", 2.5)
    for k in chaves:
        if len(k) < 5:
            continue
        m = tab[tab.chave.str.contains(r"\b" + re.escape(k) + r"\b", regex=True) & (tab.chave != k)]
        for r in m.head(3).itertuples():
            add(r.lat, r.lon, f"{r.nome} — {r.origem} (nome parecido)", f"seu arquivo, nome parecido ({r.origem})", 3, r.feicao)
    perto = [c for c in cands if not centro_regiao or c["dist"] <= raio_km]
    if internet and not any(c["prio"] <= 2.5 for c in perto):
        for q in variantes(nome)[:3]:
            for lat, lon, desc in osm(q, centro_regiao)[:3]:
                add(lat, lon, f"{desc[:75]} — OpenStreetMap", "OpenStreetMap", 4)
            if any(c["prio"] == 4 and (not centro_regiao or c["dist"] <= raio_km) for c in cands):
                break
    vistos, unicos = set(), []
    for c in sorted(cands, key=lambda c: (bool(centro_regiao) and c["dist"] > raio_km, c["prio"], c["dist"])):
        k = (round(c["lat"], 2), round(c["lon"], 2))
        if k not in vistos:
            vistos.add(k)
            unicos.append(c)
    return unicos[:8]
