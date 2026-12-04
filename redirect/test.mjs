// node --test redirect/test.mjs
import test from "node:test";
import assert from "node:assert/strict";

const SITEMAP = `<urlset>${["/", "/dublador/marcio-simoes/", "/ator/samuel-l-jackson/", "/obra/one-piece/", "/obra/ana-maria/", "/dublador/ana-maria/"]
  .concat(Array.from({ length: 1200 }, (_, i) => `/obra/x-${i}/`))
  .map((p) => `<url><loc>https://dubladex.ogoulart.dev${p}</loc></url>`).join("")}</urlset>`;

const chamadas = [];
globalThis.fetch = async (alvo, init) => {
  const u = typeof alvo === "string" ? alvo : alvo.url;
  chamadas.push(u);
  if (u.endsWith("/sitemap.xml")) return new Response(SITEMAP);
  return new Response("origem", { status: 200, headers: { "x-origem": "vps" } });
};
const { default: w, slug } = await import("./worker.js");
const ir = (caminho, opts = {}, env = {}) => w.fetch(new Request(`https://dublapedia.com${caminho}`, opts), env);

test("slug igual ao do gerador", () => {
  assert.equal(slug("Márcio Simões"), "marcio-simoes");
  assert.equal(slug("Homem-Aranha: Sem Volta"), "homem-aranha-sem-volta");
  assert.equal(slug("  Samuel L. Jackson "), "samuel-l-jackson");
  assert.equal(slug("?"), "");
});

test("wiki de dublador, ator e obra vai para a página certa", async () => {
  assert.equal((await ir("/wiki/M%C3%A1rcio_Sim%C3%B5es")).headers.get("location"), "https://dubladex.ogoulart.dev/dublador/marcio-simoes/");
  assert.equal((await ir("/wiki/Samuel_L._Jackson")).headers.get("location"), "https://dubladex.ogoulart.dev/ator/samuel-l-jackson/");
  assert.equal((await ir("/wiki/One_Piece")).headers.get("location"), "https://dubladex.ogoulart.dev/obra/one-piece/");
  // o mesmo nome em dublador e em obra: o dublador vem primeiro
  assert.equal((await ir("/wiki/Ana_Maria")).headers.get("location"), "https://dubladex.ogoulart.dev/dublador/ana-maria/");
});

test("sem página própria cai na busca, e o resto vai para a inicial", async () => {
  assert.equal((await ir("/wiki/Fulano_Inexistente")).headers.get("location"), "https://dubladex.ogoulart.dev/busca/?q=Fulano%20Inexistente");
  assert.equal((await ir("/")).headers.get("location"), "https://dubladex.ogoulart.dev/");
  assert.equal((await ir("/wiki/Categoria:Anime")).headers.get("location"), "https://dubladex.ogoulart.dev/");
  assert.equal((await ir("/index.php?title=One_Piece&action=history")).headers.get("location"), "https://dubladex.ogoulart.dev/obra/one-piece/");
  assert.equal((await ir("/qualquer/coisa?x=1")).headers.get("location"), "https://dubladex.ogoulart.dev/");
});

test("status 301 por padrão e 302 só quando a variável pede", async () => {
  assert.equal((await ir("/wiki/One_Piece")).status, 301);
  assert.equal((await ir("/wiki/One_Piece", {}, { STATUS: "302" })).status, 302);
  assert.equal((await ir("/wiki/One_Piece", {}, { STATUS: "301" })).status, 301);
  assert.equal((await ir("/wiki/One_Piece", {}, { STATUS: "500" })).status, 301);
});

test("imagens, API e métodos que não são GET dão 410, sem tocar a origem", async () => {
  const antes = chamadas.length;
  for (const c of ["/images/social/abc/01.jpg", "/api.php?action=query&format=json", "/rest.php/v1/page/X", "/hit", "/.well-known/x"]) {
    const r = await ir(c);
    assert.equal(r.status, 410, c);
  }
  assert.equal((await ir("/wiki/One_Piece", { method: "POST", body: "x" })).status, 410);
  assert.equal((await ir("/api.php", { method: "POST", body: "x" })).status, 410);
  assert.equal(chamadas.length, antes, "nenhuma chamada à origem");
});

test("robots.txt é servido pelo próprio Worker e libera tudo", async () => {
  const r = await ir("/robots.txt");
  assert.equal(r.status, 200);
  assert.match(await r.text(), /Allow: \//);
  assert.equal((await ir("/robots.txt", { method: "HEAD" })).status, 200);
});

test("o sitemap é buscado uma vez e guardado", async () => {
  const antes = chamadas.filter((c) => c.endsWith("/sitemap.xml")).length;
  await ir("/wiki/One_Piece"); await ir("/wiki/Ana_Maria");
  assert.equal(chamadas.filter((c) => c.endsWith("/sitemap.xml")).length, antes);
});
