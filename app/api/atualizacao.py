"""Aviso de versão nova: consulta a última versão publicada no GitHub.

Só envia ao GitHub o pedido "qual é a última versão?" — nenhum dado de projeto sai do computador.
Se não houver internet, ou o repositório ainda não estiver configurado, simplesmente não avisa nada.
"""
import re
import time

import requests
from fastapi import APIRouter

from .. import REPOSITORIO, VERSAO

r = APIRouter(prefix="/api", tags=["atualizacao"])
_cache = {"quando": 0.0, "resposta": None}
SEIS_HORAS = 6 * 3600


def _numeros(v: str):
    """'v0.10.2' -> (0, 10, 2). Partes não numéricas viram 0."""
    return tuple(int(x) if x.isdigit() else 0 for x in re.sub(r"^[vV]", "", v or "").split("-")[0].split("."))


def mais_nova(remota: str, local: str = VERSAO) -> bool:
    a, b = _numeros(remota), _numeros(local)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def configurado() -> bool:
    return bool(REPOSITORIO) and "SEU-USUARIO" not in REPOSITORIO and "/" in REPOSITORIO


def links() -> dict:
    if not configurado():
        return {}
    base = f"https://github.com/{REPOSITORIO}"
    return dict(pagina=base, downloads=f"{base}/releases", ideias=f"{base}/discussions", erros=f"{base}/issues/new/choose",
                guia=f"{base}#readme")


@r.get("/atualizacao")
def atualizacao(forcar: bool = False):
    base = dict(versao_atual=VERSAO, disponivel=False, links=links())
    if not configurado():
        return base
    if not forcar and _cache["resposta"] and time.time() - _cache["quando"] < SEIS_HORAS:
        return _cache["resposta"]
    try:
        resp = requests.get(f"https://api.github.com/repos/{REPOSITORIO}/releases/latest",
                            headers={"Accept": "application/vnd.github+json"}, timeout=4)
        resp.raise_for_status()
        d = resp.json()
        tag = d.get("tag_name", "")
        res = dict(base, disponivel=mais_nova(tag), versao_nova=tag.lstrip("vV"), url=d.get("html_url") or links()["downloads"],
                   notas=(d.get("body") or "")[:1500])
    except Exception:  # sem internet, limite do GitHub etc.: não atrapalha o uso
        res = base
    _cache.update(quando=time.time(), resposta=res)
    return res
