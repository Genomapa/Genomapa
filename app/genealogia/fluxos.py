"""Fluxos genealógicos calculados a partir dos vínculos e dos lugares de cada pessoa.

- Entre gerações: lugar de um genitor → lugar do filho (só quando os dois lugares são conhecidos e diferentes).
- De vida: nascimento → lugar de referência da mesma pessoa.
Os fluxos não são guardados: são recalculados sempre que os vínculos pessoa→lugar mudam.
"""
from __future__ import annotations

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


def fluxos_entre_geracoes(vinculos, pessoa_lugar, pessoas, so_confirmadas=True):
    """DataFrame (origem, destino, genealogia, pessoas) + resumo com quantos ficaram de fora e por quê."""
    lp = lugar_principal(pessoa_lugar, so_confirmadas)
    gen = vinculos[vinculos.papel == "genitor"][["familia", "pessoa"]].rename(columns={"pessoa": "genitor"})
    fil = vinculos[vinculos.papel == "filho"][["familia", "pessoa"]].rename(columns={"pessoa": "filho"})
    pares = fil.merge(gen, on="familia")
    pares["origem"], pares["destino"] = pares.genitor.map(lp), pares.filho.map(lp)
    filhos = fil.filho.unique()
    com_ambos = pares.dropna(subset=["origem", "destino"])
    moveu = com_ambos[com_ambos.origem != com_ambos.destino]
    gmap = pessoas.set_index("id").genealogia
    moveu = moveu.assign(genealogia=moveu.filho.map(gmap))
    fl = (moveu.groupby(["origem", "destino", "genealogia"]).filho.nunique()
          .rename("pessoas").reset_index().sort_values("pessoas", ascending=False))
    resumo = dict(
        filhos=int(len(filhos)),
        sem_lugar_do_filho=int(sum(1 for f in filhos if f not in lp.index)),
        sem_lugar_dos_pais=int(pares[pares.destino.notna()].groupby("filho").origem.apply(lambda s: s.isna().all()).sum()),
        ficaram_no_mesmo_lugar=int(com_ambos[com_ambos.origem == com_ambos.destino].filho.nunique()),
        com_deslocamento=int(moveu.filho.nunique()),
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
