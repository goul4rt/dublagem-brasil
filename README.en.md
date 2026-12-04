# Dublagem Brasil

> [Português](./README.md)

[![Data: CC BY-SA 3.0](https://img.shields.io/badge/data-CC%20BY--SA%203.0-lightgrey.svg)](./ATTRIBUTION.md)
[![Code: MIT](https://img.shields.io/badge/code-MIT-yellow.svg)](./LICENSE)
[![Explorar online](https://img.shields.io/badge/explorar-dubladex.ogoulart.dev-1b7246.svg)](https://dubladex.ogoulart.dev)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-dataset-orange.svg)](https://huggingface.co/datasets/snowlew/dublagem-brasil)
[![CI](https://github.com/goul4rt/dublagem-brasil/actions/workflows/ci.yml/badge.svg)](https://github.com/goul4rt/dublagem-brasil/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/goul4rt/dublagem-brasil)](https://github.com/goul4rt/dublagem-brasil/releases)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](./pyproject.toml)
[![Support on Ko-fi](https://img.shields.io/badge/support-Ko--fi-ff5e5b.svg)](https://ko-fi.com/ogoul4rt)

> **Open dataset of Brazilian dubbing credits**: which voice actor dubbed which character, in which work and year. Extracted from the [Dublapédia](https://dublagem.fandom.com) (the community wiki about Brazilian dubbing, hosted on Fandom) into two tables, `creditos` (credits) and `dubladores` (voice actors), as Parquet and SQLite. Column names and values are in Portuguese, as on the source wiki; this page explains them in English.

> **Explore it without installing anything:** [dubladex](https://dubladex.ogoulart.dev) lets you search voice actors, original actors, works and characters in the browser, with photos, posters and the cast of each work (the interface is in Portuguese).

Each edition is dated and immutable: the wiki changes, the edition does not. What matters to people who *use* the data, not only those who build it, is in the limitations and license sections.

## Contents

- [Edition numbers](#edition-numbers)
- [Files](#files)
- [Data dictionary](#data-dictionary)
- [How to use](#how-to-use)
- [Known limitations](#known-limitations)
- [How to regenerate](#how-to-regenerate)
- [Editions and automatic updates](#editions-and-automatic-updates)
- [How to cite](#how-to-cite)
- [Contributing](#contributing)
- [Support the project](#support-the-project)
- [License and attribution](#license-and-attribution)

## Edition numbers

<!-- numeros:inicio -->
|  |  |
|---|---|
| Edition | `2026-12`, extracted on 2026-12-03 |
| Credits | 265,133 |
| Voice actors | 3,867 |
| Distinct works | 38,256 |
| Distinct original actors | 58,470 |
| Credits with an original actor | 72.85% |
| Voice actors with a hub (Brazilian state or abroad) | 98.01% |
<!-- numeros:fim -->

## Files

| File | Content | Format |
|---|---|---|
| `creditos.parquet` | One credit per row: a voice actor dubbing a character in a work | Parquet (zstd) |
| `dubladores.parquet` | One voice actor per row, with hub (place of work) and status | Parquet (zstd) |
| `dublagem-brasil.sqlite` | Both tables, with indexes on `dublador`, `obra` and `ator_original` | SQLite 3 |
| `linhas-nao-lidas.csv` | Work lines the parser could not turn into credits, for auditing | CSV |
| `edicao.json` | Edition summary (extraction date, counts, unrecognised `status` texts) | JSON |

Each edition's files land in `dist/<edition>/` after `make construir`. The data dictionary below comes from `schema/datapackage.yaml`, the single source for column names, types and descriptions.

## Data dictionary

<!-- dicionario:inicio -->
### `creditos`

| Column | Type | Required | Filled | Description |
|---|---|---|---:|---|
| `dublador` | string | yes | 100.00% | Title of the voice actor's page on the source wiki. Key to `dubladores.nome`. |
| `obra` | string | yes | 100.00% | Dubbed work. The title of the linked page, or the line's text when there is no link. |
| `obra_pagina` | string | no | 99.40% | Title of the work's page on the source wiki. Empty when the work appears only as text. |
| `ano_ini` | integer | no | 99.47% | First year of the dubbing. Empty when the line has no year. |
| `ano_fim` | integer | no | 91.87% | Last year of the dubbing. Empty when the work is still airing ("Presente") or the line has no year. |
| `personagem` | string | no | 99.66% | Dubbed role as written on the wiki. Empty when the line only states the version ("2ª Dublagem"). |
| `personagem_pagina` | string | no | 7.23% | Title of the character's page. Empty when the character has no link. |
| `ator_original` | string | no | 72.85% | Actor who played the role in the original, when the wiki states it by heading, parentheses or link. |
| `generico` | integer | no | 100.00% | 1 for a credit with no defined character ("Vozes adicionais", "Coro", a version label); 0 otherwise. |
| `nota` | string | no | 7.46% | Remark on the line, such as "ep. 79", the version label or the suffix of "Vozes adicionais". |
| `estudio` | string | no | 8.13% | Dubbing studio, when the line links it. Low coverage. |
| `secao` | string | no | 99.86% | Heading of the page section where the credit appears ("Filmes", "Séries"), as written on the wiki. |
| `linha_original` | string | yes | 100.00% | The page's work line, in the original wikitext, that the credit came from. Use it to audit the parsing. |

### `dubladores`

| Column | Type | Required | Filled | Description |
|---|---|---|---:|---|
| `nome` | string | yes | 100.00% | Title of the voice actor's page on the source wiki. Key of `creditos.dublador`. |
| `nome_completo` | string | no | 53.79% | Full name, when the infobox gives it. |
| `polo` | string | no | 91.93% | Brazilian state (UF) where the actor works: that of the first place listed. Empty when the first place is not Brazilian or there is none. |
| `polo_exterior` | string | no | 6.08% | State or country code abroad (FL, CA, AR) of the first place listed, as written on the wiki. Never filled together with `polo`. |
| `polos` | string | no | 98.19% | All places of work listed, separated by "; ", as written on the wiki. |
| `situacao` | string | yes | 100.00% | Status on the extraction date, read from the infobox `status` field: ativo (active), inativo (inactive), falecido (deceased) or desconhecido (unknown). |
| `pagina_url` | string | yes | 100.00% | Address of the voice actor's page on the source wiki. |
| `revisao_id` | integer | yes | 100.00% | Revision of the page at extraction time. |
<!-- dicionario:fim -->

Glossary of the Portuguese terms: *dublador* = voice actor; *obra* = work (film, series, anime, game); *personagem* = character (role); *ator original* = actor of the original version; *polo* = state where the actor works; *situação* = active/inactive/deceased status; *redublagem* = redubbing.

## How to use

**Load straight from Hugging Face**, with nothing to download by hand:

```python
from datasets import load_dataset

creditos = load_dataset("snowlew/dublagem-brasil", "creditos", split="train")
print(creditos)
```

```
Dataset({
    features: ['dublador', 'obra', 'obra_pagina', 'ano_ini', 'ano_fim', 'personagem', 'personagem_pagina', 'ator_original', 'generico', 'nota', 'estudio', 'secao', 'linha_original'],
    num_rows: 265133
})
```

For the voice-actor table, replace `"creditos"` with `"dubladores"`. The examples below run inside the repository folder, against `dist/2026-12/` (after `make construir`). The pasted output is what the commands printed.

**In how many credits did Márcio Simões voice Samuel L. Jackson?** (`datasets`)

```python
from datasets import load_dataset

creditos = load_dataset("parquet", data_files="dist/2026-12/creditos.parquet", split="train")
dubla = creditos.filter(lambda c: c["dublador"] == "Márcio Simões" and c["ator_original"] == "Samuel L. Jackson")
print(len(dubla), "créditos; o primeiro:", dubla[0]["obra"], "-", dubla[0]["personagem"])
```

```
87 créditos; o primeiro: Febre da Selva - Gator Purify
```

**Who voiced Tom Hanks most often?** (`pandas`)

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

**Which deceased voice actors have the most credits?** (`sqlite3`)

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

## Known limitations

The data is what the editors of the source wiki wrote, read by a parser. It inherits the wiki's errors and gaps and adds its own.

- Only people with a page in the source wiki's voice-actor category are included. Anyone who dubs but has no page is missing.
- Identity only through linked pages: a work or character has an identity of its own only when the wiki links a page for it. Without a link the written text is used, and the same work may appear under different spellings.
- Redubbing is not modelled: the version label ("2ª Dublagem", "Redublagem") goes to `nota`, and two credits for the same work in different versions have no column of their own to tell them apart.
- `estudio` (studio) has low coverage, because the wiki records it on only part of the lines.
- `situacao` holds on the extraction date, and `polo` is the first place listed, not the actor's history.
- `ator_original` comes from a heading, parentheses or a link on the line; studios that the wiki writes in place of the actor may slip through the cleaning (Keywords Studios, Maximal Studio).
- Some lines carry a web address inside `personagem`, and version labels may be left in the middle of the role.
- When the wiki writes a year range backwards, the parser reorders it; the original line stays in `linha_original`.
- The spelling of `polo_exterior` is the wiki's, with no standardisation between state and country, and at least one value is a spelling error in the source (`BH`).
- `status` texts the status table does not know become `desconhecido` (unknown).

The counts behind each limitation come from the edition itself:

<!-- limitacoes:inicio -->
| What it measures | How many |
|---|---:|
| Voice actors with a page and no credits | 34 |
| Credits with `personagem_pagina` filled | 7.23% |
| Credits with `obra_pagina` filled | 99.40% |
| Credits with a version label in `nota` (redubbing is not modelled) | 2,329 |
| Credits with a version label in the middle of `personagem` | 210 |
| Credits with `estudio` filled | 8.13% |
| Credits where a studio (Keywords Studios, Maximal Studio) was read as the original actor | 45 |
| Credits with a web address inside `personagem` | 143 |
| Credits without a year | 1,404 |
| Voice actors with unknown `situacao` | 202 |
| Pages with a `status` outside the status table | 20 |
| Voice actors with `polo_exterior` equal to `BH` | 1 |
| Work lines not read | 2,781 |
| Duplicate credits removed | 776 |
<!-- limitacoes:fim -->

The full report for the edition is in `docs/qualidade/<edition>.md`.

## How to regenerate

```
make baixar                    # reads the source wiki's API into .cache/bruto (uses the cache if present; FORCAR=1 downloads again)
make construir EDICAO=2026-12  # builds dist/2026-12/
make validar EDICAO=2026-12    # checks the files against schema/datapackage.yaml and the invariants
make relatorio EDICAO=2026-12  # quality report and the generated blocks of the READMEs and the dataset card
make testar                    # tests (invented wikitext, no network)
make changelog EDICAO=2026-12  # adds the edition to CHANGELOG.md (ANTERIOR=<folder> for the diff)
make semanal                   # the weekly job, by hand: reads the wiki and compares with the latest published edition
make publicar EDICAO=2026-12   # dry run of publishing to GitHub and Hugging Face (PUBLICA=1 sends; needs HUGGING_FACE in .env)
make preservar EDICAO=2026-12  # dry run of the Internet Archive copy (ENVIA=1 sends; needs IA_ACCESS_KEY and IA_SECRET_KEY in .env)
```

`make ajuda` lists every target. The project uses [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer. Settled decisions are in `docs/adr/` (in Portuguese) and the vocabulary is in `GLOSSARY.md`.

## Editions and automatic updates

One edition per month, dated and immutable. The [CHANGELOG.md](./CHANGELOG.md) (in Portuguese) lists, edition by edition, what changed in the data and in the parser.

Every Monday a GitHub Actions job ([`semanal.yml`](./.github/workflows/semanal.yml)) reads the source wiki, builds the candidate edition and compares it with the latest published one. When the difference is relevant it opens or updates an issue with the summary and keeps the files as an artifact for 14 days. **The job never publishes**: the maintainer decides. To keep a copy outside GitHub and Hugging Face, `make preservar` sends the edition to the Internet Archive.

## How to cite

GitHub shows a "Cite this repository" button from [`CITATION.cff`](./CITATION.cff). In BibTeX:

```bibtex
@dataset{dublagem_brasil_2026,
  title  = {Dublagem Brasil: créditos da dublagem brasileira},
  author = {goul4rt},
  year   = {2026},
  note   = {Edition 2026-12. Data extracted from the Dublapédia (https://dublagem.fandom.com), CC BY-SA 3.0},
  url    = {https://huggingface.co/datasets/snowlew/dublagem-brasil}
}
```

Please also credit the [Dublapédia](https://dublagem.fandom.com) and its community of editors, where the data comes from.

## Contributing

- **Wrong data**: if a credit is wrong on the source wiki, fix it there, on the voice actor's own page; the next edition inherits the fix. If the parser is at fault (the wiki is right and the dataset is wrong), open an [issue](https://github.com/goul4rt/dublagem-brasil/issues) with the page, the original line (`linha_original` column) and what was expected.
- **Code**: see [CONTRIBUTING.md](./CONTRIBUTING.md). Run `make verificar` before opening a PR.
- **People**: anyone listed who wants a correction or removal can open an issue (there is a dedicated template); security problems go through the private report described in [SECURITY.md](./SECURITY.md). What personal data is kept is set in `docs/adr/0002-dados-de-pessoa.md`.

## Support the project

The dataset is free and open. If it helped you and you want to help maintain it and publish the next editions, you can support it on [Ko-fi](https://ko-fi.com/ogoul4rt). Supporting unlocks nothing extra: the data is the same for everyone. And the best help is still fixing and completing pages on the [Dublapédia](https://dublagem.fandom.com), where everything comes from.

## License and attribution

- **Data**: CC BY-SA 3.0, the same license as the source wiki's text.
- **Code**: MIT (`LICENSE`).

Created and maintained by [goul4rt](https://ogoulart.dev) ([site](https://ogoulart.dev), [GitHub](https://github.com/goul4rt), [LinkedIn](https://br.linkedin.com/in/aroldo-barros)).

Content extracted from the Dublapédia (https://dublagem.fandom.com), written by its community of editors, under CC BY-SA 3.0. This dataset is not affiliated with the Dublapédia or Fandom. Details in `ATTRIBUTION.md`.
