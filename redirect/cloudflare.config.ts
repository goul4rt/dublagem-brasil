// Worker que redireciona dublapedia.com para o Dubladex. Ver redirect/worker.js.
// Para desligar o redirecionamento, tire a linha de `triggers` e rode `cf deploy` de novo.
export default {
  worker: {
    name: "dublapedia-redirect",
    compatibilityDate: "2026-11-01",
    entrypoint: "./worker.js",
    triggers: [{ type: "fetch", pattern: "dublapedia.com/*", zone: "dublapedia.com" }],
  },
};
