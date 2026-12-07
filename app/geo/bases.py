"""Bases cartográficas de referência (baixadas uma vez e guardadas em cache no disco).

Cada base tem uma fonte principal e uma alternativa; se nenhuma responder, o mapa sai sem ela
e um aviso é registrado (mostrado na prévia), em vez de falhar em silêncio.
"""
from __future__ import annotations

import io
import os

import geopandas as gpd
import pandas as pd
import requests

CACHE = os.environ.get("GENOMAPA_CACHE", os.path.join(os.path.expanduser("~"), ".genomapa", "cache"))
AGENTE = {"User-Agent": "GenoMapa/0.1 (pesquisa genealogica)"}
IBGE = "https://servicodados.ibge.gov.br/api/v3/malhas"
GEOJSON_IBGE = {"formato": "application/vnd.geo+json", "qualidade": "intermediaria"}   # requests codifica o "+"

FONTES = {
    # escala 1:10 milhões: os vizinhos encostam bem melhor nos limites do IBGE que a de 1:50 milhões
    "paises_natural_earth": [
        ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson", None),
        ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson", None)],
    "estados_ibge": [
        (f"{IBGE}/paises/BR", {**GEOJSON_IBGE, "intrarregiao": "UF"}),
        ("https://raw.githubusercontent.com/codeforamerica/click_that_hood/master/public/data/brazil-states.geojson", None)],
}
CODIGO_UF = {11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA", 16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE",
             24: "RN", 25: "PB", 26: "PE", 27: "AL", 28: "SE", 29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP",
             41: "PR", 42: "SC", 43: "RS", 50: "MS", 51: "MT", 52: "GO", 53: "DF"}
SIGLA_CODIGO = {v: k for k, v in CODIGO_UF.items()}
MANTER = ("sigla", "codarea", "NAME", "ADMIN", "ISO_A3", "CONTINENT", "name", "id")

_mem: dict = {}
_falhas: dict = {}
avisos: list[str] = []          # problemas da última composição (lidos pela API)


def fontes_municipios(uf: str):
    cod = SIGLA_CODIGO.get(uf, uf)
    return [(f"{IBGE}/estados/{cod}", {**GEOJSON_IBGE, "intrarregiao": "municipio"}),
            (f"https://raw.githubusercontent.com/tbrugz/geodata-br/master/geojson/geojs-{cod}-mun.json", None)]


def _ler_url(url, params):
    r = requests.get(url, params=params, headers=AGENTE, timeout=90)
    r.raise_for_status()
    if not r.content.lstrip()[:1] == b"{":
        raise ValueError(f"resposta não é GeoJSON ({r.headers.get('content-type')})")
    g = gpd.read_file(io.BytesIO(r.content))
    return (g.set_crs("EPSG:4674") if g.crs is None else g).to_crs("EPSG:4674")


def _baixar(nome: str, fontes, descricao: str) -> gpd.GeoDataFrame | None:
    if nome in _mem:
        if _mem[nome] is None and nome in _falhas:
            avisos.append(_falhas[nome])
        return _mem[nome]
    os.makedirs(CACHE, exist_ok=True)
    arq = os.path.join(CACHE, nome + ".gpkg")
    g, erros = None, []
    if os.path.exists(arq):
        g = gpd.read_file(arq)
    else:
        for url, params in fontes:
            try:
                g = _ler_url(url, params)
                g[[c for c in g.columns if c == "geometry" or c in MANTER]].to_file(arq, driver="GPKG")
                break
            except Exception as e:
                erros.append(f"{url.split('/')[2]}: {e}")
                g = None
        if g is None:
            _falhas[nome] = f"Não consegui baixar {descricao} (" + "; ".join(erros)[:300] + "). O mapa saiu sem essa camada."
            avisos.append(_falhas[nome])
    _mem[nome] = g
    return g


def paises():
    return _baixar("paises_ne_10m", FONTES["paises_natural_earth"], "o contorno dos países (Natural Earth)")


def brasil():
    """Contorno do Brasil feito com os estados do IBGE: casa exatamente com os limites estaduais e municipais
    (o contorno do Natural Earth é mais grosseiro e não coincide com eles)."""
    if "brasil_ibge" not in _mem:
        uf = estados()
        _mem["brasil_ibge"] = None if uf is None else gpd.GeoDataFrame(geometry=[uf.geometry.union_all()], crs=uf.crs)
    return _mem["brasil_ibge"]


def estados():
    return _baixar("estados_ibge", FONTES["estados_ibge"], "os limites estaduais (IBGE)")


def fronteiras():
    """Limites internacionais como linhas: a fronteira do Brasil vem do IBGE (casa com estados e municípios),
    e as fronteiras entre os outros países vêm do Natural Earth, sem o trecho que encosta no Brasil."""
    if "fronteiras" not in _mem:
        br, pz = brasil(), paises()
        partes = []
        if br is not None:
            partes.append(br.boundary)
        if pz is not None:
            col = next((c for c in ("ADMIN", "NAME") if c in pz.columns), None)
            viz = pz[pz[col] != "Brazil"] if col else pz
            linhas = viz.boundary
            if br is not None:
                linhas = linhas.difference(br.geometry.iat[0].buffer(0.05))
            partes.append(linhas[~linhas.is_empty])
        _mem["fronteiras"] = (gpd.GeoDataFrame(geometry=pd.concat(partes, ignore_index=True), crs="EPSG:4674")
                              if partes else None)
    return _mem["fronteiras"]


def estados_internos():
    """Linhas entre estados, sem o contorno externo do Brasil (que é desenhado como limite internacional)."""
    if "estados_internos" not in _mem:
        uf, br = estados(), brasil()
        if uf is None:
            _mem["estados_internos"] = None
        else:
            linhas = uf.boundary
            if br is not None:
                linhas = linhas.difference(br.geometry.iat[0].boundary.buffer(0.002))
            _mem["estados_internos"] = gpd.GeoDataFrame(geometry=linhas[~linhas.is_empty], crs=uf.crs)
    return _mem["estados_internos"]


def siglas_na_area(caixa) -> list[str]:
    ufs = estados()
    if ufs is None:
        return []
    sel = ufs[ufs.intersects(caixa)]
    if "sigla" in sel:
        return list(sel.sigla)
    if "codarea" in sel:
        return [CODIGO_UF.get(int(v), str(v)) for v in sel.codarea]
    return []


def municipios(ufs) -> gpd.GeoDataFrame | None:
    partes = [g for uf in ufs
              if (g := _baixar(f"municipios_{uf}", fontes_municipios(uf), f"os limites municipais de {uf} (IBGE)")) is not None]
    return gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), crs="EPSG:4674") if partes else None
