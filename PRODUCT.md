# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Pesquisadores acadêmicos (antropólogos, historiadores) e equipes técnicas de órgãos públicos e ONGs que fazem relatórios, laudos, estudos territoriais e artigos. Já registram genealogias no GenoPro e precisam transformá-las em mapas, quase sempre sem formação em SIG (sistemas de informação geográfica).

## Product Purpose

O GenoMapa lê as árvores do GenoPro, descobre onde cada pessoa vivia e desenha mapas prontos para relatório e artigo: deslocamentos entre gerações (fluxos do lugar dos pais ao dos filhos) e concentração de parentes no território (mapa de calor). Sucesso é a pessoa sair com uma folha de mapa publicável, conferida por ela, sem precisar de um programa de SIG.

## Positioning

Lê a convenção que os pesquisadores já usam no GenoPro (o lugar de cada pessoa marcado pela cor do ícone, explicado na legenda) e a converte em geografia, cruzando com os arquivos da própria pessoa (KMZ/KML, shapefile, GeoJSON, GeoPackage), as bases da FUNAI e do IBGE e o OpenStreetMap.

## Operating Context

Programa local: um servidor FastAPI no computador da pessoa abre a interface no navegador (no Windows, por um `GenoMapa.exe`). O trabalho segue um assistente de 9 etapas: Projeto, Genealogia, Dados geográficos, Classificação, Associações, Simbologia, Mapa e frame, Composição, Exportação. Painel à esquerda, mapa MapLibre à direita. Exporta PNG (300 dpi), PDF, SVG e os dados em GeoPackage + CSV.

## Capabilities and Constraints

- Interface em HTML, CSS e JavaScript puros (`web/`), sem etapa de compilação; backend em Python/FastAPI (`app/`).
- Cada projeto é um único arquivo GeoPackage na pasta de projetos da pessoa.
- Os mapas de fundo e a busca de coordenadas usam internet; o resto roda localmente.

## Brand Commitments

- Nome: GenoMapa ("Mapa" em destaque na cor principal). Logo: pino de mapa com um diagrama de parentesco (`web/logo.svg`, `web/favicon.svg`).
- Paleta já estabelecida: verde-azulado (`#0f6e66`) como cor principal e terracota (`#ef8a4c`) como acento.
- Toda a interface em português do Brasil, em linguagem simples, para quem não é técnico.

## Evidence on Hand

- Genealogia fictícia de exemplo em `exemplo/` (27 pessoas, 7 famílias, 4 gerações, 6 lugares inventados) e o mapa gerado com ela em `docs/img/`.
- Guia de uso (`docs/GUIA.md`) e metodologia para citação (`docs/METODOLOGIA.md`).
- Não há depoimentos, números de uso nem clientes; não inventar.

## Product Principles

1. Nada entra no mapa sem a conferência da pessoa: localizações vindas de arquivos ou da internet são sugestões até serem confirmadas.
2. Os dados ficam no computador da pessoa, em arquivos dela.
3. O resultado é uma folha de mapa pronta para publicar, com título, legenda, escala, norte, localização e fontes.
4. Português simples: cada etapa explica o que fazer, sem jargão de SIG.
