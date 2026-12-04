// Site estático do Dublagem Brasil, publicado como Worker só de assets (sem código de servidor).
// A pasta vem de `make site` (dist/site): `cf deploy dist/site`.
//
// Objeto puro, sem `defineConfig` de "cf/config": o helper só devolve o que recebe e importá-lo
// exigiria um package.json com o cf como dependência, num repositório que é todo Python.
export default {
  worker: {
    name: "dubladex",
    compatibilityDate: "2026-11-01",
    assets: {
      // /ator/nome/ serve ator/nome/index.html
      htmlHandling: "auto-trailing-slash",
      // Sem arquivo para o caminho: entrega a página inicial só em navegação do navegador.
      // O app.js lê o caminho e monta a busca ou a entidade que não ganhou página própria.
      notFoundHandling: "single-page-application",
    },
    domains: ["dubladex.ogoulart.dev"],
  },
};
