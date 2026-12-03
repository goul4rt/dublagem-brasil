# De um dublador entram nome, nome completo, polo e situação

As páginas de dublador da wiki de origem trazem nascimento, família e redes sociais na maioria dos casos. Decidimos que a tabela `dubladores` tem uma lista fechada de colunas: `nome`, `nome_completo`, `polo`, `polos`, `situacao`, `pagina_url` e `revisao_id`. Nascimento, idade, família, nacionalidade, redes sociais e imagem ficam fora, e o wikitext bruto nunca é versionado nem publicado.

O critério é o que as análises e a busca precisam: quem é a pessoa, onde atua e se está em atividade. O resto é dado pessoal que não muda nenhuma resposta sobre créditos e que, publicado em formato tabular, fica muito mais fácil de cruzar do que espalhado em páginas de wiki.

## Consequências

- Um teste trava a lista de colunas; acrescentar uma coluna de pessoa exige rever esta nota.
- `situacao` vale para a data da extração, e cada edição carrega essa data.
- Análises por idade ou geração não são possíveis com o dataset.
