"""Funções de texto usadas em vários módulos."""
import re
import unicodedata


def chave(s) -> str:
    """Texto sem acento, minúsculo, só letras e números — para comparar nomes."""
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "-", chave(s)).strip("-") or "sem-nome"


NAO_E_LUGAR = [r"sem identifica", r"entrevistad", r"desconhecid", r"nao identific", r"\blegenda\b", r"\bego\b"]


def nao_e_lugar(nome) -> bool:
    """Entradas da legenda que não são lugares ("sem identificação", "entrevistado"...)."""
    k = chave(nome)
    return any(re.search(p, k) for p in NAO_E_LUGAR)
