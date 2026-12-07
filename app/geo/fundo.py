"""Mapa de fundo em blocos (tiles) para a composição final: os mesmos fundos do mapa interativo.

Os blocos estão em Web Mercator; cada um é desenhado com a sua própria extensão em graus, o que,
na escala de um mapa regional, coincide com a projeção geográfica da folha. Os blocos baixados
ficam em cache no disco.
"""
from __future__ import annotations

import io
import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

from .bases import AGENTE, CACHE

ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
FUNDOS = {
    # nome: (url, zoom máximo, atribuição)
    "osm": ("https://tile.openstreetmap.org/{z}/{x}/{y}.png", 18, "Mapa de fundo: © colaboradores do OpenStreetMap"),
    # rios, represas, oceano e relevo, sem nenhum rótulo; só tem detalhe até o zoom 10
    "relevo": (ESRI.format("Ocean/World_Ocean_Base"), 10, "Mapa de fundo: Esri, Garmin, GEBCO, NOAA NGDC"),
    "cinza": (ESRI.format("Canvas/World_Light_Gray_Base"), 16, "Mapa de fundo: Esri, HERE, Garmin, © OpenStreetMap"),
    "topo": (ESRI.format("World_Topo_Map"), 18, "Mapa de fundo: Esri, HERE, Garmin, USGS, © OpenStreetMap"),
    "satelite": (ESRI.format("World_Imagery"), 18, "Mapa de fundo: Esri, Maxar, Earthstar Geographics"),
}
NOMES = {"simples": "Simples (países e oceano)", "osm": "OpenStreetMap", "relevo": "Águas e relevo (sem rótulos)", "cinza": "Cinza claro (Esri)",
         "topo": "Topográfico (Esri)", "satelite": "Satélite (Esri)"}
MAX_BLOCOS = 160


def _x(lon, n):
    return (lon + 180) / 360 * n


def _y(lat, n):
    la = math.radians(max(min(lat, 85.0511), -85.0511))
    return (1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * n


def _lat(y, n):
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def escolher_zoom(x0, x1, largura_px, zmax):
    z = int(math.ceil(math.log2(max(largura_px, 256) / 256 * 360 / max(x1 - x0, 1e-6))))
    return max(1, min(z, zmax))


def baixar_bloco(nome, z, x, y):
    """PNG/JPEG do bloco (do cache, ou da internet). Devolve bytes ou None."""
    arq = os.path.join(CACHE, "blocos", nome, str(z), str(x), f"{y}.img")
    if os.path.exists(arq):
        return open(arq, "rb").read()
    try:
        r = requests.get(FUNDOS[nome][0].format(z=z, x=x, y=y), headers=AGENTE, timeout=20)
        r.raise_for_status()
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        open(arq, "wb").write(r.content)
        return r.content
    except Exception:
        return None


def desenhar(ax, nome, x0, y0, x1, y1, largura_px, avisos: list, projetor=None) -> str | None:
    """Desenha o fundo no eixo. A área [x0, y0, x1, y1] é em graus; com um projetor UTM, cada bloco é
    levado para o sistema do mapa pelos seus cantos (os blocos são pequenos, então a diferença não se vê).
    Devolve a atribuição, ou None se não deu para baixar."""
    if nome not in FUNDOS:
        return None
    from PIL import Image
    url, zmax, atrib = FUNDOS[nome]
    z = escolher_zoom(x0, x1, largura_px, zmax)
    while True:
        n = 2 ** z
        xs = range(int(_x(x0, n)), int(_x(x1, n)) + 1)
        ys = range(int(_y(y1, n)), int(_y(y0, n)) + 1)
        if len(xs) * len(ys) <= MAX_BLOCOS or z <= 1:
            break
        z -= 1
    pedidos = [(x % n, x, y) for x in xs for y in ys if 0 <= y < n]
    with ThreadPoolExecutor(max_workers=8) as ex:
        dados = list(ex.map(lambda p: baixar_bloco(nome, z, p[0], p[2]), pedidos))
    ok = 0
    for (xw, x, y), b in zip(pedidos, dados):
        if not b:
            continue
        try:
            img = np.asarray(Image.open(io.BytesIO(b)).convert("RGB"))
        except Exception:
            continue
        lon0, lon1 = x / n * 360 - 180, (x + 1) / n * 360 - 180
        lat1, lat0 = _lat(y, n), _lat(y + 1, n)
        ext = (lon0, lon1, lat0, lat1)
        if projetor is not None and projetor.utm:
            X, Y = projetor.xy([lon0, lon1, lon1, lon0], [lat0, lat0, lat1, lat1])
            ext = ((X[0] + X[3]) / 2, (X[1] + X[2]) / 2, (Y[0] + Y[1]) / 2, (Y[2] + Y[3]) / 2)
        ax.imshow(img, extent=ext, origin="upper", zorder=0.6, interpolation="bilinear", aspect="auto")
        ok += 1
    if ok == 0:
        avisos.append(f"Não consegui baixar o mapa de fundo \"{NOMES.get(nome, nome)}\" (sem internet?). "
                      "O mapa saiu com o fundo simples.")
        return None
    if ok < len(pedidos):
        avisos.append(f"{len(pedidos) - ok} de {len(pedidos)} blocos do mapa de fundo não carregaram.")
    return atrib
