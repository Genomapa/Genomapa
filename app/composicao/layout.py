"""Folha, posição dos elementos e textos automáticos (título sugerido, fontes)."""
from __future__ import annotations

FOLHAS = {"A4 paisagem": (11.69, 8.27), "A3 paisagem": (16.54, 11.69)}

# caixas em fração da folha: [esquerda, base, largura, altura]
LAYOUT_PADRAO = {
    "mapa": [0.05, 0.08, 0.66, 0.84],
    "painel": [0.735, 0.08, 0.245, 0.85],      # título, legenda, localização e créditos, de cima para baixo
}


def proporcao_mapa(folha="A4 paisagem") -> float:
    """Largura/altura da área do mapa na folha (o frame é travado nessa proporção)."""
    w, h = FOLHAS.get(folha, FOLHAS["A4 paisagem"])
    _, _, lw, lh = LAYOUT_PADRAO["mapa"]
    return (lw * w) / (lh * h)


def sugerir_titulo(genealogias: list[dict], mostrar: dict, categorias: set[str]) -> str:
    nomes = [g["nome"] for g in genealogias]
    alvo = nomes[0] if len(nomes) == 1 else "Genealogias" if not nomes else f"{len(nomes)} genealogias"
    partes = []
    if mostrar.get("fluxos"):
        partes.append("Fluxos genealógicos")
    if mostrar.get("calor"):
        partes.append("Concentração de pessoas")
    if not partes:
        partes.append("Distribuição das pessoas")
    tema = " e ".join(partes)
    if categorias & {"terra", "aldeia"}:
        tema += " e ocupação territorial"
    elif categorias & {"local histórico", "área histórica", "patrimônio"}:
        tema += " e lugares históricos"
    return f"{tema} — {alvo}"


def montar_fontes(genealogias, camadas_visiveis, extra="") -> list[str]:
    """Fontes sem repetição: genealogias, camadas visíveis (as que têm fonte cadastrada), bases cartográficas."""
    linhas = []
    for g in genealogias:
        f = (g.get("fonte") or "").strip()
        if f and f not in linhas:
            linhas.append(f)
    for c in camadas_visiveis:
        f = (c.get("fonte") or "").strip()
        if f and f not in linhas:
            linhas.append(f)
    for f in [x.strip() for x in (extra or "").split("\n") if x.strip()]:
        if f not in linhas:
            linhas.append(f)
    linhas.append("Limites: IBGE; Natural Earth")
    return linhas
