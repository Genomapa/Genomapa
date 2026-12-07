"""Paletas e regras de simbologia. A cor representa a genealogia (ou grupo), nunca o lugar."""

# 10 cores categóricas de alto contraste, distinguíveis com daltonismo (base Okabe–Ito + Tol)
GENEALOGIAS = ["#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#882255", "#117733",
               "#332288", "#999933"]
# depois de 10 genealogias, o formato do marcador também muda
MARCADORES = ["o", "s", "^", "D"]

# estilo sugerido por categoria de camada (só é aplicado se o usuário pedir)
ESTILO_CATEGORIA = {
    "rio": dict(cor_linha="#3a87c8", largura=1.2),
    "corpo d'água": dict(cor_area="#a9d3f0", alfa_area=0.8, cor_linha="#3a87c8", largura=0.6),
    "bacia": dict(cor_area="#cfe6f7", alfa_area=0.25, cor_linha="#6aa6d6", largura=0.8),
    "limite": dict(cor_linha="#7a7a7a", largura=1.0, cor_area="#ffffff", alfa_area=0.0),
    "terra": dict(cor_area="#f2d16b", alfa_area=0.35, cor_linha="#b8860b", largura=1.0),
    "área histórica": dict(cor_area="#e8a0a0", alfa_area=0.3, cor_linha="#a33", largura=0.8),
    "local histórico": dict(cor_ponto="#8b1a1a", marcador="s"),
    "patrimônio": dict(cor_ponto="#6a3d9a", marcador="^"),
    "deslocamento": dict(cor_linha="#444444", largura=1.5),
}


def cor_genealogia(i: int) -> str:
    return GENEALOGIAS[i % len(GENEALOGIAS)]


def marcador_genealogia(i: int) -> str:
    return MARCADORES[(i // len(GENEALOGIAS)) % len(MARCADORES)]
