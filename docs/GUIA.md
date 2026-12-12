# Guia de uso do GenoMapa

Este guia é para quem conhece genealogia e trabalho de campo, não necessariamente mapas ou programação. Os exemplos usam a **genealogia fictícia** da pasta [`exemplo/`](../exemplo).

[Antes de começar: preparar a genealogia no GenoPro](#antes-de-começar-preparar-a-genealogia-no-genopro) · [1. Projeto](#1-projeto) · [2. Genealogia](#2-genealogia) · [3. Dados geográficos](#3-dados-geográficos) · [4. Classificação](#4-classificação) · [5. Associações](#5-associações) · [6. Simbologia](#6-simbologia) · [7. Mapa e frame](#7-mapa-e-frame) · [8. Composição](#8-composição) · [9. Exportação](#9-exportação) · [Atualizar o GenoMapa](#atualizar-o-genomapa) · [Perguntas frequentes](#perguntas-frequentes)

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

Para **apagar** um projeto, clique na lixeira ao lado do nome dele na lista. Ele não some de vez: vai para a lixeira do GenoMapa, e logo depois aparece um botão **Desfazer**. Mais tarde, ainda dá para recuperá-lo pela pasta `.lixeira`, dentro da pasta de projetos.

Os projetos ficam em `GenoMapa/projetos`, na sua pasta pessoal (no Windows, `C:\Users\<você>\GenoMapa\projetos`). Para fazer backup, copie essa pasta.

## 2. Genealogia

Envie um ou mais arquivos do GenoPro. Cada arquivo vira **uma genealogia**, com uma cor própria no mapa final.

O programa mostra o que encontrou: o número de pessoas, de famílias, de gerações, de cores na legenda e de pessoas com lugar identificado.

O gráfico **Pessoas por geração** mostra, em cada geração, quantas pessoas já têm lugar no mapa (parte colorida) e quantas ainda estão sem lugar. Ele ajuda a ver onde a genealogia ainda precisa de atenção na etapa 5.

![Etapa Genealogia](img/tela_genealogia.png)

## 3. Dados geográficos

Aqui entram os seus **arquivos de mapa**: KMZ ou KML (do Google Earth), shapefile compactado em `.zip`, GeoJSON ou GeoPackage. Pontos, linhas e áreas são reconhecidos, e as cores e símbolos que você usou no Google Earth são mantidos.

Essas camadas têm dois usos:

- **aparecer no mapa**, como terras indígenas, rios, sítios ou locais históricos;
- **ajudar a localizar os lugares** da genealogia. Se um ponto do seu KMZ tem o mesmo nome de um lugar da legenda, ele vira a primeira sugestão de posição.

Esta etapa é opcional. Sem arquivos, o programa procura os lugares nas bases públicas.

### Camadas de referência

Abra **Camadas de referência** para trazer, com um clique, dados oficiais e gratuitos:

- **Terras Indígenas** (FUNAI);
- **Unidades de Conservação** (MMA);
- **hidrelétricas e reservatórios** (ANEEL);
- **processos minerários** (ANM).

O GenoMapa baixa **só a região do seu mapa**, para não pesar, e guarda uma cópia no computador. Antes de baixar, ele mostra quanto há na região. Clique em **Adicionar ao projeto**; depois, **Atualizar** baixa a versão mais nova. Essas camadas funcionam como as suas: dá para mudar a cor, colorir por fase ou tipo, e a fonte entra sozinha nos créditos do mapa.

> Os botões só funcionam quando o projeto já tem uma região: lugares com coordenadas, uma camada sua ou o retângulo de enquadramento (etapa 7).

## 4. Classificação

Para cada camada, você define:

- o **nome na legenda**;
- a **categoria** (por exemplo, terra, local histórico, rio, deslocamento);
- a **fonte**, que entra sozinha na lista de fontes do mapa.

Você também pode preencher atributos de cada elemento, como nome, tipo, período, família relacionada e observações.

## 5. Associações

É a etapa mais importante, porque é onde você **confere**. A regra do GenoMapa é: **nada entra no mapa por suposição.** Tudo começa como <span>sugerida</span> e só vai para o mapa depois de **confirmado** por você.

![Etapa Associações](img/tela_associacoes.png)

No alto, dois cartões mostram quanto já foi conferido (por exemplo, "6 de 6 lugares confirmados"). São quatro abas:

- **Lugares:** onde fica cada lugar. Clique em **Procurar coordenadas**. As sugestões vêm, nesta ordem, dos seus arquivos, das terras indígenas da FUNAI, dos municípios do IBGE e do OpenStreetMap. Lugares com o mesmo nome muito longe dos demais (mais de 700 km) são descartados, para evitar confusão entre homônimos. Para corrigir, escolha outra sugestão, digite `latitude, longitude` (por exemplo `-27.761, -53.011`; dá para copiar do Google Maps clicando com o botão direito no local) ou clique em **Marcar no mapa** e depois no ponto onde fica o lugar: a coordenada é preenchida sozinha. Confira e clique em **Confirmar**. Para desistir da marcação, aperte **Esc**.
- **Cores:** qual lugar cada cor do GenoPro indica. Confira se a leitura automática está certa.
- **Pessoas:** exceções, pessoa por pessoa, por exemplo alguém pintado com a cor errada.
- **Terras e áreas:** liga uma genealogia ou família a uma área, linha ou ponto das suas camadas, como uma terra indígena ou um local histórico. Use **Escolher no mapa** para clicar direto na feição.

Toda confirmação mostra um aviso com o botão **Desfazer**. Se confirmou algo por engano, é só clicar nele.

## 6. Simbologia

Aqui você escolhe a aparência do mapa:

- a **cor de cada genealogia**;
- as **cores das camadas** (KMZ, KML, shapefile e as camadas de referência);
- **o que aparece no mapa**: pontos, fluxos entre gerações, concentração (mapa de calor), nomes dos lugares, limites municipais e o **logo do GenoMapa** acima do título (ligado por padrão nos projetos novos; desmarque se não quiser).

Para cada camada, em **Colorir**, você escolhe:

- **Uma cor só, para a camada inteira**; ou
- **um campo do arquivo**, por exemplo "situação" ou "fase". Cada valor ganha uma cor (dá para trocar cada uma), e a legenda do mapa final mostra todos eles.

Clique em **Aplicar cores**. **Voltar às cores do arquivo** desfaz a troca e usa as cores que vieram do Google Earth ou do arquivo.

Logo abaixo dos fluxos, escolha a **espessura das linhas de fluxo**: **Fina**, **Normal** ou **Grossa**. Em mapas com muitos fluxos, a fina deixa o mapa mais limpo. A escolha vale para o mapa da tela, o mapa final e a legenda.

**Fluxos por década.** Se as pessoas têm data de nascimento no GenoPro, aparecem mais duas opções abaixo dos fluxos. O ano de cada fluxo é o do nascimento do filho:

- **Colorir os fluxos pela década de nascimento do filho:** cada década ganha uma cor, da mais antiga (azul-escuro) à mais recente (laranja), e a legenda do mapa final mostra as décadas. Fluxos de pessoas sem data ficam em cinza, como "sem data".
- **Fluxos a partir de … até …:** mostra só os fluxos desse período. Para fazer um mapa por período, escolha o período, exporte e repita com o próximo. Cada década mantém a mesma cor em todos os mapas, e o período aparece no título da legenda. Ao escolher um período, os fluxos sem data ficam de fora.

Logo abaixo, o GenoMapa diz quantas das pessoas que mudaram de lugar têm data de nascimento.

Se ligar a **concentração de pessoas** (mapa de calor), escolha logo abaixo como a legenda aparece no mapa final: **Menos pessoas → mais pessoas**, mais fácil de ler, ou **Números**, com a quantidade de pessoas.

Os **limites municipais** vêm desligados nos projetos novos, para o mapa ficar mais limpo. Marque a opção se quiser vê-los.

## 7. Mapa e frame

Este é o mapa interativo. Dá para aproximar, afastar, girar para o modo **globo**, ligar e desligar camadas e clicar num elemento para ver seus dados.

Desenhe o **retângulo de enquadramento** (o frame): ele define a área que vai aparecer no mapa final. O **fundo do mapa** escolhido aqui também vale para o mapa final:

- **Simples:** países, estados e municípios, com o oceano em azul;
- **Águas e relevo (sem rótulos):** rios, mar e relevo suave, sem nomes de cidades ou ruas por cima dos seus dados;
- **OpenStreetMap (com rótulos)**, **Cinza claro**, **Topográfico** e **Satélite**.

## 8. Composição

Aqui você preenche os textos da folha: título, subtítulo, região, período, autoria, colaboração, outras fontes e observações. Também escolhe:

- o **tamanho da folha**: **A4 paisagem** (padrão) ou **A3 paisagem**, que dá mais espaço para mapas com muitas camadas. As duas têm a mesma proporção, então o enquadramento continua valendo;
- se o **mapa de localização** (Brasil) entra no painel. Desmarque para sobrar mais espaço para a legenda.

Depois, clique em **Salvar e ver prévia**. A prévia mostra **exatamente** o que será exportado.

![Etapa Composição](img/tela_composicao.png)

A folha já vem com:

- **título e subtítulo** centralizados no alto do painel, com o logo do GenoMapa (opção da Simbologia, ligada por padrão);
- **legenda** dividida em grupos (genealogias, fluxos, camadas e limites), com linhas separando cada grupo. Com muitas camadas, ela passa para duas colunas e diminui a letra para caber; se mesmo assim não couber, tira o mapa de localização e, por último, deixa de fora as últimas camadas, sempre com um aviso. Ela nunca fica por cima dos créditos;
- **norte** com a seta do GenoMapa, no canto superior esquerdo;
- **escala gráfica** no canto inferior esquerdo, com um trecho dividido à esquerda do zero para medir distâncias pequenas (por exemplo 25 · 0 · 25 km), e a escala numérica em cima;
- **mapa de localização**;
- **limites**: o internacional em traço e ponto, e o contorno do Brasil, dos estados e dos municípios do IBGE, que casam entre si;
- **créditos** com o sistema de coordenadas separado por uma linha e a lista de fontes, montada a partir das camadas e genealogias usadas, alinhados ao quadro do mapa.

No rodapé aparece quantas pessoas da genealogia estão no mapa.

### Sistema de coordenadas

Em **Sistema de coordenadas** há três opções:

- **Automático (recomendado):** mapas locais, de até 150 km, que cabem num só fuso saem em **SIRGAS 2000 / UTM** (grade em metros). Os demais saem em **SIRGAS 2000**, em graus. Depois da prévia, aparece embaixo qual foi usado e por quê.
- **SIRGAS 2000 — coordenadas geográficas (graus):** o padrão para mapas regionais.
- **SIRGAS 2000 / UTM (metros):** para mapas de uma aldeia, terra ou município. O fuso é escolhido sozinho.

O sistema usado sai escrito nos créditos do mapa.

## 9. Exportação

Você pode baixar o mapa em:

- **PNG** (imagem em 300 dpi, para Word e apresentações);
- **PDF** (para impressão);
- **SVG** (para editar no Inkscape ou no Illustrator).

Também pode baixar os **dados**: um GeoPackage, que abre no QGIS, e tabelas CSV com pessoas, lugares e fluxos. Tudo vem num `.zip`, e uma cópia fica na pasta `saidas` do projeto.

---

## Atualizar o GenoMapa

O GenoMapa recebe melhorias de tempos em tempos. Atualizar é simples e **não apaga nenhum projeto**.

**Como saber que saiu versão nova.** Com internet, o próprio GenoMapa avisa no topo da tela: "Versão X disponível". Clique em **Ver novidades e baixar**. Se preferir deixar para depois, clique em **Agora não**: o aviso dessa versão some e só volta quando sair outra. Para receber um e-mail a cada versão, entre na página do GenoMapa no GitHub e clique em **Watch → Custom → Releases** (precisa de uma conta gratuita no GitHub).

**No Windows:**

1. Feche o GenoMapa: feche a janela preta.
2. Na página de [Downloads](../../../releases/latest), baixe o arquivo `GenoMapa-...-windows.zip` da versão nova.
3. Clique com o botão direito no arquivo e escolha **Extrair tudo**.
4. Abra a pasta nova e dê dois cliques em **`GenoMapa.exe`**. Se o Windows mostrar "O Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo**.
5. Quando tudo estiver funcionando, pode apagar a pasta da versão antiga.

**No Mac e no Linux:** feche o GenoMapa, baixe o `GenoMapa-...-codigo.zip` da versão nova, descompacte e rode `./abrir_mac_linux.sh` na pasta nova. Da primeira vez ele pode levar alguns minutos para instalar o que mudou.

**Seus projetos continuam onde estavam.** Eles ficam na pasta `GenoMapa/projetos`, na sua pasta pessoal, separados do programa. A versão nova abre os mesmos projetos. Antes de atualizar, se quiser ficar tranquilo, faça uma cópia dessa pasta.

**Para saber qual versão você usa,** veja o número ao lado do nome GenoMapa, no topo do programa. O que mudou em cada versão está no [CHANGELOG](../CHANGELOG.md).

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

**O mapa ficou com nomes de cidades demais por cima.**
Troque o fundo para **Simples** ou **Águas e relevo (sem rótulos)**, na etapa 7 ou na Composição.

**Apaguei um projeto sem querer.**
Clique em **Desfazer** no aviso que aparece logo depois. Se já passou, o projeto está na pasta `.lixeira`, dentro da pasta de projetos: mova a pasta dele de volta para `projetos`.

**Como posso apoiar o GenoMapa?**
O GenoMapa é gratuito. Se ele ajudou a sua pesquisa, clique em **Apoiar**, no topo do programa, para ver a chave PIX. Citar o GenoMapa nos seus trabalhos também ajuda muito.

**Achei um erro ou tenho uma ideia.**
Conte em [Ideias e dúvidas](../../../discussions) ou [Relatar um erro](../../../issues/new/choose). Lembre-se de **não** anexar genealogias reais.
