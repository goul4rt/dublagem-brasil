# Atribuição e licença

## Dados

Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de editores, sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom.

Os arquivos de dados (`creditos.parquet`, `dubladores.parquet`, `dublagem-brasil.sqlite`, `linhas-nao-lidas.csv`) derivam do texto das páginas de dublador da wiki de origem e herdam a licença dela: [Creative Commons Atribuição-CompartilhaIgual 3.0 Não Adaptada](https://creativecommons.org/licenses/by-sa/3.0/deed.pt_BR) (CC BY-SA 3.0). Quem reutiliza os dados deve:

- creditar a Dublapédia e sua comunidade de editores, com o texto acima;
- indicar se fez alterações;
- distribuir o resultado sob a mesma licença ou uma compatível.

A página de cada dublador na wiki de origem registra o histórico de autoria; `dubladores.pagina_url` leva a ela e `dubladores.revisao_id` aponta a revisão lida.

## Código

O código deste repositório (`src/`, `tests/`, `Makefile`) é licenciado sob a licença MIT (arquivo `LICENSE`).

## Como o dado foi obtido

Leitura da API pública da wiki de origem (`https://dublagem.fandom.com/api.php`), com o agente `dublagem-brasil/<versão>`, lotes de 50 páginas, uma requisição por segundo e `maxlag=5`. A edição é uma cópia datada: a wiki muda, a edição não.
