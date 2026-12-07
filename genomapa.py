"""Ponto de entrada do programa instalado (GenoMapa.exe). Para rodar pelo código, use: python -m app.main"""
import multiprocessing

from app.main import principal

if __name__ == "__main__":
    multiprocessing.freeze_support()
    principal()
