"""Aviso de versão nova: comparação de versões e falha silenciosa sem internet."""
from app.api import atualizacao as A


def test_comparacao_de_versoes():
    assert A.mais_nova("v0.2.1", "0.2.0")
    assert A.mais_nova("0.10.0", "0.9.9")
    assert A.mais_nova("1.0", "0.9.9")
    assert not A.mais_nova("v0.2.0", "0.2.0")
    assert not A.mais_nova("0.1.9", "0.2.0")


def test_sem_repositorio_nao_avisa(monkeypatch):
    monkeypatch.setattr(A, "REPOSITORIO", "SEU-USUARIO/genomapa")
    assert A.atualizacao(forcar=True)["disponivel"] is False


def test_avisa_quando_ha_versao_nova(monkeypatch):
    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"tag_name": "v9.0.0", "html_url": "https://github.com/x/genomapa/releases/tag/v9.0.0", "body": "novidades"}
    monkeypatch.setattr(A, "REPOSITORIO", "x/genomapa")
    monkeypatch.setattr(A.requests, "get", lambda *a, **k: Resp())
    r = A.atualizacao(forcar=True)
    assert r["disponivel"] and r["versao_nova"] == "9.0.0" and r["links"]["ideias"].endswith("/discussions")


def test_sem_internet_nao_atrapalha(monkeypatch):
    def falha(*a, **k): raise OSError("sem rede")
    monkeypatch.setattr(A, "REPOSITORIO", "x/genomapa")
    monkeypatch.setattr(A.requests, "get", falha)
    assert A.atualizacao(forcar=True)["disponivel"] is False
