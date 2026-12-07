"""Composição cartográfica final (Matplotlib). A mesma função gera a prévia e a exportação,
então o que se vê na prévia é o que sai em PNG, PDF e SVG.

Sistema de coordenadas geográficas, datum SIRGAS 2000 (EPSG:4674).
"""
from __future__ import annotations

import json
import math
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import to_rgba  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402
from matplotlib.transforms import ScaledTranslation  # noqa: E402
from shapely.geometry import box  # noqa: E402

from ..genealogia.fluxos import fluxos_entre_geracoes, lugar_principal  # noqa: E402
from ..geo import bases  # noqa: E402
from ..geo import fundo as fundo_mapa  # noqa: E402
from .layout import FOLHAS, LAYOUT_PADRAO, montar_fontes, sugerir_titulo  # noqa: E402

ESTILO = dict(mar="#dcebf2", brasil="#fbfbf8", vizinhos="#ececec", estados="#5f5f5f", municipios="#c9c9c9",
              calor="YlOrRd")
HALO = [pe.withStroke(linewidth=3, foreground="white")]
num = lambda n: f"{n:,}".replace(",", ".")


# ------------------------------------------------------------------ dados
def dados_do_mapa(p) -> dict:
    """Junta, do projeto, tudo o que o mapa desenha."""
    comp = p.meta["composicao"]
    so_conf = bool(comp["mostrar"].get("so_confirmadas"))
    lg = p.t["lugares"].copy()
    lg = lg[lg.lat.notna() & lg.lon.notna()]
    if so_conf:
        lg = lg[lg.estado == "confirmada"]
    pessoas = p.t["pessoas"][~p.t["pessoas"].eh_legenda]
    pl = p.t["pessoa_lugar"]
    lp = lugar_principal(pl, so_conf)
    lp = lp[lp.isin(lg.id)]
    gen = pessoas.set_index("id").genealogia
    cont = (pd.DataFrame(dict(lugar=lp.values, genealogia=lp.index.map(gen)))
            .groupby(["lugar", "genealogia"]).size().rename("pessoas").reset_index())
    fl, resumo_fl = fluxos_entre_geracoes(p.t["vinculos"], pl[pl.lugar.isin(lg.id)], pessoas, so_conf)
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
        if len(usados):
            x0, x1, y0, y1 = usados.lon.min(), usados.lon.max(), usados.lat.min(), usados.lat.max()
        elif d["camadas"]:
            b = np.array([g.total_bounds for _, g in d["camadas"] if len(g)])
            x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()
        else:
            x0, y0, x1, y1 = -54, -34, -48, -22
        mx, my = max((x1 - x0) * 0.08, 0.15), max((y1 - y0) * 0.08, 0.15)
        x0, x1, y0, y1 = x0 - mx, x1 + mx, y0 - my, y1 + my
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


def _escala(ax, x0, x1, y0, y1, kx, largura_papel_cm):
    largura_km = (x1 - x0) * kx * 111.32
    alvo = largura_km * 0.22 / 2
    e = 10 ** math.floor(math.log10(alvo))
    seg = max(m * e for m in (1, 2, 2.5, 5) if m * e <= alvo)
    g = 1 / (111.32 * kx)
    xs, ys = x0 + (x1 - x0) * 0.05, y0 + (y1 - y0) * 0.05
    h = (y1 - y0) * 0.011
    fundo = Rectangle((xs - (x1 - x0) * 0.02, ys - (y1 - y0) * 0.035), seg * 2 * g + (x1 - x0) * 0.05,
                      (y1 - y0) * 0.1, facecolor="white", edgecolor="none", alpha=0.85, zorder=9)
    ax.add_patch(fundo)
    for i in range(2):
        ax.add_patch(Rectangle((xs + i * seg * g, ys), seg * g, h, facecolor="black" if i == 0 else "white",
                               edgecolor="black", lw=0.8, zorder=10))
    for i in range(3):
        ax.text(xs + i * seg * g, ys - h * 0.6, f"{i * seg:g}", ha="center", va="top", fontsize=7, zorder=10)
    ax.text(xs + 2 * seg * g + (x1 - x0) * 0.01, ys + h / 2, "km", ha="left", va="center", fontsize=7, zorder=10)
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


def _desenhar_camadas(ax, camadas, caixa):
    itens = []
    moda = lambda s: s.mode().iat[0]
    for ficha, g in camadas:
        if not len(g):
            continue
        g = g[g.intersects(caixa)]
        if not len(g):
            continue
        est = _estilo_camada(ficha)
        if est:
            g = g.assign(**{k: v for k, v in est.items() if k in g.columns})
        nome = ficha["nome_legenda"] or ficha["nome_original"]
        a, l, pt = g[g.tipo == "area"], g[g.tipo == "linha"], g[g.tipo == "ponto"]
        lw = lambda ws: [max(float(w) * 0.35, 0.3) for w in ws]
        if len(a):
            a.plot(ax=ax, facecolor=[to_rgba(c, float(al)) for c, al in zip(a.cor_area, a.alfa_area)],
                   edgecolor=["none" if s is True else c for c, s in zip(a.cor_linha, a.sem_contorno)],
                   linewidth=lw(a.largura), zorder=2.5)
            itens.append(Rectangle((0, 0), 1, 1, facecolor=to_rgba(moda(a.cor_area), max(float(moda(a.alfa_area)), 0.15)),
                                   edgecolor=moda(a.cor_linha), lw=0.9, label=nome))
        if len(l):
            l.plot(ax=ax, color=list(l.cor_linha), linewidth=lw(l.largura), zorder=2.7)
            itens.append(Line2D([], [], color=moda(l.cor_linha), lw=1.4, label=nome + (" (linhas)" if len(a) else "")))
        if len(pt):
            for mk, gm in pt.groupby("marcador"):
                gm.plot(ax=ax, color=list(gm.cor_ponto), marker=mk,
                        markersize=[max(6.0, 12 * float(e)) for e in gm.escala],
                        edgecolor="#333333", linewidth=0.3, zorder=2.8)
            itens.append(Line2D([], [], ls="", marker=moda(pt.marcador), color=moda(pt.cor_ponto), mec="#333333", ms=5,
                                label=nome + (" (pontos)" if (len(a) or len(l)) else "")))
    return itens


def _empilhar_legendas(ax_leg, grupos, fig):
    y = 1.0
    rend = fig.canvas.get_renderer()
    for titulo, itens in grupos:
        if not itens:
            continue
        lg = ax_leg.legend(handles=itens, loc="upper left", bbox_to_anchor=(0, y), fontsize=7.5, frameon=False,
                           title=titulo or None, title_fontproperties={"weight": "bold", "size": 8},
                           labelspacing=0.55, borderpad=0, handlelength=2.4, handletextpad=0.8, alignment="left")
        ax_leg.add_artist(lg)
        bb = lg.get_window_extent(rend).transformed(ax_leg.transAxes.inverted())
        y = bb.y0 - 0.03
    return y


# ------------------------------------------------------------------ mapa
def desenhar(p, base: str, formatos=("png",), dpi=300) -> dict:
    comp = p.meta["composicao"]
    mostrar = comp["mostrar"]
    folha = FOLHAS.get(comp.get("folha"), FOLHAS["A4 paisagem"])
    caixa_mapa = LAYOUT_PADRAO["mapa"]
    proporcao = (caixa_mapa[2] * folha[0]) / (caixa_mapa[3] * folha[1])
    d = dados_do_mapa(p)
    x0, y0, x1, y1 = extensao(p, d, proporcao)
    kx = math.cos(math.radians((y0 + y1) / 2))
    caixa = box(x0, y0, x1, y1)
    gens = {g["id"]: g for g in p.meta["genealogias"]}
    ordem_gen = list(gens)

    fig = plt.figure(figsize=folha)
    ax = fig.add_axes(caixa_mapa)
    ax.set_facecolor(ESTILO["mar"])
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(1 / kx, adjustable="datalim")

    # base: fundo escolhido (o mesmo do mapa interativo) ou fundo simples; estados e municípios sem nomes
    bases.avisos.clear()
    pz, uf = bases.paises(), bases.estados()
    nome_fundo = comp.get("fundo", "simples")
    atrib_fundo = None
    if nome_fundo in fundo_mapa.FUNDOS:
        atrib_fundo = fundo_mapa.desenhar(ax, nome_fundo, x0, y0, x1, y1, caixa_mapa[2] * folha[0] * dpi, bases.avisos)
    escuro = atrib_fundo is not None and nome_fundo == "satelite"
    cor_uf, cor_mun = ("#ffffff", "#e6e6e6") if escuro else (ESTILO["estados"], ESTILO["municipios"])
    if pz is not None and atrib_fundo is None:
        pz.plot(ax=ax, color=ESTILO["vizinhos"], edgecolor="#9a9a9a", lw=0.6, zorder=1)
        col = next((c for c in ("ADMIN", "NAME") if c in pz.columns), None)
        if col:
            pz[pz[col] == "Brazil"].plot(ax=ax, color=ESTILO["brasil"], edgecolor="#8a8a8a", lw=0.6, zorder=1.1)
    leg_ref = []
    if mostrar.get("municipios", True):
        mun = bases.municipios(bases.siglas_na_area(caixa))
        if mun is not None:
            mun[mun.intersects(caixa)].boundary.plot(ax=ax, color=cor_mun, lw=0.35, zorder=2.2)
            leg_ref.append(Line2D([], [], color=ESTILO["municipios"], lw=0.8, label="Limite municipal"))
    if uf is not None:
        uf.boundary.plot(ax=ax, color=cor_uf, lw=1.0, zorder=2.9)
        leg_ref.append(Line2D([], [], color=ESTILO["estados"], lw=1.2, label="Limite estadual"))
    leg_ref += _desenhar_camadas(ax, d["camadas"], caixa)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)

    lg, cont = d["lugares"], d["contagem"]
    hm = None
    # concentração (opcional)
    if mostrar.get("calor") and len(cont):
        tot = cont.groupby("lugar").pessoas.sum()
        pts = lg.loc[tot.index]
        gx, gy = np.meshgrid(np.linspace(x0, x1, 450), np.linspace(y0, y1, 380))
        bw = max((x1 - x0) * kx * 111.32 / 28, 3) / 111.32
        z = np.zeros_like(gx)
        for lon, lat, n in zip(pts.lon, pts.lat, tot.values):
            z += n * np.exp(-(((gx - lon) * kx) ** 2 + (gy - lat) ** 2) / (2 * bw ** 2))
        if z.max() > 0:
            hm = ax.imshow(np.ma.masked_less(z, z.max() * 0.04), extent=(x0, x1, y0, y1), origin="lower",
                           cmap=ESTILO["calor"], aspect="auto", alpha=0.8, zorder=4, vmin=0, vmax=z.max())
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)

    # fluxos entre gerações: curvas com seta, cor da genealogia, espessura ∝ pessoas
    fl = d["fluxos"]
    leg_fluxo = []
    if mostrar.get("fluxos") and len(fl):
        nmax = fl.pessoas.max()
        larg = lambda n: 0.7 + 3.8 * math.sqrt(n / nmax)
        for r in fl.sort_values("pessoas").itertuples():
            if r.origem not in lg.index or r.destino not in lg.index:
                continue
            a, b = lg.loc[r.origem], lg.loc[r.destino]
            w = larg(r.pessoas)
            ax.add_patch(FancyArrowPatch((a.lon, a.lat), (b.lon, b.lat), connectionstyle="arc3,rad=0.22",
                                         arrowstyle="-|>", mutation_scale=6 + 2.2 * w, lw=w,
                                         color=gens.get(r.genealogia, {}).get("cor", "#444"), alpha=0.72, zorder=6,
                                         shrinkA=4, shrinkB=5))
        vals = sorted({max(1, int(round(v))) for v in (nmax, nmax / 4, 1)}, reverse=True)
        leg_fluxo = [Line2D([], [], color="#555555", lw=larg(v), label=f"{v} pessoa{'s' if v > 1 else ''}") for v in vals]

    # pontos: um marcador por genealogia em cada lugar (lado a lado quando há mais de uma)
    dentro = lg[(lg.lon > x0) & (lg.lon < x1) & (lg.lat > y0) & (lg.lat < y1)]
    if mostrar.get("pontos", True) and len(cont):
        for lid, cg in cont[cont.lugar.isin(dentro.index)].groupby("lugar"):
            r = lg.loc[lid]
            gs = sorted(cg.genealogia, key=lambda g: ordem_gen.index(g) if g in ordem_gen else 99)
            for i, gid in enumerate(gs):
                dx = (i - (len(gs) - 1) / 2) * 7 / 72
                tr = ax.transData + ScaledTranslation(dx, 0, fig.dpi_scale_trans)
                ax.plot(r.lon, r.lat, marker="o", ms=6.5, mfc=gens.get(gid, {}).get("cor", "#222"), mec="white",
                        mew=0.9, transform=tr, zorder=7, ls="")
    # nomes dos lugares (estados e municípios nunca recebem nome)
    escala = _escala(ax, x0, x1, y0, y1, kx, caixa_mapa[2] * folha[0] * 2.54)
    ax.text(0.045, 0.975, "N", transform=ax.transAxes, ha="center", va="top", fontsize=12, fontweight="bold",
            zorder=9, path_effects=HALO)
    norte = ax.annotate("", xy=(0.045, 0.93), xytext=(0.045, 0.85), xycoords="axes fraction", zorder=9,
                        arrowprops=dict(facecolor="black", edgecolor="white", width=4, headwidth=12, headlength=13))
    com_gente = dentro[dentro.index.isin(cont.lugar)] if len(cont) else dentro.iloc[0:0]
    if mostrar.get("nomes", True) and len(com_gente):
        from adjustText import adjust_text
        tot = cont.groupby("lugar").pessoas.sum()
        rot = (com_gente.assign(_x=com_gente.lon.round(4), _y=com_gente.lat.round(4), _n=tot.reindex(com_gente.index).values)
               .groupby(["_x", "_y"], as_index=False)
               .agg(lon=("lon", "first"), lat=("lat", "first"), nome=("nome", lambda v: " / ".join(v)), n=("_n", "sum"))
               .sort_values("n", ascending=False))
        txt = [ax.text(r.lon, r.lat, r.nome, fontsize=7, color="#1a1a1a", zorder=8, path_effects=HALO)
               for r in rot.itertuples()]
        for t in txt:
            t.set_clip_on(True)                 # nenhum nome sai da moldura do mapa
        adjust_text(txt, target_x=list(rot.lon), target_y=list(rot.lat), objects=[escala, norte], ax=ax,
                    expand=(1.15, 1.35), force_text=(0.4, 0.6),
                    arrowprops=dict(arrowstyle="-", color="#555", lw=0.5), time_lim=4)

    # grade
    passo = next(pz_ for pz_ in (0.1, 0.25, 0.5, 1, 2, 3, 5, 10) if (x1 - x0) / pz_ <= 7)
    lons = np.arange(math.ceil(x0 / passo) * passo, x1, passo)
    lats = np.arange(math.ceil(y0 / passo) * passo, y1, passo)
    for v in lons:
        ax.axvline(v, color="#6f6f6f", lw=0.35, ls=(0, (4, 3)), zorder=5)
    for v in lats:
        ax.axhline(v, color="#6f6f6f", lw=0.35, ls=(0, (4, 3)), zorder=5)
    ax.set_xlabel("")
    ax.set_ylabel("")                           # versões novas do GeoPandas escrevem "Geodetic latitude" nos eixos
    ax.set_xticks(lons, [_graus(v, "lon") for v in lons], fontsize=7)
    ax.set_yticks(lats, [_graus(v, "lat") for v in lats], fontsize=7, rotation=90, va="center")
    ax.tick_params(length=3, top=True, right=True, labeltop=True, labelright=True)
    for s in ax.spines.values():
        s.set_linewidth(1.2)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)

    # ---------------- painel lateral
    px = LAYOUT_PADRAO["painel"][0]
    categorias = {f["categoria"] for f, _ in d["camadas"]}
    titulo = comp.get("titulo") or sugerir_titulo(p.meta["genealogias"], mostrar, categorias)
    t1 = textwrap.fill(titulo, 26)
    fig.text(px, 0.93, t1, fontsize=12.5, fontweight="bold", va="top", linespacing=1.2)
    y = 0.93 - 0.031 * (t1.count("\n") + 1) - 0.006
    sub = " · ".join(x for x in (comp.get("subtitulo"), comp.get("regiao"), comp.get("periodo")) if x)
    if sub:
        s1 = textwrap.fill(sub, 40)
        fig.text(px, y, s1, fontsize=8.5, va="top", color="#333", linespacing=1.3)
        y -= 0.022 * (s1.count("\n") + 1) + 0.008
    fig.text(px, y - 0.01, "Legenda", fontsize=9.5, fontweight="bold", va="top")
    y -= 0.042
    BASE = 0.17
    lgx = fig.add_axes([px, BASE, 0.245, max(y - BASE, 0.05)])
    lgx.axis("off")
    pres = cont.groupby("genealogia").pessoas.sum() if len(cont) else pd.Series(dtype=int)
    itens_gen = [Line2D([], [], ls="", marker="o", ms=6.5, mfc=gens[g]["cor"], mec="white",
                        label=textwrap.shorten(gens[g]["nome"], 38, placeholder="…"))
                 for g in ordem_gen if g in pres.index] if mostrar.get("pontos", True) else []
    grupos = [("Genealogias (lugar de cada pessoa)", itens_gen),
              ("Fluxos entre gerações (pais → filhos)", leg_fluxo), ("Referências", leg_ref)]
    ylg = _empilhar_legendas(lgx, grupos, fig)
    yb = BASE + ylg * (y - BASE)
    if hm is not None:
        fig.text(px, yb - 0.005, "Concentração de pessoas", fontsize=8, fontweight="bold", va="top")
        cax = fig.add_axes([px + 0.007, yb - 0.06, 0.19, 0.018])
        cb = fig.colorbar(hm, cax=cax, orientation="horizontal")
        zmax = hm.get_clim()[1]
        st = _redondo(zmax / 4) or 1
        ticks = list(np.arange(0, zmax + 1e-9, st))
        cb.set_ticks(ticks)
        cb.ax.set_xticklabels([f"{v:g}" for v in ticks], fontsize=7)
        cb.outline.set_linewidth(0.5)
        yb -= 0.09
    # créditos: ancorados no pé da folha; a localização ocupa o espaço que sobra entre a legenda e os créditos
    fontes = montar_fontes(p.meta["genealogias"], [f for f, _ in d["camadas"]], comp.get("fontes_extra", ""))
    if atrib_fundo:
        fontes.append(atrib_fundo.replace("Mapa de fundo: ", "Fundo: "))
    autor = comp.get("autor") or p.meta.get("autor", "")
    linhas = ["Sistema de coordenadas geográficas", "Datum SIRGAS 2000 (EPSG:4674)"]
    linhas += [textwrap.fill(("Fontes: " if i == 0 else "") + f, 62, subsequent_indent="  ") for i, f in enumerate(fontes)]
    if autor:
        linhas.append(f"Elaboração: {autor}, {comp.get('ano', '')}".rstrip(", "))
    if comp.get("colaboracao"):
        linhas.append(f"Colaboração: {comp['colaboracao']}")
    linhas.append(f"Pessoas na genealogia: {num(d['total_pessoas'])}; no mapa: {num(d['pessoas_no_mapa'])}")
    if comp.get("observacoes"):
        linhas.append(textwrap.fill(comp["observacoes"], 62))
    cred = fig.text(px, 0.03, "\n".join(linhas), fontsize=6.3, va="bottom", color="#333", linespacing=1.4)
    topo_cred = cred.get_window_extent(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted()).y1
    # localização (centrada no Brasil)
    topo = min(0.40, yb - 0.04)
    alt = min(topo - topo_cred - 0.035, 0.24)
    larg = alt * 0.2 / 0.22
    if alt >= 0.07:
        loc = fig.add_axes([px + 0.12 - larg / 2, topo - alt, larg, alt])
        if pz is not None:
            am = pz[pz["CONTINENT"] == "South America"] if "CONTINENT" in pz.columns else pz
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
    return dict(arquivos=saidas, extensao=[x0, y0, x1, y1], titulo=titulo, avisos=list(bases.avisos),
                resumo=dict(total=d["total_pessoas"], no_mapa=d["pessoas_no_mapa"], fluxos=d["resumo_fluxos"]))
