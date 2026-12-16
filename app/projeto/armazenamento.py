"""Projetos: uma pasta com projeto.gpkg (genealogia + feições + lugares), projeto.json (configuração)
e originais/ (arquivos enviados, sem alteração). É o único módulo que lê e grava arquivos de projeto."""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import shutil
import threading

import geopandas as gpd
import pandas as pd
import pyogrio
from shapely.geometry import Point

from ..texto import slug

CRS = "EPSG:4674"
PASTA_PROJETOS = os.environ.get("GENOMAPA_PROJETOS", os.path.join(os.path.expanduser("~"), "GenoMapa", "projetos"))

COLUNAS = {
    "pessoas": ["id", "genealogia", "id_genopro", "nome", "genero", "nascimento", "obito", "lugar_nascimento",
                "lugar_obito", "assinatura", "borda", "eh_legenda", "geracao"],
    "familias": ["id", "genealogia", "id_genopro", "relacao"],
    "vinculos": ["familia", "pessoa", "papel", "tipo"],
    "legenda": ["genealogia", "assinatura", "borda", "nome", "eh_lugar", "lugar"],
    "pessoa_lugar": ["pessoa", "lugar", "papel", "origem", "via", "estado"],
    "lugares": ["id", "nome", "chave", "lat", "lon", "fonte", "estado", "feicao", "candidatos", "nome_mapa"],
    "camadas": ["id", "arquivo", "grupo", "nome_original", "nome_legenda", "categoria", "fonte", "ordem", "visivel",
                "tipos", "n", "tipo_principal", "estilo"],
    "associacoes": ["id", "entidade_tipo", "entidade", "feicao", "relacao", "periodo", "fonte", "estado"],
}
FEICOES = ["id", "camada", "arquivo", "nome", "tipo", "atributos", "cor_ponto", "marcador", "escala", "cor_linha",
           "largura", "cor_area", "alfa_area", "sem_contorno", "f_tipo", "f_periodo", "f_proprietario",
           "f_genealogia", "f_fonte", "f_obs"]

COMPOSICAO_PADRAO = dict(
    titulo="", subtitulo="", periodo="", regiao="", autor="", ano=dt.date.today().year, colaboracao="",
    fontes_extra="", observacoes="", folha="A4 paisagem", fundo="simples", sistema="auto",
    mostrar=dict(pontos=True, fluxos=True, calor=False, calor_legenda="texto", nomes=True, municipios=False, so_confirmadas=False, logo=True,
                localizacao=True, fluxos_espessura="normal", fluxos_decadas=False, fluxos_de="", fluxos_ate=""),
)


def _agora():
    return dt.datetime.now().isoformat(timespec="seconds")


class Projeto:
    def __init__(self, pasta: str):
        self.pasta = pasta
        self.id = os.path.basename(pasta)
        self.trava = threading.RLock()
        self.meta = json.load(open(self.arq_json, encoding="utf-8"))
        self.meta.setdefault("composicao", copy.deepcopy(COMPOSICAO_PADRAO))
        for k, v in COMPOSICAO_PADRAO.items():
            self.meta["composicao"].setdefault(k, copy.deepcopy(v))
        for k, v in COMPOSICAO_PADRAO["mostrar"].items():
            self.meta["composicao"]["mostrar"].setdefault(k, v)
        self.t: dict[str, pd.DataFrame] = {}
        camadas = set(pyogrio.list_layers(self.arq_gpkg)[:, 0]) if os.path.exists(self.arq_gpkg) else set()
        for nome, cols in COLUNAS.items():
            if nome in camadas:
                df = pyogrio.read_dataframe(self.arq_gpkg, layer=nome, read_geometry=False)
                df = pd.DataFrame(df)
                for c in cols:
                    if c not in df:
                        df[c] = None
                self.t[nome] = df[cols]
            else:
                self.t[nome] = pd.DataFrame(columns=cols)
        if "feicoes" in camadas:
            self.feicoes = gpd.read_file(self.arq_gpkg, layer="feicoes")
        else:
            self.feicoes = gpd.GeoDataFrame(columns=FEICOES + ["geometry"], geometry="geometry", crs=CRS)
        self._tipos()

    # ---------- caminhos ----------
    @property
    def arq_json(self):
        return os.path.join(self.pasta, "projeto.json")

    @property
    def arq_gpkg(self):
        return os.path.join(self.pasta, "projeto.gpkg")

    @property
    def pasta_originais(self):
        return os.path.join(self.pasta, "originais")

    @property
    def pasta_saidas(self):
        p = os.path.join(self.pasta, "saidas")
        os.makedirs(p, exist_ok=True)
        return p

    # ---------- tipos (o GeoPackage devolve tudo como texto ou número) ----------
    def _tipos(self):
        t = self.t
        for c in ("eh_legenda",):
            t["pessoas"][c] = t["pessoas"][c].map(lambda v: str(v).lower() in ("true", "1")).astype(bool)
        t["pessoas"]["geracao"] = pd.to_numeric(t["pessoas"].geracao, errors="coerce").astype("Int64")
        t["legenda"]["eh_lugar"] = t["legenda"].eh_lugar.map(lambda v: str(v).lower() in ("true", "1")).astype(bool)
        for c in ("lat", "lon"):
            t["lugares"][c] = pd.to_numeric(t["lugares"][c], errors="coerce")
        t["lugares"]["feicao"] = pd.to_numeric(t["lugares"].feicao, errors="coerce").astype("Int64")
        t["camadas"]["visivel"] = t["camadas"].visivel.map(lambda v: str(v).lower() in ("true", "1")).astype(bool)
        for c in ("ordem", "n"):
            t["camadas"][c] = pd.to_numeric(t["camadas"][c], errors="coerce").fillna(0).astype(int)
        for df in t.values():
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].where(df[c].notna(), None)
        if len(self.feicoes):
            self.feicoes["id"] = self.feicoes.id.astype(int)
            for c in ("escala", "largura", "alfa_area"):
                self.feicoes[c] = pd.to_numeric(self.feicoes[c], errors="coerce").fillna(1.0)
            self.feicoes["sem_contorno"] = self.feicoes.sem_contorno.map(lambda v: str(v).lower() in ("true", "1"))
            for c in FEICOES:
                if c not in self.feicoes:
                    self.feicoes[c] = ""

    # ---------- gravação ----------
    def salvar_meta(self):
        self.meta["alterado"] = _agora()
        tmp = self.arq_json + ".tmp"
        json.dump(self.meta, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        os.replace(tmp, self.arq_json)

    def salvar(self, *nomes: str):
        """Grava as tabelas indicadas (ou todas) no GeoPackage."""
        with self.trava:
            nomes = nomes or tuple(COLUNAS) + ("feicoes",)
            for nome in nomes:
                if nome == "feicoes":
                    if len(self.feicoes):
                        self.feicoes[FEICOES + ["geometry"]].to_file(self.arq_gpkg, layer="feicoes", driver="GPKG",
                                                                     engine="pyogrio", geometry_type="Unknown")
                    continue
                df = self.t[nome].copy()
                if nome == "lugares":
                    geo = [Point(lo, la) if pd.notna(la) and pd.notna(lo) else None for la, lo in zip(df.lat, df.lon)]
                    g = gpd.GeoDataFrame(df, geometry=geo, crs=CRS)
                    g["feicao"] = pd.to_numeric(g.feicao.astype(object).where(g.feicao.notna(), None), errors="coerce")
                    g["lat"], g["lon"] = pd.to_numeric(g.lat, errors="coerce"), pd.to_numeric(g.lon, errors="coerce")
                    g.to_file(self.arq_gpkg, layer="lugares", driver="GPKG", engine="pyogrio", geometry_type="Point")
                    continue
                for c in df.columns:
                    if str(df[c].dtype) in ("Int64",):
                        df[c] = df[c].astype("float")
                if not len(df):
                    df = pd.DataFrame({c: pd.Series(dtype="str") for c in df.columns})
                pyogrio.write_dataframe(df, self.arq_gpkg, layer=nome, driver="GPKG")
            self.salvar_meta()

    def resumo(self) -> dict:
        m = self.meta
        p = self.t["pessoas"]
        return dict(id=self.id, nome=m.get("nome"), autor=m.get("autor", ""), regiao=m.get("regiao", ""),
                    periodo=m.get("periodo", ""), criado=m.get("criado"), alterado=m.get("alterado"),
                    genealogias=m.get("genealogias", []), pessoas=int((~p.eh_legenda).sum()) if len(p) else 0,
                    camadas=int(len(self.t["camadas"])), lugares=int(len(self.t["lugares"])))


# ---------- gerenciamento ----------
_abertos: dict[str, Projeto] = {}
_trava = threading.Lock()


def listar() -> list[dict]:
    os.makedirs(PASTA_PROJETOS, exist_ok=True)
    out = []
    for d in sorted(os.listdir(PASTA_PROJETOS)):
        arq = os.path.join(PASTA_PROJETOS, d, "projeto.json")
        if os.path.exists(arq):
            m = json.load(open(arq, encoding="utf-8"))
            out.append(dict(id=d, nome=m.get("nome", d), alterado=m.get("alterado", ""), autor=m.get("autor", "")))
    return sorted(out, key=lambda x: x["alterado"] or "", reverse=True)


def criar(nome: str, autor="", regiao="", periodo="") -> Projeto:
    os.makedirs(PASTA_PROJETOS, exist_ok=True)
    base = pid = slug(nome)
    k = 2
    while os.path.exists(os.path.join(PASTA_PROJETOS, pid)):
        pid, k = f"{base}-{k}", k + 1
    pasta = os.path.join(PASTA_PROJETOS, pid)
    os.makedirs(os.path.join(pasta, "originais"))
    comp = copy.deepcopy(COMPOSICAO_PADRAO)
    comp.update(autor=autor, regiao=regiao, periodo=periodo)
    meta = dict(nome=nome, autor=autor, regiao=regiao, periodo=periodo, criado=_agora(), alterado=_agora(),
                versao="0.1", genealogias=[], composicao=comp, frame=None, proximo_feicao=1)
    json.dump(meta, open(os.path.join(pasta, "projeto.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return abrir(pid)


def abrir(pid: str) -> Projeto:
    with _trava:
        if pid in _abertos and not os.path.exists(_abertos[pid].arq_json):
            del _abertos[pid]                               # pasta apagada por fora
        if pid not in _abertos:
            pasta = os.path.join(PASTA_PROJETOS, pid)
            if not os.path.exists(os.path.join(pasta, "projeto.json")):
                raise KeyError(pid)
            _abertos[pid] = Projeto(pasta)
        return _abertos[pid]


LIXEIRA = ".lixeira"   # projetos apagados ficam aqui e podem ser recuperados


def excluir(pid: str) -> str:
    """Move o projeto para a lixeira (dentro da pasta de projetos) e devolve o nome que ele recebeu lá."""
    with _trava:
        _abertos.pop(pid, None)
        destino = os.path.join(PASTA_PROJETOS, LIXEIRA)
        os.makedirs(destino, exist_ok=True)
        nome = f"{pid}--{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}"
        shutil.move(os.path.join(PASTA_PROJETOS, pid), os.path.join(destino, nome))
        return nome


def restaurar(nome: str) -> str:
    """Traz de volta um projeto da lixeira. Se já existir outro com o mesmo id, usa um id novo."""
    with _trava:
        origem = os.path.join(PASTA_PROJETOS, LIXEIRA, os.path.basename(nome))
        if not os.path.exists(os.path.join(origem, "projeto.json")):
            raise KeyError(nome)
        pid = base = os.path.basename(nome).split("--")[0]
        n = 2
        while os.path.exists(os.path.join(PASTA_PROJETOS, pid)):
            pid, n = f"{base}-{n}", n + 1
        shutil.move(origem, os.path.join(PASTA_PROJETOS, pid))
        return pid
