import os
import shutil
import tempfile

import numpy as np
import pandas as pd
from fastapi import HTTPException, UploadFile

from ..projeto import armazenamento as A


def projeto(pid: str) -> A.Projeto:
    try:
        return A.abrir(pid)
    except KeyError:
        raise HTTPException(404, f"Projeto '{pid}' não encontrado.")


def salvar_upload(f: UploadFile) -> str:
    pasta = tempfile.mkdtemp(prefix="genomapa_")
    caminho = os.path.join(pasta, os.path.basename(f.filename or "arquivo"))
    with open(caminho, "wb") as out:
        shutil.copyfileobj(f.file, out)
    return caminho


def registros(df: pd.DataFrame) -> list[dict]:
    """DataFrame → lista de dicionários prontos para JSON (sem NaN/NA/numpy)."""
    out = []
    for r in df.to_dict("records"):
        out.append({k: limpar(v) for k, v in r.items()})
    return out


def limpar(v):
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, (list, tuple)):
        return [limpar(x) for x in v]
    if isinstance(v, dict):
        return {k: limpar(x) for k, x in v.items()}
    return v
