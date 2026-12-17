"""Cor das camadas: uma cor só (estilo fixo) ou uma cor por valor de um atributo ("colorir por").

O estilo de uma camada é um dicionário guardado em camadas.estilo. Além das cores fixas (cor_area, cor_linha,
cor_ponto, largura, alfa_area), ele pode ter
    por_atributo = {"campo": "f_tipo", "cores": {"Regularizada": "#0f6e66", ...}, "outros": "#b9b2a5"}
e então cada feição recebe a cor do seu valor naquele campo. Vale igual para o mapa da tela e para a exportação.
"""
from __future__ import annotations

import json

import pandas as pd

CAMPOS_FIXOS = {"nome": "Nome", "f_tipo": "Tipo", "f_periodo": "Período", "f_proprietario": "Proprietário / família",
                "f_genealogia": "Genealogia"}
COR_OUTROS = "#b9b2a5"


def _atributos(a) -> dict:
    if isinstance(a, dict):
        return a
    try:
        return json.loads(a) if isinstance(a, str) and a else {}
    except ValueError:
        return {}


def _texto(v) -> str:
    if v is None or (isinstance(v, float) and v != v) or v is pd.NA:
        return ""
    s = str(v).strip()
    return "" if s.lower() in ("nan", "none") else s


def valores(g: pd.DataFrame, campo: str) -> pd.Series:
    """O valor de cada feição no campo (coluna própria do GenoMapa ou atributo do arquivo original), como texto."""
    if campo in CAMPOS_FIXOS and campo in g.columns:
        s = g[campo]
    elif "atributos" in g.columns:
        s = g["atributos"].map(lambda a: _atributos(a).get(campo))
    else:
        s = pd.Series([None] * len(g), index=g.index)
    return s.map(_texto)


def campos(g: pd.DataFrame) -> list[dict]:
    """Campos que servem para colorir: os do GenoMapa e os que vieram no arquivo, com o número de valores diferentes."""
    out = []
    for k, rot in CAMPOS_FIXOS.items():
        n = valores(g, k).replace("", pd.NA).nunique()
        if n:
            out.append(dict(campo=k, rotulo=rot, distintos=int(n)))
    chaves = []
    if "atributos" in g.columns:
        for a in g["atributos"]:
            for k in _atributos(a):
                if k not in chaves and k not in CAMPOS_FIXOS:
                    chaves.append(k)
    for k in chaves:
        n = valores(g, k).replace("", pd.NA).nunique()
        if n:
            out.append(dict(campo=k, rotulo=k, distintos=int(n)))
    return out


def contagem(g: pd.DataFrame, campo: str, limite: int = 60) -> list[dict]:
    v = valores(g, campo).value_counts()
    return [dict(valor=k, n=int(n)) for k, n in v.head(limite).items()]


def aplicar(g: pd.DataFrame, est: dict) -> pd.DataFrame:
    """Devolve as feições com as cores do estilo aplicadas (fixas e, se houver, por atributo)."""
    if not est:
        return g
    fixas = {k: v for k, v in est.items() if k in g.columns}
    if fixas:
        g = g.assign(**fixas)
    pa = est.get("por_atributo") or {}
    if pa.get("campo"):
        cores, outra = pa.get("cores") or {}, pa.get("outros") or COR_OUTROS
        cor = valores(g, pa["campo"]).map(lambda v: cores.get(v, outra))
        g = g.assign(cor_area=cor, cor_ponto=cor)
        if "tipo" in g.columns:
            linhas = g["tipo"] == "linha"
            if linhas.any():
                g = g.assign(cor_linha=g["cor_linha"].where(~linhas, cor))
        if "alfa_area" in g.columns:   # área transparente esconderia a cor escolhida
            g = g.assign(alfa_area=pd.to_numeric(g["alfa_area"], errors="coerce").fillna(0.45).clip(lower=0.35))
    return g


def itens_legenda(g: pd.DataFrame, est: dict, limite: int = 12) -> list[tuple[str, str]]:
    """(nome na legenda, cor) de cada valor presente, na ordem do mais comum; o resto vira "outros".
    O nome é o que a pessoa escreveu para o valor (por_atributo["rotulos"]) ou, se nada, o próprio valor."""
    pa = (est or {}).get("por_atributo") or {}
    if not pa.get("campo"):
        return []
    cores, outra = pa.get("cores") or {}, pa.get("outros") or COR_OUTROS
    cont = valores(g, pa["campo"]).value_counts()
    nomes = {k: str(t).strip() for k, t in (pa.get("rotulos") or {}).items() if str(t or "").strip()}
    itens = [(nomes.get(v) or v or "(sem valor)", cores.get(v, outra)) for v in cont.index[:limite]]
    if len(cont) > limite:
        itens.append(("outros", outra))
    return itens
