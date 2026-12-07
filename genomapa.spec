# Receita do PyInstaller: gera a pasta "GenoMapa" com o executável e tudo de que ele precisa.
# Uso: pyinstaller genomapa.spec   (o GitHub faz isso sozinho a cada versão nova)
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [("web", "web")], [], []
for pacote in ("pyogrio", "pyproj", "shapely", "geopandas", "uvicorn", "adjustText"):
    d, b, h = collect_all(pacote)
    datas += d; binaries += b; hiddenimports += h
hiddenimports += ["app.api.atualizacao", "multipart", "python_multipart", "truststore"]

a = Analysis(["genomapa.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             excludes=["tkinter", "pytest", "IPython", "notebook"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="GenoMapa", console=True, icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="GenoMapa")
