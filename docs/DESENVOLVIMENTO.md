# Para quem quer mexer no código

## Rodar pelo código

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip ...
.venv/bin/python -m app.main                   # abre http://localhost:8000
```

Testes: `pip install pytest httpx` e `python -m pytest -q tests`. A documentação da API fica em `http://localhost:8000/docs`.

## Estrutura

```
app/
  __init__.py      VERSAO e REPOSITORIO (usado no aviso de atualização)
  main.py          FastAPI: cria o app e serve a interface
  api/             rotas HTTP, uma por etapa (+ atualizacao.py)
  genealogia/      genopro.py (leitura do GenoPro), fluxos.py
  geo/             kml.py (camadas), lugares.py (busca de coordenadas), bases.py (IBGE, Natural Earth), fundo.py (mapa de fundo)
  associacao/      servico.py (importar, sugerir, confirmar, ligar)
  simbologia/      paletas.py
  composicao/      layout.py (folha, título, fontes), desenho.py (Matplotlib)
  exportacao/      exportar.py
  projeto/         armazenamento.py (GeoPackage + JSON) — único módulo que grava arquivos
web/               index.html, app.js, estilo.css, vendor/ (MapLibre GL JS)
exemplo/           genealogia e lugares fictícios
genomapa.py        entrada do executável; genomapa.spec é a receita do PyInstaller
```

## Lançar uma versão nova

1. Atualize `VERSAO` em `app/__init__.py` e `VERSAO_INTERFACE` em `web/app.js`.
2. Escreva o que mudou no topo do `CHANGELOG.md`, numa seção `## [x.y.z] - data`.
3. Faça o commit e crie a etiqueta (tag) `vx.y.z`. No site: **Releases → Draft a new release → Choose a tag → vx.y.z → Publish**.
4. O GitHub Actions (`.github/workflows/versao.yml`) testa, gera o `.exe` do Windows e o zip do código, e anexa os dois à Release com as notas do CHANGELOG. Leva uns 10 minutos.
5. Quem estiver usando uma versão antiga vê o aviso no topo do GenoMapa.

## Contribuir

Sugestões em Discussions, erros em Issues. Pull requests são bem-vindos. Nunca inclua genealogias reais em código, testes, prints ou issues: use a pasta `exemplo/`.
