"""GenoMapa — produção cartográfica orientada a genealogia e território.

Para abrir:  python -m app.main   (ou: uvicorn app.main:app)  e acesse http://localhost:8000
"""
import os
import sys

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import VERSAO
from .api import associacoes, atualizacao, camadas, composicao, genealogia, projetos

# No programa instalado (.exe), os arquivos da interface ficam na pasta temporária do PyInstaller.
RAIZ = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(RAIZ, "web")

app = FastAPI(title="GenoMapa", version=VERSAO, description="Mapas a partir de genealogias do GenoPro e camadas KMZ/KML.")
for m in (projetos, genealogia, camadas, associacoes, composicao, atualizacao):
    app.include_router(m.r)
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.middleware("http")
async def sem_cache(request: Request, chamar):
    """O navegador sempre confere se a interface mudou (evita ficar com a versão antiga depois de atualizar)."""
    resposta = await chamar(request)
    if request.url.path == "/" or request.url.path.startswith("/web/"):
        resposta.headers["Cache-Control"] = "no-cache"
    return resposta


@app.get("/", include_in_schema=False)
def inicio():
    html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
    html = (html.replace("/web/app.js", f"/web/app.js?v={VERSAO}").replace("/web/estilo.css", f"/web/estilo.css?v={VERSAO}")
            .replace("{{VERSAO}}", VERSAO))
    return HTMLResponse(html)


def principal():
    import argparse
    import webbrowser

    import uvicorn
    ap = argparse.ArgumentParser(description="Abre o GenoMapa no navegador.")
    ap.add_argument("--porta", type=int, default=8000)
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    if not a.sem_navegador:
        import threading
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{a.porta}")).start()
    print(f"GenoMapa {VERSAO} aberto em http://localhost:{a.porta}  (Ctrl+C para fechar)")
    uvicorn.run(app, host="127.0.0.1", port=a.porta, log_level="warning")


if __name__ == "__main__":
    principal()
