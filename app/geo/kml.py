"""Leitura de camadas geográficas: KMZ/KML (com a simbologia do arquivo), shapefile em .zip, GeoJSON, GeoPackage.

Cada arquivo vira fichas de camada + feições. A organização segue o próprio arquivo:
KMZ com pastas → pasta principal = grupo, subpasta = camada; arquivo de uma pasta só → uma camada.
"""
from __future__ import annotations

import io
import json
import os
import re
import zipfile

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, MultiLineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union

from ..texto import chave, slug

CRS = "EPSG:4674"   # SIRGAS 2000
K = "{http://www.opengis.net/kml/2.2}"
PALETA_CAMADAS = ["#1f77b4", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#ff7f0e"]

ESTILO_PADRAO = dict(cor_ponto="#d62728", marcador="o", escala=1.0, cor_linha="#555555", largura=1.0,
                     cor_area="#888888", alfa_area=0.3, sem_contorno=False)

CATEGORIAS = {
    "ponto": ["local histórico", "residência", "nascimento", "casamento", "falecimento", "igreja", "fazenda",
              "cidade", "aldeia", "patrimônio", "outro"],
    "linha": ["deslocamento", "migração", "rota", "rio", "limite", "conexão genealógica", "outro"],
    "area": ["terra", "área histórica", "corpo d'água", "bacia", "limite", "outro"],
}
_PALAVRAS = [  # palavra no nome da camada → categoria sugerida (só sugestão; o usuário decide)
    (r"\b(rio|rios|arroio|hidro|drenagem|curso)", {"linha": "rio", "area": "corpo d'água", "ponto": "outro"}),
    (r"\b(bacia)", {"area": "bacia"}),
    (r"\b(massa|lago|represa|reservat)", {"area": "corpo d'água"}),
    (r"\b(terra|terras|ti|tis|indigena|car|imove|lote|fazenda)", {"area": "terra", "ponto": "aldeia"}),
    (r"\b(historic)", {"ponto": "local histórico", "area": "área histórica", "linha": "rota"}),
    (r"\b(arqueolog|sitio|patrimon)", {"ponto": "patrimônio", "area": "área histórica"}),
    (r"\b(limite|municip|estado)", {"linha": "limite", "area": "limite"}),
    (r"\b(desloc|migra|rota|caminho|trilha)", {"linha": "deslocamento"}),
    (r"\b(igreja|capela)", {"ponto": "igreja"}),
    (r"\b(cidade|sede)", {"ponto": "cidade"}),
]


def sugerir_categoria(nome: str, tipo: str) -> str:
    k = chave(nome)
    for padrao, por_tipo in _PALAVRAS:
        if re.search(padrao, k) and tipo in por_tipo:
            return por_tipo[tipo]
    return "outro"


def _kml_cor(c, padrao="#555555"):
    """Cor do KML (aabbggrr) → ('#rrggbb', alfa 0–1)."""
    c = (c or "").strip().lstrip("#")
    if len(c) != 8:
        return padrao, 1.0
    a, b, g, r = c[0:2], c[2:4], c[4:6], c[6:8]
    return f"#{r}{g}{b}".lower(), int(a, 16) / 255


def _marcador(href):
    h = (href or "").lower()
    for k, m in (("triangle", "^"), ("square", "s"), ("star", "*"), ("diamond", "D"), ("cross", "P"), ("polygon", "p")):
        if k in h:
            return m
    return "o"


def _estilo(el):
    if el is None:
        return {}
    ic, ln, pl = el.find(K + "IconStyle"), el.find(K + "LineStyle"), el.find(K + "PolyStyle")
    e = {}
    if ic is not None:
        e["cor_ponto"], _ = _kml_cor(ic.findtext(K + "color"), "#d62728")
        e["marcador"] = _marcador(ic.findtext(f"{K}Icon/{K}href"))
        try:
            e["escala"] = float(ic.findtext(K + "scale") or 1)
        except ValueError:
            pass
    if ln is not None:
        e["cor_linha"], _ = _kml_cor(ln.findtext(K + "color"), "#555555")
        try:
            e["largura"] = float(ln.findtext(K + "width") or 1)
        except ValueError:
            pass
    if pl is not None:
        e["cor_area"], e["alfa_area"] = _kml_cor(pl.findtext(K + "color"), "#888888")
        if (pl.findtext(K + "fill") or "1").strip() == "0":
            e["alfa_area"] = 0.0
        if (pl.findtext(K + "outline") or "1").strip() == "0":
            e["sem_contorno"] = True
    return e


def _coords(el):
    t = el.findtext(K + "coordinates") or ""
    out = []
    for x in t.split():
        p = x.split(",")
        if len(p) >= 2:
            try:
                out.append((float(p[0]), float(p[1])))
            except ValueError:
                pass
    return out


def ler_kml(caminho: str, nome_arquivo: str | None = None) -> gpd.GeoDataFrame:
    from lxml import etree
    nome_arquivo = nome_arquivo or os.path.basename(caminho)
    dados = open(caminho, "rb").read()
    if dados[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(dados)) as z:
            kmls = [n for n in z.namelist() if n.lower().endswith(".kml")]
            if not kmls:
                raise ValueError(f"'{nome_arquivo}' não tem nenhum .kml dentro.")
            dados = z.read("doc.kml" if "doc.kml" in kmls else kmls[0])
    raiz = etree.fromstring(dados, etree.XMLParser(recover=True, huge_tree=True))
    if raiz is None:
        raise ValueError(f"'{nome_arquivo}' não é um KML válido.")
    estilos = {s.get("id"): _estilo(s) for s in raiz.iter(K + "Style") if s.get("id")}
    for sm in raiz.iter(K + "StyleMap"):
        for par in sm.findall(K + "Pair"):
            if (par.findtext(K + "key") or "") == "normal":
                estilos[sm.get("id")] = estilos.get((par.findtext(K + "styleUrl") or "").lstrip("#"), {})
    doc = raiz.find(K + "Document")
    nome_doc = ((doc.findtext(K + "name") if doc is not None else "") or "").strip() or _bonito(nome_arquivo)
    linhas = []
    for pm in raiz.iter(K + "Placemark"):
        nome = " ".join((pm.findtext(K + "name") or "").split())
        pastas, e = [], pm.getparent()
        while e is not None:
            if e.tag == K + "Folder":
                n = (e.findtext(K + "name") or "").strip()
                if n:
                    pastas.append(n)
            e = e.getparent()
        pastas.reverse()
        attrs = {s.get("name"): (s.text or "") for s in pm.iter(K + "SimpleData")}
        attrs.update({d.get("name"): (d.findtext(K + "value") or "") for d in pm.iter(K + "Data")})
        desc = (pm.findtext(K + "description") or "").strip()
        if desc:
            attrs.setdefault("descricao", desc)
        nome = nome or attrs.get("terrai_nome", "") or attrs.get("NOME", "") or attrs.get("nome", "")
        est = dict(estilos.get((pm.findtext(K + "styleUrl") or "").lstrip("#"), {}))
        est.update(_estilo(pm.find(K + "Style")))
        pts = [Point(c[0]) for p in pm.iter(K + "Point") if (c := _coords(p))]
        lns = [LineString(c) for l in pm.iter(K + "LineString") if len(c := _coords(l)) >= 2]
        pls = []
        for pg in pm.iter(K + "Polygon"):
            ext = pg.find(f"{K}outerBoundaryIs/{K}LinearRing")
            if ext is None or len(ce := _coords(ext)) < 3:
                continue
            furos = [c for r in pg.findall(f"{K}innerBoundaryIs/{K}LinearRing") if len(c := _coords(r)) >= 3]
            p = Polygon(ce, furos)
            pls.append(p if p.is_valid else p.buffer(0))
        if len(pastas) >= 2:
            grupo, camada = pastas[0], pastas[1]
        else:
            grupo, camada = "", (pastas[0] if pastas else nome_doc)
        base = dict(nome=nome, grupo=grupo, camada_nome=camada, atributos=attrs, **est)
        if pts:
            linhas.append({**base, "tipo": "ponto", "geometry": pts[0] if len(pts) == 1 else MultiPoint(pts)})
        if lns:
            linhas.append({**base, "tipo": "linha", "geometry": lns[0] if len(lns) == 1 else MultiLineString(lns)})
        if pls:
            linhas.append({**base, "tipo": "area", "geometry": unary_union(pls)})
    g = gpd.GeoDataFrame(linhas, geometry="geometry", crs="EPSG:4326") if linhas else \
        gpd.GeoDataFrame(columns=["nome", "grupo", "camada_nome", "atributos", "tipo", "geometry"],
                         geometry="geometry", crs="EPSG:4326")
    g["estilo_do_arquivo"] = True
    return g


def _bonito(nome):
    s = re.sub(r"[_\-]+", " ", os.path.splitext(os.path.basename(nome))[0]).strip()
    s = re.sub(r"^[0-9a-f]{8}\s+", "", s)
    return s[:1].upper() + s[1:]


def _tipo_geom(geom):
    t = geom.geom_type
    return "ponto" if "Point" in t else "linha" if "Line" in t else "area"


def ler_arquivo(caminho: str, nome_arquivo: str | None = None) -> gpd.GeoDataFrame:
    """Qualquer formato aceito → GeoDataFrame em SIRGAS 2000 com nome, grupo, camada_nome, tipo, atributos, estilo."""
    nome_arquivo = nome_arquivo or os.path.basename(caminho)
    n = nome_arquivo.lower()
    if n.endswith((".kmz", ".kml")):
        g = ler_kml(caminho, nome_arquivo)
    else:
        g = gpd.read_file(("zip://" + caminho) if n.endswith(".zip") else caminho)
        if g.crs is None:
            g = g.set_crs("EPSG:4326")
        g = g[g.geometry.notna() & ~g.geometry.is_empty].copy()
        g["tipo"] = g.geometry.map(_tipo_geom)
        col = next((c for c in g.columns if str(c).lower() in ("nome", "name", "terrai_nome", "noriocomp", "nome_rio")), None)
        outros = [c for c in g.columns if c not in ("geometry", "tipo")]
        g["atributos"] = g[outros].astype(str).to_dict("records")
        g["nome"] = g[col].astype(str) if col else ""
        g["grupo"], g["camada_nome"], g["estilo_do_arquivo"] = "", _bonito(nome_arquivo), False
        g = g[["nome", "grupo", "camada_nome", "atributos", "tipo", "estilo_do_arquivo", "geometry"]]
    g = g.to_crs(CRS)
    g["arquivo"] = nome_arquivo
    for c, v in ESTILO_PADRAO.items():
        if c not in g:
            g[c] = v
        g[c] = g[c].where(g[c].notna(), v)
    return g


def importar(caminho: str, nome_arquivo: str, camadas_existentes: pd.DataFrame, proximo_id: int, n_camadas: int):
    """Lê um arquivo e devolve (fichas de camadas novas, feições novas)."""
    g = ler_arquivo(caminho, nome_arquivo)
    if not len(g):
        return pd.DataFrame(), g
    usados = set(camadas_existentes.id) if len(camadas_existentes) else set()
    fichas, partes = [], []
    pref = re.split(r"[\s_\-]", _bonito(nome_arquivo).lower())[0]
    for i, (cam, gc) in enumerate(g.groupby("camada_nome", sort=False)):
        cid = base = slug(cam)
        k = 2
        while cid in usados:
            cid, k = f"{base}-{k}", k + 1
        usados.add(cid)
        tipos = gc.tipo.value_counts()
        tipo_principal = tipos.index[0]
        gc = gc.copy()
        if not gc.estilo_do_arquivo.any():                       # sem estilo: uma cor por camada
            cor = PALETA_CAMADAS[(n_camadas + i) % len(PALETA_CAMADAS)]
            gc["cor_ponto"] = gc["cor_linha"] = gc["cor_area"] = cor
            gc["alfa_area"], gc["largura"] = 0.3, 1.5
        gc["camada"] = cid
        partes.append(gc)
        fichas.append(dict(id=cid, arquivo=nome_arquivo, grupo=gc.grupo.iat[0] or "", nome_original=cam,
                           nome_legenda=cam, categoria=sugerir_categoria(f"{cam} {nome_arquivo}", tipo_principal),
                           fonte="", ordem=n_camadas + i, visivel=True,
                           tipos=", ".join(f"{n} {t}" for t, n in tipos.items()), n=int(len(gc)),
                           tipo_principal=tipo_principal, estilo=""))
    feic = gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), geometry="geometry", crs=CRS)
    feic.insert(0, "id", range(proximo_id, proximo_id + len(feic)))
    feic["atributos"] = feic.atributos.map(lambda d: json.dumps(d, ensure_ascii=False))
    for c in ("f_tipo", "f_periodo", "f_proprietario", "f_genealogia", "f_fonte", "f_obs"):
        feic[c] = ""
    feic = feic.drop(columns=["camada_nome", "grupo", "estilo_do_arquivo"])
    return pd.DataFrame(fichas), feic
