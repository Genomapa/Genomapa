<img src="web/logo.svg" alt="" width="72" align="left">

# GenoMapa

**Mapas a partir de genealogias.** O GenoMapa lê as árvores que você já faz no **GenoPro**, descobre onde cada pessoa vivia e desenha mapas prontos para relatório e artigo. Os mapas mostram os **deslocamentos entre gerações** e a **concentração de parentes no território**.



| Deslocamentos entre gerações | Concentração de parentes no território |
| --- | --- |
| ![Mapa de fluxos entre gerações](docs/img/exemplo_mapa_fluxos.png) | ![Mapa de calor da concentração de pessoas](docs/img/exemplo_mapa_concentracao.png) |

<sub>Mapas feitos com a genealogia **fictícia** que vem junto com o programa. Pessoas e lugares são inventados.</sub>

---

## Baixar

### Windows (mais fácil)

1. Abra a página de **[Downloads (Releases)](../../releases/latest)** e baixe o arquivo `GenoMapa-...-windows.zip`.
2. Clique com o botão direito no arquivo baixado e escolha **Extrair tudo**.
3. Abra a pasta extraída e dê dois cliques em **`GenoMapa.exe`**.
   - Se o Windows mostrar "O Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo**. O aviso aparece porque o programa é novo e não tem assinatura comercial. O código está todo aqui, aberto.
4. Abre uma janela preta e, logo depois, o GenoMapa no navegador. **Deixe a janela preta aberta** enquanto usa o programa. Fechar a janela preta encerra o GenoMapa.

### Mac e Linux

1. Instale o **Python 3.10 ou mais novo** ([python.org](https://www.python.org/downloads/)).
2. Na página de **[Downloads](../../releases/latest)**, baixe `GenoMapa-...-codigo.zip` e descompacte.
3. Abra o Terminal na pasta e rode `./abrir_mac_linux.sh`. Da primeira vez ele leva alguns minutos para instalar as bibliotecas; depois abre direto.

---

## Experimente em 10 minutos com o exemplo

A pasta [`exemplo/`](exemplo) traz uma **genealogia fictícia**: 27 pessoas, 7 famílias, 4 gerações e 6 lugares inventados. Com ela você vê o programa inteiro funcionando sem usar dados reais.

1. **Projeto:** crie um projeto chamado "Teste".
2. **Genealogia:** envie `exemplo/Genealogia_Exemplo_Ficticia.xml`.
3. **Dados geográficos:** envie `exemplo/lugares_exemplo.kml`, que tem a posição dos 6 lugares.
4. **Associações:** clique em **Procurar coordenadas** e depois em **Confirmar 6 que vieram dos seus arquivos**.
5. **Composição:** clique em **Salvar e ver prévia**. O mapa está pronto.
6. **Exportação:** baixe em PNG, PDF ou SVG.

O passo a passo completo, com imagens, está no **[Guia de uso](docs/GUIA.md)**.

---

## Como o GenoMapa funciona, em poucas palavras

No GenoPro, muitos pesquisadores marcam **o lugar de cada pessoa pela cor do ícone**, e a legenda diz qual cor é qual lugar. O GenoMapa:

1. **lê essa convenção** e descobre o lugar de cada pessoa;
2. **localiza cada lugar** no mapa, usando os seus arquivos KMZ/KML, as bases da FUNAI e do IBGE e o OpenStreetMap, ou o ponto que você marcar no mapa. Nada entra no mapa sem a sua conferência;
3. **traça os fluxos** do lugar dos pais ao lugar dos filhos, com a espessura proporcional ao número de pessoas;
4. **calcula a concentração** de pessoas no território (mapa de calor);
5. **monta a folha do mapa**, em A4 ou A3, com título, legenda, escala, norte, localização e fontes, e exporta tudo. A legenda se ajusta ao espaço quando há muitas camadas. O sistema de coordenadas é escolhido sozinho: SIRGAS 2000 em graus ou, em mapas locais, SIRGAS 2000 / UTM.

Você também pode trazer, com um clique, **camadas de referência** oficiais para a região do seu mapa: Terras Indígenas (FUNAI), Unidades de Conservação (MMA), hidrelétricas e reservatórios (ANEEL) e processos minerários (ANM). E pode colorir qualquer camada pelos valores de um campo, por exemplo a fase de cada terra indígena.

A explicação completa, para citar e escrever a metodologia de um trabalho, está em **[Metodologia](docs/METODOLOGIA.md)**.

| Telas do programa | |
| --- | --- |
| ![Genealogia: pessoas por geração](docs/img/tela_genealogia.png) | ![Associações: conferência dos lugares](docs/img/tela_associacoes.png) |
| ![Simbologia: cores e o que aparece no mapa](docs/img/tela_simbologia.png) | ![Composição: prévia da folha](docs/img/tela_composicao.png) |

---

## Seus dados ficam com você

- O GenoMapa **roda no seu computador**. As genealogias **não são enviadas** para nenhum servidor.
- A internet só é usada para buscar coordenadas pelo **nome** dos lugares, baixar uma vez os limites do IBGE, baixar as camadas de referência que você pedir e carregar o mapa de fundo. Nenhum nome de pessoa sai do computador.
- Os projetos ficam na pasta `GenoMapa/projetos`, dentro da sua pasta pessoal. Cada projeto tem um `projeto.gpkg`, que também abre no QGIS.
- **Não publique genealogias reais aqui**, nem em comentários nem em relatos de erro. Use a genealogia de exemplo para mostrar um problema.

---

## Atualizações

Quando sai uma versão nova, o próprio GenoMapa mostra um aviso no topo da tela com o link para baixar. Também dá para receber um e-mail a cada versão: clique em **Watch → Custom → Releases**, no alto desta página (precisa de conta no GitHub, que é gratuita).

**Para atualizar:** feche o GenoMapa, baixe a versão nova e use-a no lugar da antiga. **Seus projetos não se perdem**, porque ficam em outra pasta. O passo a passo está no [Guia de uso](docs/GUIA.md#atualizar-o-genomapa), e o que mudou em cada versão está no [CHANGELOG](CHANGELOG.md).

---

## Comentar, sugerir, perguntar

- 💬 **[Ideias e dúvidas](../../discussions):** sugestões, perguntas, exemplos de uso. Não precisa saber nada de programação.
- 🐞 **[Relatar um erro](../../issues/new/choose):** algo não funcionou? Conte o que fez e o que aconteceu. Um print ajuda muito.

## Apoie o GenoMapa

O GenoMapa é gratuito e de código aberto. Se ele ajuda na sua pesquisa, você pode contribuir com qualquer valor por **PIX**. O apoio ajuda a manter o programa e a fazer melhorias.

**Chave PIX (aleatória):** `3529c28a-66cc-442b-abf9-ab96c2ed0e1e`

No app do seu banco, escolha PIX, depois "Pagar com chave", e cole a chave. A chave também aparece no próprio GenoMapa, no link **Apoiar**, no alto da tela.

---

## Como citar

> GODOY, Rafael Dias Franco de; GÓES, Paulo Roberto Homem de. **GenoMapa**: mapas a partir de genealogias. Programa de computador. Registro INPI BR 51 2026 011156-0, 2026. Disponível em: <https://github.com/Genomapa/Genomapa>.

O arquivo [`CITATION.cff`](CITATION.cff) também permite copiar a citação pelo botão **Cite this repository**, ao lado direito desta página.

## Licença

O GenoMapa é **software livre**, sob a licença **[GNU GPL 3.0](LICENSE)**. Você pode usar, estudar, modificar e redistribuir o programa. Quem distribuir uma versão modificada deve mantê-la também livre, sob a mesma licença, e preservar os créditos dos autores. O programa está registrado no INPI (processo BR 51 2026 011156-0).

Usa bibliotecas livres de terceiros, entre elas MapLibre GL JS (BSD-3), FastAPI, GeoPandas, Shapely, PyProj e Matplotlib, cada uma com sua licença.

---

<sub>Para quem quer mexer no código: veja [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md).</sub>
