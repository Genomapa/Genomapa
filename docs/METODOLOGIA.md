# Metodologia do GenoMapa

Este texto descreve **o que o GenoMapa faz com os dados** e por quê. Serve para entender os mapas e para escrever a seção de metodologia de um trabalho que use o programa. Os trechos podem ser adaptados livremente, desde que o programa seja citado (veja [Como citar](#como-citar)).

## Ponto de partida

Em pesquisas com genealogias, especialmente com povos indígenas, o **lugar** de cada pessoa é uma informação central: onde nasceu, onde vive, a que território está ligada. No GenoPro, uma convenção comum é registrar esse lugar pela **cor do ícone** da pessoa, com uma legenda de cores montada dentro da própria árvore. É uma solução prática no campo, mas que fica presa ao diagrama e não vira mapa.

O GenoMapa transforma essa informação em dados geográficos. São três entradas:

1. **a genealogia**, exportada do GenoPro;
2. **camadas geográficas** do pesquisador (KMZ/KML), opcionais;
3. **a conferência do pesquisador**, que valida cada associação entre pessoa e lugar.

## 1. Interpretação da genealogia

O programa lê o arquivo do GenoPro e reconstrói:

- **pessoas**, com nome, sexo e cor do ícone. Se o ícone for dividido em partes coloridas, cada parte é lida separadamente;
- **famílias**, isto é, quem é pai ou mãe e quem é filho ou filha em cada união;
- **gerações**, calculadas a partir da posição de cada pessoa no diagrama;
- a **legenda de cores**: são os ícones soltos, sem vínculo de parentesco, cujo nome é o nome de um lugar.

Cada cor usada nas pessoas é comparada com as cores da legenda. Tons muito próximos (até 80 unidades de diferença na escala RGB) são considerados a mesma cor, para tolerar pequenas variações de pintura. A pessoa recebe o lugar da cor correspondente. Quando a ficha do GenoPro traz o lugar de nascimento, ele também é registrado.

**A cor do GenoPro serve só para descobrir o lugar.** No mapa final, a cor representa a **genealogia**, e é o pesquisador quem escolhe.

## 2. Localização e conferência

Cada lugar da legenda precisa de coordenadas. O programa sugere posições consultando fontes nesta ordem de prioridade:

1. lugares **já confirmados** pelo pesquisador;
2. **arquivos do próprio pesquisador**, quando um ponto de um KMZ/KML tem o mesmo nome do lugar;
3. **terras indígenas da FUNAI**;
4. **municípios do IBGE**;
5. **nomes semelhantes** nessas bases;
6. **OpenStreetMap** (Nominatim).

Para evitar confusão entre lugares com o mesmo nome em regiões diferentes, sugestões a mais de **700 km** do centro dos demais lugares são descartadas.

Toda sugestão começa como **sugerida** e só entra no mapa depois de **confirmada** pelo pesquisador. A mesma conferência vale para a leitura de cores e para os casos individuais. Por isso **o mapa nunca se apoia em associações automáticas que não foram revistas**. Essa é uma escolha metodológica: a ferramenta organiza e acelera, mas a interpretação continua com quem conhece o campo.

## 3. Classificação das camadas

As camadas do pesquisador (terras, aldeias, locais históricos, rios, empreendimentos etc.) recebem nome de legenda, categoria e fonte. Cada elemento pode receber atributos como período, família relacionada e observações. A simbologia original do Google Earth é preservada sempre que possível.

## 4. Representação

### Lugar principal

Quando uma pessoa tem mais de um lugar registrado, o programa usa um **lugar principal**, escolhido nesta ordem: o lugar de referência da legenda de cores, depois a residência, depois o nascimento e, por último, o óbito.

### Fluxos entre gerações

Um **fluxo** liga o lugar principal de **um dos pais** ao lugar principal do **filho ou da filha**, quando os dois lugares são conhecidos, confirmados e **diferentes**. Os fluxos são agregados por par origem → destino e por genealogia:

- a **espessura** da seta é proporcional ao número de filhos que fizeram aquele deslocamento;
- a **cor** é a da genealogia.

O programa também informa quantos filhos permaneceram no mesmo lugar dos pais, quantos mudaram e quantos ficaram de fora por falta de informação.

> Os fluxos mostram **diferença de lugar entre gerações**, não trajetórias de viagem. Uma seta de A para B quer dizer que os pais estão associados a A e o filho a B. Não diz quando nem como foi o deslocamento.

### Concentração

A **concentração** mostra onde as pessoas estão mais agrupadas no território. Cada lugar contribui com o número de pessoas associadas a ele, espalhado ao redor do ponto por uma curva gaussiana. É uma estimativa de densidade por núcleo, o chamado *kernel density estimation*.

- A largura da curva se ajusta à escala do mapa: 1/28 da largura da área mostrada, com mínimo de 3 km.
- Valores abaixo de 4% do máximo ficam transparentes, para não manchar o mapa inteiro.

> A superfície de concentração é uma **visualização**, não uma medida de área ocupada. Ela depende da escala escolhida e do número de pessoas registradas em cada lugar.

## 5. Composição e exportação

O mapa final é montado numa folha A4 paisagem, com:

- título, legenda, escala gráfica e numérica, indicação do norte e mapa de localização;
- grade de coordenadas, sistema de referência **SIRGAS 2000 (EPSG:4674)**, fontes, autoria e número de pessoas representadas.

Os **limites estaduais e municipais** vêm do IBGE. Os **países** vêm da Natural Earth. O **mapa de fundo** é opcional e pode ser OpenStreetMap ou Esri.

A exportação gera PNG (300 dpi), PDF e SVG, além dos dados em **GeoPackage** e **CSV**. Assim o mapa pode ser refeito ou aprofundado em um SIG como o QGIS.

## Privacidade

O programa roda localmente. As genealogias não são enviadas a servidores: nas consultas de coordenadas, só o **nome do lugar** é transmitido. Recomenda-se que figuras e exemplos publicados usem dados fictícios ou autorizados, como a genealogia de exemplo distribuída com o programa.

## Texto-modelo para a seção de metodologia

> Os mapas foram produzidos no GenoMapa (GODOY; GÓES, 2026), programa que converte genealogias elaboradas no GenoPro em dados geográficos. O lugar de cada pessoa, registrado na genealogia pela cor do ícone, foi associado a coordenadas a partir de [arquivos de campo / bases da FUNAI e do IBGE], e todas as associações foram conferidas manualmente antes da representação. Os fluxos ligam o lugar dos genitores ao lugar dos filhos, com espessura proporcional ao número de pessoas, e a concentração foi estimada por densidade de núcleo gaussiano. Os mapas utilizam o sistema de referência SIRGAS 2000, com limites do IBGE.

## Como citar

> GODOY, Rafael Dias Franco de; GÓES, Paulo Roberto Homem de. **GenoMapa**: mapas a partir de genealogias. Programa de computador. Registro INPI BR 51 2026 011156-0, 2026. Disponível em: <https://github.com/raffaelgodoy/Genomapa-2.0>.

Indique também a versão usada, que aparece no topo da tela do programa (por exemplo, v0.2.0).
