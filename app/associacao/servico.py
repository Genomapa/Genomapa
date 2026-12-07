"""Operações que ligam a genealogia ao espaço: importar dados, sugerir e confirmar lugares,
ligar cores e pessoas a lugares, ligar genealogias/famílias a feições.

Regra: o que é automático entra como "sugerida"; só o usuário marca "confirmada".
"""
from __future__ import annotations

import json
import os
import re
import shutil

import geopandas as gpd
import pandas as pd

from ..genealogia.genopro import ler_genopro
from ..geo import kml, lugares as L
from ..projeto.armazenamento import CRS, FEICOES, Projeto
from ..simbologia.paletas import cor_genealogia
from ..texto import chave, slug

GRUPOS_PREFIXO = {"hidro": "Hidrografia", "arq": "Arqueologia"}


def _bonito(arquivo: str) -> str:
    s = re.sub(r"[_\-]+", " ", os.path.splitext(os.path.basename(arquivo))[0]).strip()
    s = re.sub(r"^[0-9a-f]{8}\s+", "", s)
    s = re.sub(r"(\s\d+)+$", "", s)
    return s[:1].upper() + s[1:]


def _guardar_original(p: Projeto, caminho: str, nome: str):
    os.makedirs(p.pasta_originais, exist_ok=True)
    destino = os.path.join(p.pasta_originais, os.path.basename(nome))
    if os.path.abspath(caminho) != os.path.abspath(destino):
        shutil.copyfile(caminho, destino)


# ---------------------------------------------------------------- genealogia
def _garantir_lugar(p: Projeto, nome: str) -> str:
    lg = p.t["lugares"]
    k = chave(nome)
    achado = lg[lg.chave == k]
    if len(achado):
        return achado.id.iat[0]
    lid = base = slug(nome)
    n = 2
    while lid in set(lg.id):
        lid, n = f"{base}-{n}", n + 1
    p.t["lugares"] = pd.concat([lg, pd.DataFrame([dict(id=lid, nome=nome, chave=k, lat=None, lon=None, fonte="",
                                                        estado="sem coordenada", feicao=pd.NA, candidatos="[]")])],
                               ignore_index=True)
    return lid


def remover_genealogia(p: Projeto, gid: str):
    t = p.t
    ids = set(t["pessoas"][t["pessoas"].genealogia == gid].id)
    t["pessoas"] = t["pessoas"][t["pessoas"].genealogia != gid]
    t["familias"] = t["familias"][t["familias"].genealogia != gid]
    t["vinculos"] = t["vinculos"][~t["vinculos"].pessoa.isin(ids)]
    t["legenda"] = t["legenda"][t["legenda"].genealogia != gid]
    t["pessoa_lugar"] = t["pessoa_lugar"][~t["pessoa_lugar"].pessoa.isin(ids)]
    a = t["associacoes"]
    t["associacoes"] = a[~((a.entidade_tipo == "genealogia") & (a.entidade == gid))]
    p.meta["genealogias"] = [g for g in p.meta["genealogias"] if g["id"] != gid]


def importar_genealogia(p: Projeto, caminho: str, nome_arquivo: str) -> dict:
    with p.trava:
        existente = next((g for g in p.meta["genealogias"] if g["arquivo"] == nome_arquivo), None)
        if existente:                                   # mesmo arquivo de novo = atualizar
            gid, cor = existente["id"], existente["cor"]
            remover_genealogia(p, gid)
        else:
            usados = {g["id"] for g in p.meta["genealogias"]}
            gid = base = slug(_bonito(nome_arquivo))[:40]
            n = 2
            while gid in usados:
                gid, n = f"{base}-{n}", n + 1
            cor = cor_genealogia(len(p.meta["genealogias"]))
        t = ler_genopro(caminho, gid)
        ids = {n: _garantir_lugar(p, n) for n in t["nomes_lugares"].nome}
        leg = t["legenda"]
        leg["lugar"] = [ids.get(n) if ok else None for n, ok in zip(leg.nome, leg.eh_lugar)]
        pl = t["pessoa_lugar"]
        pl["lugar"] = pl.lugar_nome.map(ids)
        pl = pl.drop(columns="lugar_nome")
        for nome, df in (("pessoas", t["pessoas"]), ("familias", t["familias"]), ("vinculos", t["vinculos"]),
                         ("legenda", leg), ("pessoa_lugar", pl)):
            p.t[nome] = pd.concat([p.t[nome], df[[c for c in p.t[nome].columns if c in df.columns]]], ignore_index=True)
        p.meta["genealogias"].append(dict(id=gid, nome=_bonito(nome_arquivo), arquivo=nome_arquivo, cor=cor,
                                          fonte=f"Genealogia elaborada no GenoPro ({nome_arquivo})"))
        _guardar_original(p, caminho, nome_arquivo)
        p.salvar("pessoas", "familias", "vinculos", "legenda", "pessoa_lugar", "lugares", "associacoes")
        reais = t["pessoas"][~t["pessoas"].eh_legenda]
        return dict(id=gid, pessoas=int(len(reais)), familias=int(len(t["familias"])),
                    geracoes=int(reais.geracao.max()) if reais.geracao.notna().any() else 0,
                    cores=int(leg.eh_lugar.sum()), lugares=len(ids),
                    pessoas_com_lugar=int(pl.pessoa.nunique()))


# ---------------------------------------------------------------- camadas
def importar_camadas(p: Projeto, caminho: str, nome_arquivo: str) -> dict:
    with p.trava:
        antigas = p.t["camadas"][p.t["camadas"].arquivo == nome_arquivo]
        if len(antigas):                                   # mesmo arquivo de novo = substituir as camadas dele
            p.t["camadas"] = p.t["camadas"][p.t["camadas"].arquivo != nome_arquivo]
            p.feicoes = p.feicoes[~p.feicoes.camada.isin(antigas.id)]
        fichas, feic = kml.importar(caminho, nome_arquivo, p.t["camadas"], int(p.meta.get("proximo_feicao", 1)),
                                    len(p.t["camadas"]))
        if not len(fichas):
            return dict(arquivo=nome_arquivo, camadas=[], feicoes=0)
        p.t["camadas"] = pd.concat([p.t["camadas"], fichas], ignore_index=True)
        p.feicoes = gpd.GeoDataFrame(pd.concat([p.feicoes, feic[FEICOES + ["geometry"]]], ignore_index=True),
                                     geometry="geometry", crs=CRS)
        p.meta["proximo_feicao"] = int(feic.id.max()) + 1
        _agrupar_por_prefixo(p)
        _guardar_original(p, caminho, nome_arquivo)
        p.salvar("camadas", "feicoes")
        return dict(arquivo=nome_arquivo, camadas=list(fichas.nome_original), feicoes=int(len(feic)))


def _agrupar_por_prefixo(p: Projeto):
    """Arquivos de uma camada só com o mesmo prefixo (hidro_rios, hidro_bacias...) formam um grupo."""
    c = p.t["camadas"]
    soltos = c[c.grupo.fillna("") == ""]
    pref = soltos.arquivo.map(lambda a: re.split(r"[\s_\-]", _bonito(a).lower())[0])
    cont = pref.value_counts()
    for i, pr in pref.items():
        c.at[i, "grupo"] = GRUPOS_PREFIXO.get(pr, pr.capitalize()) if cont[pr] > 1 else ""


def remover_camada(p: Projeto, cid: str):
    with p.trava:
        p.t["camadas"] = p.t["camadas"][p.t["camadas"].id != cid]
        p.feicoes = p.feicoes[p.feicoes.camada != cid]
        p.salvar("camadas", "feicoes")


# ---------------------------------------------------------------- lugares
def pessoas_por_lugar(p: Projeto) -> pd.Series:
    pl = p.t["pessoa_lugar"].dropna(subset=["lugar"])
    return pl.groupby("lugar").pessoa.nunique()


def buscar_lugares(p: Projeto, internet=True, raio_km=700, refazer=False) -> dict:
    """Sugere coordenadas para os lugares ainda não confirmados."""
    with p.trava:
        lg = p.t["lugares"]
        tab = L.tabela_feicoes(p.feicoes, p.t["camadas"])
        conf = {r.chave: (r.lat, r.lon) for r in lg[lg.estado == "confirmada"].itertuples()}
        centro = L.centro(list(lg.nome), conf, tab)
        p.meta["centro_regiao"] = centro
        n_sug = 0
        for i, r in lg.iterrows():
            if r.estado == "confirmada" and not refazer:
                continue
            cands = L.sugestoes(r.nome, tab, centro, raio_km, internet, conf)
            lg.at[i, "candidatos"] = json.dumps(cands, ensure_ascii=False)
            melhor = next((c for c in cands if not centro or c["dist"] <= raio_km), None)
            if melhor:
                lg.at[i, "lat"], lg.at[i, "lon"] = melhor["lat"], melhor["lon"]
                lg.at[i, "fonte"], lg.at[i, "estado"] = melhor["fonte"], "sugerida"
                lg.at[i, "feicao"] = melhor["feicao"] if melhor["feicao"] is not None else pd.NA
                n_sug += 1
            elif r.estado != "confirmada":
                lg.at[i, "lat"] = lg.at[i, "lon"] = None
                lg.at[i, "fonte"], lg.at[i, "estado"], lg.at[i, "feicao"] = "", "sem coordenada", pd.NA
        p.salvar("lugares")
        return dict(centro=centro, sugeridos=n_sug, total=int(len(lg)))


def definir_lugar(p: Projeto, lid: str, lat=None, lon=None, fonte="digitado", feicao=None, confirmar=True, nome=None):
    with p.trava:
        lg = p.t["lugares"]
        i = lg.index[lg.id == lid]
        if not len(i):
            raise KeyError(lid)
        i = i[0]
        if nome:
            lg.at[i, "nome"], lg.at[i, "chave"] = nome, chave(nome)
        if lat is not None and lon is not None:
            lg.at[i, "lat"], lg.at[i, "lon"], lg.at[i, "fonte"] = float(lat), float(lon), fonte
            lg.at[i, "feicao"] = int(feicao) if feicao not in (None, "") else pd.NA
        if confirmar is not None and pd.notna(lg.at[i, "lat"]):
            lg.at[i, "estado"] = "confirmada" if confirmar else "sugerida"
        p.salvar("lugares")


def confirmar_lugares(p: Projeto, so_arquivos=True) -> int:
    with p.trava:
        lg = p.t["lugares"]
        m = (lg.estado == "sugerida") & lg.lat.notna()
        if so_arquivos:
            m &= lg.fonte.fillna("").str.startswith(("seu arquivo (", "confirmado antes"))
        lg.loc[m, "estado"] = "confirmada"
        p.salvar("lugares")
        return int(m.sum())


def novo_lugar(p: Projeto, nome: str) -> str:
    with p.trava:
        lid = _garantir_lugar(p, nome)
        p.salvar("lugares")
        return lid


# ---------------------------------------------------------------- pessoa → lugar
def tabela_cores(p: Projeto) -> list[dict]:
    """Uma linha por cor da legenda de cada genealogia, com o lugar e o estado das pessoas ligadas a ela."""
    pl = p.t["pessoa_lugar"]
    cor = pl[pl.origem.fillna("").str.startswith("cor do ícone")]
    nomes = p.t["lugares"].set_index("id").nome.to_dict()
    out = []
    for r in p.t["legenda"].itertuples():
        sel = cor[(cor.via == r.assinatura) & cor.pessoa.str.startswith(r.genealogia + ":")]
        estados = sel.estado.value_counts().to_dict()
        out.append(dict(genealogia=r.genealogia, assinatura=r.assinatura, borda=r.borda, nome_legenda=r.nome,
                        eh_lugar=bool(r.eh_lugar), lugar=r.lugar, lugar_nome=nomes.get(r.lugar, ""),
                        pessoas=int(sel.pessoa.nunique()), confirmadas=int(estados.get("confirmada", 0))))
    return sorted(out, key=lambda x: -x["pessoas"])


def definir_cor(p: Projeto, genealogia: str, assinatura: str, lugar: str | None, confirmar=True):
    """Liga (ou religa) uma cor da legenda a um lugar e confirma os vínculos das pessoas dessa cor."""
    with p.trava:
        leg = p.t["legenda"]
        m = (leg.genealogia == genealogia) & (leg.assinatura == assinatura)
        leg.loc[m, "lugar"] = lugar
        leg.loc[m, "eh_lugar"] = lugar is not None
        pl = p.t["pessoa_lugar"]
        sel = pl.origem.fillna("").str.startswith("cor do ícone") & (pl.via == assinatura) & \
            pl.pessoa.str.startswith(genealogia + ":")
        if lugar is None:
            p.t["pessoa_lugar"] = pl[~sel]
        else:
            pl.loc[sel, "lugar"] = lugar
            pl.loc[sel, "estado"] = "confirmada" if confirmar else "sugerida"
            if not sel.any():                       # cor que antes não era lugar: criar os vínculos
                pes = p.t["pessoas"]
                alvo = pes[(pes.genealogia == genealogia) & (pes.assinatura == assinatura) & ~pes.eh_legenda]
                novos = pd.DataFrame(dict(pessoa=alvo.id, lugar=lugar, papel="referencia", origem="cor do ícone",
                                          via=assinatura, estado="confirmada" if confirmar else "sugerida"))
                p.t["pessoa_lugar"] = pd.concat([pl, novos], ignore_index=True)
        p.salvar("legenda", "pessoa_lugar")


def confirmar_todas_cores(p: Projeto) -> int:
    with p.trava:
        pl = p.t["pessoa_lugar"]
        m = pl.lugar.notna() & (pl.estado == "sugerida")
        pl.loc[m, "estado"] = "confirmada"
        p.salvar("pessoa_lugar")
        return int(m.sum())


def definir_pessoa_lugar(p: Projeto, pessoa: str, papel: str, lugar: str | None):
    """Vínculo manual de uma pessoa (substitui o vínculo daquele papel)."""
    with p.trava:
        pl = p.t["pessoa_lugar"]
        pl = pl[~((pl.pessoa == pessoa) & (pl.papel == papel))]
        if lugar:
            pl = pd.concat([pl, pd.DataFrame([dict(pessoa=pessoa, lugar=lugar, papel=papel, origem="manual",
                                                   via=None, estado="confirmada")])], ignore_index=True)
        p.t["pessoa_lugar"] = pl
        p.salvar("pessoa_lugar")


# ---------------------------------------------------------------- genealogia/família/pessoa → feição
def adicionar_associacao(p: Projeto, entidade_tipo, entidade, feicao, relacao="viveu em", periodo="", fonte=""):
    with p.trava:
        a = p.t["associacoes"]
        nid = int(pd.to_numeric(a.id, errors="coerce").max() + 1) if len(a) else 1
        p.t["associacoes"] = pd.concat([a, pd.DataFrame([dict(id=nid, entidade_tipo=entidade_tipo, entidade=entidade,
                                                              feicao=int(feicao), relacao=relacao, periodo=periodo,
                                                              fonte=fonte, estado="confirmada")])], ignore_index=True)
        p.salvar("associacoes")
        return nid


def remover_associacao(p: Projeto, aid):
    with p.trava:
        a = p.t["associacoes"]
        p.t["associacoes"] = a[pd.to_numeric(a.id, errors="coerce") != int(aid)]
        p.salvar("associacoes")
