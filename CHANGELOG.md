# O que mudou em cada versão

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
