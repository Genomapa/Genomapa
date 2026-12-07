"""Sobe o GenoMapa com os serviços da internet substituídos por cópias locais (ambiente de teste sem rede)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import stubs
stubs.instalar(); stubs.instalar_bases(); stubs.instalar_fundo_falso()
import uvicorn
from app.main import app
uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8000, log_level="warning")
