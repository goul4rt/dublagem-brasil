# Segurança e privacidade

## Reportar uma vulnerabilidade

Se você achou uma falha no código (por exemplo, no extrator, no validador ou nas rotinas de publicação), **não abra uma issue pública**. Use o relato privado do GitHub: aba **Security** do repositório → **Report a vulnerability**.

Respondemos assim que possível. O projeto não guarda senhas, tokens nem dados de usuários; o único segredo é o token de publicação do mantenedor, que fica fora do repositório.

## Dados de pessoas

O dataset traz, de cada dublador, nome, nome completo, polo (lugar de atuação) e situação, todos informados publicamente na página dele na wiki de origem. Nascimento, família, redes sociais e imagem ficam de fora (`docs/adr/0002-dados-de-pessoa.md`).

Se você aparece no dataset e quer **corrigir** ou **retirar** algum dado, abra uma issue com o modelo "Pedido de correção ou retirada de pessoa". Para retirada, vale também ajustar ou apagar a informação na própria página da wiki de origem, porque a próxima edição a relê de lá.

## Versões atendidas

Corrigimos a edição mais recente e o código da branch `main`. Edições publicadas são imutáveis; uma correção entra na edição seguinte.
