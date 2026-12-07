"""Camadas de referência: dados oficiais que a pessoa liga com um clique, sem ter os arquivos.

Tudo o que costuma entrar em conflito com terras indígenas: as próprias Terras Indígenas (FUNAI), Unidades de
Conservação (CNUC/MMA), hidrelétricas e reservatórios (ANEEL/SIGEL) e processos minerários (ANM/SIGMINE).

Para não deixar o programa pesado:
- só se baixa a área do projeto (com folga), nunca o Brasil inteiro;
- o que foi baixado fica guardado no disco (pasta de cache, a mesma das bases do IBGE) por 30 dias,
  e uma área já baixada que contenha a pedida é reaproveitada sem ir à internet;
- as geometrias já vêm simplificadas (~20 m), o que não muda nada no mapa e encolhe muito o arquivo;
- nada é baixado sem a pessoa pedir.

Fontes verificadas em dez/2026 (todas gratuitas e sem chave). O INCRA (assentamentos) ficou de fora:
acervofundiario.incra.gov.br e certificacao.incra.gov.br não respondiam (o endereço não existe na rede).
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import time

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import box

from .bases import AGENTE, CACHE

CRS = "EPSG:4674"
LIMITE_FEICOES = 5000       # acima disso a área é grande demais para um mapa de trabalho
MAIOR_LADO = 12.0           # graus (~1.300 km): mais que isso, pedir para diminuir a área
GRADE = 0.25                # a área é arredondada para fora nesta grade, para o cache servir de novo
VALIDADE = 30 * 24 * 3600   # segundos
TOLERANCIA = 0.0002         # graus (~20 m) de simplificação ao guardar
TEMPO = 60

WFS_FUNAI = "https://geoserver.funai.gov.br/geoserver/Funai/ows"
WFS_INDE = "https://geoservicos.inde.gov.br/geoserver/{ns}/ows"
SIGEL = "https://sigel.aneel.gov.br/arcgis/rest/services/PORTAL/WFS/MapServer/{n}/query"
SIGMINE = "https://geo.anm.gov.br/arcgis/rest/services/SIGMINE/dados_anm/MapServer/{n}/query"

_CAMPOS_CNUC = {"nome_uc": "Nome", "categoria": "Categoria", "grupo": "Grupo", "esfera": "Esfera",
                "org_gestor": "Órgão gestor", "cria_ato": "Ato de criação", "ha_total": "Área (ha)",
                "municipio": "Municípios", "situacao": "Situação"}
_HIDRO = {"NOME": "Nome", "FASE": "Fase", "PROPRIETAR": "Proprietário", "RIO": "Rio", "POT_KW": "Potência (kW)",
          "MUNIC_1": "Município", "UF_1": "UF"}

# Cada item: o que é, de onde vem e como fica no mapa. Em "fontes", a primeira que responder é usada.
CATALOGO = [
    dict(id="ti", nome="Terras Indígenas", orgao="FUNAI", tipo="area", categoria="terra",
         descricao="Limites de todas as terras indígenas, em qualquer fase (em estudo, delimitada, declarada, "
                   "homologada, regularizada).",
         credito="Terras Indígenas: FUNAI (geoserver.funai.gov.br)",
         cor="#c07a12", alfa=0.22, bytes_feicao=9000,
         fontes=[dict(modo="wfs", url=WFS_FUNAI, camada="Funai:tis_poligonais", nome="terrai_nome", tipo="fase_ti",
                      campos={"terrai_nome": "Nome", "etnia_nome": "Povo", "fase_ti": "Fase",
                              "modalidade_ti": "Modalidade", "municipio_nome": "Municípios", "uf_sigla": "UF",
                              "superficie_perimetro_ha": "Área (ha)"})]),
    dict(id="uc", nome="Unidades de Conservação", orgao="MMA / ICMBio", tipo="area", categoria="limite",
         descricao="Parques, reservas, florestas nacionais, APAs e RPPNs federais, estaduais e municipais "
                   "(Cadastro Nacional de Unidades de Conservação).",
         credito="Unidades de Conservação: CNUC/MMA (geoservicos.inde.gov.br)",
         cor="#2f7d3b", alfa=0.2, bytes_feicao=7000,
         fontes=[
             # obs.: a versão "cnuc_2026_03_atualizado" do MMA estava com os nomes trocados entre as áreas
             dict(modo="wfs", url=WFS_INDE.format(ns="MMA"), camada="MMA:cnuc_2026_03", nome="nome_uc",
                  tipo="grupo", campos=_CAMPOS_CNUC),
             dict(modo="wfs", url=WFS_INDE.format(ns="MMA"), camada="MMA:cnuc_2025_08", nome="nome_uc",
                  tipo="grupo", campos=_CAMPOS_CNUC),
             dict(modo="wfs", url=WFS_INDE.format(ns="ICMBio"), camada="ICMBio:limiteucsfederais_a",
                  nome="nomeuc", tipo="grupouc", credito="Unidades de Conservação federais: ICMBio",
                  campos={"nomeuc": "Nome", "categoria_": "Categoria", "grupouc": "Grupo", "esferaadm": "Esfera",
                          "criacaoato": "Ato de criação", "areahaalb": "Área (ha)"})]),
    dict(id="hidreletricas", nome="Hidrelétricas (UHE, PCH e CGH)", orgao="ANEEL", tipo="ponto", categoria="outro",
         descricao="Usinas hidrelétricas, pequenas centrais (PCH) e centrais geradoras (CGH), em operação, "
                   "em construção ou planejadas.",
         credito="Hidrelétricas: ANEEL/SIGEL (sigel.aneel.gov.br)",
         cor="#1f5fa8", marcador="^", bytes_feicao=260,
         fontes=[dict(modo="arcgis", url=SIGEL.format(n=n), nome="NOME", tipo_fixo=t, campos=_HIDRO)
                 for n, t in ((8, "Usina hidrelétrica (UHE)"), (7, "Pequena central (PCH)"),
                              (6, "Central geradora (CGH)"))],
         juntar=True),
    dict(id="reservatorios", nome="Reservatórios de hidrelétricas", orgao="ANEEL", tipo="area", categoria="corpo d'água",
         descricao="Área alagada pelos reservatórios (nível máximo), quando a ANEEL tem o desenho.",
         credito="Reservatórios: ANEEL/SIGEL (sigel.aneel.gov.br)",
         cor="#3d8fd1", alfa=0.45, bytes_feicao=8000,
         fontes=[dict(modo="arcgis", url=SIGEL.format(n=15), nome="USINA", tipo="TIPO_AHE", tolerancia=0.0005,
                      campos={"USINA": "Usina", "TIPO_AHE": "Tipo", "RIO": "Rio", "AREA_HA": "Área (ha)"})]),
    dict(id="mineracao", nome="Processos minerários", orgao="ANM", tipo="area", categoria="outro",
         descricao="Áreas com pedido ou autorização de pesquisa e lavra de minérios, inclusive garimpo "
                   "(processos ativos na Agência Nacional de Mineração).",
         credito="Processos minerários: ANM/SIGMINE (geo.anm.gov.br)",
         cor="#a4532a", alfa=0.25, bytes_feicao=650,
         fontes=[dict(modo="arcgis", url=SIGMINE.format(n=0), nome="PROCESSO", tipo="FASE",
                      campos={"PROCESSO": "Processo", "FASE": "Fase", "SUBS": "Substância", "USO": "Uso",
                              "NOME": "Titular", "AREA_HA": "Área (ha)", "ULT_EVENTO": "Último evento"})]),
]
POR_ID = {c["id"]: c for c in CATALOGO}


class SemInternet(Exception):
    """A fonte não respondeu (sem internet ou site fora do ar)."""


class AreaGrande(Exception):
    """A área pedida é grande demais para baixar."""


# ------------------------------------------------------------------ área
def area_baixar(x0, y0, x1, y1, folga=0.15) -> tuple[float, float, float, float]:
    """Área com folga, arredondada para fora na grade (assim pequenas mudanças de enquadramento reaproveitam o cache)."""
    mx, my = (x1 - x0) * folga, (y1 - y0) * folga
    x0, y0, x1, y1 = x0 - mx, y0 - my, x1 + mx, y1 + my
    q = lambda v, f: round(f(v / GRADE) * GRADE, 4)
    caixa = (q(x0, math.floor), q(y0, math.floor), q(x1, math.ceil), q(y1, math.ceil))
    if max(caixa[2] - caixa[0], caixa[3] - caixa[1]) > MAIOR_LADO:
        raise AreaGrande("A área do mapa é grande demais para baixar camadas de referência (mais de uns 1.300 km). "
                         "Aproxime o enquadramento na etapa Composição e tente de novo.")
    return caixa


# ------------------------------------------------------------------ download
def _sessao() -> requests.Session:
    """Conexão que confia nos certificados do sistema (Windows/macOS). O servidor da FUNAI não manda o certificado
    intermediário; o sistema completa a cadeia sozinho, o pacote certifi (padrão do requests) não."""
    s = requests.Session()
    try:
        import ssl

        import truststore
        from requests.adapters import HTTPAdapter

        class _Sistema(HTTPAdapter):
            def init_poolmanager(self, *a, **k):
                k["ssl_context"] = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                return super().init_poolmanager(*a, **k)
        s.mount("https://", _Sistema())
    except ImportError:
        pass
    return s


_http = _sessao()


def _pedir(url, params, json_=True):
    try:
        r = _http.get(url, params=params, headers=AGENTE, timeout=TEMPO)
    except (requests.ConnectionError, requests.Timeout) as e:
        raise SemInternet(str(e)) from e
    if r.status_code >= 400:
        raise SemInternet(f"{url.split('/')[2]} respondeu {r.status_code}")
    if not json_:
        return r.text
    try:
        return r.json()
    except ValueError as e:
        raise SemInternet(f"{url.split('/')[2]} não devolveu dados ({r.headers.get('content-type')})") from e


def _wfs(f, caixa, contar=False):
    base = dict(service="WFS", request="GetFeature", typeName=f["camada"])
    bb = ",".join(str(v) for v in caixa)
    if contar:
        t = _pedir(f["url"], {**base, "version": "1.1.0", "resultType": "hits", "bbox": bb + ",EPSG:4326"}, json_=False)
        m = re.search(r'numberOfFeatures="(\d+)"', t)
        if not m:
            raise SemInternet("resposta inesperada ao contar")
        return int(m.group(1))
    d = _pedir(f["url"], {**base, "version": "1.0.0", "outputFormat": "application/json", "srsName": "EPSG:4326",
                          "bbox": bb, "maxFeatures": LIMITE_FEICOES + 1})
    if "features" not in d:
        raise SemInternet("resposta sem feições")
    return d["features"]


def _arcgis(f, caixa, contar=False):
    base = dict(geometry=",".join(str(v) for v in caixa), geometryType="esriGeometryEnvelope", inSR=4326,
                spatialRel="esriSpatialRelIntersects", where="1=1")
    if contar:
        d = _pedir(f["url"], {**base, "returnCountOnly": "true", "f": "json"})
        if "count" not in d:
            raise SemInternet(str(d.get("error", d))[:200])
        return int(d["count"])
    # Páginas pelo número do registro (OBJECTID > último já recebido). A paginação por posição (resultOffset)
    # do servidor da ANM repete e pula registros entre as páginas.
    out, ultimo = [], -1
    while True:
        d = _pedir(f["url"], {**base, "where": f"OBJECTID>{ultimo}", "outFields": ",".join(f["campos"]) + ",OBJECTID",
                              "outSR": 4326, "f": "geojson", "orderByFields": "OBJECTID",
                              "maxAllowableOffset": f.get("tolerancia", TOLERANCIA), "geometryPrecision": 5,
                              "resultRecordCount": 1000})
        if "features" not in d:
            raise SemInternet(str(d.get("error", d))[:200])
        novos = d["features"]
        if not novos or len(out) > LIMITE_FEICOES:
            return out
        out += novos
        ultimo = max(int(x.get("id", (x.get("properties") or {}).get("OBJECTID", ultimo))) for x in novos)


def _baixar_fonte(f, caixa, contar=False):
    return (_wfs if f["modo"] == "wfs" else _arcgis)(f, caixa, contar)


def _texto(v):
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v:,.0f}".replace(",", ".") if abs(v) >= 100 else f"{v:g}"
    return str(v).strip()


def _tabela(feats, f) -> gpd.GeoDataFrame:
    linhas = []
    for x in feats:
        if not x.get("geometry"):
            continue
        pr = x.get("properties") or {}
        atrib = {rot: _texto(pr.get(k)) for k, rot in f["campos"].items() if _texto(pr.get(k))}
        tipo = f.get("tipo_fixo") or _texto(pr.get(f.get("tipo", ""), ""))
        if f.get("tipo_fixo"):
            atrib = {"Tipo": tipo, **atrib}
        linhas.append(dict(nome=_texto(pr.get(f["nome"])), f_tipo=tipo,
                           atributos=json.dumps(atrib, ensure_ascii=False), geometry=x["geometry"]))
    if not linhas:
        return gpd.GeoDataFrame(columns=["nome", "f_tipo", "atributos", "geometry"], geometry="geometry", crs=CRS)
    g = gpd.GeoDataFrame.from_features(
        [dict(type="Feature", geometry=l.pop("geometry"), properties=l) for l in linhas], crs="EPSG:4326")
    g = g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(CRS)
    if f["modo"] == "wfs":     # o ArcGIS já simplifica no servidor
        g["geometry"] = g.geometry.simplify(TOLERANCIA, preserve_topology=True)
    return g[["nome", "f_tipo", "atributos", "geometry"]]


def _arq_cache(rid, caixa):
    return os.path.join(CACHE, "referencia", f"{rid}_{'_'.join(f'{v:g}' for v in caixa)}.gpkg")


def _do_cache(rid, caixa):
    """Uma área já baixada (e ainda válida) que contenha a pedida."""
    alvo = box(*caixa)
    for arq in glob.glob(os.path.join(CACHE, "referencia", f"{rid}_*.gpkg")):
        try:
            vals = [float(v) for v in os.path.basename(arq)[len(rid) + 1:-5].split("_")]
        except ValueError:
            continue
        if len(vals) == 4 and box(*vals).contains(alvo) and time.time() - os.path.getmtime(arq) < VALIDADE:
            g = gpd.read_file(arq)
            return g[g.intersects(alvo)].reset_index(drop=True), json.load(open(arq + ".json", encoding="utf-8"))
    return None


def baixar(rid: str, caixa) -> tuple[gpd.GeoDataFrame, dict]:
    """Feições da camada de referência na área (do cache, se já houver). Devolve (feições, informações)."""
    item = POR_ID[rid]
    achado = _do_cache(rid, caixa)
    if achado:
        g, info = achado
        return g, {**info, "do_cache": True}
    t0, erros = time.time(), []
    partes, credito = [], item["credito"]
    for f in item["fontes"]:
        try:
            if f["modo"] == "arcgis" and _baixar_fonte(f, caixa, contar=True) > LIMITE_FEICOES:
                feats = [None] * (LIMITE_FEICOES + 1)     # contar antes evita baixar milhares à toa
            else:
                feats = _baixar_fonte(f, caixa)
        except SemInternet as e:
            erros.append(str(e))
            if item.get("juntar"):
                raise SemInternet("; ".join(erros)) from e
            continue
        if len(feats) > LIMITE_FEICOES:
            raise AreaGrande(f"Há mais de {num(LIMITE_FEICOES)} {item['nome'].lower()} nesta área: o mapa ficaria "
                             "pesado demais. Aproxime o enquadramento na etapa Composição e tente de novo.")
        partes.append(_tabela(feats, f))
        credito = f.get("credito", credito)
        if not item.get("juntar"):
            break
    if not partes:
        raise SemInternet("; ".join(erros))
    g = gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), geometry="geometry", crs=CRS)
    g = g[g.intersects(box(*caixa))].reset_index(drop=True)    # o filtro dos serviços é pelo retângulo envolvente
    info = dict(credito=credito, baixado=time.strftime("%d/%m/%Y"), segundos=round(time.time() - t0, 1))
    for k in [k for k in _contagens if k[0] == rid]:
        del _contagens[k]
    if len(g):     # área vazia não vai para o cache (contar de novo custa pouco)
        os.makedirs(os.path.join(CACHE, "referencia"), exist_ok=True)
        arq = _arq_cache(rid, caixa)
        g.to_file(arq, driver="GPKG", engine="pyogrio", geometry_type="Unknown")
        json.dump(info, open(arq + ".json", "w", encoding="utf-8"), ensure_ascii=False)
    return g, {**info, "do_cache": False}


_contagens: dict = {}


def estimar(rid: str, caixa) -> dict:
    """Quantas feições há na área e o tamanho aproximado (sem baixar as geometrias)."""
    item = POR_ID[rid]
    if (rid, caixa) in _contagens:
        return _contagens[(rid, caixa)]
    achado = _do_cache(rid, caixa)
    if achado:
        n = len(achado[0])
    else:
        n = 0
        for f in item["fontes"]:
            try:
                n += _baixar_fonte(f, caixa, contar=True)
            except SemInternet:
                if item.get("juntar"):
                    raise
                continue
            if not item.get("juntar"):
                break
        else:
            if not item.get("juntar"):
                raise SemInternet("nenhuma fonte respondeu")
    out = dict(n=n, kb=round(n * item["bytes_feicao"] / 1024), grande=n > LIMITE_FEICOES, guardada=bool(achado))
    _contagens[(rid, caixa)] = out
    return out


def num(v) -> str:
    return f"{v:,}".replace(",", ".")
