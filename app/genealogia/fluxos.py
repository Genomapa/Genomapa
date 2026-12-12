"""Fluxos genealógicos calculados a partir dos vínculos e dos lugares de cada pessoa.

- Entre gerações: lugar de um genitor → lugar do filho (só quando os dois lugares são conhecidos e diferentes).
- De vida: nascimento → lugar de referência da mesma pessoa.
Os fluxos não são guardados: são recalculados sempre que os vínculos pessoa→lugar mudam.
"""
from __future__ import annotations

import re

import pandas as pd

# ordem de preferência para "onde a pessoa está" quando há mais de um vínculo
PREFERENCIA = {"referencia": 0, "residencia": 1, "nascimento": 2, "obito": 3}


def lugar_principal(pessoa_lugar: pd.DataFrame, so_confirmadas: bool) -> pd.Series:
    """pessoa → lugar (id) mais representativo."""
    pl = pessoa_lugar.dropna(subset=["lugar"])
    if so_confirmadas:
        pl = pl[pl.estado == "confirmada"]
    if not len(pl):
        return pd.Series(dtype=object)
    pl = pl.assign(_o=pl.papel.map(PREFERENCIA).fillna(9)).sort_values("_o")
    return pl.drop_duplicates("pessoa").set_index("pessoa").lugar


SEM_DATA = -1   # década dos fluxos de filhos sem ano de nascimento


def ano_de(texto) -> int | None:
    """Ano de uma data do GenoPro, em qualquer formato ("1921", "03 Nov 1921", "abt 1920", "1920-05-03")."""
    for a in re.findall(r"(?<!\d)(\d{4})(?!\d)", str(texto or "")):
        if 1000 <= int(a) <= 2100:
            return int(a)
    return None


def fluxos_entre_geracoes(vinculos, pessoa_lugar, pessoas, so_confirmadas=True, por_decada=False, de=None, ate=None):
    """DataFrame (origem, destino, genealogia, pessoas[, decada]) + resumo com quantos ficaram de fora e por quê.

    A década de um fluxo é a do nascimento do filho. por_decada separa os fluxos por década (coluna decada,
    SEM_DATA quando o filho não tem ano); de/ate (décadas, inclusive) deixam só os fluxos desse período."""
    lp = lugar_principal(pessoa_lugar, so_confirmadas)
    gen = vinculos[vinculos.papel == "genitor"][["familia", "pessoa"]].rename(columns={"pessoa": "genitor"})
    fil = vinculos[vinculos.papel == "filho"][["familia", "pessoa"]].rename(columns={"pessoa": "filho"})
    pares = fil.merge(gen, on="familia")
    pares["origem"], pares["destino"] = pares.genitor.map(lp), pares.filho.map(lp)
    filhos = fil.filho.unique()
    com_ambos = pares.dropna(subset=["origem", "destino"])
    moveu = com_ambos[com_ambos.origem != com_ambos.destino]
    gmap = pessoas.set_index("id").genealogia
    anos = pessoas.set_index("id").nascimento.map(ano_de) if "nascimento" in pessoas else pd.Series(dtype=object)
    moveu = moveu.assign(genealogia=moveu.filho.map(gmap),
                         decada=moveu.filho.map(anos).map(lambda a: SEM_DATA if pd.isna(a) else int(a) // 10 * 10))
    decadas = sorted(int(d) for d in moveu.decada.unique() if d != SEM_DATA)
    com_data = int(moveu[moveu.decada != SEM_DATA].filho.nunique())
    if de is not None or ate is not None:
        moveu = moveu[(moveu.decada != SEM_DATA) & (moveu.decada >= (de if de is not None else -10**6))
                      & (moveu.decada <= (ate if ate is not None else 10**6))]
    chave = ["origem", "destino", "genealogia"] + (["decada"] if por_decada else [])
    fl = (moveu.groupby(chave).filho.nunique()
          .rename("pessoas").reset_index().sort_values("pessoas", ascending=False))
    resumo = dict(
        filhos=int(len(filhos)),
        sem_lugar_do_filho=int(sum(1 for f in filhos if f not in lp.index)),
        sem_lugar_dos_pais=int(pares[pares.destino.notna()].groupby("filho").origem.apply(lambda s: s.isna().all()).sum()),
        ficaram_no_mesmo_lugar=int(com_ambos[com_ambos.origem == com_ambos.destino].filho.nunique()),
        com_deslocamento=int(com_ambos[com_ambos.origem != com_ambos.destino].filho.nunique()),
        com_data=com_data,
        decadas=decadas,
    )
    return fl, resumo


def fluxos_de_vida(pessoa_lugar, pessoas, so_confirmadas=True):
    pl = pessoa_lugar.dropna(subset=["lugar"])
    if so_confirmadas:
        pl = pl[pl.estado == "confirmada"]
    nasc = pl[pl.papel == "nascimento"].drop_duplicates("pessoa").set_index("pessoa").lugar
    ref = pl[pl.papel.isin(["referencia", "residencia"])].drop_duplicates("pessoa").set_index("pessoa").lugar
    df = pd.DataFrame(dict(origem=nasc, destino=ref)).dropna()
    df = df[df.origem != df.destino].reset_index().rename(columns={"index": "pessoa"})
    df["genealogia"] = df.pessoa.map(pessoas.set_index("id").genealogia)
    return (df.groupby(["origem", "destino", "genealogia"]).pessoa.nunique().rename("pessoas").reset_index()
            if len(df) else pd.DataFrame(columns=["origem", "destino", "genealogia", "pessoas"]))
