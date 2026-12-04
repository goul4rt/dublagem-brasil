// Redireciona dublapedia.com para o Dubladex (https://dubladex.ogoulart.dev).
//
// /wiki/<Título> vai para a página do dublador, do ator original ou da obra com o mesmo nome, se ela existir no
// sitemap do Dubladex (o site responde 200 a qualquer caminho, então só o sitemap diz o que existe). Sem página
// própria, cai na busca. O resto das páginas humanas vai para a página inicial.
//
// O wiki da VPS foi desligado em 2026-12-04 e este Worker não depende mais de origem nenhuma:
//   /robots.txt    é servido aqui (libera tudo, para os buscadores seguirem o redirecionamento)
//   GONE           /images/*, /api.php, /rest.php, /hit, /.well-known/* e qualquer método que não seja GET/HEAD
//                  respondem 410 (o wiki, as imagens e a API não existem mais)
// Todo o resto é redirecionado como descrito acima.
//
// STATUS é 302 enquanto se testa e vira 301 quando o redirecionamento estiver aprovado.
const DESTINO = "https://dubladex.ogoulart.dev";
const STATUS = 302; // vira 301 quando o redirecionamento estiver aprovado (e redeploy)
const GONE = [/^\/images\//, /^\/api\.php$/, /^\/rest\.php/, /^\/hit$/, /^\/\.well-known\//];
const ROBOTS = "User-agent: *\nAllow: /\n";
const TIPOS = ["dublador", "ator", "obra"];
const VALIDADE_MS = 60 * 60 * 1000;

// Igual a slug() em src/dublagem_brasil/paginas.py e em site/app.js.
export const slug = (s) =>
  String(s ?? "").toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "");

let paginas = null; // Set com os caminhos do sitemap, guardado enquanto o isolate vive
let carregadoEm = 0;

async function caminhosDoSitemap() {
  if (paginas && Date.now() - carregadoEm < VALIDADE_MS) return paginas;
  try {
    const r = await fetch(`${DESTINO}/sitemap.xml`, { cf: { cacheEverything: true, cacheTtl: 3600 } });
    if (!r.ok) throw new Error(`sitemap ${r.status}`);
    const texto = await r.text();
    const novo = new Set();
    for (const m of texto.matchAll(/<loc>https:\/\/dubladex\.ogoulart\.dev(\/[^<]*)<\/loc>/g)) novo.add(m[1]);
    if (novo.size > 1000) { paginas = novo; carregadoEm = Date.now(); }
  } catch { /* fica com o anterior ou sem lista: cai na busca */ }
  return paginas ?? new Set();
}

function tituloDe(url) {
  let t = null;
  if (url.pathname.startsWith("/wiki/")) t = url.pathname.slice(6);
  else if (url.pathname === "/index.php") t = url.searchParams.get("title");
  if (!t) return null;
  try { t = decodeURIComponent(t); } catch { /* fica como veio */ }
  return t.replace(/_/g, " ").trim() || null;
}

export async function destinoPara(url) {
  const titulo = tituloDe(url);
  if (!titulo || titulo.includes(":")) return `${DESTINO}/`; // Categoria:, Especial:, Dados:, Arquivo: e a raiz
  const s = slug(titulo);
  if (s) {
    const existentes = await caminhosDoSitemap();
    for (const tipo of TIPOS) if (existentes.has(`/${tipo}/${s}/`)) return `${DESTINO}/${tipo}/${s}/`;
  }
  return `${DESTINO}/busca/?q=${encodeURIComponent(titulo)}`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/robots.txt" && ["GET", "HEAD"].includes(request.method)) {
      return new Response(request.method === "HEAD" ? null : ROBOTS, { headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
    }
    if (!["GET", "HEAD"].includes(request.method) || GONE.some((p) => p.test(url.pathname))) {
      return new Response("Gone: o wiki da Dublapédia foi encerrado. Veja https://dubladex.ogoulart.dev\n", {
        status: 410, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" },
      });
    }
    const status = Number(env?.STATUS ?? STATUS) === 301 ? 301 : 302;
    return new Response(null, {
      status,
      headers: { Location: await destinoPara(url), "Cache-Control": "public, max-age=300", "X-Redirect-By": "dublapedia-redirect" },
    });
  },
};
