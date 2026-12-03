# Dublagem Brasil

Dataset aberto dos créditos da dublagem brasileira — quem dublou quem, em qual obra e em que ano —, extraído da [Dublapédia](https://dublagem.fandom.com) (a wiki da dublagem brasileira, no Fandom) e organizado em duas tabelas. A ficha do dataset fica no [Hugging Face](https://huggingface.co/datasets/goul4rt/dublagem-brasil) (ainda não publicada); este repositório guarda o pipeline que gera cada edição.

## Números da edição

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

## Arquivos

| Arquivo | Conteúdo | Formato |
|---|---|---|
| `creditos.parquet` | Um crédito por linha: um dublador fazendo um personagem em uma obra | Parquet (zstd) |
| `dubladores.parquet` | Um dublador por linha, com polo e situação | Parquet (zstd) |
| `dublagem-brasil.sqlite` | As duas tabelas, com índices em `dublador`, `obra` e `ator_original` | SQLite 3 |
| `linhas-nao-lidas.csv` | Linhas de trabalho que o parser não transformou em crédito, para auditoria | CSV |
| `edicao.json` | Resumo da edição (data da extração, contagens, textos de `status` não reconhecidos) | JSON |

Os arquivos de cada edição ficam em `dist/<edição>/` depois de `make construir`. O dicionário de dados abaixo vem de `schema/datapackage.yaml`, a fonte única de nomes, tipos e descrições.

## Dicionário de dados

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

## Como usar

Os exemplos rodam dentro da pasta do repositório, contra `dist/2026-12/`. A saída colada é a que os comandos imprimiram.

**Em quantos créditos Márcio Simões dublou Samuel L. Jackson?** (`datasets`)

```python
from datasets import load_dataset

creditos = load_dataset("parquet", data_files="dist/2026-12/creditos.parquet", split="train")
dubla = creditos.filter(lambda c: c["dublador"] == "Márcio Simões" and c["ator_original"] == "Samuel L. Jackson")
print(len(dubla), "créditos; o primeiro:", dubla[0]["obra"], "-", dubla[0]["personagem"])
```

```
87 créditos; o primeiro: Febre da Selva - Gator Purify
```

**Quem dublou Tom Hanks mais vezes?** (`pandas`)

```python
import pandas as pd

creditos = pd.read_parquet("dist/2026-12/creditos.parquet")
print(creditos[creditos.ator_original == "Tom Hanks"].dublador.value_counts().head(3))
```

```
dublador
Marco Ribeiro    62
Ézio Ramos        4
Garcia Júnior     3
Name: count, dtype: int64
```

**Quais dubladores falecidos têm mais créditos?** (`sqlite3`)

```python
import sqlite3

db = sqlite3.connect("dist/2026-12/dublagem-brasil.sqlite")
consulta = """SELECT d.nome, COUNT(*) FROM creditos c JOIN dubladores d ON d.nome = c.dublador
              WHERE d.situacao = 'falecido' GROUP BY d.nome ORDER BY 2 DESC LIMIT 3"""
for nome, n in db.execute(consulta):
    print(nome, n)
```

```
Júlio Chaves 1294
Antônio Moreno 849
Gileno Santoro 663
```

## Limitações conhecidas

O dado é o que os editores da wiki de origem escreveram, lido por um parser. Ele herda os erros e as lacunas da wiki e acrescenta os seus.

- Só entra quem tem página na categoria de dubladores da wiki de origem. Quem dubla e não tem página não aparece.
- Identidade só por página linkada: obra e personagem só têm identidade própria quando a wiki linka uma página para eles. Sem link, vale o texto escrito, e a mesma obra pode aparecer com grafias diferentes.
- Redublagem não é modelada: o rótulo de versão ("2ª Dublagem", "Redublagem") vai para `nota`, e dois créditos da mesma obra em versões diferentes não se distinguem por coluna própria.
- `estudio` tem cobertura baixa, porque a wiki só o registra em parte das linhas.
- `situacao` vale para a data da extração, e `polo` é o primeiro lugar listado, não o histórico do dublador.
- `ator_original` vem de cabeçalho, parênteses ou link da linha; estúdios que a wiki escreve no lugar do ator podem escapar da limpeza (Keywords Studios, Maximal Studio).
- Algumas linhas trazem endereço de internet dentro de `personagem`, e rótulos de versão podem sobrar no meio do papel.
- Quando o intervalo de anos vem de trás para frente na wiki, o parser o reordena; a linha original fica em `linha_original`.
- A grafia de `polo_exterior` é a da wiki, sem padronizar entre estado e país, e há ao menos um valor que é erro de grafia da origem (`BH`).
- Textos de `status` que a tabela de situação não conhece viram `desconhecido`.

As contagens que sustentam cada limitação saem da edição:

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

O relatório completo da edição está em `docs/qualidade/<edição>.md`.

## Como regenerar

```
make baixar                    # lê a API da wiki de origem para .cache/bruto (usa o cache se existir; FORCAR=1 rebaixa)
make construir EDICAO=2026-12  # gera dist/2026-12/
make validar EDICAO=2026-12    # confere os arquivos contra schema/datapackage.yaml e as invariantes
make relatorio EDICAO=2026-12  # relatório de qualidade e os blocos gerados deste README e da ficha
make testar                    # testes (wikitext inventado, nada de rede)
make publicar EDICAO=2026-12    # ensaio da publicação no GitHub e no Hugging Face (PUBLICA=1 envia; precisa de HUGGING_FACE no .env)
```

`make ajuda` lista todos os alvos. O projeto usa [uv](https://docs.astral.sh/uv/) e Python 3.12 ou mais novo. As decisões fechadas estão em `docs/adr/` e o vocabulário em `GLOSSARY.md`.

## Licença e atribuição

- **Dados**: CC BY-SA 3.0, a mesma licença do texto da wiki de origem.
- **Código**: MIT (`LICENSE`).

Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de editores, sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom. Detalhes em `ATTRIBUTION.md`.
