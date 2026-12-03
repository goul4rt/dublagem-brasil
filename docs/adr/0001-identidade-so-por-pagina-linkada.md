# Obra e personagem só têm identidade quando a wiki linka uma página

Na wiki de origem, a maior parte das obras e dos personagens aparece como texto puro: 17 mil nomes de personagem se repetem em obras diferentes, e "Batman" sozinho tem dezenas de dubladores. Decidimos publicar duas tabelas simples (`creditos` e `dubladores`) e só afirmar identidade quando a linha de trabalho linka uma página (`obra_pagina`, `personagem_pagina`); onde é só texto, essas colunas ficam vazias.

A alternativa era criar tabelas de obra e de personagem com identificadores próprios, agrupando por nome. Isso afirmaria que dois créditos com o mesmo texto são a mesma coisa, o que a origem não diz, e depois de publicado um identificador errado não se corrige sem quebrar quem usa.

## Consequências

- Contar "personagens distintos" ou "obras distintas" por texto superestima ou funde casos; a ficha de dados avisa isso.
- Redublagem não é modelada: um personagem pode ter dois dubladores na mesma obra, e a única pista é a coluna `nota`.
