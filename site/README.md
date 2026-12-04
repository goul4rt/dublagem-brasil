# Site

Site estático para consultar o dataset, publicado na Cloudflare como Worker só de assets (`cloudflare.config.ts`, na raiz do repositório). Sem servidor, sem cadastro, sem rastreador.

Esta pasta guarda a parte fixa: `modelo.html` (casca de todas as páginas), `estilo.css`, `app.js`, `tema.js`, fontes e `amostra.json`. As páginas saem de `src/dublagem_brasil/paginas.py`.

## Como funciona

**Páginas estáticas.** O gerador lê os Parquet da edição e escreve uma página HTML completa por:

- dublador (todos);
- ator original com pelo menos 5 créditos;
- obra com pelo menos 10 créditos.

Na edição `2026-12` isso dá 18.530 páginas e 19.008 arquivos (com os cartões e o índice), abaixo do limite de 20.000 do plano gratuito. Se uma edição futura passar do limite, o gerador para com erro e pede um corte maior (`--min-ator`, `--min-obra`).

Cada página tem título, descrição, link canônico, JSON-LD e entra no `sitemap.xml`. A tabela vem inteira no HTML; o `app.js` só pagina e filtra no navegador, sem baixar dados.

**Explorador.** A busca (`/busca/?q=`) e as entidades sem página própria usam DuckDB-WASM. Com `notFoundHandling: "single-page-application"`, a Cloudflare entrega a página inicial para qualquer caminho sem arquivo (inclusive um dado que não existe, que volta como HTML com status 200); o `app.js` lê o caminho, baixa os Parquet de `/dados/<edição>/` (do próprio site, com cache de um ano) e monta a tela. Essas telas levam `noindex`.

**Endereços.** `/dublador/<slug>/`, `/ator/<slug>/`, `/obra/<slug>/`, `/busca/?q=termo`. O slug é o nome sem acento, em minúsculas, com hífen no lugar de espaço e pontuação. A mesma regra está em `paginas.py`, em `app.js` e numa macro SQL; os três batem nos 238 mil nomes da edição `2026-12`. Slugs com caracteres fora do ASCII (como `ranma-½`, 23 casos) não viram arquivo e ficam com o explorador. Endereços antigos com `#/` são redirecionados.

**Grafias.** Atores e obras com o mesmo slug viram uma página só: "Grey DeLisle" e "Grey Delisle" somam os créditos, e a página lista as grafias e quantos créditos cada uma tem. Nas tabelas, cada linha mostra a grafia como está no dado.

**Visual gerado no build** (`src/dublagem_brasil/visual.py`, sem JavaScript): monograma colorido de cada pessoa e obra (iniciais e cor vêm do slug, e a mesma regra está em `busca.js`); gráfico de créditos por ano em SVG, que deixa de fora anos impossíveis (como `8996`), destaca em âmbar anos isolados que costumam ser erro da wiki e diz quantos créditos ficaram de fora; na página do ator, o card da voz principal e a barra com a divisão entre as vozes.

**Busca instantânea e atalhos** (`busca.js`). Um índice só com nomes (`dados/<edição>/indice.json`, uns 770 KB, 290 KB comprimido) traz dubladores, atores originais e obras que têm página. A busca sugere enquanto se digita, sem baixar os 10 MB dos Parquet; "Buscar em tudo" leva à busca completa, que também acha personagens. Atalhos: `/` ou Ctrl/Cmd+K focam a busca, `T` alterna o tema.

**Tabelas.** Cada cabeçalho ordena a coluna (crescente, decrescente, original) e fica fixo no alto da tabela, que rola por dentro em telas largas. Células vazias vão sempre para o fim.

**Cartões de compartilhamento** (`src/dublagem_brasil/cartoes.py`, Pillow). O gerador cria PNGs 1200x630 para o início e para as 150 páginas mais acessadas de cada tipo (`--og-top`, 0 desliga); as outras páginas usam o cartão padrão. Nomes com caracteres que as fontes não têm ficam sem cartão próprio. Sem Pillow instalado, o gerador avisa e o site sai com o card simples (`uv sync --group site`).

**Transição de tema.** A troca claro/escuro espalha a cor nova a partir do botão (View Transitions API, sem dependência). Respeita "reduzir movimento".

**Período.** As fichas ignoram anos fora de 1900 até o ano seguinte ao atual (17 linhas na edição `2026-12`, erros de digitação na wiki como `8996`). As tabelas mostram o ano como está.

**Segurança.** O `_headers` gerado define CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy` e `Permissions-Policy`. Fora o próprio site, só são liberados o jsDelivr (o `.wasm` do DuckDB passa de 25 MiB, o limite por arquivo dos assets) e `extensions.duckdb.org` (extensão de Parquet). Todo texto dos dados é escapado; links para a wiki só saem se começam com `https://dublagem.fandom.com/`.

**Modo amostra.** Se o DuckDB-WASM não carregar, a busca usa `amostra.json`, uma amostra **fictícia**, e a página avisa. As páginas estáticas não dependem do DuckDB.

## Rodar localmente

```sh
make construir   # ou copie creditos.parquet e dubladores.parquet para dist/2026-12/
uv sync --group site   # Pillow, para os cartões de compartilhamento
make site
make previa      # http://localhost:8000, com os cabeçalhos e a página única da Cloudflare
```

## Publicação

O site vai ao ar com o CLI `cf` (`npm install --global cf`, Node 22.18 ou mais). O `cloudflare.config.ts` define o Worker `dubladex`, o tratamento de HTML e do fallback e o domínio `dubladex.ogoulart.dev`.

À mão, depois de `make site URL=https://dubladex.ogoulart.dev`:

```sh
cf auth login
cf deploy dist/site --dry-run   # valida sem enviar
cf deploy dist/site
```

O workflow `.github/workflows/site.yml` faz o mesmo a cada release, a cada push em `main` que mexa no site e à mão: baixa a edição do Hugging Face, roda os testes do gerador, gera o site e publica. Ele precisa dos segredos `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID` (Settings › Secrets and variables › Actions). O token edita Workers e, por causa do domínio, lê a zona e edita o DNS de `ogoulart.dev`. A variável `SITE_URL`, opcional, troca o endereço do sitemap e dos links canônicos.

Depois do primeiro deploy, cadastre o site no Google Search Console e envie o `sitemap.xml`.

## Nova edição

Os tamanhos dos Parquet em `ARQUIVOS`, no topo de `app.js`, servem só de estimativa para a barra de progresso. Confira se os exemplos em `EXEMPLOS` (`paginas.py`) ainda existem; se algum sumir, a página inicial simplesmente não o mostra.

## Catálogo de obras e dados extras

`/obras/` lista as obras com página, com gráficos feitos no build e filtros no navegador (`obras.js`, sobre
`/dados/<edição>/obras.json`). Sem JavaScript a lista e a paginação (`/obras/pagina/N/`) já vêm no HTML. As páginas
de lista da wiki ("Lista de Filmes e Especiais de ...") não são obras e ficam fora do catálogo.

A página de cada obra mostra sinopse, nota, gêneros, país e links para IMDb e TMDB quando há dados. Eles vêm de
`python -m dublagem_brasil.enriquecer <edição>` (TMDB e Wikidata, guardados em `data/enriquecimento.json`):

- Só vale resultado com o mesmo título (ou título original) e que não seja posterior à dublagem; na dúvida, a obra fica sem dados.
- A chave do TMDB fica em `TMDB_API_KEY` (`.env` ou segredo do GitHub). Sem ela, só o Wikidata roda.
- Entradas com mais de 90 dias são consultadas de novo (regra do TMDB para dados em cache). O workflow `site.yml` faz isso sozinho no dia 1 de cada mês.
- O IMDb entra só como link; nenhum dado dele é copiado. O rodapé traz o aviso e o logo exigidos pelo TMDB.
