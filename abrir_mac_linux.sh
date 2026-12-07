#!/usr/bin/env bash
# GenoMapa — na primeira vez instala o necessário (alguns minutos); depois só abre.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Preparando o GenoMapa pela primeira vez..."
  python3 -m venv .venv || { echo "Instale o Python 3.10 ou mais novo."; exit 1; }
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
exec .venv/bin/python -m app.main "$@"
