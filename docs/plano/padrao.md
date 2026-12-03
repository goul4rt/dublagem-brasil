# Padrão de repositório e de ficha

Forma copiada de datasets abertos conhecidos, consultados em 03/12/2026. Referência para as tarefas T1, T6 e T8 de `etapa-1.md`.

## De onde vem cada escolha

| Referência | O que copiamos |
|---|---|
| Modelo de ficha do Hugging Face (`huggingface_hub/templates/datasetcard_template.md`) | As seções da ficha e os metadados YAML |
| `wikimedia/wikipedia` (Hugging Face) | Edição datada; campos listados com tipo; licença herdada da origem |
| `RyokoAI/Fandom23K` (Hugging Face) | `license: cc-by-sa-3.0` para conteúdo de wiki do Fandom |
| `openfoodfacts/product-database` (Hugging Face) | Um Parquet por tabela, solto na raiz; seção de condições de reuso |
| `datasets/country-codes` (GitHub) | `datapackage.yml` como dicionário de dados validado; Makefile; arquivo de atribuição; seção de limitações conhecidas |
| `manami-project/anime-offline-database` (GitHub) | README que abre com os números da edição, depois tabela de arquivos e referência de campos; release datada |
| `kelvins/municipios-brasileiros` (GitHub) | README em português com exemplo de uso por formato; validação dos arquivos em CI |

## Licença

- **Dados**: CC BY-SA 3.0 Unported, a mesma do texto das wikis do Fandom (confirmado em fandom.com/licensing; a API da wiki de origem responde `CC-BY-SA`).
- **Código**: MIT.
- **Atribuição** (`ATTRIBUTION.md`, README e ficha): "Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de editores, sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom."

## Repositório (GitHub)

```
README.md            vitrine: números da edição, arquivos, dicionário, como usar, limitações, licença
AGENTS.md  CLAUDE.md
GLOSSARY.md
LICENSE              MIT, cobre o código
ATTRIBUTION.md       licença e crédito dos dados
Makefile             baixar, construir, validar, relatorio, testar, verificar, ajuda
pyproject.toml       uv; pacote em src/
schema/datapackage.yaml   dicionário de dados: fonte única de nomes, tipos e descrições das colunas
src/dublagem_brasil/      baixar, parser, dubladores, construir, validar, relatorio
tests/
docs/adr/  docs/plano/  docs/qualidade/<edição>.md
hf/README.md         ficha do dataset, do jeito que sobe para o Hugging Face
.cache/              bruto da wiki (fora do git)
dist/<edição>/       arquivos gerados (fora do git)
```

### Seções do README, nesta ordem

1. Uma frase do que é, com link para a ficha no Hugging Face e para a wiki de origem.
2. **Números da edição**: bloco gerado entre `<!-- numeros:inicio -->` e `<!-- numeros:fim -->`.
3. **Arquivos**: tabela com arquivo, conteúdo e formato.
4. **Dicionário de dados**: uma tabela por tabela do dataset, gerada do `datapackage.yaml`.
5. **Como usar**: três exemplos curtos (`datasets`, `pandas`, `sqlite3`), cada um respondendo a uma pergunta real.
6. **Limitações conhecidas**.
7. **Como regenerar**: os comandos `make`.
8. **Contribuindo** e **Apoie o projeto** (depois de Como regenerar, antes da licença; o apoio vem de `.github/FUNDING.yml`, igual ao `lgpd-skills`).
9. **Licença e atribuição**.

## Dataset (Hugging Face)

Arquivos soltos na raiz, e cada edição marcada com uma tag (`2026-12`), que também nomeia a release no GitHub:

```
README.md   creditos.parquet   dubladores.parquet   dublagem-brasil.sqlite
```

### Metadados da ficha

```yaml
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
- credits
- brazil
- wiki
source_datasets:
- original
configs:
- config_name: creditos
  data_files: creditos.parquet
  default: true
- config_name: dubladores
  data_files: dubladores.parquet
---
```

### Seções da ficha, nesta ordem

A ficha é em português e abre com um resumo de um parágrafo em inglês.

1. **Resumo** (inglês, depois português) e o bloco de números gerado.
2. **Origem**: wiki de origem, data da extração, link do repositório.
3. **Usos**: para que serve; e fora de escopo (síntese ou clonagem de voz, perfilar pessoas).
4. **Estrutura**: as duas tabelas, cada coluna com tipo e descrição, um exemplo de registro.
5. **Criação**: por que existe, como foi extraído e limpo, o que o parser descarta.
6. **Dados de pessoa**: o que entra e o que fica fora (`docs/adr/0002`).
7. **Vieses e limitações**: só entra quem tem página de dublador; identidade só por página linkada; redublagem não modelada; cobertura baixa de `estudio`; `situacao` vale para a data da extração.
8. **Contribuindo** e **Apoie o projeto** (depois de Como regenerar, antes da licença; o apoio vem de `.github/FUNDING.yml`, igual ao `lgpd-skills`).
9. **Licença e atribuição**.
9. **Como citar** e **contato** (issues do repositório).
