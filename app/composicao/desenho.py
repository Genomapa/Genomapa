"""Composição cartográfica final (Matplotlib). A mesma função gera a prévia e a exportação,
então o que se vê na prévia é o que sai em PNG, PDF e SVG.

Os dados ficam em SIRGAS 2000 geográfico (EPSG:4674); o desenho sai em graus ou em SIRGAS 2000 / UTM,
conforme a escolha da composição (ver geo/sistema.py).
"""
from __future__ import annotations

import json
import math
import os
import sys
import textwrap
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import to_rgba  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle  # noqa: E402
from matplotlib.transforms import ScaledTranslation  # noqa: E402
from shapely.geometry import box  # noqa: E402

from ..genealogia.fluxos import SEM_DATA, fluxos_entre_geracoes, lugar_principal  # noqa: E402
from ..geo import bases  # noqa: E402
from ..geo import fundo as fundo_mapa  # noqa: E402
from ..geo import sistema  # noqa: E402
from ..simbologia import atributo as AT  # noqa: E402
from .layout import FOLHAS, LAYOUT_PADRAO, montar_fontes, sugerir_titulo  # noqa: E402

# logo do GenoMapa que pode ir acima do título (para trocar o logo, basta trocar este arquivo)
LOGO_MAPA = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                         "web", "logo-mapa.png")
NORTE_SETA = os.path.join(os.path.dirname(LOGO_MAPA), "norte.png")   # símbolo do norte (para trocar, basta trocar o arquivo)
TRACO_PONTO = (0, (7, 2, 1.5, 2))
ESTILO = dict(fronteira="#2b2b2b", mar="#b9d9ec", brasil="#fbfbf8", vizinhos="#ececec", estados="#5f5f5f", municipios="#c9c9c9",
              calor="YlOrRd")
HALO = [pe.withStroke(linewidth=3, foreground="white")]
num = lambda n: f"{n:,}".replace(",", ".")


# ------------------------------------------------------------------ dados
# espessura das linhas de fluxo escolhida na Simbologia (multiplica a largura proporcional às pessoas)
ESPESSURA_FLUXOS = {"fina": 0.5, "normal": 1.0, "grossa": 1.5}
COR_SEM_DATA = "#9a9a9a"


def _decada(v):
    """Década escolhida na Simbologia ("1920", 1920, "" ou None) → int ou None."""
    try:
        return int(v) // 10 * 10 if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def periodo_fluxos(mostrar) -> tuple[int | None, int | None]:
    de, ate = _decada(mostrar.get("fluxos_de")), _decada(mostrar.get("fluxos_ate"))
    if de is not None and ate is not None and de > ate:
        de, ate = ate, de
    return de, ate


def cores_decadas(decadas) -> dict:
    """Uma cor por década, da mais antiga (azul-escuro) à mais recente (laranja); sem data em cinza."""
    cm = matplotlib.colormaps["plasma"]
    ds = sorted(d for d in decadas if d != SEM_DATA)
    cores = {d: matplotlib.colors.to_hex(cm(0.05 + 0.75 * (i / max(len(ds) - 1, 1)))) for i, d in enumerate(ds)}
    cores[SEM_DATA] = COR_SEM_DATA
    return cores


def estilo_decadas(decadas, mostrar) -> dict:
    """Cor e espessura de cada década: a escolhida na Simbologia ou, se não houver, a automática.
    {década: (cor, fator)}; o fator multiplica a largura proporcional às pessoas."""
    escolhas = mostrar.get("fluxos_estilo_decadas") or {}
    out = {}
    for d, auto in cores_decadas(decadas).items():
        e = escolhas.get(str(d)) or {}
        cor = e.get("cor") if isinstance(e.get("cor"), str) and len(e["cor"]) == 7 and e["cor"].startswith("#") else auto
        fator = ESPESSURA_FLUXOS.get(e.get("largura"), 1.0)
        out[d] = (cor, fator)
    return out


def rotulo_decada(d) -> str:
    return "sem data" if d == SEM_DATA else f"{d}–{d + 9}"


def texto_periodo(de, ate) -> str:
    if de is None and ate is None:
        return ""
    if de is not None and ate is not None:
        return f"{de}–{ate + 9}" if de != ate else f"{de}–{de + 9}"
    return f"a partir de {de}" if de is not None else f"até {ate + 9}"

def dados_do_mapa(p) -> dict:
    """Junta, do projeto, tudo o que o mapa desenha."""
    comp = p.meta["composicao"]
    so_conf = bool(comp["mostrar"].get("so_confirmadas"))
    lg = p.t["lugares"].copy()
    lg = lg[lg.lat.notna() & lg.lon.notna()]
    lg["rotulo"] = lg.nome_mapa.where(lg.nome_mapa.notna() & (lg.nome_mapa.astype(str).str.strip() != ""), lg.nome)
    if so_conf:
        lg = lg[lg.estado == "confirmada"]
    pessoas = p.t["pessoas"][~p.t["pessoas"].eh_legenda]
    pl = p.t["pessoa_lugar"]
    lp = lugar_principal(pl, so_conf)
    lp = lp[lp.isin(lg.id)]
    gen = pessoas.set_index("id").genealogia
    cont = (pd.DataFrame(dict(lugar=lp.values, genealogia=lp.index.map(gen)))
            .groupby(["lugar", "genealogia"]).size().rename("pessoas").reset_index())
    de, ate = periodo_fluxos(comp["mostrar"])
    fl, resumo_fl = fluxos_entre_geracoes(p.t["vinculos"], pl[pl.lugar.isin(lg.id)], pessoas, so_conf,
                                          por_decada=bool(comp["mostrar"].get("fluxos_decadas")), de=de, ate=ate)
    cam = p.t["camadas"]
    vis = cam[cam.visivel].sort_values("ordem")
    camadas = [(r._asdict(), p.feicoes[p.feicoes.camada == r.id]) for r in vis.itertuples(index=False)]
    return dict(lugares=lg.set_index("id"), contagem=cont, fluxos=fl, resumo_fluxos=resumo_fl, camadas=camadas,
                total_pessoas=int(len(pessoas)), pessoas_no_mapa=int(len(lp)))


def extensao(p, d, proporcao) -> tuple[float, float, float, float]:
    """Frame do usuário; senão, a área dos lugares (ou das camadas visíveis) com margem.
    Sempre ajustada à proporção da área do mapa na folha (corrigida pela latitude)."""
    fr = p.meta.get("frame")
    if fr:
        x0, y0, x1, y1 = fr
    else:
        lg = d["lugares"]
        usados = lg.loc[lg.index.isin(d["contagem"].lugar)] if len(d["contagem"]) else lg
        # camadas de referência (FUNAI, ANM...) não mexem no enquadramento: foram baixadas para a área dele
        caixas = [g.total_bounds for f, g in d["camadas"]
                  if len(g) and not str(f.get("arquivo") or "").startswith("referencia:")]
        if len(usados):
            caixas.append((usados.lon.min(), usados.lat.min(), usados.lon.max(), usados.lat.max()))
        if caixas:   # lugares das pessoas e camadas visíveis, juntos
            b = np.array(caixas, dtype=float)
            x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()
        else:
            x0, y0, x1, y1 = -54, -34, -48, -22
        # folga: as setas dos fluxos fazem curva para fora, os nomes ficam ao lado dos pontos,
        # (por isso mais folga à direita) e o norte e a escala ocupam os cantos da esquerda
        mx, my = max((x1 - x0) * 0.12, 0.15), max((y1 - y0) * 0.12, 0.15)
        x0, x1, y0, y1 = x0 - mx * 1.3, x1 + mx * 1.8, y0 - my * 1.1, y1 + my
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    kx = math.cos(math.radians(cy))
    meia_y = max((y1 - y0) / 2, (x1 - x0) * kx / proporcao / 2, 0.05)
    meia_x = meia_y * proporcao / kx
    return cx - meia_x, cy - meia_y, cx + meia_x, cy + meia_y


# ------------------------------------------------------------------ partes do desenho
def _graus(v, eixo):
    h = ("S" if v < 0 else "N") if eixo == "lat" else ("O" if v < 0 else "L")
    g = abs(v)
    d = int(g)
    m = round((g - d) * 60)
    if m == 60:
        d, m = d + 1, 0
    return f"{d}°{m:02d}'{h}" if m else f"{d}°{h}"


def _redondo(v):
    if v <= 0:
        return 0
    e = 10 ** math.floor(math.log10(v))
    return next(m * e for m in (1, 2, 5, 10) if v <= m * e * 1.001)


# Mapa de calor: creme → âmbar → urucum → vinho, com a transparência caindo para as bordas.
_CORES_CALOR = ["#fff3c4", "#fbc96b", "#f08a3c", "#c43d1d", "#7a1f12"]


def _cmap_calor():
    from matplotlib.colors import LinearSegmentedColormap
    base = LinearSegmentedColormap.from_list("genomapa_calor", _CORES_CALOR, N=256)
    cores = base(np.linspace(0, 1, 256))
    cores[:, 3] = np.clip(np.linspace(0, 1, 256) ** 0.42 * 0.9, 0, 0.9)
    return LinearSegmentedColormap.from_list("genomapa_calor_alfa", cores, N=256), base


_CMAP_CALOR, _CMAP_CALOR_LEGENDA = _cmap_calor()


def _escala(ax, x0, x1, y0, y1, sx, km_por_unidade, largura_papel_cm):
    """Escala gráfica e numérica. sx corrige a largura (cosseno da latitude, em graus; 1 em UTM) e
    km_por_unidade converte a unidade do eixo em km (111,32 por grau; 0,001 por metro).
    Escala gráfica clássica: à esquerda do zero, um trecho subdividido (talão) para medir distâncias
    pequenas; à direita, um trecho inteiro do mesmo tamanho (por exemplo 25 · 0 · 25 km)."""
    largura_km = (x1 - x0) * sx * km_por_unidade
    alvo = largura_km * 0.30 / 2
    e = 10 ** math.floor(math.log10(alvo))
    m, seg = max(((m, m * e) for m in (1, 2, 2.5, 5) if m * e <= alvo), key=lambda t: t[1])
    partes = 4 if m == 2 else 5                    # subdivisões do talão em números redondos
    g = 1 / (km_por_unidade * sx)
    xs, ys = x0 + (x1 - x0) * 0.05, y0 + (y1 - y0) * 0.065
    h = (y1 - y0) * 0.011
    fundo = Rectangle((xs - (x1 - x0) * 0.028, ys - (y1 - y0) * 0.052), seg * 2 * g + (x1 - x0) * 0.072,
                      (y1 - y0) * 0.122, facecolor=(1, 1, 1, 0.96), edgecolor=COR_DIVISORIA, lw=0.6, zorder=9)
    ax.add_patch(fundo)
    zero = xs + seg * g
    sub = seg / partes
    for i in range(partes):                         # talão, da esquerda até o zero
        ax.add_patch(Rectangle((xs + i * sub * g, ys), sub * g, h,
                               facecolor="black" if (partes - 1 - i) % 2 == 0 else "white",
                               edgecolor="black", lw=0.6, zorder=10))
    ax.add_patch(Rectangle((zero, ys), seg * g, h, facecolor="white", edgecolor="black", lw=0.8, zorder=10))
    ax.add_patch(Rectangle((xs, ys), seg * 2 * g, h, fill=False, edgecolor="black", lw=0.8, zorder=11))
    rotulos = [(xs, seg), (zero, 0), (zero + seg * g, seg)]
    for x, v in rotulos:
        ax.text(x, ys - h * 0.6, f"{v:g}".replace(".", ","), ha="center", va="top", fontsize=7, zorder=10)
    ax.text(zero + seg * g + (x1 - x0) * 0.01, ys + h / 2, "km", ha="left", va="center", fontsize=7, zorder=10)
    den = largura_km * 100_000 / largura_papel_cm
    e = 10 ** (math.floor(math.log10(den)) - 1)
    den = round(den / e) * e
    ax.text(xs + seg * g, ys + h * 2.2, "Escala 1:" + f"{den:,.0f}".replace(",", "."), ha="center", va="bottom",
            fontsize=7.5, zorder=10)
    return fundo


def _estilo_camada(ficha):
    try:
        return json.loads(ficha.get("estilo") or "{}")
    except (TypeError, ValueError):
        return {}


def _desenhar_camadas(ax, camadas, caixa, projetor):
    """Desenha as camadas e devolve (itens de uma cor só, grupos por atributo, nomes de pontos a escrever).
    Cada camada colorida por atributo vira um grupo da legenda com o nome dela como título. Os nomes dos pontos
    só vêm das camadas em que a pessoa ligou "Escrever o nome dos pontos no mapa" (estilo["rotulos"])."""
    itens, grupos, nomes_pontos = [], [], []
    moda = lambda s: s.mode().iat[0]
    for ficha, g in camadas:
        if not len(g):
            continue
        g = g[g.intersects(caixa)]
        if not len(g):
            continue
        g = projetor.gdf(g)
        est = _estilo_camada(ficha)
        g = AT.aplicar(g, est)
        nome = ficha["nome_legenda"] or ficha["nome_original"]
        a, l, pt = g[g.tipo == "area"], g[g.tipo == "linha"], g[g.tipo == "ponto"]
        lw = lambda ws: [max(float(w) * 0.35, 0.3) for w in ws]
        por_valor = AT.itens_legenda(g, est)
        if por_valor:   # colorida por atributo: a legenda mostra um item por valor, com o nome da camada antes
            vals = []
            for valor, cor in por_valor:
                if len(a):
                    vals.append(Rectangle((0, 0), 1, 1, facecolor=to_rgba(cor, 0.6), edgecolor=cor, lw=0.9, label=valor))
                elif len(l):
                    vals.append(Line2D([], [], color=cor, lw=1.6, label=valor))
                else:
                    vals.append(Line2D([], [], ls="", marker=moda(pt.marcador), color=cor, mec="#333333", mew=0.4, ms=7, label=valor))
            grupos.append((nome, vals))
        if len(a):
            a.plot(ax=ax, facecolor=[to_rgba(c, float(al)) for c, al in zip(a.cor_area, a.alfa_area)],
                   edgecolor=["none" if s is True else c for c, s in zip(a.cor_linha, a.sem_contorno)],
                   linewidth=lw(a.largura), zorder=2.5)
            if not por_valor:
                itens.append(Rectangle((0, 0), 1, 1, facecolor=to_rgba(moda(a.cor_area), max(float(moda(a.alfa_area)), 0.15)),
                                       edgecolor=moda(a.cor_linha), lw=0.9, label=nome))
        if len(l):
            l.plot(ax=ax, color=list(l.cor_linha), linewidth=lw(l.largura), zorder=2.7)
            if not por_valor:
                itens.append(Line2D([], [], color=moda(l.cor_linha), lw=1.4, label=nome + (" (linhas)" if len(a) else "")))
        if len(pt) and est.get("rotulos"):
            for r_ in pt.itertuples():
                nome_pt = str(r_.nome or "").strip()
                if nome_pt and nome_pt.lower() != "nan":
                    nomes_pontos.append((r_.geometry.x, r_.geometry.y, nome_pt))
        if len(pt):
            for mk, gm in pt.groupby("marcador"):
                gm.plot(ax=ax, color=list(gm.cor_ponto), marker=mk,
                        markersize=[max(6.0, 12 * float(e)) for e in gm.escala],
                        edgecolor="#333333", linewidth=0.3, zorder=2.8)
            if not por_valor:
                itens.append(Line2D([], [], ls="", marker=moda(pt.marcador), color=moda(pt.cor_ponto), mec="#333333", mew=0.4, ms=7,
                                    label=nome + (" (pontos)" if (len(a) or len(l)) else "")))
    return itens, grupos, nomes_pontos


def _empilhar_legendas(ax_leg, grupos, fig, tamanho=7.5, duas_colunas=False):
    """Empilha os grupos da legenda de cima para baixo e devolve onde terminou (fração do eixo).
    Com duas_colunas, grupos de 4 itens ou mais e nomes curtos ocupam duas colunas. A folga entre os grupos
    é fixa na folha (não cresce com a altura do eixo) e fica menor quando a letra diminui."""
    y = 1.0
    rend = fig.canvas.get_renderer()
    folga = (0.012 if tamanho >= 7.5 else 0.008) / ax_leg.get_position().height
    for titulo, itens in grupos:
        if not itens:
            continue
        curtos = max(len(h.get_label()) for h in itens) <= 24
        ncol = 2 if duas_colunas and len(itens) >= 4 and curtos else 1
        lg = ax_leg.legend(handles=itens, loc="upper left", bbox_to_anchor=(0, y), fontsize=tamanho, frameon=False,
                           title=titulo or None, title_fontproperties={"weight": "bold", "size": tamanho + 0.5},
                           ncols=ncol, columnspacing=1.2,
                           labelspacing=0.55, borderpad=0, borderaxespad=0, handlelength=2.4, handletextpad=0.8,
                           alignment="left")
        ax_leg.add_artist(lg)
        ax_leg.legend_ = None                   # senão o último grupo é desenhado duas vezes (fica "em negrito")
        bb = lg.get_window_extent(rend).transformed(ax_leg.transAxes.inverted())
        y = bb.y0 - folga
        _divisoria(ax_leg, y)                   # linha fina separando cada grupo da legenda
        y -= folga
    return y


COR_DIVISORIA = "#cfc6b5"


def _divisoria(ax_leg, y):
    ax_leg.plot([0, 0.97], [y, y], transform=ax_leg.transAxes, color=COR_DIVISORIA, lw=0.6, clip_on=False,
                solid_capstyle="butt")


def _rosa_norte(ax):
    """Norte: a seta de web/norte.png (já com fundo transparente e contorno branco que a separa do fundo).
    Fica num quadradinho próprio no canto do mapa, para não deformar com a proporção do mapa."""
    na = ax.inset_axes([0.008, 0.835, 0.055, 0.155], zorder=9)
    seta = plt.imread(NORTE_SETA)
    larg = 170
    alt = larg * seta.shape[0] / seta.shape[1]
    na.imshow(seta, extent=(128 - larg / 2, 128 + larg / 2, 8 + alt, 8), interpolation="lanczos", zorder=3)
    na.set_xlim(40, 216)
    na.set_ylim(max(252, 12 + alt), 0)        # y para baixo; a seta fica no alto do quadradinho
    na.set_aspect("equal")
    na.set_anchor("N")                        # encostado no alto do quadradinho, não centrado
    na.axis("off")
    return na


CRED_TAM = 7.4   # letra dos créditos (sistema de coordenadas, fontes, autoria)
LOGO_LARG = 1.05  # largura da logo do GenoMapa (o "carimbo") no topo do painel, em polegadas


# ------------------------------------------------------------------ mapa
def desenhar(p, base: str, formatos=("png",), dpi=300) -> dict:
    comp = p.meta["composicao"]
    mostrar = comp["mostrar"]
    folha = FOLHAS.get(comp.get("folha"), FOLHAS["A4 paisagem"])
    caixa_mapa = LAYOUT_PADRAO["mapa"]
    proporcao = (caixa_mapa[2] * folha[0]) / (caixa_mapa[3] * folha[1])
    d = dados_do_mapa(p)
    x0, y0, x1, y1 = extensao(p, d, proporcao)          # em graus
    sis = sistema.escolher(comp.get("sistema", "auto"), x0, y0, x1, y1)
    P = sistema.Projetor(sis)
    if P.utm:   # a mesma área em metros, de novo na proporção da folha; (x0..y1) passa a ser a área em graus que ela cobre
        X0, Y0, X1, Y1 = P.caixa_projetada(x0, y0, x1, y1)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        meia_y = max((Y1 - Y0) / 2, (X1 - X0) / proporcao / 2)
        X0, X1, Y0, Y1 = cx - meia_y * proporcao, cx + meia_y * proporcao, cy - meia_y, cy + meia_y
        x0, y0, x1, y1 = P.caixa_geografica(X0, Y0, X1, Y1)
        sx, km_por_unidade = 1.0, 0.001
    else:
        X0, Y0, X1, Y1 = x0, y0, x1, y1
        sx, km_por_unidade = math.cos(math.radians((y0 + y1) / 2)), 111.32
    caixa = box(x0, y0, x1, y1)
    caixa_larga = box(x0 - 1, y0 - 1, x1 + 1, y1 + 1)
    no_mapa = lambda g: P.gdf(g.clip(caixa_larga)) if P.utm else g   # recorta antes de projetar (o mundo inteiro não cabe num fuso)
    gens = {g["id"]: g for g in p.meta["genealogias"]}
    ordem_gen = list(gens)

    fig = plt.figure(figsize=folha)
    ax = fig.add_axes(caixa_mapa)
    ax.set_facecolor(ESTILO["mar"])
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)
    ax.set_aspect(1 / sx, adjustable="datalim")

    # base: fundo escolhido (o mesmo do mapa interativo) ou fundo simples; estados e municípios sem nomes
    bases.avisos.clear()
    pz, uf = bases.paises(), bases.estados()
    nome_fundo = comp.get("fundo", "simples")
    atrib_fundo = None
    if nome_fundo in fundo_mapa.FUNDOS:
        atrib_fundo = fundo_mapa.desenhar(ax, nome_fundo, x0, y0, x1, y1, caixa_mapa[2] * folha[0] * dpi, bases.avisos,
                                          projetor=P)
    escuro = atrib_fundo is not None and nome_fundo == "satelite"
    cor_uf, cor_mun = ("#ffffff", "#e6e6e6") if escuro else (ESTILO["estados"], ESTILO["municipios"])
    if pz is not None and atrib_fundo is None:
        # vizinhos do Natural Earth; o Brasil e a fronteira vêm do IBGE, para casar com estados e municípios
        col = next((c for c in ("ADMIN", "NAME") if c in pz.columns), None)
        br = bases.brasil()
        viz = pz[pz.intersects(caixa_larga)]
        if col and br is not None:
            viz = viz[viz[col] != "Brazil"]
            # alargados ~5 km por baixo do Brasil: tapa as frestas onde as duas bases não coincidem
            # (em graus de propósito: é só um preenchimento, que o Brasil do IBGE cobre por cima)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                viz = viz.assign(geometry=viz.geometry.intersection(caixa_larga).buffer(0.05))
        no_mapa(viz).plot(ax=ax, color=ESTILO["vizinhos"], edgecolor="none", zorder=1)
        if br is not None:
            no_mapa(br).plot(ax=ax, color=ESTILO["brasil"], edgecolor="none", zorder=1.1)
        elif col:
            no_mapa(pz[pz[col] == "Brazil"]).plot(ax=ax, color=ESTILO["brasil"], edgecolor="#8a8a8a", lw=0.6, zorder=1.1)
    leg_ref = []
    if mostrar.get("municipios", False):
        mun = bases.municipios(bases.siglas_na_area(caixa))
        if mun is not None:
            no_mapa(mun[mun.intersects(caixa)]).boundary.plot(ax=ax, color=cor_mun, lw=0.35, zorder=2.2)
            leg_ref.append(Line2D([], [], color=ESTILO["municipios"], lw=0.8, label="Limite municipal"))
    if uf is not None:
        internos = bases.estados_internos()
        linhas_uf = internos[internos.intersects(caixa_larga)] if internos is not None else None
        if linhas_uf is not None and len(linhas_uf):
            no_mapa(linhas_uf).plot(ax=ax, color=cor_uf, lw=1.0, zorder=2.9)
            leg_ref.append(Line2D([], [], color=ESTILO["estados"], lw=1.2, label="Limite estadual"))
    # limite internacional em qualquer fundo: traço e ponto, mais forte que o estadual, com halo claro
    fr = bases.fronteiras()
    if fr is not None:
        fr = fr[fr.intersects(caixa)]
        if len(fr):
            cor_fr = "#ffffff" if escuro else ESTILO["fronteira"]
            no_mapa(fr).plot(ax=ax, color=cor_fr, lw=1.5, ls=TRACO_PONTO, zorder=3.0,
                             path_effects=[pe.withStroke(linewidth=3.2, foreground="white" if not escuro else "#333")])
            leg_ref.insert(0, Line2D([], [], color=ESTILO["fronteira"], lw=1.5, ls=TRACO_PONTO, label="Limite internacional"))
    ordem_lim = {"Limite internacional": 0, "Limite estadual": 1, "Limite municipal": 2}
    leg_ref.sort(key=lambda h: ordem_lim.get(h.get_label(), 9))      # do limite mais forte ao mais fraco
    itens_cam, grupos_cam, nomes_pontos = _desenhar_camadas(ax, d["camadas"], caixa, P)
    leg_ref += itens_cam
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)

    lg, cont = d["lugares"], d["contagem"]
    px_, py_ = P.xy(lg.lon.to_numpy(float), lg.lat.to_numpy(float))
    lg = lg.assign(px=px_, py=py_)                # posição no sistema do mapa
    hm = None
    calor_max = 0.0
    # concentração (opcional)
    if mostrar.get("calor") and len(cont):
        tot = cont.groupby("lugar").pessoas.sum()
        pts = lg.loc[tot.index]
        gx, gy = np.meshgrid(np.linspace(X0, X1, 640), np.linspace(Y0, Y1, 520))
        # raio de influência: pela distância típica entre lugares vizinhos (não pelo zoom), para a mancha
        # ter o mesmo tamanho com o mapa mais perto ou mais longe; limitado a 1/14 da largura do mapa
        larg_km = (X1 - X0) * sx * km_por_unidade
        xs, ys = pts.px.to_numpy(float) * sx, pts.py.to_numpy(float)
        if len(xs) > 1:
            dd = np.hypot(xs[:, None] - xs[None, :], ys[:, None] - ys[None, :]) * km_por_unidade
            np.fill_diagonal(dd, np.inf)
            raio_km = 0.25 * float(np.median(dd.min(axis=1)))
        else:
            raio_km = larg_km / 20
        bw = min(max(raio_km, 3), larg_km / 14) / km_por_unidade
        z = np.zeros_like(gx)
        for px, py, n in zip(pts.px, pts.py, tot.values):
            z += n * np.exp(-(((gx - px) * sx) ** 2 + (gy - py) ** 2) / (2 * bw ** 2))
        if z.max() > 0:
            calor_max = float(z.max())
            zn = (z / z.max()) ** 0.7       # realça os lugares com poucas pessoas sem apagar o pico
            # a cor fica transparente nas bordas e vai ganhando corpo até o centro: sem "carimbo" recortado
            hm = ax.imshow(np.ma.masked_less(zn, 0.002), extent=(X0, X1, Y0, Y1), origin="lower",
                           cmap=_CMAP_CALOR, aspect="auto", zorder=4, vmin=0, vmax=1, interpolation="bilinear")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)

    # fluxos entre gerações: curvas com seta, cor da genealogia, espessura ∝ pessoas
    fl = d["fluxos"]
    leg_fluxo, leg_decadas = [], []
    if mostrar.get("fluxos") and len(fl):
        nmax = fl.pessoas.max()
        fator = ESPESSURA_FLUXOS.get(mostrar.get("fluxos_espessura"), 1.0)
        larg = lambda n: fator * (0.7 + 3.8 * math.sqrt(n / nmax))
        por_dec = "decada" in fl.columns
        est_dec = estilo_decadas(d["resumo_fluxos"]["decadas"], mostrar) if por_dec else {}   # a mesma cor em qualquer período
        cores_dec = {k: v[0] for k, v in est_dec.items()}
        # mesmo caminho em mais de uma década (ou genealogia): cada um com uma curva, para não ficarem por cima
        fl = fl.assign(curva=fl.sort_values("decada" if por_dec else "genealogia").groupby(["origem", "destino"]).cumcount())
        for r in fl.sort_values("pessoas").itertuples():
            if r.origem not in lg.index or r.destino not in lg.index:
                continue
            a, b = lg.loc[r.origem], lg.loc[r.destino]
            w = larg(r.pessoas) * (est_dec[r.decada][1] if por_dec else 1.0)
            ax.add_patch(FancyArrowPatch((a.px, a.py), (b.px, b.py), connectionstyle=f"arc3,rad={0.22 + 0.12 * r.curva:.2f}",
                                         arrowstyle="-|>", mutation_scale=5 + 2.2 * w, lw=w,
                                         color=cores_dec[r.decada] if por_dec else gens.get(r.genealogia, {}).get("cor", "#444"),
                                         alpha=0.72, zorder=6,
                                         shrinkA=4, shrinkB=5))
        vals = sorted({max(1, int(round(v))) for v in (nmax, nmax / 4, 1)}, reverse=True)
        leg_fluxo = [Line2D([], [], color="#555555", lw=larg(v), label=f"{v} pessoa{'s' if v > 1 else ''}") for v in vals]
        if por_dec:
            ordem_dec = sorted(cores_dec, key=lambda d: (d == SEM_DATA, d))
            leg_decadas = [Line2D([], [], color=cores_dec[d], lw=3 * est_dec[d][1], label=rotulo_decada(d))
                           for d in ordem_dec if d in set(fl.decada)]

    # pontos: um marcador por genealogia em cada lugar (lado a lado quando há mais de uma)
    dentro = lg[(lg.px > X0) & (lg.px < X1) & (lg.py > Y0) & (lg.py < Y1)]
    if mostrar.get("pontos", True) and len(cont):
        for lid, cg in cont[cont.lugar.isin(dentro.index)].groupby("lugar"):
            r = lg.loc[lid]
            gs = sorted(cg.genealogia, key=lambda g: ordem_gen.index(g) if g in ordem_gen else 99)
            for i, gid in enumerate(gs):
                dx = (i - (len(gs) - 1) / 2) * 7 / 72
                tr = ax.transData + ScaledTranslation(dx, 0, fig.dpi_scale_trans)
                ax.plot(r.px, r.py, marker="o", ms=6.5, mfc=gens.get(gid, {}).get("cor", "#222"), mec="white",
                        mew=0.9, transform=tr, zorder=7, ls="")
    # nomes dos lugares (estados e municípios nunca recebem nome)
    escala = _escala(ax, X0, X1, Y0, Y1, sx, km_por_unidade, caixa_mapa[2] * folha[0] * 2.54)
    norte = _rosa_norte(ax)
    com_gente = dentro[dentro.index.isin(cont.lugar)] if len(cont) else dentro.iloc[0:0]
    # nomes dos pontos das camadas (opção de cada camada): itálico e um pouco menores, para não confundir com os lugares
    nomes_pontos = [(x, y, n) for x, y, n in nomes_pontos if X0 <= x <= X1 and Y0 <= y <= Y1]
    txt, alvo_x, alvo_y = [], [], []
    if mostrar.get("nomes", True) and len(com_gente):
        tot = cont.groupby("lugar").pessoas.sum()
        rot = (com_gente.assign(_x=com_gente.px.round(4), _y=com_gente.py.round(4), _n=tot.reindex(com_gente.index).values)
               .groupby(["_x", "_y"], as_index=False)
               .agg(lon=("px", "first"), lat=("py", "first"), nome=("rotulo", lambda v: " / ".join(v)), n=("_n", "sum"))
               .sort_values("n", ascending=False))
        txt += [ax.text(r.lon, r.lat, r.nome, fontsize=7, color="#1a1a1a", zorder=8, path_effects=HALO)
                for r in rot.itertuples()]
        alvo_x += list(rot.lon)
        alvo_y += list(rot.lat)
    for x, y, n in nomes_pontos:
        txt.append(ax.text(x, y, n, fontsize=6.3, style="italic", color="#2b2b2b", zorder=8, path_effects=HALO))
        alvo_x.append(x)
        alvo_y.append(y)
    if txt:
        from adjustText import adjust_text
        for t in txt:
            t.set_clip_on(True)                 # nenhum nome sai da moldura do mapa
        adjust_text(txt, target_x=alvo_x, target_y=alvo_y, objects=[escala, norte], ax=ax,
                    expand=(1.15, 1.35), force_text=(0.4, 0.6),
                    arrowprops=dict(arrowstyle="-", color="#555", lw=0.5), time_lim=4)

    # grade
    if P.utm:   # grade em metros (E e N)
        passo = next(m for m in (1000, 2000, 5000, 10000, 20000, 25000, 50000, 100000, 200000) if (X1 - X0) / m <= 7)
    else:
        passo = next(pz_ for pz_ in (0.1, 0.25, 0.5, 1, 2, 3, 5, 10) if (X1 - X0) / pz_ <= 7)
    lons = np.arange(math.ceil(X0 / passo) * passo, X1, passo)
    lats = np.arange(math.ceil(Y0 / passo) * passo, Y1, passo)
    for v in lons:
        ax.axvline(v, color="#6f6f6f", lw=0.35, ls=(0, (4, 3)), zorder=5)
    for v in lats:
        ax.axhline(v, color="#6f6f6f", lw=0.35, ls=(0, (4, 3)), zorder=5)
    ax.set_xlabel("")
    ax.set_ylabel("")                           # versões novas do GeoPandas escrevem "Geodetic latitude" nos eixos
    if P.utm:
        ax.set_xticks(lons, [f"{num(int(v))} mE" for v in lons], fontsize=7)
        ax.set_yticks(lats, [f"{num(int(v))} mN" for v in lats], fontsize=7, rotation=90, va="center")
    else:
        ax.set_xticks(lons, [_graus(v, "lon") for v in lons], fontsize=7)
        ax.set_yticks(lats, [_graus(v, "lat") for v in lats], fontsize=7, rotation=90, va="center")
    ax.tick_params(length=3, top=True, right=True, labeltop=True, labelright=True)
    for s in ax.spines.values():
        s.set_linewidth(1.2)
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)

    # ---------------- painel lateral
    px = LAYOUT_PADRAO["painel"][0]
    categorias = {f["categoria"] for f, _ in d["camadas"]}
    titulo = comp.get("titulo") or sugerir_titulo(p.meta["genealogias"], mostrar, categorias)
    # cabeçalho centrado no painel: logo (opcional), título e subtítulo, a partir do topo da moldura do mapa
    meio = px + 0.237 / 2
    y = caixa_mapa[1] + caixa_mapa[3] + 0.006
    if mostrar.get("logo") and os.path.exists(LOGO_MAPA):
        img_logo = plt.imread(LOGO_MAPA)
        # logo (o "carimbo"): LOGO_LARG pol. de largura em qualquer folha; a altura segue a proporção da imagem
        lw_ = LOGO_LARG / folha[0]
        lh_ = LOGO_LARG * img_logo.shape[0] / img_logo.shape[1] / folha[1]
        lax = fig.add_axes([meio - lw_ / 2, y - lh_, lw_, lh_])
        lax.imshow(img_logo, interpolation="lanczos")
        lax.axis("off")
        y -= lh_ + 0.014
    t1 = textwrap.fill(titulo, 26)
    fig.text(meio, y, t1, fontsize=12.5, fontweight="bold", va="top", ha="center", multialignment="center",
             linespacing=1.2)
    y -= 0.031 * (t1.count("\n") + 1) + 0.006
    sub = " · ".join(x for x in (comp.get("subtitulo"), comp.get("regiao"), comp.get("periodo")) if x)
    if sub:
        s1 = textwrap.fill(sub, 40)
        fig.text(meio, y, s1, fontsize=8.5, va="top", ha="center", multialignment="center", color="#333",
                 linespacing=1.3)
        y -= 0.022 * (s1.count("\n") + 1) + 0.008
    fig.add_artist(Line2D([px, px + 0.237], [y - 0.002, y - 0.002], transform=fig.transFigure, color="#1a2731", lw=0.9))
    fig.text(px, y - 0.012, "Legenda", fontsize=9.5, fontweight="bold", va="top")
    y -= 0.042
    y_leg = y
    # créditos: ancorados no pé da folha; desenhados antes da legenda, para ela saber até onde pode descer
    fontes = montar_fontes(p.meta["genealogias"], [f for f, _ in d["camadas"]], comp.get("fontes_extra", ""))
    if atrib_fundo:
        fontes.append(atrib_fundo.replace("Mapa de fundo: ", "Fundo: "))
    autor = comp.get("autor") or p.meta.get("autor", "")
    if P.utm:
        linhas = [f"Projeção Universal Transversa de Mercator (UTM), fuso {sis['fuso']}",
                  f"Datum SIRGAS 2000 (EPSG:{sis['epsg']})"]
    else:
        linhas = ["Sistema de coordenadas geográficas", "Datum SIRGAS 2000 (EPSG:4674)"]
    linhas += [textwrap.fill(("Fontes: " if i == 0 else "") + f, 54, subsequent_indent="  ") for i, f in enumerate(fontes)]
    if autor:
        linhas.append(f"Elaboração: {autor}, {comp.get('ano', '')}".rstrip(", "))
    if comp.get("colaboracao"):
        linhas.append(f"Colaboração: {comp['colaboracao']}")
    linhas.append(f"Pessoas na genealogia: {num(d['total_pessoas'])}; no mapa: {num(d['pessoas_no_mapa'])}")
    if comp.get("observacoes"):
        linhas.append(textwrap.fill(comp["observacoes"], 54))
    # dois blocos separados por uma linha: o sistema de coordenadas em cima, fontes e autoria embaixo
    ren = fig.canvas.get_renderer()
    topo_de = lambda t: t.get_window_extent(ren).transformed(fig.transFigure.inverted()).y1  # noqa: E731
    cred = fig.text(px, caixa_mapa[1],   # última linha alinhada com a base da moldura do mapa
                    "\n".join(linhas[2:]), fontsize=CRED_TAM, va="bottom", color="#333", linespacing=1.4)
    y_sis = topo_de(cred) + 0.009
    fig.add_artist(Line2D([px, px + 0.237], [y_sis] * 2, transform=fig.transFigure, color=COR_DIVISORIA, lw=0.6))
    sis_txt = fig.text(px, y_sis + 0.009, "\n".join(linhas[:2]), fontsize=CRED_TAM, va="bottom", color="#333", linespacing=1.4)
    topo_cred = topo_de(sis_txt)
    fig.add_artist(Line2D([px, px + 0.237], [topo_cred + 0.012] * 2, transform=fig.transFigure, color=COR_DIVISORIA, lw=0.6))

    # legenda: tenta caber no espaço entre o cabeçalho e os créditos (deixando lugar para o mapa de calor
    # e para a localização); se não couber, passa para duas colunas, diminui a letra, tira a localização e,
    # por último, deixa de fora os grupos do fim, sempre avisando
    pres = cont.groupby("genealogia").pessoas.sum() if len(cont) else pd.Series(dtype=int)
    itens_gen = [Line2D([], [], ls="", marker="o", ms=6.5, mfc=gens[g]["cor"], mec="white",
                        label=textwrap.shorten(gens[g]["nome"], 38, placeholder="…"))
                 for g in ordem_gen if g in pres.index] if mostrar.get("pontos", True) else []
    grupos = [("Genealogias (lugar de cada pessoa)", itens_gen),
              (f"Fluxos (pais → filhos), {per}" if (per := texto_periodo(*periodo_fluxos(mostrar)))
               else "Fluxos entre gerações (pais → filhos)", leg_fluxo),
              ("Década de nascimento do filho", leg_decadas), *grupos_cam, (None, leg_ref)]   # limites e camadas de uma cor, sem título
    grupos = [g for g in grupos if g[1]]
    piso = topo_cred + 0.03 + (0.09 if hm is not None else 0)
    ESPACO_LOC = 0.07 + 0.075                      # localização mínima, com o título e as folgas
    lgx = fig.add_axes([px, piso, 0.237, max(y_leg - piso, 0.05)])
    fim_leg = lambda ylg: piso + ylg * (y_leg - piso)  # noqa: E731   (fração do eixo -> fração da folha)
    avisos_leg = []
    com_loc = True
    quer_loc = mostrar.get("localizacao", True)    # o usuário pode tirar a localização para sobrar espaço
    tentativas = [(7.5, False, True), (7.5, True, True), (6.5, True, True),
                  (7.5, False, False), (7.5, True, False), (6.5, True, False), (6, True, False)]
    for tamanho, duas, com_loc in [t for t in tentativas if quer_loc or not t[2]]:
        lgx.cla()
        lgx.axis("off")
        yb = fim_leg(_empilhar_legendas(lgx, grupos, fig, tamanho, duas))
        if yb >= piso + (ESPACO_LOC if com_loc else 0):
            break
    else:
        fora = []
        while len(grupos) > 1 and yb < piso:
            # sai a última camada; os limites (grupo sem título, no fim) são pequenos e ficam até o fim
            i = len(grupos) - 2 if grupos[-1][0] is None and len(grupos) > 2 else len(grupos) - 1
            fora.append(grupos.pop(i))
            lgx.cla()
            lgx.axis("off")
            yb = fim_leg(_empilhar_legendas(lgx, grupos, fig, tamanho, duas))
        if fora:
            nomes = ", ".join(t or "limites" for t, _ in reversed(fora))
            dica = "Escolha a folha A3 em Composição ou mostre menos camadas." if folha == FOLHAS["A4 paisagem"]                 else "Mostre menos camadas."
            avisos_leg.append(f"A legenda não coube inteira; ficaram de fora: {nomes}. {dica}")
    if quer_loc and not com_loc:
        avisos_leg.append("Para a legenda caber, o mapinha de Localização ficou de fora"
                          + (" (na folha A3, em Composição, ele pode caber)." if folha == FOLHAS["A4 paisagem"] else "."))
    for a in avisos_leg:
        if a not in bases.avisos:
            bases.avisos.append(a)
    if hm is not None:
        fig.text(px, yb - 0.005, "Concentração de pessoas", fontsize=8, fontweight="bold", va="top")
        cax = fig.add_axes([px + 0.007, yb - 0.06, 0.19, 0.018])
        from matplotlib.cm import ScalarMappable
        from matplotlib.colors import Normalize, PowerNorm
        if mostrar.get("calor_legenda") == "numero":
            # mesma curva de cor do mapa (expoente 0,7), com a escala em pessoas
            cb = fig.colorbar(ScalarMappable(PowerNorm(0.7, 0, calor_max), _CMAP_CALOR_LEGENDA), cax=cax,
                              orientation="horizontal")
            from matplotlib.ticker import MaxNLocator
            ticks = [v for v in MaxNLocator(nbins=5, integer=True).tick_values(0, calor_max) if 0 <= v <= calor_max]
            cb.set_ticks(ticks)
            cb.ax.set_xticklabels([f"{v:g}" for v in ticks], fontsize=7)
            cb.ax.set_xlabel("pessoas", fontsize=6.5, labelpad=2)
        else:
            cb = fig.colorbar(ScalarMappable(Normalize(0, 1), _CMAP_CALOR_LEGENDA), cax=cax, orientation="horizontal")
            cb.set_ticks([0, 1])
            rot = cb.ax.set_xticklabels(["menos pessoas", "mais pessoas"], fontsize=7)
            rot[0].set_ha("left"); rot[1].set_ha("right")
        cb.ax.tick_params(length=0)
        cb.outline.set_linewidth(0.5)
        yb -= 0.09
    # localização (centrada no Brasil)
    topo = min(0.40, yb - 0.04)
    alt = min(topo - topo_cred - 0.035, 0.24)
    larg = alt * 0.2 / 0.22
    if com_loc and alt >= 0.07:
        loc = fig.add_axes([px + 0.12 - larg / 2, topo - alt, larg, alt])
        if pz is not None:
            am = pz[pz["CONTINENT"] == "South America"] if "CONTINENT" in pz.columns else pz
            am = am.assign(geometry=am.geometry.simplify(0.03))     # no mapinha, detalhe fino só pesa
            am.plot(ax=loc, color="#d9d9d2", edgecolor="#999", lw=0.3)
            col = next((c for c in ("ADMIN", "NAME") if c in am.columns), None)
            if col:
                am[am[col] == "Brazil"].plot(ax=loc, color="#f7f7f3", edgecolor="#777", lw=0.5)
        if uf is not None:
            uf.boundary.plot(ax=loc, color="#bbb", lw=0.2)
        loc.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec="#c62828", lw=1.3))
        rl = (larg * folha[0]) / (alt * folha[1])
        loc.set_ylim(-35.5, 7)
        loc.set_xlim(-53.5 - 42.5 * rl / 2, -53.5 + 42.5 * rl / 2)
        loc.set_aspect("auto")
        loc.set_xticks([])
        loc.set_yticks([])
        loc.set_facecolor(ESTILO["mar"])
        loc.set_title("Localização", fontsize=7.5)
        loc.set_xlabel("")
        loc.set_ylabel("")

    saidas = {}
    for ext in formatos:
        caminho = f"{base}.{ext}"
        fig.savefig(caminho, dpi=dpi if ext == "png" else None)
        saidas[ext] = caminho
    plt.close(fig)
    return dict(arquivos=saidas, extensao=[x0, y0, x1, y1], titulo=titulo, sistema=sis, avisos=list(bases.avisos),
                resumo=dict(total=d["total_pessoas"], no_mapa=d["pessoas_no_mapa"], fluxos=d["resumo_fluxos"]))
