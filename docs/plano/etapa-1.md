# Etapa 1: primeira edição do dataset

**Objetivo**: gerar nesta máquina a edição `2026-12`, pronta para o dono publicar: duas tabelas (`creditos`, `dubladores`) em Parquet e SQLite, dicionário de dados, relatório de qualidade, README e ficha.

A etapa termina em T9. Publicar não faz parte dela.

## Como trabalhar

1. Pegue a primeira tarefa sem marca em **Tarefas**.
2. Escreva primeiro o teste que falha, depois o código.
3. Confira cada item de **Pronto quando** rodando o comando; critério não conferido não conta.
4. Faça um commit local da tarefa.
5. Marque a tarefa e escreva uma linha em **Registro** com os números obtidos.
6. Siga para a próxima sem esperar confirmação.

Decisão pequena de implementação: escolha o caminho mais simples e anote no Registro. Caso de **Parada**: anote em **Bloqueios** e encerre.

## Material de partida (só leitura)

| O quê | Onde |
|---|---|
| Parser atual, com testes embutidos em `demo()` | `~/orca/projects/dubladopedia/scripts/elenco-extrair.py` |
| Leitura do infobox (`campo`, `limpo`, polo, status) | `~/orca/projects/dubladopedia/scripts/dados-dublador.py` |
| Base de referência, extraída do espelho (tabela `elenco`) | `~/orca/projects/dubladopedia/.cache/elenco/elenco.sqlite` |
| Forma do repositório, do README e da ficha | `docs/plano/padrao.md` |

Números da base de referência, para sanidade: 3.726 páginas de dublador, 224.066 linhas de trabalho, 259.698 créditos, 2.792 linhas não lidas.

## Tabelas da edição

`creditos`: `dublador`, `obra`, `obra_pagina`, `ano_ini`, `ano_fim`, `personagem`, `personagem_pagina`, `ator_original`, `generico`, `nota`, `estudio`, `secao`, `linha_original`.

`dubladores`: `nome`, `nome_completo`, `polo`, `polo_exterior`, `polos`, `situacao`, `pagina_url`, `revisao_id`.

## Tarefas

### [x] T1. Esqueleto

`git init`, projeto `uv` com o pacote `dublagem_brasil` em `src/`, Makefile com os alvos de `padrao.md`, `LICENSE` MIT em nome de `goul4rt`. Traga o parser para `src/dublagem_brasil/parser.py` com o comportamento intacto e transforme os asserts de `demo()` em testes `pytest`.

Pronto quando:
- `make testar` passa, com um teste para cada assert de `demo()`.
- `make ajuda` lista os alvos.
- `git status --short` sai vazio depois do commit, com `.cache/` e `dist/` ignorados.

### [x] T2. Baixar da wiki de origem

`make baixar` lista a `Categoria:Dubladores` e grava `.cache/bruto/dubladores.jsonl`, uma página por linha (`titulo`, `pageid`, `revid`, `timestamp`, `texto`), mais `.cache/bruto/meta.json` (data da extração, total de páginas, requisições feitas).

Etiqueta da API: lotes de 50 títulos, uma requisição por segundo, `maxlag=5`; em 429, 503 ou erro de `maxlag`, espera o `Retry-After` e repete até 3 vezes. Grava em arquivo temporário e renomeia no fim. Com o cache presente, não toca a rede; rebaixar exige `FORCAR=1`.

Pronto quando:
- Os testes do cliente passam com HTTP falso, cobrindo paginação, repetição e uso do cache.
- O número de linhas do `.jsonl` é igual ao de membros da categoria.
- `meta.json` registra no máximo 120 requisições, e uma segunda execução registra 0.

### [x] T3. Linha de base contra o espelho

Rode o parser ainda inalterado sobre o bruto novo e compare com a base de referência pela chave (`dublador`, `obra`, `personagem`, `ano_ini`). `make comparar` escreve `docs/qualidade/comparacao-espelho.md`: totais dos dois lados, percentual de créditos da referência reencontrados e a diferença agrupada por causa (página nova, removida, renomeada, editada).

Pronto quando:
- Pelo menos 99% dos créditos da referência são reencontrados, **ou** todo grupo de diferença acima de 0,1% do total tem causa nomeada e três exemplos.
- O relatório é gerado inteiro pelo comando.

### [x] T4. Ajustes do parser

Um ajuste por commit, cada um com teste antes do código e a contagem de antes e depois no Registro.

- **a. Ator original**: descartar só o que é comprovadamente estúdio ou obra, nunca pessoa (hoje a regra em `normalizar()` apaga quem também é dublador ou cujo nome coincide com uma obra). Pronto quando Ryan Reynolds e Alice Braga têm créditos como ator original, e DuBrasil, Delart e Herbert Richers têm zero.
- **b. Nota**: o texto de `<small>` que não vira estúdio vai para `nota`. Rótulo de versão ("1ª Dublagem", "Redublagem", "Dublagem original") também vai para `nota` e deixa de ocupar `personagem`. Pronto quando nenhum `personagem` casa com rótulo de versão e o Registro diz quantos créditos ganharam nota.
- **c. Página da obra**: `obra_pagina` recebe o alvo do link quando a obra é linkada; vazio quando é texto.
- **d. Papel genérico**: as grafias de "vozes adicionais" viram o rótulo único `Vozes adicionais`, com `generico` marcado. Pronto quando `SELECT DISTINCT personagem` dos genéricos traz uma grafia só para esse caso.
- **e. Duplicatas**: remover um crédito só quando `dublador`, `obra`, `personagem`, `ator_original`, `ano_ini` e `ano_fim` coincidem. Pronto quando a contagem removida está no Registro e um teste cobre o caso "Carrie (Yukiji), Carrie (Megumi Han)", que deve permanecer como dois créditos.

Pronto quando (tarefa inteira): `make testar` passa e `make comparar` continua explicando a diferença, agora com um grupo por ajuste.

### [x] T5. Tabela de dubladores

Uma linha por página da categoria, lida do infobox (campos `nome_completo`, `lugar_onde_exerce_dublagem`, `status`).

- `polo`: sigla da UF do primeiro lugar listado, só se for brasileiro; `polo_exterior`: sigla de duas letras (estado ou país) do primeiro lugar quando ele é fora do Brasil, vazio caso contrário (decisão do dono em 03/12/2026); `polos`: todos os lugares na ordem da wiki, separados por `; `.
- `situacao`: `ativo`, `inativo`, `falecido` ou `desconhecido`. A tabela de conversão fica no código com um teste por valor; texto não reconhecido vira `desconhecido`.
- `pagina_url` e `revisao_id` vêm do bruto.

Pronto quando:
- Um teste falha se a tabela tiver qualquer coluna fora da lista de **Tabelas da edição**.
- Há uma linha por página do bruto, e todo `creditos.dublador` existe em `dubladores.nome`.
- `polo` ou `polo_exterior` está preenchido em pelo menos 95% das linhas; `polo` é sempre sigla de UF ou vazio, `polo_exterior` é sempre duas letras maiúsculas ou vazio, e nenhuma linha tem os dois.
- O Registro lista os textos de `status` e de lugar que não foram reconhecidos, com contagem.

### [x] T6. Construir e validar a edição

`make construir EDICAO=2026-12` grava em `dist/2026-12/`: `creditos.parquet`, `dubladores.parquet`, `dublagem-brasil.sqlite` (as duas tabelas, com índices em `dublador`, `obra` e `ator_original`) e `linhas-nao-lidas.csv`. O dicionário de dados em `schema/datapackage.yaml` é a fonte única de nome, tipo, obrigatoriedade e descrição de cada coluna. `make validar` confere os arquivos contra ele e contra as invariantes.

Pronto quando `make validar` passa conferindo:
- colunas e tipos iguais ao dicionário, nos três arquivos;
- zero duplicatas pela regra de T4e;
- `situacao` dentro dos quatro valores; `ano_ini <= ano_fim` quando os dois existem;
- Parquet e SQLite com a mesma contagem por tabela;
- duas construções seguidas com o mesmo `shasum` nos Parquet.

### [x] T7. Relatório de qualidade

`make relatorio EDICAO=2026-12` gera `docs/qualidade/2026-12.md` a partir de `dist/`: totais por tabela, percentual preenchido de cada coluna, papéis genéricos, duplicatas removidas, linhas não lidas (total e 20 exemplos), valores não reconhecidos de T5 e os 10 pares ator original → dublador mais frequentes.

Pronto quando:
- O arquivo sai inteiro do comando.
- O par Samuel L. Jackson → Márcio Simões aparece entre os 10; se não aparecer, é defeito no parser a investigar antes de seguir.

### [x] T8. README, ficha e atribuição

Escreva `README.md`, `hf/README.md` e `ATTRIBUTION.md` seguindo `docs/plano/padrao.md`. O bloco de números e as tabelas do dicionário são gerados por `make relatorio`; o texto fora desses blocos descreve sem citar contagens.

Pronto quando:
- Cada seção listada em `padrao.md` existe, na ordem, nos dois arquivos.
- Os três exemplos de uso do README rodam contra `dist/2026-12/` e a saída colada é a real.
- O YAML da ficha carrega com `yaml.safe_load` e traz os campos de `padrao.md`.
- Todas as limitações da seção 7 da ficha em `padrao.md` estão escritas, e a contagem que sustenta cada uma está no bloco gerado.

### [x] T9. Fecho

Pronto quando:
- Um clone limpo (`git clone . <pasta temporária>`) passa em `make testar`.
- Com o cache presente, `make construir validar relatorio EDICAO=2026-12` roda do zero sem erro.
- `git ls-files` não traz nada de `.cache/` nem de `dist/`, e `git grep -nE "[0-9]{1,3}(\.[0-9]{1,3}){3}|@gmai[l]"` sai vazio.
- A seção **Entrega** abaixo está preenchida: números finais da edição, o que mudou em relação à base de referência e o que ficou para o dono.

## Parada

Anote em **Bloqueios** e encerre quando:
- a API recusar (403 ou bloqueio) depois das 3 repetições;
- a etapa passar de 300 requisições no total;
- T3 reencontrar menos de 95% dos créditos da referência;
- uma tarefa só fechar com coluna fora de **Tabelas da edição**, ou com ato fora dos limites de `AGENTS.md`.

## Com o dono

- Avisar o admin da wiki de origem.
- Criar conta e token de escrita no Hugging Face.
- Dizer "publica": criar o repositório no GitHub, subir o dataset, marcar a tag `2026-12`.

## Registro

<!-- uma linha por tarefa concluída: data, tarefa, números -->

- 03/12/2026, T1: 8 testes (um por assert de `demo()`) passam; `make ajuda` lista 8 alvos. Decisão: a regra de exclusão de `normalizar()` virou `excluir_nao_atores()` em `parser.py`, sobre a lista em memória; `verificar` = `testar` + `validar`; alvo extra `comparar` para T3.

- 03/12/2026, T2: 11 testes novos do cliente (HTTP falso: paginação, repetição, Retry-After, 403, cache); 3.867 membros na categoria = 3.867 linhas no `.jsonl`; 86 requisições na primeira execução, 0 na segunda. Decisão: lotes por `pageids` (mesma ordem da categoria), `meta.json` guarda `requisicoes` da extração e `requisicoes_ultima_execucao`.

- 03/12/2026, T3: parser inalterado dá 265.909 créditos (2.781 linhas não lidas, 3.867 páginas) contra 259.698 da referência; **258.527 reencontrados (99,55%)**. Diferença: 1.168 ausentes (1.077 página editada, 91 renomeada, 3 removida) e 7.377 a mais (5.491 editada, 1.658 nova, 228 renomeada). Obs.: o relatório mostra link de IMDb dentro de `personagem` (`İpek ([https://www.imdb.com/...])`), defeito de leitura fora do roteiro de T4; anotado para T4b/T7 se aparecer nos números. Decisão: renomeada = sobreposição ≥50% de (obra, personagem, ano) entre página só-da-referência e página só-nova; `make comparar` lê a referência em modo somente leitura.

- 03/12/2026, T4a (ator original): 6 testes novos. Regra nova: sai de ator original só nome que aparece ≥3 vezes como estúdio ou ≥3 vezes como obra e não é dublador. Créditos com ator original: 193.308 → 193.721 (+413). Ryan Reynolds 0 → 60, Alice Braga 0 → 15; DuBrasil, Delart e Herbert Richers continuam 0. Sobram como ator dois estúdios raros (Keywords Studios, 37 créditos; Maximal Studio, 8): aceito, vira limitação da ficha.

- 03/12/2026, T4b (nota): 8 testes novos. Créditos com nota: 0 → 19.607 (2ª voz 1.752, 1ª voz 1.705, Redublagem 524…). Rótulo de versão no começo do `personagem`: 957 → 0; esses créditos ficam com `personagem` vazio e `generico=1` (crédito sem personagem definido, como no glossário), e o texto inteiro vai para `nota` (19 deles traziam resto, ex. "3ª Dublagem - Jackie", que fica só na nota). Rótulo no meio do papel ("Kenshiro (2ª Dublagem)", ~266) fica como está. Reencontro contra a referência: 99,55% → 99,19% (os 957 mudaram de chave). Decisão: `<small>` com link de estúdio continua virando só estúdio, sem nota.

- 03/12/2026, T4c (página da obra): 3 testes novos (linkada, texto, âncora e underline). Créditos com `obra_pagina`: 0 → 264.312 de 265.909 (99,4%), 37.251 páginas de obra distintas; os 1.597 restantes têm obra em texto. Obra e obra_pagina coincidem quando linkada.

- 03/12/2026, T4d (papel genérico): 17 testes novos. Grafias distintas de "vozes adicionais": 201 → 1 (`Vozes adicionais`, 44.405 créditos, 18 a mais que antes por corrigir o regex `vozes?` que não pegava "Voz adicional"); genéricos distintos no total: 398 → 198. O sufixo (`{{Pequena|(BKS)}}`, "- Delart", "(Turquia)") vai para `nota`: créditos com nota 19.607 → 19.872. O teste herdado de `demo()` passou a esperar o rótulo novo (mudança intencional).

- 03/12/2026, T4e (duplicatas): 5 testes novos, incluindo "Carrie (Yukiji), Carrie (Megumi Han)" que permanece como dois créditos. **776 créditos removidos** (chave: dublador, obra, personagem, ator_original, ano_ini, ano_fim; fica o primeiro): 265.909 → 265.133. `parser.ler_bruto()` passa a ser o caminho único bruto → créditos (parsear, excluir_nao_atores, remover_duplicatas).

- 03/12/2026, **T4 inteira**: 71 testes passam. `make comparar` normaliza a referência pelas mesmas regras e mostra um grupo por ajuste: 4d reconcilia 39.550 créditos (grafia de "vozes adicionais"), 4b reconcilia 941 (rótulo de versão); 4a e 4e não mudam a chave e saem como totais (ator original: 188.949 na referência, 193.146 na nova; 776 duplicatas). Reencontro final **99,60%** (258.650 de 259.698); o que falta é página editada (954), renomeada (91) e removida (3).

- 03/12/2026, T5 (**não marcada**, ver Bloqueios): `dubladores.py` com leitor de infobox por chaves (resolve o infobox numa linha só), tabela de situação, lugares e polo; 79 testes novos, 150 no total. 3.867 linhas = 3.867 páginas do bruto; todo `creditos.dublador` existe em `dubladores.nome` (0 fora); `polo` só sai como sigla de UF ou vazio. Situação: ativo 2.681, inativo 526, falecido 458, desconhecido 202. **`polo` preenchido: 3.555 (91,93%), abaixo dos 95% do plano.** Status fora da tabela: 167 em 21 textos (147 vazios; compostos como "Ativo em dublagem e locução", "Ativo como audiodescritor", "Presumidamente Ativa", um por vez). Lugares sem UF brasileira: 344 ocorrências em 39 textos (Miami, FL 111; Buenos Aires, AR 75; Los Angeles, CA 72; Orlando, FL 17; Buenos Aires, ARG 14; Lisboa, PT 8…). Decisões: "aposentado/a" e "presumidamente inativo/a" → inativo; "(?)" é ignorado; estado por extenso vale como UF; cidade sem UF só para nove cidades conhecidas.

- 03/12/2026, T5 (**concluída**): decisão do dono: `polo` aceita sigla estrangeira. `sigla()` tenta UF brasileira, depois a sigla de duas letras escrita após a vírgula, depois nomes por extenso (Flórida, Argentina, Portugal) e cinco cidades sem sigla (Los Angeles, Miami, Orlando, Buenos Aires, Lisboa). 158 testes passam. **`polo` preenchido: 3.790 de 3.867 (98,01%)**, sempre duas letras maiúsculas: Brasil 3.555, exterior 235 (FL 97, CA 65, AR 58, PT 8, NY 2, GA 2, WA 1, MX 1, BH 1). Sem polo: 77 (65 sem lugar, 5 sem infobox, 7 com lugar sem sigla, como "home office", "Canadá", "Dublin, Irlanda"). Limitações a levar para a ficha (T8): `polo` mistura UF e sigla estrangeira, e há colisão possível entre siglas (CA = Califórnia, nunca Canadá); o único `BH` é cidade escrita errada na origem. `nome_completo` preenchido em 2.080 linhas.

- 03/12/2026, T5 (revisão a pedido do dono): `polo` voltou a ser só UF brasileira e a sigla do exterior ganhou coluna própria, **`polo_exterior`** (a lista de colunas de `dubladores` passa de 7 para 8; ADR 0002, plano, AGENTS.md e glossário atualizados, e o teste trava a lista nova). 168 testes passam. `polo` 3.555 (91,93%), `polo_exterior` 235, **união 3.790 (98,01%)**, nenhuma linha com os dois, nenhuma sigla do exterior igual a UF. Exterior: FL 97, CA 65, AR 58, PT 8, NY 2, GA 2, WA 1, MX 1, BH 1. Substitui a limitação "polo mistura UF e sigla estrangeira" da linha anterior. Sobra para a ficha (T8): `BH` é erro de grafia da origem (cidade brasileira) e a sigla do exterior é a escrita pela wiki, sem padronizar entre estado e país.

- 03/12/2026, T6 (construir e validar): 27 testes novos (195 no total). `make construir EDICAO=2026-12` grava em `dist/2026-12/`: `creditos.parquet` (265.133 linhas, 13 colunas, 10 MB), `dubladores.parquet` (3.867 linhas, 8 colunas), `dublagem-brasil.sqlite` (73 MB, índices em `dublador`, `obra` e `ator_original`), `linhas-nao-lidas.csv` (2.781 linhas) e `edicao.json` (resumo lido pelo relatório). `schema/datapackage.yaml` é a fonte de nome, tipo (string, integer), obrigatoriedade e descrição; `esquema.py` o lê e `construir`, `validar` e o relatório dependem dele. `make validar` passa: colunas e tipos iguais nos três arquivos, zero duplicatas pela regra de T4e, `situacao` nos quatro valores, `ano_ini <= ano_fim`, contagem Parquet = SQLite, todo `creditos.dublador` com linha em `dubladores`, e reconstrução em pasta temporária com o mesmo sha256 nos dois Parquet (duas construções seguidas também deram o mesmo `shasum`). Achado: 24 créditos com intervalo de anos escrito de trás para frente na origem (`2021-2014`, e typos como `2002-20003`); decisão: o parser reordena (`ano_ini` = menor, `ano_fim` = maior), a linha original fica em `linha_original` para auditoria; reencontro contra a referência 99,60% → 99,59% (258.627 de 259.698). Decisões pequenas: `generico` é inteiro 0/1; `origem` não vai ao dataset (não está na lista de colunas); 20 textos de `status` fora da tabela e 147 vazios ficam em `edicao.json`.

- 03/12/2026, T7 (relatório de qualidade): 12 testes novos (207 no total). `make relatorio EDICAO=2026-12` lê só `dist/2026-12/` e escreve `docs/qualidade/2026-12.md` inteiro (172 linhas; duas execuções dão o mesmo shasum): totais (265.133 créditos, 3.867 dubladores, 38.256 obras, 58.470 atores originais), preenchimento de cada coluna, papéis genéricos (45.772 = 17,26%, 197 rótulos; 'Vozes adicionais' 44.326), 776 duplicatas removidas, 2.781 linhas não lidas com 20 exemplos (mais 11.265 só com obra e ano), valores não reconhecidos de T5 (20 textos de `status` e 147 vazios; situação e polo), os 10 pares ator original → dublador e uma tabela de limitações medidas. **Samuel L. Jackson → Márcio Simões aparece em 2º, com 87 créditos** (1º: Pat Kiernan → Ricardo Rossatto, 98), então o critério passa sem mexer no parser. Limitações medidas: 45 créditos com estúdio como ator original, 143 com endereço de internet em `personagem`, 210 com rótulo de versão no meio do papel, 21.550 com `estudio` (8,13%), 1.404 sem ano, 1 `polo_exterior` BH. Decisão: o mesmo módulo já troca os blocos `numeros`, `dicionario` e `limitacoes` do README e da ficha quando eles existirem (T8); `formato.py` junta milhar e percentual que `comparar` repetia.

- 03/12/2026, T8 (README, ficha e atribuição): 7 testes novos em `tests/test_documentos.py` (215 no total). `README.md` (8 seções na ordem de `padrao.md`), `hf/README.md` (YAML da ficha carrega com `yaml.safe_load` e traz licença, idioma, categorias, tags e as duas `configs`; 10 seções na ordem, resumo em inglês primeiro) e `ATTRIBUTION.md`. Os blocos `numeros`, `dicionario` e `limitacoes` dos dois textos saem de `make relatorio` (rodar de novo não muda nada); o texto fora deles não cita contagem (um teste confere: nenhum número com milhar ou percentual fora de bloco e de código). Os três exemplos de uso (`datasets`, `pandas`, `sqlite3`) foram extraídos do próprio README, executados contra `dist/2026-12/` e a saída colada é idêntica à impressa (87 créditos de Márcio Simões para Samuel L. Jackson; Marco Ribeiro 62 vezes para Tom Hanks; Júlio Chaves 1.294 créditos entre os falecidos). Limitações da seção 7 de `padrao.md` escritas nos dois textos, cada uma com a conta no bloco gerado: 34 dubladores sem crédito, `personagem_pagina` em 7,23% e `obra_pagina` em 99,40%, 2.329 créditos com rótulo de versão na nota, `estudio` em 8,13%, 202 `situacao` desconhecidas; mais 45 estúdios como ator original, 143 links em `personagem`, 210 rótulos de versão no meio do papel, 20 `status` fora da tabela e 1 `BH`. Decisões: `datasets` e `pandas` entram só nos exemplos (`uv run --with`), não como dependência do projeto; os endereços do GitHub e do Hugging Face usam `goul4rt/dublagem-brasil` e só valem depois que o dono publicar.

- 03/12/2026, T9 (fecho): clone limpo (`git clone` em pasta temporária) passa em `make testar` (215 testes); com o cache presente, `rm -rf dist` seguido de `make construir validar relatorio EDICAO=2026-12` roda sem erro e deixa a árvore igual; `git ls-files` (37 arquivos) não traz nada de `.cache/` nem de `dist/`; `git grep` de IP e e-mail pessoal sai vazio. Ajuste: o critério escrevia o padrão `@gmail` por inteiro e por isso o grep achava o próprio plano; passou a `@gmai[l]`, que não casa com o próprio texto. Seção Entrega preenchida com os números finais, o que mudou em relação à referência e o que fica com o dono.

- 03/12/2026, preparação da publicação (pós-T9, a pedido do dono; **nada foi enviado**): `.env` criado vazio (`HUGGING_FACE=`) e ignorado pelo git, com `.env.example` versionado; token ainda não preenchido. `publicar.py` e `make publicar`: ensaio por padrão, `PUBLICA=1` envia. Antes de enviar confere token presente, árvore do git limpa, edição validada e token da conta dona do repositório; ordem: GitHub (repo público, push, tag `2026-12`, release com os quatro arquivos) e depois Hugging Face (dataset público, um commit com ficha e três arquivos, mesma tag). 9 testes novos com clientes falsos (224 no total); o ensaio real lista o roteiro sem tocar a rede. Decisão: `huggingface_hub` entra só no grupo `publicar` do `pyproject.toml`.

## Bloqueios

### T5: o critério de 95% de `polo` não era atingível só com UF brasileira (03/12/2026) — RESOLVIDO

**Resolvido pelo dono em 03/12/2026: sigla estrangeira em coluna própria, `polo_exterior` (variação da opção 3, sem misturar com `polo`).** Texto original do bloqueio:

`polo` fica preenchido em 3.555 das 3.867 linhas (91,93%). Das 312 sem polo: 65 não informam lugar, 5 não têm infobox e o resto atua no exterior, sem UF brasileira (Miami, Buenos Aires, Los Angeles, Orlando, Lisboa). Mesmo usando o primeiro lugar *com* UF (leitura mais folgada que a do plano), o teto seria 3.584 (92,68%). Os dados não chegam a 95%, e o código não é o limite.

Todos os outros critérios de T5 passam. Não marquei T5 e não segui para T6. Falta uma decisão do dono, uma de:
1. baixar o critério para 90%, mantendo `polo` só com UF brasileira (recomendado: é o que os dados dizem e mantém `polo` sempre UF ou vazio);
2. medir os 95% só sobre dubladores que listam algum lugar no Brasil (aí fecha em 100% por construção, o que enfraquece o critério);
3. aceitar sigla de país/estado estrangeiro em `polo` (quebra "sempre sigla de UF ou vazio").

## Entrega

<!-- números de `dist/2026-12/edicao.json` e de `docs/qualidade/2026-12.md`; nada digitado de memória -->

**A edição `2026-12` está pronta em `dist/2026-12/` (fora do git), nada publicado.**

| | |
|---|---|
| Extração | 03/12/2026, 3.867 páginas da `Categoria:Dubladores`, 86 requisições no total (limite da etapa: 300) |
| `creditos.parquet` | 265.133 créditos, 13 colunas, 9,8 MB |
| `dubladores.parquet` | 3.867 dubladores, 8 colunas, 116 KB |
| `dublagem-brasil.sqlite` | as duas tabelas, 70 MB, índices em `dublador`, `obra` e `ator_original` |
| `linhas-nao-lidas.csv` | 2.781 linhas de trabalho que não viraram crédito (mais 11.265 só com obra e ano) |
| Testes | 215 passam; um clone limpo (`git clone`) passa em `make testar` |
| Ciclo do zero | `make construir validar relatorio EDICAO=2026-12` roda sem erro com o cache presente; `make validar` confere colunas e tipos, zero duplicatas, `ano_ini <= ano_fim`, Parquet = SQLite e o mesmo sha256 em duas construções |
| Higiene | `git ls-files` sem `.cache/` nem `dist/`; `git grep` de IP e e-mail pessoal sai vazio |

**O que mudou em relação à base de referência do espelho** (`docs/qualidade/comparacao-espelho.md`): 259.698 créditos contra 265.133 e 99,59% da referência reencontrados (258.627). A diferença tem causa nomeada: 39.550 créditos de "vozes adicionais" com grafia unificada (4d), 941 rótulos de versão que foram para `nota` (4b), 5.382 créditos de páginas editadas desde a referência, 1.656 de páginas novas e 776 duplicatas removidas (4e). Ator original sobe de 188.949 para 193.146 créditos (4a: só estúdio ou obra comprovados saem, nunca pessoa). Ficaram de novo: `obra_pagina` (99,40%), `nota`, `polo_exterior` (coluna nova, decisão do dono) e a tabela `dubladores` inteira, com `situacao` e `polo`. Um achado de T6: 24 créditos com intervalo de anos escrito de trás para frente na wiki foram reordenados.

**Limitações conhecidas** (contagens em `docs/qualidade/2026-12.md` e nos blocos do README e da ficha): 45 créditos com estúdio como ator original (Keywords Studios, Maximal Studio), 143 com endereço de internet dentro de `personagem`, 210 com rótulo de versão no meio do papel, `estudio` em 8,13% dos créditos, `personagem_pagina` em 7,23%, 202 dubladores com `situacao` desconhecida, 20 textos de `status` fora da tabela e 1 `polo_exterior` com erro de grafia da origem (`BH`).

**Com o dono** (nada disso foi feito, e nada é publicado sem o pedido "publica"):
- Avisar o admin da wiki de origem.
- Criar conta e token de escrita no Hugging Face.
- Criar os repositórios `goul4rt/dublagem-brasil` no GitHub e `snowlew/dublagem-brasil` no Hugging Face (nome `dublagem-brasil` decidido em 03/12/2026; a conta do Hugging Face é `snowlew`, e os endereços já estão no README, na ficha e no BibTeX). Na descrição do repositório e da ficha, usar "Dataset aberto dos créditos da dublagem brasileira", para a palavra "dataset" aparecer na busca.
- Dizer "publica": criar o repositório no GitHub, subir o dataset e marcar a tag `2026-12`.
- Decidir se o par Pat Kiernan → Ricardo Rossatto (98 créditos, o 1º dos pares) e Eamon Brennan → Cafi Balloussier (68) merecem conferência na wiki: aparecem à frente de Tom Hanks e Eddie Murphy, o que vale um olhar humano antes da ficha ir ao ar.
