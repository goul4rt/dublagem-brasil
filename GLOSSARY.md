# Dublagem Brasil

Dataset aberto dos créditos da dublagem brasileira, extraído da Dublapédia (wiki no Fandom). Este glossário fixa os termos usados no código, na ficha de dados e nas análises.

## Linguagem

### Origem

**Wiki de origem**:
A Dublapédia hospedada no Fandom (dublagem.fandom.com), de onde todo o conteúdo é extraído.
_Avoid_: Dublapédia (sozinho), Fandom, o site

**Espelho**:
A cópia da wiki de origem que rodou em dublapedia.com. Não é fonte do dataset.
_Avoid_: Dublapédia, o site, a wiki

**Edição**:
Uma publicação do dataset, datada pelo mês da extração e imutável depois de publicada.
_Avoid_: versão, snapshot, foto, release

**Linha de trabalho**:
Um item da lista de trabalhos na página de um dublador na wiki de origem. Uma linha de trabalho pode gerar vários créditos.
_Avoid_: linha, registro

### Créditos

**Crédito**:
Um dublador fazendo um personagem em uma obra. É a unidade do dataset.
_Avoid_: linha, trabalho, registro, papel

**Dublador**:
Pessoa com página na categoria de dubladores da wiki de origem.
_Avoid_: ator de voz, voz

**Obra**:
Filme, série, anime, jogo ou qualquer outra produção que recebeu dublagem.
_Avoid_: produção, título, filme

**Personagem**:
O papel dublado, como escrito na linha de trabalho. Só tem identidade própria quando a wiki de origem linka uma página para ele.
_Avoid_: papel

**Ator original**:
Quem fez o personagem na versão original da obra, em cena ou em voz. Pode ser também um dublador, inclusive o mesmo do crédito.
_Avoid_: intérprete original, seiyū, voz original

**Papel genérico**:
Crédito sem personagem definido, como "Vozes adicionais" ou "Coro".
_Avoid_: figuração, genérico

**Nota**:
Anotação crua que acompanha um crédito na wiki de origem, como "ep. 4", "1ª voz" ou "Redublagem".
_Avoid_: observação, detalhe

### Dubladores

**Polo**:
Lugar onde o dublador exerce a dublagem, como sigla da UF do primeiro lugar listado na wiki de origem (`SP`). Vazio quando esse lugar é fora do Brasil; aí vale o polo exterior.
_Avoid_: praça, cidade, base

**Polo exterior**:
Sigla de duas letras (estado ou país, como `FL` ou `AR`) do primeiro lugar listado quando ele é fora do Brasil. Nunca vem junto com o polo.
_Avoid_: polo estrangeiro, país

**Situação**:
Se o dublador está ativo, inativo ou falecido na data da extração.
_Avoid_: status
