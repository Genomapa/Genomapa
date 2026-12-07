"""Sistema de coordenadas do mapa final: SIRGAS 2000 em graus (padrão) ou SIRGAS 2000 / UTM.

Os dados do projeto ficam sempre em SIRGAS 2000 geográfico (EPSG:4674). Só o desenho do mapa final
muda de sistema. No modo "auto", o mapa vai para UTM quando é local (até LIMITE_UTM_KM de largura e
de altura) e cabe inteiro num único fuso; senão, fica em graus.
"""
from __future__ import annotations

import math

import numpy as np
from pyproj import Transformer

GEO = "EPSG:4674"
LIMITE_UTM_KM = 150
MODOS = ("auto", "geo", "utm")


def fuso_utm(lon: float) -> int:
    return int(math.floor((lon + 180) / 6)) + 1


def epsg_sirgas_utm(fuso: int, sul: bool) -> int:
    """SIRGAS 2000 / UTM: fusos 17S–25S são EPSG:31977–31985; fusos 18N–22N, EPSG:31972–31976."""
    return 31960 + fuso if sul else 31954 + fuso


def tamanho_km(x0, y0, x1, y1) -> tuple[float, float]:
    kx = math.cos(math.radians((y0 + y1) / 2))
    return (x1 - x0) * kx * 111.32, (y1 - y0) * 111.32


def escolher(modo: str, x0, y0, x1, y1) -> dict:
    """Decide o sistema para a área [x0, y0, x1, y1] em graus. Devolve um dicionário com tipo ('geo' ou 'utm'),
    epsg, nome (para os créditos) e motivo (frase curta para mostrar a quem usa)."""
    modo = modo if modo in MODOS else "auto"
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    fuso, sul = fuso_utm(cx), cy < 0
    um_fuso = fuso_utm(x0 + 1e-9) == fuso_utm(x1 - 1e-9)
    larg, alt = tamanho_km(x0, y0, x1, y1)
    rot_fuso = f"{fuso}{'S' if sul else 'N'}"
    utm = dict(tipo="utm", epsg=epsg_sirgas_utm(fuso, sul), fuso=rot_fuso,
               nome=f"SIRGAS 2000 / UTM fuso {rot_fuso}")
    geo = dict(tipo="geo", epsg=4674, fuso=None, nome="SIRGAS 2000 (coordenadas geográficas)")
    if modo == "geo":
        return dict(geo, motivo="Escolhido por você: SIRGAS 2000 em graus.")
    if modo == "utm":
        aviso = "" if um_fuso else f" Atenção: o mapa passa de um fuso UTM; longe do fuso {rot_fuso} há mais distorção."
        return dict(utm, motivo=f"Escolhido por você: SIRGAS 2000 / UTM fuso {rot_fuso}.{aviso}")
    if um_fuso and max(larg, alt) <= LIMITE_UTM_KM:
        return dict(utm, motivo=f"Automático: o mapa é local (cerca de {larg:.0f} × {alt:.0f} km) e cabe no fuso "
                                f"{rot_fuso}, então usa SIRGAS 2000 / UTM, em metros.")
    porque = "atravessa mais de um fuso UTM" if not um_fuso else f"é regional (cerca de {larg:.0f} × {alt:.0f} km)"
    return dict(geo, motivo=f"Automático: o mapa {porque}, então usa SIRGAS 2000 em graus.")


class Projetor:
    """Leva coordenadas e camadas de SIRGAS 2000 geográfico para o sistema do mapa (ou deixa como estão)."""

    def __init__(self, sistema: dict):
        self.sistema = sistema
        self.utm = sistema["tipo"] == "utm"
        self.crs = f"EPSG:{sistema['epsg']}"
        if self.utm:
            self._ida = Transformer.from_crs(GEO, self.crs, always_xy=True)
            self._volta = Transformer.from_crs(self.crs, GEO, always_xy=True)

    def xy(self, lon, lat):
        return self._ida.transform(lon, lat) if self.utm else (lon, lat)

    def lonlat(self, x, y):
        return self._volta.transform(x, y) if self.utm else (x, y)

    def gdf(self, g):
        return g.to_crs(self.crs) if self.utm and g is not None and len(g) else g

    def caixa_projetada(self, x0, y0, x1, y1, n=24):
        """Limites, no sistema do mapa, de uma caixa em graus (com as bordas adensadas, porque em UTM
        as linhas de latitude e longitude não são retas)."""
        if not self.utm:
            return x0, y0, x1, y1
        t = np.linspace(0, 1, n)
        lon = np.concatenate([x0 + (x1 - x0) * t, np.full(n, x1), x1 - (x1 - x0) * t, np.full(n, x0)])
        lat = np.concatenate([np.full(n, y0), y0 + (y1 - y0) * t, np.full(n, y1), y1 - (y1 - y0) * t])
        X, Y = self.xy(lon, lat)
        return float(np.min(X)), float(np.min(Y)), float(np.max(X)), float(np.max(Y))

    def caixa_geografica(self, X0, Y0, X1, Y1, n=24):
        """O inverso: limites em graus de um retângulo no sistema do mapa."""
        if not self.utm:
            return X0, Y0, X1, Y1
        t = np.linspace(0, 1, n)
        X = np.concatenate([X0 + (X1 - X0) * t, np.full(n, X1), X1 - (X1 - X0) * t, np.full(n, X0)])
        Y = np.concatenate([np.full(n, Y0), Y0 + (Y1 - Y0) * t, np.full(n, Y1), Y1 - (Y1 - Y0) * t])
        lon, lat = self.lonlat(X, Y)
        return float(np.min(lon)), float(np.min(lat)), float(np.max(lon)), float(np.max(lat))
