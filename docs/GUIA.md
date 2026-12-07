# Guia de uso do GenoMapa

Este guia é para quem conhece genealogia e trabalho de campo, não necessariamente mapas ou programação. Os exemplos usam a **genealogia fictícia** da pasta [`exemplo/`](../exemplo).

[Antes de começar: preparar a genealogia no GenoPro](#antes-de-começar-preparar-a-genealogia-no-genopro) · [1. Projeto](#1-projeto) · [2. Genealogia](#2-genealogia) · [3. Dados geográficos](#3-dados-geográficos) · [4. Classificação](#4-classificação) · [5. Associações](#5-associações) · [6. Simbologia](#6-simbologia) · [7. Mapa e frame](#7-mapa-e-frame) · [8. Composição](#8-composição) · [9. Exportação](#9-exportação) · [Perguntas frequentes](#perguntas-frequentes)

---

## Antes de começar: preparar a genealogia no GenoPro

O GenoMapa descobre **onde cada pessoa está pela cor do ícone** no GenoPro. Para isso, a árvore precisa seguir três combinados:

1. **Cada lugar tem uma cor.** Pinte o ícone de cada pessoa com a cor do lugar onde ela vive (ou viveu, conforme a sua pesquisa).
2. **Faça uma legenda dentro da árvore.** Crie ícones **soltos**, sem família, sem pais nem filhos, um para cada lugar. Dê a cada um o **nome do lugar** e pinte com a cor correspondente. Por exemplo, um ícone solto chamado "Toldo Kavã", pintado de laranja, diz que todas as pessoas laranja estão em Toldo Kavã.
3. **Exporte em XML.** No GenoPro, use **Arquivo → Exportar → XML**. O GenoMapa também aceita o arquivo `.gno`.

Mais detalhes:

- Cores **parecidas** são tratadas como a mesma cor. Pequenas diferenças de tom ao pintar não atrapalham.
- Se o ícone estiver **dividido em partes de cores diferentes**, o GenoMapa registra todos os lugares daquela pessoa. Na etapa 5 você confere e corrige, se for preciso.
- Pessoas **sem cor** ficam como "sem lugar". Elas aparecem na contagem, mas não no mapa.
- Se você também preencheu o **lugar de nascimento** nas fichas do GenoPro, o programa aproveita essa informação.

> **Dica:** abra o arquivo `exemplo/Genealogia_Exemplo_Ficticia.xml` no GenoPro para ver como a legenda foi montada.

---

## 1. Projeto

Um **projeto** reúne as genealogias, as camadas e os mapas de uma pesquisa. Dê um nome, por exemplo "Genealogias do Toldo". Autor, região e período são opcionais e aparecem no mapa final.

Os projetos ficam em `GenoMapa/projetos`, na sua pasta pessoal (no Windows, `C:\Users\<você>\GenoMapa\projetos`). Para fazer backup, copie essa pasta.

## 2. Genealogia

Envie um ou mais arquivos do GenoPro. Cada arquivo vira **uma genealogia**, com uma cor própria no mapa final.

O programa mostra o que encontrou: o número de pessoas, de famílias, de gerações, de cores na legenda e de pessoas com lugar identificado.

![Etapa Genealogia](img/tela_genealogia.png)

## 3. Dados geográficos

Aqui entram os seus **arquivos de mapa**: KMZ ou KML (do Google Earth), shapefile compactado em `.zip`, GeoJSON ou GeoPackage. Pontos, linhas e áreas são reconhecidos, e as cores e símbolos que você usou no Google Earth são mantidos.

Essas camadas têm dois usos:

- **aparecer no mapa**, como terras indígenas, rios, sítios ou locais históricos;
- **ajudar a localizar os lugares** da genealogia. Se um ponto do seu KMZ tem o mesmo nome de um lugar da legenda, ele vira a primeira sugestão de posição.

Esta etapa é opcional. Sem arquivos, o programa procura os lugares nas bases públicas.

## 4. Classificação

Para cada camada, você define:

- o **nome na legenda**;
- a **categoria** (por exemplo, terra, local histórico, rio, deslocamento);
- a **fonte**, que entra sozinha na lista de fontes do mapa.

Você também pode preencher atributos de cada elemento, como nome, tipo, período, família relacionada e observações.

## 5. Associações

É a etapa mais importante, porque é onde você **confere**. A regra do GenoMapa é: **nada entra no mapa por suposição.** Tudo começa como <span>sugerida</span> e só vai para o mapa depois de **confirmado** por você.

![Etapa Associações](img/tela_associacoes.png)

São quatro abas:

- **Lugares:** onde fica cada lugar. Clique em **Procurar coordenadas**. As sugestões vêm, nesta ordem, dos seus arquivos, das terras indígenas da FUNAI, dos municípios do IBGE e do OpenStreetMap. Lugares com o mesmo nome muito longe dos demais (mais de 700 km) são descartados, para evitar confusão entre homônimos. Para corrigir, escolha outra sugestão ou digite `latitude, longitude`, por exemplo `-27.761, -53.011`. Dá para copiar as coordenadas do Google Maps clicando com o botão direito no local.
- **Cores → lugares:** qual cor da legenda corresponde a qual lugar. Confira se a leitura automática está certa.
- **Pessoas:** correções caso a caso, por exemplo uma pessoa pintada com a cor errada.
- **Genealogia → feição:** liga uma genealogia ou família a um elemento do mapa, como uma terra ou um local histórico.

## 6. Simbologia

Aqui você escolhe a aparência do mapa:

- a **cor de cada genealogia**;
- as **cores das camadas**;
- **o que aparece no mapa**: pontos, fluxos entre gerações, concentração (mapa de calor), nomes dos lugares e limites municipais.

## 7. Mapa e frame

Este é o mapa interativo. Dá para aproximar, afastar, girar para o modo **globo**, ligar e desligar camadas e clicar num elemento para ver seus dados.

Desenhe o **retângulo de enquadramento** (o frame): ele define a área que vai aparecer no mapa final. O **fundo do mapa** (contornos, OpenStreetMap, cinza, topográfico ou satélite) escolhido aqui também vale para o mapa final.

## 8. Composição

Aqui você preenche os textos da folha: título, subtítulo, região, período, autoria, colaboração, outras fontes e observações. Depois, clique em **Salvar e ver prévia**. A prévia mostra **exatamente** o que será exportado.

![Etapa Composição](img/tela_composicao.png)

A folha já vem com legenda, escala, norte, mapa de localização, sistema de coordenadas (SIRGAS 2000) e a lista de fontes, montada a partir das camadas e genealogias usadas. No rodapé aparece quantas pessoas da genealogia estão no mapa.

## 9. Exportação

Você pode baixar o mapa em:

- **PNG** (imagem em 300 dpi, para Word e apresentações);
- **PDF** (para impressão);
- **SVG** (para editar no Inkscape ou no Illustrator).

Também pode baixar os **dados**: um GeoPackage, que abre no QGIS, e tabelas CSV com pessoas, lugares e fluxos. Tudo vem num `.zip`, e uma cópia fica na pasta `saidas` do projeto.

---

## Perguntas frequentes

**Preciso de internet?**
Só para procurar lugares nas bases públicas e para carregar o mapa de fundo. O que é baixado fica guardado, então depois o programa funciona sem internet naquela região.

**Meus dados vão para algum lugar?**
Não. Para o serviço de busca só vai o **nome do lugar**, nunca nomes de pessoas.

**Um lugar não foi encontrado.**
Ele pode ser pequeno, antigo ou ter outro nome nas bases públicas. Digite as coordenadas na etapa 5, ou crie um ponto com esse nome no Google Earth, salve como KMZ e envie na etapa 3.

**O mapa mostra menos pessoas que a genealogia.**
O rodapé do mapa diz quantas foram representadas. Ficam de fora as pessoas sem cor, as de cor que não está na legenda e as de lugares ainda não confirmados. Confira a etapa 5.

**Como trabalho com mais de uma genealogia?**
Envie os vários arquivos na etapa 2. Cada um ganha uma cor, e os fluxos e a concentração podem ser vistos juntos ou separados.

**Achei um erro ou tenho uma ideia.**
Conte em [Ideias e dúvidas](../../../discussions) ou [Relatar um erro](../../../issues/new/choose). Lembre-se de **não** anexar genealogias reais.
