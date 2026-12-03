# Contribuindo

Obrigado pelo interesse. O dado vem da [Dublapédia](https://dublagem.fandom.com), então a maior contribuição é corrigir e completar as páginas lá; cada edição nova herda o que a comunidade escreveu.

## Reportar problemas

Abra uma issue com um destes rótulos:

- **dado**: um crédito veio errado. Diga o dublador, a linha (coluna `linha_original`) e o que era esperado. Se a wiki de origem está errada, corrija lá primeiro.
- **parser**: a wiki está certa e a leitura errou (personagem trocado, ator original que é estúdio, ano torto). Linhas que o parser não leu estão em `linhas-nao-lidas.csv`.
- **pessoa**: pedido de correção ou de retirada de dado de um dublador (ver `docs/adr/0002-dados-de-pessoa.md`).
- **docs** e **enhancement**: texto, exemplos, ideias de coluna ou de ferramenta.

## Pull requests

```bash
uv sync
make verificar   # testes + validação da edição em dist/
```

- Escreva o teste antes do código. Os testes usam wikitext inventado, com nomes fictícios; dado real da wiki não entra no git (`.cache/` e `dist/` ficam de fora).
- Português em nomes de módulo, colunas (sem acento), testes, commits e textos; vocabulário em `GLOSSARY.md`.
- Mudar a lista de colunas de `dubladores` exige rever `docs/adr/0002-dados-de-pessoa.md`. Mudar qualquer coluna exige atualizar `schema/datapackage.yaml`, que é a fonte única do dicionário.
- Números em README, ficha e relatório saem de `make relatorio`, nunca digitados.
- Commits curtos, no imperativo, com o escopo na frente: `parser: reordena anos invertidos`.

## Regras de rede

A única rede que o extrator usa é a API pública da wiki de origem, com o agente `dublagem-brasil/<versão>`, lotes de 50 páginas e uma requisição por segundo. Não mude isso sem abrir uma issue para discutir.

## Edições

Uma edição publicada é imutável. Correções do parser entram na edição seguinte; a publicação (`make publicar`) é ato do mantenedor.
