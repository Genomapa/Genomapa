@echo off
REM GenoMapa — na primeira vez instala o necessário (alguns minutos); depois só abre.
cd /d "%~dp0"
if not exist .venv (
  echo Preparando o GenoMapa pela primeira vez...
  python -m venv .venv || (echo Instale o Python 3.10 ou mais novo em python.org e marque "Add to PATH". & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
)
.venv\Scripts\python -m app.main
pause
