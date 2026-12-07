"""Leitura de árvores do GenoPro (.xml exportado ou .gno).

Devolve tabelas (pandas) — pessoas, famílias, vínculos, legenda de cores, lugares citados e
vínculos pessoa→lugar *sugeridos*. Nada aqui decide o que é verdade: tudo que é inferido sai
com origem e estado "sugerida", para conferência na interface.
"""
from __future__ import annotations

import collections
import io
import math
import os
import zipfile
import xml.etree.ElementTree as ET

import pandas as pd

from ..texto import chave, nao_e_lugar

# Os 4 quartos do ícone; "Mask" diz quais estão pintados (1 sup.esq, 2 sup.dir, 4 inf.esq, 8 inf.dir)
_BITS = {"TL": 1, "TR": 2, "BL": 4, "BR": 8}
_IGUAIS = {"#FE0000": "#FF0000", "#0000FE": "#0000FF"}
BRANCO = "#FFFFFF"


class ArquivoInvalido(ValueError):
    pass


def abrir_xml(caminho: str) -> ET.Element:
    dados = open(caminho, "rb").read()
    if dados[:2] == b"PK":                                   # .gno = XML compactado
        with zipfile.ZipFile(io.BytesIO(dados)) as z:
            dentro = [n for n in z.namelist() if not n.endswith("/")]
            dados = z.read(next((n for n in dentro if n.lower().endswith(".xml")), dentro[0]))
    for bom, cod in ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if dados.startswith(bom):
            dados = dados.decode(cod).encode("utf-8")
            break
    dados = dados.lstrip()
    if not dados.startswith(b"<"):
        tipo = ("um GEDCOM (.ged)" if dados.startswith(b"0 HEAD") else
                "um PDF" if dados.startswith(b"%PDF") else "outro formato")
        raise ArquivoInvalido(f"'{os.path.basename(caminho)}' é {tipo}. Envie o XML exportado do GenoPro ou o .gno.")
    if dados.startswith(b"<?xml"):
        dados = b"<?xml version='1.0' encoding='UTF-8'?>" + dados[dados.index(b"?>") + 2:]
    try:
        raiz = ET.fromstring(dados)
    except ET.ParseError:
        raiz = ET.fromstring(dados.decode("latin-1").encode("utf-8"))
    if raiz.find("Individuals") is None:
        raise ArquivoInvalido(f"'{os.path.basename(caminho)}' não parece uma árvore do GenoPro (sem <Individuals>).")
    return raiz


def _cor(c):
    c = (c or "").upper()
    return _IGUAIS.get(c, c) or None


def _padrao(raiz):
    gf = raiz.find("Global/Display/Colors/Gender/Fill")
    p = {}
    for pos, a in (("Top", "T"), ("Bottom", "B")):
        e = gf.find(pos) if gf is not None else None
        for lado, b in (("Left", "L"), ("Right", "R")):
            p[a + b] = _cor(e.get(lado)) if e is not None and e.get(lado) else "#FF0000"
    return p


def assinatura(ind, padrao):
    """(cores dos 4 quartos, cor da borda). Quartos vazios = branco. None se o ícone não tem cor."""
    g = ind.find("Display/Colors/Gender")
    if g is None:
        return None, None
    borda = _cor(g.get("Symbol"))
    f = g.find("Fill")
    if f is None or f.get("Mask") is None:
        return None, borda
    m, q = int(f.get("Mask")), {}
    for pos, a in (("Top", "T"), ("Bottom", "B")):
        e = f.find(pos)
        for lado, b in (("Left", "L"), ("Right", "R")):
            k = a + b
            c = e.get(lado) if e is not None else None
            q[k] = _cor(c or padrao[k]) if m & _BITS[k] else BRANCO
    s = tuple(q[k] for k in ("TL", "TR", "BL", "BR"))
    return (None if set(s) == {BRANCO} else s), borda


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def distancia(a, b) -> float:
    """Maior distância RGB entre quartos correspondentes; infinita se os quartos vazios diferem."""
    if [c == BRANCO for c in a] != [c == BRANCO for c in b]:
        return math.inf
    return max(math.dist(_rgb(x), _rgb(y)) for x, y in zip(a, b))


def _nome(ind):
    n = ind.findtext("Name/Display") or (ind.find("Name").text if ind.find("Name") is not None else "") or ""
    return " ".join(n.split())


def _geracoes(ids, pais_de, conjuges_de):
    """Geração = 1 para quem não tem pais registrados; senão 1 + maior geração dos pais.
    Quem entra na família por casamento recebe a geração do cônjuge."""
    ger = {}

    def g(p, pilha=()):
        if p in ger:
            return ger[p]
        if p in pilha:                       # proteção contra ciclos em árvores mal formadas
            return 1
        pais = pais_de.get(p, ())
        ger[p] = 1 if not pais else 1 + max(g(x, pilha + (p,)) for x in pais)
        return ger[p]

    for p in ids:
        g(p)
    for p in ids:
        if not pais_de.get(p) and conjuges_de.get(p):
            outros = [ger[c] for c in conjuges_de[p] if pais_de.get(c)]
            if outros:
                ger[p] = max(outros)
    return ger


def ler_genopro(caminho: str, genealogia: str, tolerancia: float = 80) -> dict[str, pd.DataFrame]:
    raiz = abrir_xml(caminho)
    padrao = _padrao(raiz)
    gid = lambda x: f"{genealogia}:{x}"

    # lugares cadastrados no GenoPro (tabela Places)
    places = {p.get("ID"): " ".join((p.findtext("Name") or "").split()) for p in raiz.iter("Place")}

    # vínculos de parentesco
    vinc = []
    for pl in raiz.iter("PedigreeLink"):
        tipo = pl.get("PedigreeLink") or ""
        vinc.append(dict(familia=gid(pl.get("Family")), pessoa=gid(pl.get("Individual")),
                         papel="genitor" if tipo == "Parent" else "filho", tipo=tipo))
    vinculos = pd.DataFrame(vinc, columns=["familia", "pessoa", "papel", "tipo"])
    ligados = set(vinculos.pessoa)

    familias = pd.DataFrame([dict(id=gid(f.get("ID")), genealogia=genealogia, id_genopro=f.get("ID"),
                                  relacao=f.findtext("Relation") or "")
                             for f in raiz.iter("Family")], columns=["id", "genealogia", "id_genopro", "relacao"])

    # pessoas
    linhas, cand, bordas = [], collections.defaultdict(collections.Counter), {}
    for ind in raiz.find("Individuals"):
        pid, nome = gid(ind.get("ID")), _nome(ind)
        s, b = assinatura(ind, padrao)
        legenda_cand = bool(s and nome and pid not in ligados)
        if legenda_cand:
            cand[s][nome] += 1
            bordas.setdefault(s, b)
        linhas.append(dict(id=pid, genealogia=genealogia, id_genopro=ind.get("ID"), nome=nome or "(sem nome)",
                           genero=ind.findtext("Gender") or "",
                           nascimento=(ind.findtext("Birth/Date") or "").strip(),
                           obito=(ind.findtext("Death/Date") or "").strip(),
                           lugar_nascimento=places.get((ind.findtext("Birth/Place") or "").strip(), ""),
                           lugar_obito=places.get((ind.findtext("Death/Place") or "").strip(), ""),
                           assinatura=",".join(s) if s else "", borda=b or "", _legenda=legenda_cand))
    pessoas = pd.DataFrame(linhas)

    # legenda: ícones soltos (sem família) e com nome; a cor mais usada por um nome vence
    leg_map = {s: max(n, key=n.get) for s, n in cand.items()}
    nomes_leg = set(leg_map.values())
    pessoas["eh_legenda"] = pessoas._legenda & pessoas.nome.isin(nomes_leg)
    pessoas = pessoas.drop(columns="_legenda")
    legenda = pd.DataFrame([dict(genealogia=genealogia, assinatura=",".join(s), borda=bordas.get(s) or "",
                                 nome=n, eh_lugar=not nao_e_lugar(n)) for s, n in leg_map.items()],
                           columns=["genealogia", "assinatura", "borda", "nome", "eh_lugar"])

    # pessoa → lugar sugerido (cor do ícone, campos de nascimento e óbito)
    reais = pessoas[~pessoas.eh_legenda]
    lugares_leg = {s: n for s, n in leg_map.items() if not nao_e_lugar(n)}
    sug = []
    for r in reais.itertuples():
        if r.assinatura:
            s = tuple(r.assinatura.split(","))
            lugar, como, via = lugares_leg.get(s), "cor do ícone", s
            if not lugar and lugares_leg:
                d, via = min((distancia(s, k), k) for k in lugares_leg)
                if d <= tolerancia:
                    lugar, como = lugares_leg[via], f"cor do ícone (tom parecido, distância {d:.0f})"
            if lugar:
                sug.append(dict(pessoa=r.id, lugar_nome=lugar, papel="referencia", origem=como, via=",".join(via)))
        if r.lugar_nascimento:
            sug.append(dict(pessoa=r.id, lugar_nome=r.lugar_nascimento, papel="nascimento", origem="campo do GenoPro"))
        if r.lugar_obito:
            sug.append(dict(pessoa=r.id, lugar_nome=r.lugar_obito, papel="obito", origem="campo do GenoPro"))
    pessoa_lugar = pd.DataFrame(sug, columns=["pessoa", "lugar_nome", "papel", "origem", "via"])
    pessoa_lugar["estado"] = "sugerida"

    # gerações
    pais_de, conj = collections.defaultdict(list), collections.defaultdict(set)
    gen_fam = vinculos[vinculos.papel == "genitor"].groupby("familia").pessoa.apply(list).to_dict()
    for f, filhos in vinculos[vinculos.papel == "filho"].groupby("familia").pessoa:
        for c in filhos:
            pais_de[c].extend(gen_fam.get(f, []))
    for f, gs in gen_fam.items():
        for a in gs:
            conj[a] |= set(gs) - {a}
    ger = _geracoes(list(reais.id), pais_de, conj)
    pessoas["geracao"] = pessoas.id.map(ger).astype("Int64")

    nomes_lugares = sorted(set(lugares_leg.values()) | {v for v in places.values() if v}, key=chave)
    return dict(pessoas=pessoas, familias=familias, vinculos=vinculos, legenda=legenda,
                pessoa_lugar=pessoa_lugar, nomes_lugares=pd.DataFrame(dict(nome=nomes_lugares)))


def resumo(t: dict[str, pd.DataFrame]) -> dict:
    p = t["pessoas"][~t["pessoas"].eh_legenda]
    ref = t["pessoa_lugar"]
    return dict(pessoas=int(len(p)), familias=int(len(t["familias"])),
                geracoes=int(p.geracao.max()) if len(p) and p.geracao.notna().any() else 0,
                cores_legenda=int(t["legenda"].eh_lugar.sum()),
                pessoas_com_lugar=int(ref.pessoa.nunique()),
                lugares=int(len(t["nomes_lugares"])))
