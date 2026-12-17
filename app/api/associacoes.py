import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..associacao import servico as S
from .comum import limpar, projeto, registros

r = APIRouter(prefix="/api/projetos/{pid}")


class Busca(BaseModel):
    internet: bool = True
    raio_km: float = 700
    refazer: bool = False


class DadosLugar(BaseModel):
    lat: float | None = None
    lon: float | None = None
    fonte: str = "digitado"
    feicao: int | None = None
    confirmar: bool | None = True
    nome: str | None = None
    nome_mapa: str | None = None     # nome curto que aparece no mapa ("" = usar o nome original)


class NovoLugar(BaseModel):
    nome: str


class Cor(BaseModel):
    genealogia: str
    assinatura: str
    lugar: str | None = None
    confirmar: bool = True


class PessoaLugar(BaseModel):
    papel: str = "referencia"
    lugar: str | None = None


class Associacao(BaseModel):
    entidade_tipo: str          # genealogia | familia | pessoa | lugar
    entidade: str
    feicao: int
    relacao: str = "viveu em"
    periodo: str = ""
    fonte: str = ""


@r.get("/lugares")
def lugares(pid: str):
    p = projeto(pid)
    lg = p.t["lugares"].copy()
    n = S.pessoas_por_lugar(p)
    lg["pessoas"] = lg.id.map(n).fillna(0).astype(int)
    out = registros(lg.sort_values(["pessoas", "nome"], ascending=[False, True]).drop(columns=["chave"]))
    for o in out:
        # "" = a busca de coordenadas ainda não rodou para este lugar; "[]" = rodou e não achou nada
        o["buscado"] = bool(o["candidatos"])
        o["candidatos"] = json.loads(o["candidatos"] or "[]")
    return out


@r.post("/lugares/buscar")
def buscar(pid: str, b: Busca):
    return limpar(S.buscar_lugares(projeto(pid), b.internet, b.raio_km, b.refazer))


@r.post("/lugares")
def novo(pid: str, d: NovoLugar):
    return dict(id=S.novo_lugar(projeto(pid), d.nome.strip()))


@r.patch("/lugares/{lid}")
def alterar_lugar(pid: str, lid: str, d: DadosLugar):
    if d.lat is not None and not -90 <= d.lat <= 90:
        raise HTTPException(400, "A latitude precisa ficar entre -90 e 90.")
    if d.lon is not None and not -180 <= d.lon <= 180:
        raise HTTPException(400, "A longitude precisa ficar entre -180 e 180.")
    try:
        S.definir_lugar(projeto(pid), lid, d.lat, d.lon, d.fonte, d.feicao, d.confirmar, d.nome, d.nome_mapa)
    except KeyError:
        raise HTTPException(404, "Lugar não encontrado.")
    return dict(ok=True)


@r.post("/lugares/confirmar")
def confirmar_lugares(pid: str, so_arquivos: bool = True):
    return dict(confirmados=S.confirmar_lugares(projeto(pid), so_arquivos))


@r.get("/cores")
def cores(pid: str):
    return limpar(S.tabela_cores(projeto(pid)))


@r.put("/cores")
def definir_cor(pid: str, c: Cor):
    S.definir_cor(projeto(pid), c.genealogia, c.assinatura, c.lugar, c.confirmar)
    return dict(ok=True)


@r.post("/cores/confirmar")
def confirmar_cores(pid: str):
    return dict(confirmados=S.confirmar_todas_cores(projeto(pid)))


@r.put("/pessoas/{pessoa}/lugar")
def pessoa_lugar(pid: str, pessoa: str, d: PessoaLugar):
    S.definir_pessoa_lugar(projeto(pid), pessoa, d.papel, d.lugar)
    return dict(ok=True)


@r.delete("/pessoas/{pessoa}/lugar")
def pessoa_pela_cor(pid: str, pessoa: str):
    return dict(lugar=S.pessoa_pela_cor(projeto(pid), pessoa))


@r.get("/familias")
def familias(pid: str):
    return S.nomes_familias(projeto(pid))


@r.get("/associacoes")
def associacoes(pid: str):
    p = projeto(pid)
    a = p.t["associacoes"].copy()
    nomes = p.feicoes.set_index("id").nome.to_dict() if len(p.feicoes) else {}
    a["feicao_nome"] = a.feicao.map(lambda f: nomes.get(int(f)) if f == f and f is not None else None)
    ent = {("genealogia", g["id"]): g["nome"] for g in p.meta["genealogias"]}
    ent.update({("familia", f["id"]): f["nome"] for f in S.nomes_familias(p)})
    ent.update({("pessoa", r.id): r.nome for r in p.t["pessoas"].itertuples()})
    a["entidade_nome"] = [ent.get((t, e), e) for t, e in zip(a.entidade_tipo, a.entidade)]
    return registros(a)


@r.post("/associacoes")
def nova_associacao(pid: str, d: Associacao):
    return dict(id=S.adicionar_associacao(projeto(pid), **d.model_dump()))


@r.delete("/associacoes/{aid}")
def remover_associacao(pid: str, aid: int):
    S.remover_associacao(projeto(pid), aid)
    return dict(ok=True)
