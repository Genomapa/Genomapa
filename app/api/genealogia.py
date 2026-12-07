from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from ..associacao import servico as S
from ..genealogia.genopro import ArquivoInvalido
from .comum import projeto, registros, salvar_upload

r = APIRouter(prefix="/api/projetos/{pid}")


class DadosGenealogia(BaseModel):
    nome: str | None = None
    cor: str | None = None
    fonte: str | None = None


@r.post("/genealogias")
async def enviar(pid: str, arquivos: list[UploadFile] = File(...)):
    p = projeto(pid)
    out = []
    for f in arquivos:
        if not (f.filename or "").lower().endswith((".xml", ".gno")):
            out.append(dict(arquivo=f.filename, erro="Envie o .xml exportado do GenoPro ou o .gno."))
            continue
        try:
            out.append(dict(arquivo=f.filename, **S.importar_genealogia(p, salvar_upload(f), f.filename)))
        except ArquivoInvalido as e:
            out.append(dict(arquivo=f.filename, erro=str(e)))
    return out


@r.patch("/genealogias/{gid}")
def alterar(pid: str, gid: str, d: DadosGenealogia):
    p = projeto(pid)
    g = next((g for g in p.meta["genealogias"] if g["id"] == gid), None)
    if not g:
        raise HTTPException(404, "Genealogia não encontrada.")
    g.update(d.model_dump(exclude_none=True))
    p.salvar_meta()
    return g


@r.delete("/genealogias/{gid}")
def remover(pid: str, gid: str):
    p = projeto(pid)
    with p.trava:
        S.remover_genealogia(p, gid)
        p.salvar("pessoas", "familias", "vinculos", "legenda", "pessoa_lugar", "associacoes")
    return dict(ok=True)


@r.get("/genealogia")
def resumo(pid: str):
    p = projeto(pid)
    pes = p.t["pessoas"][~p.t["pessoas"].eh_legenda]
    pl = p.t["pessoa_lugar"]
    out = []
    for g in p.meta["genealogias"]:
        pg = pes[pes.genealogia == g["id"]]
        ids_com = set(pl[pl.pessoa.isin(pg.id) & pl.lugar.notna()].pessoa)
        por_ger = pg.geracao.value_counts().sort_index()
        com_ger = pg[pg.id.isin(ids_com)].geracao.value_counts()
        out.append(dict(**g, pessoas=int(len(pg)),
                        familias=int((p.t["familias"].genealogia == g["id"]).sum()),
                        geracoes={int(k): int(v) for k, v in por_ger.items() if k == k},
                        geracoes_com_lugar={int(k): int(v) for k, v in com_ger.items() if k == k},
                        com_lugar=len(ids_com)))
    return out


@r.get("/pessoas")
def pessoas(pid: str, q: str = "", genealogia: str = "", limite: int = 300):
    p = projeto(pid)
    pes = p.t["pessoas"][~p.t["pessoas"].eh_legenda]
    if genealogia:
        pes = pes[pes.genealogia == genealogia]
    if q:
        pes = pes[pes.nome.str.contains(q, case=False, regex=False)]
    pl = p.t["pessoa_lugar"]
    ref = pl[pl.papel == "referencia"].drop_duplicates("pessoa").set_index("pessoa")
    nomes = p.t["lugares"].set_index("id").nome
    pes = pes.head(limite).copy()
    pes["lugar"] = pes.id.map(ref.lugar)
    pes["lugar_nome"] = pes.lugar.map(nomes)
    pes["estado"] = pes.id.map(ref.estado)
    pes["origem"] = pes.id.map(ref.origem)
    return registros(pes[["id", "genealogia", "nome", "genero", "geracao", "nascimento", "lugar_nascimento",
                          "assinatura", "lugar", "lugar_nome", "estado", "origem"]])
