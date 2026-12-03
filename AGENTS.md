# Dublagem Brasil

Pipeline que gera o dataset aberto dos créditos da dublagem brasileira, extraído da wiki de origem (dublagem.fandom.com) pela API pública.

- **Vocabulário**: `GLOSSARY.md`. Código, colunas, testes e textos usam esses termos.
- **Decisões fechadas**: `docs/adr/`.
- **Trabalho em andamento**: `docs/plano/etapa-1.md`. Leia antes de qualquer tarefa; ele também é o registro de progresso.
- **Comandos**: `make ajuda`.

## Limites

- **Rede**: só leitura de `https://dublagem.fandom.com/api.php` e instalação de pacotes. O extrator se identifica sempre como `dublagem-brasil/<versão>` e consulta o cache antes da rede.
- **Commits locais; push e publicação só a pedido do dono**. A edição `2026-12` foi publicada em 03/12/2026 (GitHub `goul4rt/dublagem-brasil`, Hugging Face `snowlew/dublagem-brasil`, tag `2026-12`); edições publicadas são imutáveis. Publicar no GitHub ou no Hugging Face é ato do dono, pedido a cada vez. `make publicar` é só ensaio; `PUBLICA=1` envia e só roda quando o dono disser "publica". O token fica em `.env` (ignorado pelo git), nunca em arquivo versionado nem em mensagem.
- **Dado bruto mora em `.cache/`**, fora do git. Testes usam trechos de wikitext inventados, com nomes fictícios.
- **Pessoas**: de um dublador entram nome, nome completo, polo (UF ou `polo_exterior`) e situação (`docs/adr/0002`).
- **Só créditos em texto**: áudio, imagem e voz estão fora do projeto.
- **`~/orca/projects/dubladopedia` é só leitura**: fonte do parser e da base de referência.
- **Números** em README, ficha e relatório saem de comando, nunca digitados.

## Idioma

Português em nomes de módulo, colunas (sem acento), testes, mensagens de commit e textos.
