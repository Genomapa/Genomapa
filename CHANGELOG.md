# O que mudou em cada versão

## [0.4.4] - 2026-12-17

### Dados geográficos
- **Editar camada:** cada camada ganhou o botão "Editar", para mudar o nome na legenda e, nas camadas com pontos, o ícone (círculo, quadrado, triângulo, losango, estrela, cruz ou pentágono) e o tamanho (pequeno a muito grande). "Do arquivo" volta ao que veio do Google Earth. Vale para o mapa da tela e o mapa final.
- **Nome dos pontos no mapa (opcional):** na mesma caixa "Editar", a opção "Escrever o nome dos pontos no mapa" põe o nome de cada ponto da camada no mapa da tela e no mapa final, em itálico, afastado dos nomes dos lugares. Vem desligada.
- **Nome de cada valor na legenda:** na Simbologia, ao colorir uma camada por um campo (por exemplo, o Tipo), cada valor ganha um campo "Nome na legenda": "pari" pode aparecer como "Armadilha de pesca (pari)". Vazio, a legenda mostra o valor como está.
- Os ícones dos pontos na legenda do mapa final ficaram maiores, com contorno fino, para a cor de cada um aparecer.
- O mapa da tela agora desenha os pontos das camadas com o ícone e o tamanho de cada um, como no mapa final (antes eram todos bolinhas iguais).

### Primeiro uso mais claro
- **Associações:** a explicação da aba Lugares começa por "Procurar coordenadas". Antes da busca, cada lugar diz "Ainda não procurado" (e não mais "Nenhuma sugestão"). O campo de coordenada vazio mostra "latitude, longitude" em vez de um número de exemplo.
- **Associações:** o botão "Nome no mapa" foi para baixo de cada lugar, e o nome do lugar não quebra mais em duas linhas. O cartão das cores diz que elas já vêm sugeridas pela cor do GenoPro.
- **Classificação:** marcada como opcional; o botão diz "Pular para Associações" até você salvar algo. A tabela de feições mostra só Nome, Tipo e Período, e "Mostrar mais campos" abre o resto.
- **Mapa da tela:** aproxima sozinho da área dos lugares depois de enviar arquivos e de procurar coordenadas, se você ainda não mexeu no zoom.
- **Dados geográficos:** "6 pontos" e "21 áreas" no plural certo; botões "Aproximar" e "×" maiores e mais afastados; "Lendo arquivo…" enquanto um arquivo é processado.
- Genealogia: legenda "com lugar identificado". Composição: sem ícone de imagem quebrada enquanto a prévia é desenhada.

## [0.4.3] - 2026-12-16

### Associações
- **Nome curto no mapa:** na aba Lugares, o botão "Nome no mapa" deixa escrever um nome mais curto para o lugar. Só muda o que aparece no mapa (da tela e final); na genealogia o lugar continua com o nome do GenoPro. Nomes longos ganham o aviso "Encurtar no mapa".

### Mapa final
- **Cor e espessura de cada década:** com os fluxos por década ligados, a Simbologia mostra cada década (e "Sem data") com a sua cor e espessura (fina, normal ou grossa), que dá para trocar. "Voltar ao automático" desfaz a escolha.
- **Logo maior:** o logo do GenoMapa acima do título ficou 50% maior.
- **Norte menor** no canto do mapa e **créditos com letra maior**.

## [0.4.2] - 2026-12-12

### Mapa final
- **Fluxos por década:** na Simbologia, os fluxos podem ser coloridos pela década de nascimento do filho, com a legenda das décadas no mapa final. Cada década tem sempre a mesma cor.
- **Período dos fluxos:** escolha de que década até que década os fluxos aparecem, para fazer um mapa por período. O período entra no título da legenda.
- Fluxos no mesmo caminho em décadas ou genealogias diferentes agora ficam lado a lado, sem um cobrir o outro.

## [0.4.1] - 2026-12-12

### Mapa final
- **Espessura dos fluxos:** na Simbologia, escolha linhas de fluxo finas, normais ou grossas. As finas deixam mais limpo o mapa com muitos fluxos. Vale para o mapa da tela, o mapa final e a legenda.
- **Logo ligado por padrão:** os projetos novos já saem com o logo do GenoMapa acima do título. Para tirar, desmarque a opção na Simbologia.

## [0.4.0] - 2026-12-10

### Mapa final
- **Folha A3:** na etapa Composição, escolha A4 paisagem (padrão) ou A3 paisagem, que dá mais espaço para mapas com muitas camadas.
- **Legenda que se ajusta:** com muitas camadas, a legenda passa para duas colunas e diminui a letra; nunca fica por cima dos créditos nem sai da folha. Se mesmo assim não couber, o programa avisa o que ficou de fora.
- **Mapa de localização opcional:** dá para tirar o mapinha do Brasil, em Composição, para sobrar espaço para a legenda.
- **Norte novo:** seta própria do GenoMapa, no alto do canto do mapa.
- **Escala gráfica com talão:** à esquerda do zero, um trecho dividido em partes para medir distâncias pequenas; à direita, um trecho inteiro (ex.: 25 · 0 · 25 km).
- **Logo do GenoMapa no mapa:** opção na Simbologia para pôr o logo acima do título.
- Painel lateral mais arrumado: título centralizado, margens menores (o mapa ficou maior) e uma linha separando o sistema de coordenadas das fontes.

### Associações
- **Marcar no mapa:** na aba Lugares, clique em "Marcar no mapa" e depois no ponto onde fica o lugar; a coordenada é preenchida sozinha.
- Cartões de andamento mais limpos, só com a contagem do que já foi confirmado.

### Outros
- O GenoMapa agora mora na organização **github.com/Genomapa/Genomapa** (os links antigos continuam funcionando).

## [0.3.2] - 2026-12-07

### Mapa final
- Mapa de calor novo: manchas suaves, cores do creme ao vinho e tamanho das manchas que não muda com o zoom.
- Legenda do mapa de calor à escolha, na etapa Simbologia: "menos pessoas / mais pessoas" ou em números.

### Outros
- Links atualizados para o novo endereço do repositório: github.com/raffaelgodoy/Genomapa.

## [0.3.1] - 2026-12-07

### Correções
- Some o aviso vermelho "A interface é de outra versão que o programa", que aparecia toda vez que a 0.3.0 abria.

### Guia de uso
- Guia atualizado com as novidades da 0.3.0 e uma seção nova explicando como atualizar o GenoMapa sem perder os projetos.

## [0.3.0] - 2026-12-07

### Novidades
- **Visual novo:** cores urucum, jenipapo e tabatinga, logo nova e telas mais claras.
- **Associações mais fáceis:** abas para lugares, cores, pessoas e terras; barra de progresso; escolha de feições direto no mapa; "Desfazer" depois de confirmar.
- **Apagar projetos:** o projeto vai para uma lixeira e pode ser recuperado na hora.
- **Cores das camadas (KMZ, KML, shapefile):** uma cor só ou "Colorir por" um campo do arquivo, com uma cor para cada valor e legenda no mapa final.
- **Camadas de referência com um clique:** Terras Indígenas (FUNAI), Unidades de Conservação (MMA), hidrelétricas e reservatórios (ANEEL) e processos minerários (ANM), baixadas só para a área do seu mapa.
- **Sistema de coordenadas automático:** SIRGAS 2000 em graus, ou SIRGAS 2000 / UTM em mapas locais que cabem num fuso; dá para escolher na etapa Composição.
- **Gráfico de pessoas por geração** mostra quem já tem lugar no mapa e quem ainda falta.
- **Apoie o GenoMapa:** link "Apoiar" no topo, com a chave PIX.

### Mapa final
- Norte em forma de flecha, legenda alinhada e dividida em grupos, escala mais legível e enquadramento com mais folga.
- Limite internacional em traço e ponto; contorno do Brasil do IBGE, que casa com estados e municípios; oceano em azul.
- Novo fundo "Águas e relevo (sem rótulos)".
- Limites municipais desligados por padrão nos projetos novos (dá para ligar na etapa Simbologia).

## [0.2.0] - 2026-12-07

### Novidades
- **Versão para Windows sem instalar nada:** basta baixar, extrair e abrir o `GenoMapa.exe`.
- **Aviso de versão nova:** quando sair uma atualização, aparece uma faixa no topo do programa com o link para baixar.
- **Links de ajuda no topo:** Guia, Ideias e dúvidas, Relatar erro.
- **Exemplo pronto:** a pasta `exemplo/` traz uma genealogia fictícia e os lugares em KML, para aprender sem usar dados reais.
- **Documentação nova:** guia de uso passo a passo e texto de metodologia para citar em trabalhos.

### Outras mudanças
- Código publicado como software livre (GNU GPL 3.0), com registro no INPI (BR 51 2026 011156-0).

## [0.1.3] - 2026-11-04
- Corrigido: mapa interativo ficava em branco em alguns computadores.

## [0.1.2] - 2026-10-05
- O mapa de fundo escolhido no mapa interativo passa a valer no mapa final.
- Limites municipais aparecem no mapa interativo e na composição.
- Versão exibida no topo da tela.

## [0.1.0] - 2026-10-05
- Primeira versão: 9 etapas, da genealogia do GenoPro ao mapa exportado.
