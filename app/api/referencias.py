"""Camadas de referência (FUNAI, MMA, ANEEL, ANM): catálogo, estimativa de tamanho e inclusão no projeto."""
import time

from fastapi import APIRouter, HTTPException

from ..associacao import servico as S
from ..composicao.desenho import dados_do_mapa, extensao
from ..composicao.layout import proporcao_mapa
from ..geo import referencia as R
from .camadas import geojson_camada
from .comum import projeto

r = APIRouter(prefix="/api/projetos/{pid}/referencias")


def _area(p):
    """A área do mapa do projeto (enquadramento, ou lugares e camadas próprias), ou None se ainda não há nada."""
    d = dados_do_mapa(p)
    proprias = [g for f, g in d["camadas"] if len(g) and not str(f.get("arquivo") or "").startswith("referencia:")]
    if not p.meta.get("frame") and not len(d["lugares"]) and not proprias:
        return None
    return R.area_baixar(*extensao(p, d, proporcao_mapa(p.meta["composicao"].get("folha"))))


def _item(rid):
    if rid not in R.POR_ID:
        raise HTTPException(404, "Camada de referência desconhecida.")
    return R.POR_ID[rid]


def _erro(e, item):
    if isinstance(e, R.AreaGrande):
        return HTTPException(422, str(e))
    return HTTPException(503, f"Não consegui baixar {item['nome'].lower()} ({item['orgao']}). Confira se o computador "
                              "está ligado à internet e tente de novo. Se a internet estiver funcionando, o site do órgão "
                              "pode estar fora do ar por um tempo.")


def _sem_area():
    return HTTPException(409, "Ainda não sei qual região baixar. Coloque os lugares no mapa (etapa Lugares), envie uma "
                              "camada sua ou defina o enquadramento na etapa Composição.")


@r.get("")
def catalogo(pid: str):
    p = projeto(pid)
    try:
        area = _area(p)
        problema = None if area else _sem_area().detail
    except R.AreaGrande as e:
        area, problema = None, str(e)
    cam = p.t["camadas"].set_index("id")
    itens = []
    for c in R.CATALOGO:
        cid = f"ref-{c['id']}"
        no = dict(n=int(cam.at[cid, "n"]), fonte=cam.at[cid, "fonte"]) if cid in cam.index else None
        itens.append(dict(id=c["id"], nome=c["nome"], orgao=c["orgao"], descricao=c["descricao"], cor=c["cor"],
                          tipo=c["tipo"], no_projeto=no))
    return dict(area=area, problema=problema, itens=itens)


@r.get("/{rid}/estimativa")
def estimativa(pid: str, rid: str):
    item, p = _item(rid), projeto(pid)
    area = _area(p)
    if not area:
        raise _sem_area()
    try:
        return R.estimar(rid, area)
    except (R.SemInternet, R.AreaGrande) as e:
        raise _erro(e, item)


@r.post("/{rid}")
def adicionar(pid: str, rid: str):
    item, p = _item(rid), projeto(pid)
    t0 = time.time()
    try:
        area = _area(p)
        if not area:
            raise _sem_area()
        g, info = R.baixar(rid, area)
    except (R.SemInternet, R.AreaGrande) as e:
        raise _erro(e, item)
    ficha = S.importar_referencia(p, rid, g, info)
    kb = round(len(geojson_camada(p, ficha["id"]).encode()) / 1024)
    return dict(camada=ficha["id"], nome=ficha["nome_legenda"], n=ficha["n"], kb_mapa=kb, do_cache=info["do_cache"],
                segundos=round(time.time() - t0, 1))
