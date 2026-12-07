from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..geo.kml import CATEGORIAS
from ..projeto import armazenamento as A
from ..simbologia.paletas import GENEALOGIAS
from .comum import limpar, projeto

r = APIRouter(prefix="/api")


class NovoProjeto(BaseModel):
    nome: str
    autor: str = ""
    regiao: str = ""
    periodo: str = ""


class DadosProjeto(BaseModel):
    nome: str | None = None
    autor: str | None = None
    regiao: str | None = None
    periodo: str | None = None


@r.get("/config")
def config():
    from .. import VERSAO
    return dict(categorias=CATEGORIAS, paleta=GENEALOGIAS, pasta_projetos=A.PASTA_PROJETOS, versao=VERSAO)


@r.get("/projetos")
def listar():
    return A.listar()


@r.post("/projetos")
def criar(d: NovoProjeto):
    if not d.nome.strip():
        raise HTTPException(400, "Dê um nome ao projeto.")
    return A.criar(d.nome.strip(), d.autor, d.regiao, d.periodo).resumo()


@r.get("/projetos/{pid}")
def abrir(pid: str):
    p = projeto(pid)
    return limpar(dict(**p.resumo(), composicao=p.meta["composicao"], frame=p.meta.get("frame"),
                       centro_regiao=p.meta.get("centro_regiao")))


@r.patch("/projetos/{pid}")
def alterar(pid: str, d: DadosProjeto):
    p = projeto(pid)
    for k, v in d.model_dump(exclude_none=True).items():
        p.meta[k] = v
        if k in ("autor", "regiao", "periodo") and not p.meta["composicao"].get(k):
            p.meta["composicao"][k] = v
    p.salvar_meta()
    return p.resumo()


@r.delete("/projetos/{pid}")
def excluir(pid: str):
    projeto(pid)
    return dict(ok=True, lixeira=A.excluir(pid))


@r.post("/lixeira/{nome}/restaurar")
def restaurar(nome: str):
    try:
        return dict(id=A.restaurar(nome))
    except KeyError:
        raise HTTPException(404, "Esse projeto não está mais na lixeira.")
