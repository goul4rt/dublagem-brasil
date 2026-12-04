---
license: cc-by-sa-3.0
language:
- pt
pretty_name: Dublagem Brasil
size_categories:
- 100K<n<1M
task_categories:
- table-question-answering
tags:
- dublagem
- dubbing
- voice-actors
- credits
- brazil
- brazilian-portuguese
- wiki
- fandom
- tabular
- parquet
- sqlite
- open-data
- entertainment
- movies
- tv-series
- anime
source_datasets:
- original
configs:
- config_name: creditos
  data_files: creditos.parquet
  default: true
- config_name: dubladores
  data_files: dubladores.parquet
---

# Dublagem Brasil

Dataset aberto dos créditos da dublagem brasileira, extraído da Dublapédia (CC BY-SA 3.0): quem dublou quem, em qual obra e em que ano.

**Explore no navegador, sem instalar nada: [dubladex.ogoulart.dev](https://dubladex.ogoulart.dev)** (busca de dubladores, atores originais, obras e personagens, com foto, pôster e elenco).

## Resumo

**Dublagem Brasil** is an open dataset of Brazilian dubbing credits: which voice actor dubbed which character, in which work and year. It is extracted from the Dublapédia (dublagem.fandom.com), the community wiki about Brazilian dubbing, and published as two tables (`creditos` and `dubladores`) in Parquet and SQLite. Each edition is dated and immutable; the data is licensed CC BY-SA 3.0, like the wiki it comes from.

**Dublagem Brasil** é um dataset aberto dos créditos da dublagem brasileira: qual dublador deu voz a qual personagem, em qual obra e em que ano. Vem da Dublapédia (dublagem.fandom.com), a wiki da comunidade sobre dublagem brasileira, e sai em duas tabelas (`creditos` e `dubladores`), em Parquet e SQLite. Cada edição é datada e imutável; os dados têm a licença CC BY-SA 3.0, a mesma da wiki de origem.

<!-- numeros:inicio -->
|  |  |
|---|---|
| Edição | `2026-12`, extraída em 03/12/2026 |
| Créditos | 265.133 |
| Dubladores | 3.867 |
| Obras distintas | 38.256 |
| Atores originais distintos | 58.470 |
| Créditos com ator original | 72,85% |
| Dubladores com polo (UF ou exterior) | 98,01% |
<!-- numeros:fim -->

## Origem

Os dados vêm das páginas de dublador da wiki de origem, a Dublapédia hospedada no Fandom (https://dublagem.fandom.com), lidas pela API pública. A data da extração está no bloco de números acima; a wiki continua mudando, a edição não. O código que gera cada edição e a documentação do processo estão em https://github.com/goul4rt/dublagem-brasil.

## Usos

**Serve para:** consultar a filmografia dublada de uma pessoa; achar quem dublou um ator ou um personagem; estudar a dublagem brasileira por obra, ano, estúdio e polo; montar índices, grafos e visualizações a partir dos créditos; treinar ou avaliar sistemas de busca e de perguntas sobre tabelas.

**Fora de escopo:** síntese ou clonagem de voz (o dataset só tem texto, nenhum áudio, e não deve ser usado para imitar a voz de ninguém); perfilar pessoas, inferir idade, origem ou vida privada de dubladores; tratar o dataset como cadastro oficial de profissionais ou como lista completa da dublagem brasileira.

## Estrutura

Duas tabelas, cada uma em um Parquet e no SQLite. A chave entre elas é `creditos.dublador` = `dubladores.nome`.

<!-- dicionario:inicio -->
### `creditos`

| Coluna | Tipo | Obrigatória | Preenchida | Descrição |
|---|---|---|---:|---|
| `dublador` | string | sim | 100,00% | Título da página do dublador na wiki de origem. Chave para `dubladores.nome`. |
| `obra` | string | sim | 100,00% | Obra dublada. É o título da página linkada, ou o texto da linha quando não há link. |
| `obra_pagina` | string | não | 99,40% | Título da página da obra na wiki de origem. Vazio quando a obra aparece só em texto. |
| `ano_ini` | integer | não | 99,47% | Primeiro ano da dublagem. Vazio quando a linha não traz ano. |
| `ano_fim` | integer | não | 91,87% | Último ano da dublagem. Vazio quando a obra segue em exibição ("Presente") ou a linha não traz ano. |
| `personagem` | string | não | 99,66% | Papel dublado, como escrito na wiki. Vazio quando a linha só informa a versão ("2ª Dublagem"). |
| `personagem_pagina` | string | não | 7,23% | Título da página do personagem. Vazio quando o personagem não tem link. |
| `ator_original` | string | não | 72,85% | Ator que fez o papel no original, quando a wiki informa por cabeçalho, parênteses ou link. |
| `generico` | integer | não | 100,00% | 1 para crédito sem personagem definido ("Vozes adicionais", "Coro", rótulo de versão); 0 nos demais. |
| `nota` | string | não | 7,46% | Observação da linha, como "ep. 79", o rótulo de versão ou o sufixo de "Vozes adicionais". |
| `estudio` | string | não | 8,13% | Estúdio de dublagem, quando a linha o linka. Cobertura baixa. |
| `secao` | string | não | 99,86% | Cabeçalho da seção da página onde o crédito aparece ("Filmes", "Séries"), como escrito na wiki. |
| `linha_original` | string | sim | 100,00% | Linha de trabalho da página, no wikitext original, de onde o crédito saiu. Serve para auditar a leitura. |

### `dubladores`

| Coluna | Tipo | Obrigatória | Preenchida | Descrição |
|---|---|---|---:|---|
| `nome` | string | sim | 100,00% | Título da página do dublador na wiki de origem. Chave de `creditos.dublador`. |
| `nome_completo` | string | não | 53,79% | Nome completo, quando o infobox traz. |
| `polo` | string | não | 91,93% | UF brasileira de atuação, a do primeiro lugar listado. Vazio quando o primeiro lugar não é brasileiro ou não há lugar. |
| `polo_exterior` | string | não | 6,08% | Sigla de estado ou país de atuação no exterior (FL, CA, AR), a do primeiro lugar listado, como escrita na wiki. Nunca preenchida junto com `polo`. |
| `polos` | string | não | 98,19% | Todos os lugares de atuação informados, separados por "; ", como escritos na wiki. |
| `situacao` | string | sim | 100,00% | Situação na data da extração, lida do campo `status` do infobox. |
| `pagina_url` | string | sim | 100,00% | Endereço da página do dublador na wiki de origem. |
| `revisao_id` | integer | sim | 100,00% | Revisão da página no momento da extração. |
<!-- dicionario:fim -->

### Exemplo de registro

`creditos`:

```json
{
  "dublador": "Márcio Simões",
  "obra": "Jurassic Park: O Parque dos Dinossauros",
  "obra_pagina": "Jurassic Park: O Parque dos Dinossauros",
  "ano_ini": 1993,
  "ano_fim": 1993,
  "personagem": "Ray Arnold",
  "personagem_pagina": null,
  "ator_original": "Samuel L. Jackson",
  "generico": 0,
  "nota": null,
  "estudio": "Herbert Richers",
  "secao": "Filmes",
  "linha_original": "*[[Jurassic Park: O Parque dos Dinossauros]] (1993) - Ray Arnold <small>([[Herbert Richers]] e [[Delart]])</small>"
}
```

`dubladores`:

```json
{
  "nome": "Márcio Simões",
  "nome_completo": "Márcio de Freitas Simões",
  "polo": "RJ",
  "polo_exterior": null,
  "polos": "Rio de Janeiro, RJ; São Paulo, SP; Campinas, SP",
  "situacao": "ativo",
  "pagina_url": "https://dublagem.fandom.com/wiki/M%C3%A1rcio_Sim%C3%B5es",
  "revisao_id": 1145411
}
```

## Criação

**Por que existe.** A Dublapédia reúne anos de trabalho voluntário sobre a dublagem brasileira, mas só em páginas de wiki, difíceis de consultar por tabela. Este dataset torna esse conhecimento consultável sem tirar o crédito de quem o escreveu.

**Como foi extraído.** Uma leitura da categoria de dubladores pela API pública (lotes de 50 páginas, uma requisição por segundo, agente identificado). Em cada página, o parser lê a lista de trabalhos linha a linha: obra e ano, personagem, ator original (por cabeçalho de seção, parênteses ou link), estúdio e nota. O infobox dá nome completo, lugar de atuação e situação.

**Como foi limpo.** Rótulos de versão ("2ª Dublagem") saem do personagem e vão para `nota`; as grafias de "Vozes adicionais" viram uma só; estúdio ou obra comprovadamente usados no lugar do ator saem de `ator_original`; créditos repetidos (mesmo dublador, obra, personagem, ator original e anos) são removidos; intervalos de anos escritos de trás para frente são reordenados.

**O que o parser descarta.** Linhas da lista de trabalhos que não seguem nenhum formato conhecido (ficam em `linhas-nao-lidas.csv`, nunca somem em silêncio); linhas só com obra e ano, sem personagem; e tudo o que não é crédito (biografia, curiosidades, links). O wikitext bruto não é publicado.

## Dados de pessoa

De um dublador entram nome, nome completo, polo (UF brasileira em `polo`, sigla do exterior em `polo_exterior`) e situação, todos informados publicamente na página dele na wiki de origem. Ficam de fora nascimento, idade, família, nacionalidade, redes sociais e imagem, que existem em muitas páginas mas não mudam nenhuma resposta sobre créditos e ficariam fáceis demais de cruzar em formato tabular. A decisão está em `docs/adr/0002-dados-de-pessoa.md` do repositório. Quem aparece e quer ser corrigido ou retirado pode abrir uma issue no repositório; a correção de origem se faz na própria wiki.

## Vieses e limitações

O dado é o que os editores da wiki de origem escreveram, lido por um parser. Ele herda os erros e as lacunas da wiki e acrescenta os seus.

- **Cobertura**: só entra quem tem página na categoria de dubladores. A dublagem de obras populares e de dubladores veteranos está mais bem documentada que a de obras recentes ou de nicho.
- **Identidade só por página linkada**: obra e personagem só têm identidade própria quando a wiki linka uma página para eles; sem link, vale o texto escrito e a mesma obra pode ter grafias diferentes.
- **Redublagem não modelada**: o rótulo de versão vai para `nota`; não há coluna que distinga a dublagem original da redublagem.
- **Cobertura baixa de `estudio`**: a wiki só o registra em parte das linhas.
- **`situacao` vale para a data da extração**, e `polo` é o primeiro lugar listado, não o histórico.
- **Ator original**: estúdios escritos no lugar do ator podem escapar da limpeza, e alguns valores trazem erro de grafia da origem.
- **Leitura**: algumas linhas trazem endereço de internet dentro de `personagem`, rótulos de versão podem sobrar no meio do papel e textos de `status` fora da tabela viram `desconhecido`.

As contagens que sustentam cada limitação:

<!-- limitacoes:inicio -->
| O que mede | Quantos |
|---|---:|
| Dubladores com página e sem nenhum crédito | 34 |
| Créditos com `personagem_pagina` preenchida | 7,23% |
| Créditos com `obra_pagina` preenchida | 99,40% |
| Créditos com rótulo de versão na `nota` (redublagem não modelada) | 2.329 |
| Créditos com rótulo de versão no meio de `personagem` | 210 |
| Créditos com `estudio` preenchido | 8,13% |
| Créditos com estúdio (Keywords Studios, Maximal Studio) lido como ator original | 45 |
| Créditos com endereço de internet dentro de `personagem` | 143 |
| Créditos sem ano | 1.404 |
| Dubladores com `situacao` desconhecida | 202 |
| Páginas com `status` fora da tabela de situação | 20 |
| Dubladores com `polo_exterior` igual a `BH` | 1 |
| Linhas de trabalho não lidas | 2.781 |
| Créditos repetidos removidos | 776 |
<!-- limitacoes:fim -->

## Licença e atribuição

Os dados são licenciados sob **CC BY-SA 3.0** (https://creativecommons.org/licenses/by-sa/3.0/), a mesma licença do texto da wiki de origem; o código que os gera, sob MIT.

Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de editores, sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom.

## Como citar

```bibtex
@dataset{dublagem_brasil_2026,
  title        = {Dublagem Brasil: créditos da dublagem brasileira},
  author       = {goul4rt},
  year         = {2026},
  note         = {Edição 2026-12. Dados extraídos da Dublapédia (https://dublagem.fandom.com), CC BY-SA 3.0},
  url          = {https://huggingface.co/datasets/snowlew/dublagem-brasil}
}
```

## Contato

Erros, sugestões e pedidos de correção: issues do repositório, https://github.com/goul4rt/dublagem-brasil/issues.

Criado e mantido por goul4rt: https://ogoulart.dev, https://github.com/goul4rt e https://br.linkedin.com/in/aroldo-barros. Para explorar os dados no navegador, sem instalar nada: https://dubladex.ogoulart.dev.
