"""Substitui serviços da internet por cópias locais (para testes sem rede)."""
import pandas as pd
from app.geo import lugares as L
from app.texto import chave

def instalar(mun_csv="/tmp/mun.csv", uf_csv="/tmp/uf.csv"):
    m = pd.read_csv(mun_csv); u = pd.read_csv(uf_csv, encoding="utf-8-sig")
    mun = m.merge(u[["codigo_uf", "uf"]], on="codigo_uf"); mun["chave"] = mun.nome.map(chave)
    L._cache["mun"] = mun
    L._cache["funai"]["tis_pontos"] = None
    L.osm = lambda q, centro=None: []


def instalar_bases():
    import geopandas as gpd
    from app.geo import bases
    bases._mem["paises_natural_earth"] = gpd.read_file("/tmp/ne.geojson").to_crs("EPSG:4674")
    bases._mem["estados_ibge"] = gpd.read_file("/tmp/br.geojson").to_crs("EPSG:4674")
    for uf, cod in {"PR": 41, "SC": 42, "RS": 43, "SP": 35}.items():
        bases._mem[f"municipios_{uf}"] = gpd.read_file(f"/tmp/mun_{cod}.json").set_crs("EPSG:4674", allow_override=True)
    for uf in bases.CODIGO_UF.values():
        bases._mem.setdefault(f"municipios_{uf}", None)


def instalar_fundo_falso():
    """Blocos de fundo sintéticos (xadrez claro com o número do bloco), para testar sem internet."""
    import io
    from PIL import Image, ImageDraw
    from app.geo import fundo

    def bloco(nome, z, x, y):
        cor = {"osm": (242, 239, 233), "cinza": (230, 230, 230), "topo": (223, 235, 210), "satelite": (60, 80, 60)}[nome]
        im = Image.new("RGB", (256, 256), cor)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 255, 255], outline=(180, 180, 180))
        d.text((8, 8), f"{nome} {z}/{x}/{y}", fill=(120, 120, 120))
        b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()
    fundo.baixar_bloco = bloco
