// Dublagem Brasil no navegador.
//
// Dois modos:
// - Página estática (gerada por dublagem_brasil.paginas): o conteúdo já vem no HTML. Aqui só
//   ligamos filtros, "Mostrar mais" e o tema. Nada de DuckDB, nada de download.
// - Explorador: busca e entidades sem página própria. O Cloudflare Pages entrega a página
//   inicial para caminhos que não existem; o app lê o caminho, baixa os dados e consulta com
//   DuckDB-WASM.

const EDICAO = document.body.dataset.edicao || '2026-12';
const DATASET = 'https://huggingface.co/datasets/snowlew/dublagem-brasil';
const ARQUIVOS_HF = `${DATASET}/resolve/${EDICAO}/`;
const PASTA_EDICAO = `${DATASET}/tree/${EDICAO}`;
const WIKI = 'https://dublagem.fandom.com/';
const DUCKDB_VERSAO = '1.33.1-dev57.0';
const DUCKDB_ESM = `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${DUCKDB_VERSAO}/+esm`;
// Tamanhos da edição 2026-12, usados se o servidor não informar Content-Length.
const ARQUIVOS = [
  { nome: 'creditos.parquet', bytes: 10243495 },
  { nome: 'dubladores.parquet', bytes: 116630 },
];
const POR_PAGINA = 200;
const PAPEIS_INICIAIS = 50;
const VOZES_INICIAIS = 30;
const LIMITE_BUSCA = 20;
// Anos fora desta faixa são erros de digitação na wiki (ex.: 8996). Ficam na tabela,
// mas não entram no cálculo de período. Mesma regra do gerador.
const ANO_MIN = 1900;
const ANO_MAX = new Date().getFullYear() + 1;
const TIPOS = ['dublador', 'ator', 'obra'];

const $app = document.getElementById('app');
const $aviso = document.getElementById('aviso');
let api = null;
let pronto = false;
let bilhete = 0; // descarta respostas de navegações anteriores
let primeiraTela = true;

/* ---------- utilitários ---------- */

const nf = new Intl.NumberFormat('pt-BR');
const pf = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 0 });
const num = (n) => (n == null ? '—' : nf.format(n));
// Abaixo de 0,5% mostra "<1%" em vez de um "0%" enganoso. Igual a pct() no gerador.
const pct = (x) => (x > 0 && x < 0.005 ? '<1%' : pf.format(x));
const plural = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0); // ordem binária, igual à do DuckDB e do Python

// Mesma regra de slug() e norm() em dublagem_brasil/paginas.py e das macros SQL abaixo.
function slug(s) {
  return String(s ?? '').toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '');
}
const norm = (s) => slug(s).replace(/-/g, ' ');

function h(tag, props, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const f of filhos.flat(Infinity)) {
    if (f == null || f === false) continue;
    el.append(f instanceof Node ? f : String(f));
  }
  return el;
}

const caminhoPara = (tipo, s) => `/${tipo}/${encodeURIComponent(s)}/`;
const caminhoBusca = (t) => `/busca/?q=${encodeURIComponent(t)}`;
function link(tipo, nome, texto = nome) {
  const s = slug(nome);
  return s ? h('a', { href: caminhoPara(tipo, s) }, texto) : texto;
}
// Só aceita endereços da wiki de origem.
function linkWiki(url, texto) {
  if (typeof url !== 'string' || !url.startsWith(WIKI)) return null;
  return h('a', { href: url, rel: 'noopener', target: '_blank' }, texto);
}
const urlObraNaWiki = (pagina) => (pagina ? `${WIKI}wiki/${encodeURIComponent(pagina.replaceAll(' ', '_'))}` : null);

function anos(ini, fim) {
  if (ini == null) return '—';
  if (fim == null) return `${ini}–presente`;
  if (fim === ini) return String(ini);
  return `${ini}–${fim}`;
}
function periodo(ini, fim) {
  if (ini == null) return '—';
  if (fim == null || fim === ini) return String(ini);
  return `${ini}–${fim}`;
}
const anoOk = (a) => a != null && a >= ANO_MIN && a <= ANO_MAX;
function listaPt(itens) {
  return itens.length <= 1 ? itens.join('') : `${itens.slice(0, -1).join(', ')} e ${itens.at(-1)}`;
}

/* ---------- rotas ---------- */

function lerRota() {
  const partes = location.pathname.split('/').filter(Boolean);
  const dec = (s) => { try { return decodeURIComponent(s); } catch { return s; } };
  if (!partes.length) return { tipo: 'inicio', chave: '' };
  if (partes[0] === 'busca' && partes.length === 1) return { tipo: 'busca', chave: '', termo: new URLSearchParams(location.search).get('q') || '' };
  if (TIPOS.includes(partes[0]) && partes.length === 2) return { tipo: partes[0], chave: dec(partes[1]) };
  return { tipo: 'desconhecida', chave: '' };
}

// Endereços antigos com #/ (primeira versão do site) viram caminhos.
function enderecoAntigo() {
  if (!location.hash.startsWith('#/')) return null;
  const [tipo, ...resto] = location.hash.slice(2).split('/');
  let arg = resto.join('/');
  try { arg = decodeURIComponent(arg); } catch { /* fica como veio */ }
  if (tipo === 'busca' && arg) return caminhoBusca(arg);
  if (TIPOS.includes(tipo) && slug(arg)) return caminhoPara(tipo, slug(arg));
  return '/';
}

/* ---------- modo estático ---------- */

// Paginação e filtro sobre as linhas que já vieram no HTML.
function controlarTabela(bloco) {
  const inicial = Number(bloco.dataset.paginada) || POR_PAGINA;
  const [um, varios] = (bloco.dataset.unidade || 'crédito|créditos').split('|');
  const linhas = [...bloco.querySelectorAll('tbody tr')];
  const status = bloco.querySelector('.status-tabela');
  const botao = bloco.querySelector('button.mais');
  let limite = inicial;
  let filtro = () => true;
  function aplicar(focar = false) {
    let total = 0;
    for (const tr of linhas) {
      const ok = filtro(tr);
      if (ok) total++;
      tr.hidden = !(ok && total <= limite);
    }
    const vis = Math.min(total, limite);
    status.textContent = total === 0 ? 'Nenhum crédito com esse filtro.'
      : vis < total ? `Mostrando ${num(vis)} de ${plural(total, um, varios)}.` : `${plural(total, um, varios)}.`;
    botao.hidden = vis >= total;
    if (focar && botao.hidden) status.focus();
  }
  botao.addEventListener('click', () => { limite += POR_PAGINA; aplicar(true); });

  // Ordenação por coluna: reordena as linhas no DOM e a paginação segue a nova ordem.
  const corpo = bloco.querySelector('tbody');
  const original = [...linhas];
  const colador = new Intl.Collator('pt-BR', { numeric: true, sensitivity: 'base' });
  const vazio = (t) => t === '' || t === '—' || t === 'sem personagem definido';
  function ordenar(coluna, tipo, dir) {
    const chave = (tr) => {
      const t = tr.children[coluna]?.textContent.trim() ?? '';
      if (vazio(t)) return null;
      return tipo === 'num' ? parseInt(t, 10) : t;
    };
    const base = dir === 0 ? original : [...original].sort((a, b) => {
      const x = chave(a); const y = chave(b);
      if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1; // sem valor vai sempre para o fim
      const r = tipo === 'num' ? x - y : colador.compare(x, y);
      return dir * r;
    });
    linhas.splice(0, linhas.length, ...base);
    corpo.append(...linhas);
    limite = inicial;
    aplicar();
  }
  aplicar();
  return { filtrar(f) { filtro = f; limite = inicial; aplicar(); }, ordenar };
}

// Cada cabeçalho vira um botão: 1º clique ordena crescente, 2º decrescente, 3º volta à ordem original.
function ligarOrdenacao(bloco, ctl) {
  const cabecalhos = [...bloco.querySelectorAll('thead th[data-ord]')];
  cabecalhos.forEach((th, i) => {
    const rotulo = th.textContent;
    const botao = h('button', { type: 'button', class: 'ordena' }, rotulo, h('span', { class: 'seta', 'aria-hidden': 'true' }));
    th.replaceChildren(botao);
    botao.addEventListener('click', () => {
      const atual = th.getAttribute('aria-sort');
      const dir = atual === 'ascending' ? -1 : atual === 'descending' ? 0 : 1;
      cabecalhos.forEach((o) => o.removeAttribute('aria-sort'));
      if (dir) th.setAttribute('aria-sort', dir === 1 ? 'ascending' : 'descending');
      ctl.ordenar(i, th.dataset.ord, dir);
    });
  });
}

function ativarEstatico() {
  const controles = new Map();
  for (const bloco of document.querySelectorAll('[data-paginada]')) {
    const ctl = controlarTabela(bloco);
    controles.set(bloco, ctl);
    ligarOrdenacao(bloco, ctl);
  }

  for (const lista of document.querySelectorAll('ol[data-vozes]')) {
    const n = Number(lista.dataset.vozes);
    const itens = [...lista.children];
    const botao = lista.parentElement.querySelector('[data-mostrar-vozes]');
    if (!botao) continue;
    itens.slice(n).forEach((li) => { li.hidden = true; });
    botao.addEventListener('click', () => { itens.forEach((li) => { li.hidden = false; }); botao.hidden = true; itens[n]?.querySelector('a')?.focus(); });
  }

  const secao = document.querySelector('[data-filtravel]');
  if (secao) {
    const ctl = controles.get(secao.querySelector('[data-paginada]'));
    const campo = secao.querySelector('#filtro-texto');
    const seletor = secao.querySelector('#filtro-secao');
    const botoes = [...document.querySelectorAll('.botao-linha[data-secao]')];
    const marcar = () => botoes.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.secao === seletor.value)));
    const filtrar = () => {
      const t = norm(campo.value);
      const s = seletor.value;
      ctl.filtrar((tr) => (!t || tr.dataset.busca.includes(t)) && (s === '*' || tr.dataset.secao === s));
      marcar();
    };
    let espera;
    campo.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(filtrar, 150); });
    seletor.addEventListener('change', filtrar);
    for (const b of botoes) {
      b.addEventListener('click', () => { seletor.value = seletor.value === b.dataset.secao ? '*' : b.dataset.secao; filtrar(); });
    }
  }
}

/* ---------- camada de dados: DuckDB-WASM ---------- */

async function abrirDuckDB(duckdb) {
  const bundle = await duckdb.selectBundle(duckdb.getJsDelivrBundles());
  // O worker vem de outro domínio (jsDelivr); um Blob local contorna a regra de mesma origem.
  const urlWorker = URL.createObjectURL(
    new Blob([`importScripts("${bundle.mainWorker}");`], { type: 'text/javascript' })
  );
  const worker = new Worker(urlWorker);
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
  await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
  URL.revokeObjectURL(urlWorker);
  return db;
}

async function baixarArquivos(aoProgresso, sinal) {
  const recebidos = ARQUIVOS.map(() => 0);
  const totais = ARQUIVOS.map((a) => a.bytes);
  const avisar = () => aoProgresso(recebidos.reduce((s, x) => s + x, 0), totais.reduce((s, x) => s + x, 0));
  return Promise.all(ARQUIVOS.map(async (arq, i) => {
    const resp = await fetch(`/dados/${EDICAO}/${arq.nome}`, { signal: sinal });
    if (!resp.ok) throw new Error(`${arq.nome}: HTTP ${resp.status}`);
    const informado = Number(resp.headers.get('content-length'));
    if (informado > 0) totais[i] = informado;
    if (!resp.body) {
      const b = new Uint8Array(await resp.arrayBuffer());
      recebidos[i] = b.length; avisar();
      return b;
    }
    const leitor = resp.body.getReader();
    const partes = [];
    for (;;) {
      const { done, value } = await leitor.read();
      if (done) break;
      partes.push(value);
      recebidos[i] += value.length;
      avisar();
    }
    const tudo = new Uint8Array(recebidos[i]);
    let pos = 0;
    for (const p of partes) { tudo.set(p, pos); pos += p.length; }
    return tudo;
  }));
}

function paraObjetos(tabela) {
  return tabela.toArray().map((linha) => {
    const o = linha.toJSON();
    for (const k in o) {
      const v = o[k];
      if (typeof v === 'bigint') o[k] = Number(v);
      else if (v && typeof v === 'object' && typeof v.toArray === 'function') o[k] = Array.from(v);
    }
    return o;
  });
}

async function criarApiDuckDB(db, [bufCreditos, bufDubladores]) {
  await db.registerFileBuffer('creditos.parquet', bufCreditos);
  await db.registerFileBuffer('dubladores.parquet', bufDubladores);
  const con = await db.connect();

  // slug(): chave dos endereços. norm(): texto de busca. Mesmas regras do gerador em Python.
  // Atores e obras são agrupados pelo slug; "nomes" guarda a grafia mais usada de cada grupo.
  // linha_original fica de fora para poupar memória.
  await con.query(`
    CREATE MACRO slug(s) AS trim(regexp_replace(strip_accents(lower(coalesce(s, ''))), '[^\\p{L}\\p{N}]+', '-', 'g'), '-');
    CREATE MACRO norm(s) AS replace(slug(s), '-', ' ');

    CREATE TABLE creditos AS
    SELECT dublador, obra, obra_pagina, ano_ini, ano_fim, personagem, ator_original, generico, nota, estudio, secao,
           slug(dublador) AS dublador_s, slug(obra) AS obra_s, slug(ator_original) AS ator_s,
           concat_ws(' ', norm(obra), nullif(norm(personagem), ''), nullif(norm(ator_original), '')) AS busca_n,
           norm(personagem) AS personagem_n
    FROM read_parquet('creditos.parquet');

    CREATE TABLE dubladores AS
    SELECT *, slug(nome) AS slug, norm(nome) AS nome_n, norm(nome_completo) AS nome_completo_n
    FROM read_parquet('dubladores.parquet');

    CREATE TABLE grafias AS
    SELECT 'ator' AS tipo, ator_s AS slug, ator_original AS nome, count(*) AS n FROM creditos WHERE ator_s <> '' GROUP BY ALL
    UNION ALL
    SELECT 'obra', obra_s, obra, count(*) FROM creditos WHERE obra_s <> '' GROUP BY ALL;

    CREATE TABLE nomes AS
    SELECT tipo, slug, first(nome ORDER BY n DESC, nome) AS nome FROM grafias GROUP BY tipo, slug;

    CREATE TABLE atores AS
    SELECT a.*, nm.nome FROM (
      SELECT ator_s AS slug, replace(ator_s, '-', ' ') AS nome_n, count(*) AS creditos, count(DISTINCT dublador) AS dubladores
      FROM creditos WHERE ator_s <> '' GROUP BY 1
    ) a JOIN nomes nm ON nm.tipo = 'ator' AND nm.slug = a.slug;

    CREATE TABLE obras AS
    SELECT o.*, nm.nome FROM (
      SELECT obra_s AS slug, replace(obra_s, '-', ' ') AS nome_n, count(*) AS creditos, count(DISTINCT dublador) AS dubladores,
             min(ano_ini) FILTER (WHERE ano_ini BETWEEN ${ANO_MIN} AND ${ANO_MAX}) AS ano
      FROM creditos WHERE obra_s <> '' GROUP BY 1
    ) o JOIN nomes nm ON nm.tipo = 'obra' AND nm.slug = o.slug;

    CREATE TABLE total_dublador AS SELECT dublador_s AS slug, count(*) AS creditos FROM creditos GROUP BY 1;
  `);
  await db.dropFile('creditos.parquet');
  await db.dropFile('dubladores.parquet');

  // Uma consulta por vez na mesma conexão.
  let fila = Promise.resolve();
  function q(sql, ...params) {
    const tarefa = fila.then(async () => {
      if (!params.length) return paraObjetos(await con.query(sql));
      const st = await con.prepare(sql);
      try { return paraObjetos(await st.query(...params)); }
      finally { await st.close(); }
    });
    fila = tarefa.catch(() => {});
    return tarefa;
  }
  const lim = (n) => Math.max(1, Math.floor(Number(n) || POR_PAGINA));
  const comTotal = (linhas) => ({ itens: linhas, total: linhas.length ? linhas[0].total : 0 });
  const PERIODO = `
    min(ano_ini) FILTER (WHERE ano_ini BETWEEN ${ANO_MIN} AND ${ANO_MAX}) AS ini,
    max(coalesce(ano_fim, ano_ini)) FILTER (WHERE coalesce(ano_fim, ano_ini) BETWEEN ${ANO_MIN} AND ${ANO_MAX}) AS fim`;
  const grafias = (tipo, s) => q(`SELECT nome, n FROM grafias WHERE tipo = $1 AND slug = $2 ORDER BY n DESC, nome`, tipo, s);

  return {
    async busca(termo) {
      const P = `WITH p AS (SELECT norm($1) AS q)`;
      const dubladores = await q(`${P}
        SELECT d.nome, d.nome_completo, d.polo, d.polo_exterior, coalesce(t.creditos, 0) AS creditos,
               count(*) OVER () AS total
        FROM dubladores d CROSS JOIN p LEFT JOIN total_dublador t ON t.slug = d.slug
        WHERE contains(d.nome_n, p.q) OR contains(d.nome_completo_n, p.q)
        ORDER BY (d.nome_n = p.q) DESC, starts_with(d.nome_n, p.q) DESC, creditos DESC, d.nome
        LIMIT ${LIMITE_BUSCA}`, termo);
      const atores = await q(`${P}
        SELECT a.nome, a.creditos, a.dubladores, count(*) OVER () AS total
        FROM atores a CROSS JOIN p WHERE contains(a.nome_n, p.q)
        ORDER BY (a.nome_n = p.q) DESC, starts_with(a.nome_n, p.q) DESC, a.creditos DESC, a.nome
        LIMIT ${LIMITE_BUSCA}`, termo);
      const obras = await q(`${P}
        SELECT o.nome, o.creditos, o.dubladores, o.ano, count(*) OVER () AS total
        FROM obras o CROSS JOIN p WHERE contains(o.nome_n, p.q)
        ORDER BY (o.nome_n = p.q) DESC, starts_with(o.nome_n, p.q) DESC, o.creditos DESC, o.nome
        LIMIT ${LIMITE_BUSCA}`, termo);
      const personagens = await q(`${P}
        SELECT c.personagem, c.obra, c.dublador, c.ano_ini, c.ano_fim, count(*) OVER () AS total
        FROM creditos c CROSS JOIN p WHERE c.generico = 0 AND contains(c.personagem_n, p.q)
        ORDER BY (c.personagem_n = p.q) DESC, starts_with(c.personagem_n, p.q) DESC,
                 c.ano_ini DESC NULLS LAST, c.obra, c.dublador
        LIMIT ${LIMITE_BUSCA}`, termo);
      return {
        dubladores: comTotal(dubladores), atores: comTotal(atores),
        obras: comTotal(obras), personagens: comTotal(personagens),
      };
    },

    async dublador(s) {
      const [info] = await q(`SELECT nome, nome_completo, polo, polo_exterior, polos, situacao, pagina_url FROM dubladores WHERE slug = $1`, s);
      const [resumo] = await q(`SELECT any_value(dublador) AS nome, count(*) AS creditos, count(DISTINCT obra) AS obras, ${PERIODO} FROM creditos WHERE dublador_s = $1`, s);
      if (!info && !resumo.creditos) return null;
      const atores = await q(`
        SELECT nm.nome, count(*) AS n FROM creditos c JOIN nomes nm ON nm.tipo = 'ator' AND nm.slug = c.ator_s
        WHERE c.dublador_s = $1 GROUP BY nm.slug, nm.nome ORDER BY n DESC, nm.nome LIMIT 10`, s);
      const secoes = await q(`
        SELECT secao, count(*) AS n FROM creditos WHERE dublador_s = $1
        GROUP BY 1 ORDER BY n DESC, secao NULLS LAST`, s);
      return { info: info || { nome: resumo.nome }, resumo, atores, secoes };
    },

    async creditosDublador(s, { texto = '', secao = null, limite }) {
      // secao: null = todas; '' = linhas sem seção
      const linhas = await q(`
        SELECT obra, ano_ini, ano_fim, personagem, generico, ator_original, nota, secao, count(*) OVER () AS total
        FROM creditos
        WHERE dublador_s = $1
          AND (norm($2) = '' OR contains(busca_n, norm($2)))
          AND ($3 = '*' OR coalesce(secao, '') = $3)
        ORDER BY ano_ini DESC NULLS LAST, obra, personagem NULLS LAST
        LIMIT ${lim(limite)}`, s, texto, secao == null ? '*' : secao);
      return comTotal(linhas);
    },

    async ator(s) {
      const [resumo] = await q(`
        SELECT count(*) AS creditos, count(DISTINCT dublador) AS dubladores, count(DISTINCT obra) AS obras, ${PERIODO}
        FROM creditos WHERE ator_s = $1`, s);
      if (!resumo.creditos) return null;
      const [{ nome }] = await q(`SELECT nome FROM nomes WHERE tipo = 'ator' AND slug = $1`, s);
      const vozes = await q(`
        SELECT dublador, count(*) AS n, ${PERIODO}
        FROM creditos WHERE ator_s = $1
        GROUP BY 1 ORDER BY n DESC, dublador`, s);
      return { nome, resumo, vozes, grafias: await grafias('ator', s) };
    },

    async papeisAtor(s, limite) {
      const linhas = await q(`
        SELECT obra, ano_ini, ano_fim, personagem, generico, dublador, nota, count(*) OVER () AS total
        FROM creditos WHERE ator_s = $1
        ORDER BY ano_ini DESC NULLS LAST, obra, dublador
        LIMIT ${lim(limite)}`, s);
      return comTotal(linhas);
    },

    async obra(s) {
      const [resumo] = await q(`
        SELECT count(*) AS creditos, count(DISTINCT dublador) AS dubladores, ${PERIODO},
               list(DISTINCT estudio ORDER BY estudio) FILTER (WHERE coalesce(estudio, '') <> '') AS estudios
        FROM creditos WHERE obra_s = $1`, s);
      if (!resumo.creditos) return null;
      const [{ nome }] = await q(`SELECT nome FROM nomes WHERE tipo = 'obra' AND slug = $1`, s);
      const [pag] = await q(`
        SELECT obra_pagina FROM creditos WHERE obra_s = $1 AND obra_pagina IS NOT NULL
        GROUP BY 1 ORDER BY count(*) DESC, obra_pagina LIMIT 1`, s);
      return { ...resumo, nome, estudios: resumo.estudios || [], pagina: pag?.obra_pagina ?? null, grafias: await grafias('obra', s) };
    },

    async elencoObra(s, limite) {
      const linhas = await q(`
        SELECT personagem, generico, dublador, ator_original, ano_ini, ano_fim, nota, count(*) OVER () AS total
        FROM creditos WHERE obra_s = $1
        ORDER BY generico, personagem NULLS LAST, ano_ini NULLS LAST, dublador
        LIMIT ${lim(limite)}`, s);
      return comTotal(linhas);
    },
  };
}

/* ---------- camada de dados: amostra fictícia em memória ----------
   Usada só quando o DuckDB-WASM não carrega. Mesmo contrato da versão DuckDB. */

function criarApiMemoria(dados) {
  const C = dados.creditos.map((c) => ({
    ...c, dublador_s: slug(c.dublador), obra_s: slug(c.obra), ator_s: slug(c.ator_original),
    busca_n: [norm(c.obra), norm(c.personagem), norm(c.ator_original)].filter(Boolean).join(' '),
    personagem_n: norm(c.personagem),
  }));
  const D = dados.dubladores.map((d) => ({ ...d, slug: slug(d.nome), nome_n: norm(d.nome), nome_completo_n: norm(d.nome_completo) }));
  const agrupar = (arr, chave) => {
    const m = new Map();
    for (const x of arr) {
      const k = chave(x);
      if (k == null || k === '') continue;
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(x);
    }
    return m;
  };
  const porDublador = agrupar(C, (c) => c.dublador_s);
  const porAtor = agrupar(C, (c) => c.ator_s);
  const porObra = agrupar(C, (c) => c.obra_s);
  const distintos = (arr, f) => new Set(arr.map(f).filter((v) => v != null && v !== '')).size;
  const contar = (arr, f) => [...agrupar(arr, f)].map(([nome, l]) => ({ nome, n: l.length })).sort((a, b) => b.n - a.n || cmp(a.nome, b.nome));
  const grafia = (arr, f) => contar(arr, f)[0]?.nome;
  const periodoDe = (arr) => {
    const ini = arr.map((c) => c.ano_ini).filter(anoOk);
    const fim = arr.map((c) => c.ano_fim ?? c.ano_ini).filter(anoOk);
    return { ini: ini.length ? Math.min(...ini) : null, fim: fim.length ? Math.max(...fim) : null };
  };
  const rank = (n, q) => (n === q ? 0 : n.startsWith(q) ? 1 : 2);
  const recente = (a, b) => (b.ano_ini ?? -1e9) - (a.ano_ini ?? -1e9);
  const corta = (arr, n) => ({ itens: arr.slice(0, n), total: arr.length });
  const sim = async (v) => v;

  return {
    amostra: true,

    busca(termo) {
      const q = norm(termo);
      const dub = D.filter((d) => d.nome_n.includes(q) || d.nome_completo_n.includes(q))
        .map((d) => ({ ...d, creditos: porDublador.get(d.slug)?.length || 0, r: rank(d.nome_n, q) }))
        .sort((a, b) => a.r - b.r || b.creditos - a.creditos || cmp(a.nome, b.nome));
      const grupos = (mapa, f) => [...mapa].filter(([s]) => s.replace(/-/g, ' ').includes(q))
        .map(([s, l]) => ({ nome: grafia(l, f), creditos: l.length, dubladores: distintos(l, (c) => c.dublador), ano: periodoDe(l).ini, r: rank(s.replace(/-/g, ' '), q) }))
        .sort((a, b) => a.r - b.r || b.creditos - a.creditos || cmp(a.nome, b.nome));
      const per = C.filter((c) => !c.generico && c.personagem_n.includes(q))
        .sort((a, b) => rank(a.personagem_n, q) - rank(b.personagem_n, q) || recente(a, b) || cmp(a.obra, b.obra));
      return sim({
        dubladores: corta(dub, LIMITE_BUSCA), atores: corta(grupos(porAtor, (c) => c.ator_original), LIMITE_BUSCA),
        obras: corta(grupos(porObra, (c) => c.obra), LIMITE_BUSCA), personagens: corta(per, LIMITE_BUSCA),
      });
    },

    dublador(s) {
      const info = D.find((d) => d.slug === s);
      const l = porDublador.get(s) || [];
      if (!info && !l.length) return sim(null);
      const atores = contar(l.filter((c) => c.ator_s), (c) => c.ator_s)
        .map(({ nome: sl, n }) => ({ nome: grafia(porAtor.get(sl), (c) => c.ator_original), n })).slice(0, 10);
      const secoes = contar(l, (c) => c.secao ?? '').map(({ nome, n }) => ({ secao: nome || null, n }));
      return sim({ info: info || { nome: l[0].dublador }, resumo: { creditos: l.length, obras: distintos(l, (c) => c.obra), ...periodoDe(l) }, atores, secoes });
    },

    creditosDublador(s, { texto = '', secao = null, limite }) {
      const t = norm(texto);
      const l = (porDublador.get(s) || [])
        .filter((c) => !t || c.busca_n.includes(t))
        .filter((c) => secao == null || (c.secao ?? '') === secao)
        .sort((a, b) => recente(a, b) || cmp(a.obra, b.obra));
      return sim(corta(l, limite));
    },

    ator(s) {
      const l = porAtor.get(s) || [];
      if (!l.length) return sim(null);
      const vozes = [...agrupar(l, (c) => c.dublador)].map(([dublador, x]) => ({ dublador, n: x.length, ...periodoDe(x) }))
        .sort((a, b) => b.n - a.n || cmp(a.dublador, b.dublador));
      return sim({
        nome: grafia(l, (c) => c.ator_original), vozes, grafias: contar(l, (c) => c.ator_original),
        resumo: { creditos: l.length, dubladores: vozes.length, obras: distintos(l, (c) => c.obra), ...periodoDe(l) },
      });
    },

    papeisAtor: (s, limite) => sim(corta([...(porAtor.get(s) || [])].sort((a, b) => recente(a, b) || cmp(a.obra, b.obra)), limite)),

    obra(s) {
      const l = porObra.get(s) || [];
      if (!l.length) return sim(null);
      return sim({
        nome: grafia(l, (c) => c.obra), grafias: contar(l, (c) => c.obra),
        creditos: l.length, dubladores: distintos(l, (c) => c.dublador), ...periodoDe(l),
        estudios: [...new Set(l.map((c) => c.estudio).filter(Boolean))].sort(cmp), pagina: null,
      });
    },

    elencoObra: (s, limite) => sim(corta([...(porObra.get(s) || [])]
      .sort((a, b) => a.generico - b.generico || cmp(a.personagem ?? '￿', b.personagem ?? '￿') || cmp(a.dublador, b.dublador)), limite)),
  };
}

/* ---------- componentes do explorador (mesmo HTML do gerador) ---------- */

function cabeca({ rotulo, titulo, lede, meta }) {
  const m = (meta || []).filter(Boolean);
  return h('header', { class: 'cabeca' },
    rotulo && h('p', { class: 'rotulo' }, rotulo),
    h('h1', { tabindex: '-1' }, titulo),
    lede && h('p', { class: 'lede' }, lede),
    m.length ? h('p', { class: 'meta' }, m.map((x) => h('span', {}, x))) : null,
  );
}

const fichas = (itens) => h('div', { class: 'fichas' }, itens.map(({ rotulo, valor, apoio }) =>
  h('div', { class: 'ficha' },
    h('span', { class: 'rotulo' }, rotulo),
    h('strong', { class: 'ficha-valor' }, valor),
    apoio && h('span', { class: 'ficha-apoio' }, apoio),
  )));

const secao = (titulo, ...conteudo) => h('section', { class: 'secao' }, h('h2', {}, titulo), ...conteudo);
const cartao = (titulo, ...conteudo) => h('section', { class: 'cartao' }, h('h3', {}, titulo), ...conteudo);
const vazio = (...texto) => h('p', { class: 'vazio' }, ...texto);

function listaContagem(itens, { nome, apoio, valor, unidade = 'créditos', rotuloNome = 'Nome' }) {
  return [
    h('div', { class: 'lista-cabeca', 'aria-hidden': 'true' }, h('span', { class: 'rotulo' }, rotuloNome), h('span', { class: 'rotulo' }, unidade)),
    h('ol', { class: 'lista' }, itens.map((it) => h('li', {},
      h('span', { class: 'lista-nome' }, nome(it), apoio && apoio(it) ? h('span', { class: 'apoio' }, apoio(it)) : null),
      h('span', { class: 'num mono' }, valor(it), h('span', { class: 'sr' }, ` ${unidade}`)),
    ))),
  ];
}

// Lista com barra fina de proporção. A largura vai pelo CSSOM, que a CSP permite.
function listaBarras(itens, { nome, apoio, n, max, total, rotuloNome }) {
  return [
    h('div', { class: 'lista-cabeca', 'aria-hidden': 'true' }, h('span', { class: 'rotulo' }, rotuloNome), h('span', { class: 'rotulo' }, 'créditos')),
    h('ol', { class: 'lista vozes' }, itens.map((it) => {
      const barra = h('span');
      barra.style.width = `${Math.max(1, (n(it) / max) * 100).toFixed(1)}%`;
      return h('li', {},
        h('span', { class: 'lista-nome' }, nome(it), apoio && apoio(it) ? h('span', { class: 'apoio' }, apoio(it)) : null),
        h('span', { class: 'barra', 'aria-hidden': 'true' }, barra),
        h('span', { class: 'num mono' }, num(n(it)), h('span', { class: 'sr' }, ' créditos')),
        h('span', { class: 'pct mono' }, pct(n(it) / total)),
      );
    })),
  ];
}

function textoPersonagem(c) {
  if (c.personagem == null || c.personagem === '') return h('span', { class: 'vazio-celula' }, 'sem personagem definido');
  return c.generico ? h('span', { class: 'generico' }, c.personagem) : c.personagem;
}
const celula = (v) => (v == null || v === '' ? h('span', { class: 'vazio-celula' }, '—') : v);
const celulaLink = (tipo, nome) => (nome ? link(tipo, nome) : celula(null));

function tabela(colunas, itens, legenda) {
  return h('div', { class: 'tabela-rolagem', role: 'region', 'aria-label': legenda, tabindex: '0' },
    h('table', {},
      h('caption', { class: 'sr' }, legenda),
      h('thead', {}, h('tr', {}, colunas.map((c) => h('th', { scope: 'col' }, c.titulo)))),
      h('tbody', {}, itens.map((it) => h('tr', {}, colunas.map((c) => h('td', { class: c.classe }, c.valor(it)))))),
    ));
}

// Tabela com "Mostrar mais": no explorador, consulta de novo com limite maior.
function tabelaPaginada({ colunas, buscar, legenda, unidade, inicial = POR_PAGINA, passo = POR_PAGINA, textoVazio }) {
  let limite = inicial;
  let versao = 0;
  const status = h('p', { class: 'status-tabela', 'aria-live': 'polite', tabindex: '-1' });
  const area = h('div');
  const botao = h('button', { type: 'button', class: 'botao mais', onclick: () => { limite += passo; atualizar(true); } }, 'Mostrar mais');
  async function atualizar(focarStatus = false) {
    const v = ++versao;
    botao.disabled = true;
    const { itens, total } = await buscar(limite);
    if (v !== versao) return;
    status.textContent = total === 0 ? '' : itens.length < total
      ? `Mostrando ${num(itens.length)} de ${plural(total, unidade[0], unidade[1])}.`
      : `${plural(total, unidade[0], unidade[1])}.`;
    area.replaceChildren(total === 0 ? vazio(textoVazio) : tabela(colunas, itens, legenda));
    botao.hidden = itens.length >= total;
    botao.disabled = false;
    if (focarStatus && botao.hidden) status.focus();
  }
  const no = h('div', { class: 'secao' }, status, area, botao);
  no.style.marginTop = '0';
  return { no, atualizar, reiniciar() { limite = inicial; return atualizar(); } };
}

function formBusca(id, valor = '') {
  const input = h('input', { id, name: 'q', type: 'search', value: valor, autocomplete: 'off', spellcheck: 'false', placeholder: 'Ex.: Samuel L. Jackson, Márcio Simões, One Piece' });
  return h('form', {
    class: 'busca busca-grande', role: 'search', action: '/busca/', method: 'get',
    onsubmit: (e) => { e.preventDefault(); const t = input.value.trim(); if (t) irPara(caminhoBusca(t)); },
  },
  h('label', { for: id, class: 'rotulo' }, 'Dublador, ator original, obra ou personagem'),
  h('div', { class: 'busca-linha' }, input, h('button', { type: 'submit', class: 'botao-primario' }, 'Buscar')));
}

function textoGrafias(lista, rotulo) {
  if (!lista || lista.length < 2) return null;
  return `${rotulo}: ${listaPt(lista.map((g) => `${g.nome} (${num(g.n)})`))}`;
}

/* ---------- telas do explorador ---------- */

async function telaBusca(meu, termo) {
  const t = termo.trim();
  if (norm(t).length < 2) {
    return { titulo: 'Busca', nos: [cabeca({ titulo: 'Busca', lede: 'Digite pelo menos duas letras.' }), formBusca('q-busca', t)] };
  }
  const r = await api.busca(t);
  if (meu !== bilhete) return null;
  const soma = r.dubladores.total + r.atores.total + r.obras.total + r.personagens.total;
  const pe = (g, uni) => (g.total > g.itens.length ? h('p', { class: 'cartao-pe' }, `Mostrando ${num(g.itens.length)} de ${num(g.total)} ${uni}. Refine a busca para ver outros.`) : null);
  const grupo = (titulo, g, vazioTxt, conteudo, uni) => cartao(titulo, ...(g.total ? [...conteudo(), pe(g, uni)] : [h('p', { class: 'apoio' }, vazioTxt)]));

  return {
    titulo: `Busca: ${t}`,
    nos: [
      cabeca({
        titulo: `Resultados para “${t}”`,
        lede: soma === 0
          ? 'Nada encontrado. Tente só uma parte do nome; acento, maiúscula e pontuação não fazem diferença.'
          : `${plural(r.dubladores.total, 'dublador', 'dubladores')}, ${plural(r.atores.total, 'ator original', 'atores originais')}, ${plural(r.obras.total, 'obra', 'obras')} e ${plural(r.personagens.total, 'personagem', 'personagens')}.`,
      }),
      h('div', { class: 'grade-2' },
        grupo('Dubladores', r.dubladores, 'Nenhum dublador com esse nome.', () => listaContagem(r.dubladores.itens, {
          nome: (d) => link('dublador', d.nome),
          apoio: (d) => [d.nome_completo && d.nome_completo !== d.nome ? d.nome_completo : null, d.polo || d.polo_exterior].filter(Boolean).join(' · '),
          valor: (d) => num(d.creditos), rotuloNome: 'Dublador',
        }), 'dubladores'),
        grupo('Atores originais', r.atores, 'Nenhum ator original com esse nome.', () => listaContagem(r.atores.itens, {
          nome: (a) => link('ator', a.nome), apoio: (a) => plural(a.dubladores, 'voz brasileira', 'vozes brasileiras'),
          valor: (a) => num(a.creditos), rotuloNome: 'Ator original',
        }), 'atores'),
        grupo('Obras', r.obras, 'Nenhuma obra com esse título.', () => listaContagem(r.obras.itens, {
          nome: (o) => link('obra', o.nome), apoio: (o) => [o.ano, plural(o.dubladores, 'dublador', 'dubladores')].filter((x) => x != null).join(' · '),
          valor: (o) => num(o.creditos), rotuloNome: 'Obra',
        }), 'obras'),
        grupo('Personagens', r.personagens, 'Nenhum personagem com esse nome.', () => listaContagem(r.personagens.itens, {
          nome: (c) => h('span', {}, c.personagem, h('span', { class: 'apoio' }, link('obra', c.obra), ' · voz de ', link('dublador', c.dublador))),
          valor: (c) => anos(c.ano_ini, c.ano_fim), unidade: 'ano', rotuloNome: 'Personagem',
        }), 'créditos'),
      ),
    ],
  };
}

function naoEncontrado(tipo, chave) {
  const oQue = { dublador: 'dublador', ator: 'ator original', obra: 'obra' }[tipo];
  const termo = chave.replace(/-/g, ' ');
  return {
    titulo: 'Não encontrado',
    nos: [
      cabeca({ titulo: 'Não encontrado', lede: oQue ? `Nenhum ${oQue === 'obra' ? 'título de obra' : oQue} com o endereço “${chave}” na edição ${EDICAO}.` : 'Esse endereço não existe.' }),
      termo ? h('p', {}, h('a', { href: caminhoBusca(termo) }, `Buscar “${termo}”`)) : h('p', {}, h('a', { href: '/' }, 'Voltar ao início')),
    ],
  };
}

async function telaDublador(meu, s) {
  const d = await api.dublador(s);
  if (meu !== bilhete) return null;
  if (!d) return naoEncontrado('dublador', s);
  const { info, resumo } = d;

  const campoTexto = h('input', { id: 'filtro-texto', type: 'search', autocomplete: 'off', placeholder: 'Ex.: Pulp Fiction, Nick Fury' });
  const seletor = h('select', { id: 'filtro-secao' },
    h('option', { value: '*' }, `Todas as seções (${num(resumo.creditos)})`),
    d.secoes.map((x) => h('option', { value: x.secao ?? '' }, `${x.secao ?? 'sem seção'} (${num(x.n)})`)));

  const t = tabelaPaginada({
    legenda: `Créditos de ${info.nome}`,
    unidade: ['crédito', 'créditos'],
    textoVazio: 'Nenhum crédito com esse filtro.',
    buscar: (limite) => api.creditosDublador(s, { texto: campoTexto.value, secao: seletor.value === '*' ? null : seletor.value, limite }),
    colunas: [
      { titulo: 'Ano', classe: 'col-ano mono', valor: (c) => anos(c.ano_ini, c.ano_fim) },
      { titulo: 'Obra', valor: (c) => link('obra', c.obra) },
      { titulo: 'Personagem', valor: textoPersonagem },
      { titulo: 'Ator original', valor: (c) => celulaLink('ator', c.ator_original) },
      { titulo: 'Seção', classe: 'col-curta', valor: (c) => celula(c.secao) },
      { titulo: 'Nota', classe: 'col-curta', valor: (c) => celula(c.nota) },
    ],
  });
  let espera;
  campoTexto.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(() => t.reiniciar(), 220); });
  seletor.addEventListener('change', () => { t.reiniciar(); marcarSecao(); });

  const botoesSecao = d.secoes.slice(0, 8).map((x) => h('button', {
    type: 'button', class: 'botao-linha', 'aria-pressed': 'false', 'data-secao': x.secao ?? '',
    onclick: () => {
      seletor.value = seletor.value === (x.secao ?? '') ? '*' : (x.secao ?? '');
      t.reiniciar(); marcarSecao();
    },
  }, h('span', { class: 'botao-linha-nome' }, x.secao ?? 'sem seção'), h('span', { class: 'mono' }, num(x.n))));
  function marcarSecao() { for (const b of botoesSecao) b.setAttribute('aria-pressed', String(b.dataset.secao === seletor.value)); }

  if (resumo.creditos) await t.atualizar();
  if (meu !== bilhete) return null;

  const polo = info.polo || info.polo_exterior;
  return {
    titulo: info.nome,
    nos: [
      cabeca({
        rotulo: 'Dublador',
        titulo: info.nome,
        lede: info.nome_completo && info.nome_completo !== info.nome ? `Nome completo: ${info.nome_completo}` : null,
        meta: [info.polos ? `Atua em ${info.polos}` : null, linkWiki(info.pagina_url, 'Página na Dublapédia')],
      }),
      fichas([
        { rotulo: 'Créditos', valor: num(resumo.creditos) },
        { rotulo: 'Obras', valor: num(resumo.obras) },
        { rotulo: 'Período', valor: periodo(resumo.ini, resumo.fim), apoio: 'anos das obras' },
        { rotulo: 'Polo', valor: polo || '—', apoio: info.situacao ? `situação: ${info.situacao}` : null },
      ]),
      resumo.creditos ? h('div', { class: 'grade-2 secao' },
        cartao('Atores originais que mais dublou',
          ...(d.atores.length ? listaBarras(d.atores, {
            nome: (a) => link('ator', a.nome), n: (a) => a.n, max: d.atores[0].n, total: resumo.creditos, rotuloNome: 'Ator original',
          }) : [h('p', { class: 'apoio' }, 'A wiki não informa ator original nos créditos desta pessoa.')])),
        cartao('Créditos por seção',
          h('p', { class: 'apoio' }, 'Clique para filtrar a tabela.'),
          h('ul', { class: 'lista botoes-secao' }, botoesSecao.map((b) => h('li', {}, b))),
        ),
      ) : null,
      secao('Créditos',
        resumo.creditos ? h('div', { class: 'controles' },
          h('div', { class: 'campo' }, h('label', { for: 'filtro-texto', class: 'rotulo' }, 'Filtrar por obra, personagem ou ator original'), campoTexto),
          h('div', { class: 'campo' }, h('label', { for: 'filtro-secao', class: 'rotulo' }, 'Seção da página'), seletor),
        ) : null,
        resumo.creditos ? t.no : vazio('Nenhum crédito nesta edição.'),
      ),
    ],
  };
}

async function telaAtor(meu, s) {
  const a = await api.ator(s);
  if (meu !== bilhete) return null;
  if (!a) return naoEncontrado('ator', s);
  const { nome, resumo, vozes } = a;
  const principal = vozes[0];

  const lede = vozes.length === 1
    ? `${resumo.creditos === 1 ? 'O único crédito' : `Todos os ${num(resumo.creditos)} créditos`} com ${nome} no original ${resumo.creditos === 1 ? 'é' : 'são'} de ${principal.dublador}.`
    : `${principal.dublador} fez ${num(principal.n)} dos ${num(resumo.creditos)} créditos (${pct(principal.n / resumo.creditos)}). Ao todo, ${num(vozes.length)} dubladores fizeram papéis de ${nome}.`;

  const listaVozes = h('div');
  let mostrandoTodas = vozes.length <= VOZES_INICIAIS;
  const botaoVozes = h('button', { type: 'button', class: 'botao mais' }, `Mostrar todas as ${num(vozes.length)} vozes`);
  const desenharVozes = () => {
    listaVozes.replaceChildren(...listaBarras(mostrandoTodas ? vozes : vozes.slice(0, VOZES_INICIAIS), {
      nome: (v) => link('dublador', v.dublador), apoio: (v) => periodo(v.ini, v.fim),
      n: (v) => v.n, max: principal.n, total: resumo.creditos, rotuloNome: 'Dublador',
    }));
    botaoVozes.hidden = mostrandoTodas;
  };
  botaoVozes.addEventListener('click', () => { mostrandoTodas = true; desenharVozes(); });
  desenharVozes();

  const t = tabelaPaginada({
    legenda: `Papéis de ${nome} e quem dublou`,
    unidade: ['crédito', 'créditos'], inicial: PAPEIS_INICIAIS,
    textoVazio: 'Nenhum papel.',
    buscar: (limite) => api.papeisAtor(s, limite),
    colunas: [
      { titulo: 'Ano', classe: 'col-ano mono', valor: (c) => anos(c.ano_ini, c.ano_fim) },
      { titulo: 'Obra', valor: (c) => link('obra', c.obra) },
      { titulo: 'Personagem', valor: textoPersonagem },
      { titulo: 'Dublador', valor: (c) => link('dublador', c.dublador) },
      { titulo: 'Nota', classe: 'col-curta', valor: (c) => celula(c.nota) },
    ],
  });
  await t.atualizar();
  if (meu !== bilhete) return null;

  return {
    titulo: `Vozes brasileiras de ${nome}`,
    nos: [
      cabeca({ rotulo: 'Ator original', titulo: `Vozes brasileiras de ${nome}`, lede, meta: [textoGrafias(a.grafias, 'Grafias na wiki')] }),
      fichas([
        { rotulo: 'Créditos', valor: num(resumo.creditos) },
        { rotulo: 'Dubladores', valor: num(resumo.dubladores) },
        { rotulo: 'Obras', valor: num(resumo.obras) },
        { rotulo: 'Período', valor: periodo(resumo.ini, resumo.fim), apoio: 'anos das obras' },
      ]),
      secao('Quem dubla', h('div', { class: 'cartao' }, listaVozes, botaoVozes)),
      secao('Papéis recentes', t.no),
    ],
  };
}

async function telaObra(meu, s) {
  const o = await api.obra(s);
  if (meu !== bilhete) return null;
  if (!o) return naoEncontrado('obra', s);

  const t = tabelaPaginada({
    legenda: `Elenco de dublagem de ${o.nome}`,
    unidade: ['crédito', 'créditos'],
    textoVazio: 'Nenhum crédito.',
    buscar: (limite) => api.elencoObra(s, limite),
    colunas: [
      { titulo: 'Personagem', valor: textoPersonagem },
      { titulo: 'Dublador', valor: (c) => link('dublador', c.dublador) },
      { titulo: 'Ator original', valor: (c) => celulaLink('ator', c.ator_original) },
      { titulo: 'Ano', classe: 'col-ano mono', valor: (c) => anos(c.ano_ini, c.ano_fim) },
      { titulo: 'Nota', classe: 'col-curta', valor: (c) => celula(c.nota) },
    ],
  });
  await t.atualizar();
  if (meu !== bilhete) return null;

  return {
    titulo: o.nome,
    nos: [
      cabeca({ rotulo: 'Obra', titulo: o.nome, meta: [linkWiki(urlObraNaWiki(o.pagina), 'Página na Dublapédia'), textoGrafias(o.grafias, 'Títulos na wiki')] }),
      fichas([
        { rotulo: 'Dubladores', valor: num(o.dubladores) },
        { rotulo: 'Créditos', valor: num(o.creditos) },
        { rotulo: 'Período', valor: periodo(o.ini, o.fim), apoio: 'anos das obras' },
        { rotulo: 'Estúdios', valor: o.estudios.length ? num(o.estudios.length) : '—', apoio: o.estudios.length ? o.estudios.join(', ') : 'não informado na wiki' },
      ]),
      secao('Elenco', t.no),
    ],
  };
}

/* ---------- estados de carregamento ---------- */

let $progresso, $status;
function telaCarregando() {
  $progresso = h('span');
  $status = h('p', { class: 'apoio', 'aria-live': 'polite' }, 'Carregando o DuckDB-WASM.');
  $app.replaceChildren(h('section', { class: 'carregando' },
    h('h1', { tabindex: '-1' }, 'Carregando os dados'),
    h('p', { class: 'lede' }, 'Para buscar, o navegador baixa cerca de 10,4 MB de dados uma vez. Depois, cada consulta roda aqui mesmo, sem servidor.'),
    h('div', { class: 'progresso', role: 'progressbar', 'aria-label': 'Download dos dados', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': '0' }, $progresso),
    $status,
  ));
}
function progresso(feito, total, texto) {
  const feitoPct = Math.min(100, Math.round((feito / total) * 100));
  $progresso.style.width = `${feitoPct}%`;
  $progresso.parentElement.setAttribute('aria-valuenow', String(feitoPct));
  if (texto) $status.textContent = texto;
}
const mb = (b) => (b / 1e6).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function telaErro(erro) {
  console.error(erro);
  $app.replaceChildren(h('section', { class: 'carregando erro', role: 'alert' },
    h('h1', { tabindex: '-1' }, 'Não deu para carregar os dados'),
    h('p', { class: 'lede' }, 'O download falhou. Confira a conexão e tente de novo, ou baixe os arquivos direto no Hugging Face:'),
    h('ul', {},
      ARQUIVOS.map((a) => h('li', {}, h('a', { href: ARQUIVOS_HF + a.nome, rel: 'noopener' }, a.nome))),
      h('li', {}, h('a', { href: PASTA_EDICAO, rel: 'noopener' }, `todos os arquivos da edição ${EDICAO}`)),
    ),
    h('p', { class: 'detalhe mono' }, String(erro?.message || erro)),
    h('div', {}, h('button', { type: 'button', class: 'botao-primario', onclick: () => location.reload() }, 'Tentar de novo')),
  ));
}

function falhaConsulta(erro) {
  console.error(erro);
  return {
    titulo: 'Erro na consulta',
    nos: [
      cabeca({ titulo: 'A consulta falhou', lede: 'Os dados carregaram, mas esta consulta deu erro. Recarregue a página e tente de novo.' }),
      h('p', { class: 'apoio mono' }, String(erro?.message || erro)),
    ],
  };
}

/* ---------- explorador: roteamento ---------- */

function irPara(url) {
  history.pushState(null, '', url);
  render();
}

async function render() {
  if (!pronto) return;
  const rota = lerRota();
  if (rota.tipo === 'inicio') { location.reload(); return; } // a página inicial é estática
  const meu = ++bilhete;
  $buscaTopo.hidden = false;
  $qTopo.value = rota.tipo === 'busca' ? rota.termo : '';
  let tela;
  try {
    switch (rota.tipo) {
      case 'busca': tela = await telaBusca(meu, rota.termo); break;
      case 'dublador': tela = await telaDublador(meu, rota.chave); break;
      case 'ator': tela = await telaAtor(meu, rota.chave); break;
      case 'obra': tela = await telaObra(meu, rota.chave); break;
      default: tela = naoEncontrado(null, '');
    }
  } catch (e) {
    tela = falhaConsulta(e);
  }
  if (!tela || meu !== bilhete) return;
  $app.replaceChildren(...tela.nos);
  document.title = `${tela.titulo} · Dublagem Brasil`;
  if (!primeiraTela) {
    window.scrollTo(0, 0);
    $app.querySelector('h1')?.focus({ preventScroll: true });
  }
  primeiraTela = false;
}

// No explorador, links internos trocam a tela sem recarregar os dados.
function interceptarLinks() {
  document.addEventListener('click', (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest('a[href]');
    if (!a || a.target || a.origin !== location.origin) return;
    const partes = a.pathname.split('/').filter(Boolean);
    if (!(partes[0] === 'busca' || (TIPOS.includes(partes[0]) && partes.length === 2))) return;
    e.preventDefault();
    irPara(a.pathname + a.search);
  });
  window.addEventListener('popstate', render);
  $buscaTopo.addEventListener('submit', (e) => {
    e.preventDefault();
    const t = $qTopo.value.trim();
    if (t) irPara(caminhoBusca(t));
  });
}

// O explorador nunca deve ser indexado: o Pages entrega a página inicial em caminhos sem arquivo.
function marcarNaoIndexavel() {
  document.querySelector('link[rel="canonical"]')?.remove();
  document.querySelectorAll('script[type="application/ld+json"]').forEach((s) => s.remove());
  if (!document.querySelector('meta[name="robots"]')) document.head.append(h('meta', { name: 'robots', content: 'noindex' }));
}

async function usarAmostra(motivo) {
  console.error('DuckDB-WASM indisponível:', motivo);
  try {
    const resp = await fetch('/amostra.json');
    if (!resp.ok) throw new Error(`amostra.json: HTTP ${resp.status}`);
    api = criarApiMemoria(await resp.json());
  } catch (e) {
    telaErro(e);
    return;
  }
  $aviso.replaceChildren(h('div', { class: 'aviso', role: 'status' },
    h('strong', {}, 'Amostra fictícia. '),
    'O DuckDB-WASM não carregou neste navegador, então a busca usa uma amostra inventada só para mostrar a interface. Nenhum nome ou número abaixo é real. As páginas de dubladores, atores e obras continuam com os dados verdadeiros, que também estão no ',
    h('a', { href: PASTA_EDICAO, rel: 'noopener' }, 'Hugging Face'), '.'));
  pronto = true;
  render();
}

async function iniciarExplorador() {
  marcarNaoIndexavel();
  interceptarLinks();
  $buscaTopo.hidden = false;
  telaCarregando();
  const controle = new AbortController();
  // O download começa junto com o carregamento do DuckDB.
  const downloads = baixarArquivos(
    (feito, total) => progresso(feito, total, `Baixando os dados: ${mb(feito)} de ${mb(total)} MB.`),
    controle.signal,
  ).then((v) => ({ v }), (e) => ({ e }));

  let db;
  try {
    const duckdb = await import(DUCKDB_ESM);
    db = await abrirDuckDB(duckdb);
  } catch (e) {
    controle.abort();
    usarAmostra(e);
    return;
  }
  const r = await downloads;
  if (r.e) { telaErro(r.e); return; }
  try {
    progresso(1, 1, 'Montando as tabelas.');
    api = await criarApiDuckDB(db, r.v);
  } catch (e) {
    telaErro(e);
    return;
  }
  pronto = true;
  render();
}

/* ---------- cabeçalho, tema e partida ---------- */

const $buscaTopo = document.getElementById('busca-topo');
const $qTopo = document.getElementById('q-topo');
const $botaoTema = document.getElementById('botao-tema');

const temaEscuroAtivo = () => {
  const t = document.documentElement.dataset.tema;
  if (t) return t === 'escuro';
  return matchMedia('(prefers-color-scheme: dark)').matches;
};
function rotularTema() {
  $botaoTema.setAttribute('aria-label', temaEscuroAtivo() ? 'Usar tema claro' : 'Usar tema escuro');
}

// Troca de tema com uma gota de tinta: a cor nova se espalha a partir do botão, com a borda
// suave. Usa a View Transitions API do navegador, sem dependência; sem suporte, ou com "reduzir
// movimento", a troca é instantânea. A ideia vem do Ink Bleed (codemure-official, MIT), que faz
// o mesmo com screenshot + WebGL: pesado demais para páginas com tabelas de milhares de linhas.
function trocarTema() {
  const novo = temaEscuroAtivo() ? 'claro' : 'escuro';
  const aplicar = () => {
    document.documentElement.dataset.tema = novo;
    try { localStorage.setItem('tema', novo); } catch { /* sem armazenamento: vale só nesta visita */ }
    rotularTema();
  };
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) {
    aplicar();
    return;
  }
  const caixa = $botaoTema.getBoundingClientRect();
  const x = caixa.left + caixa.width / 2;
  const y = caixa.top + caixa.height / 2;
  // Até o canto mais distante da tela, mais a largura da borda suave.
  const alcance = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) + 120;
  const raiz = document.documentElement;
  raiz.style.setProperty('--tinta-x', `${x}px`);
  raiz.style.setProperty('--tinta-y', `${y}px`);
  raiz.classList.add('tinta');
  const transicao = document.startViewTransition(aplicar);
  transicao.ready
    .then(() => raiz.animate(
      { '--tinta-r': ['0px', `${alcance}px`] },
      { duration: 900, easing: 'cubic-bezier(.35, 0, .2, 1)', fill: 'forwards', pseudoElement: '::view-transition-new(root)' },
    ))
    .catch(() => {}); // transição pulada: o tema já foi aplicado
  transicao.finished.finally(() => raiz.classList.remove('tinta'));
}

function ligarCabecalho() {
  $botaoTema.addEventListener('click', trocarTema);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', rotularTema);
  rotularTema();
  document.getElementById('pular').addEventListener('click', (e) => {
    e.preventDefault();
    document.getElementById('conteudo').focus();
  });
}

function iniciar() {
  const antigo = enderecoAntigo();
  if (antigo) { location.replace(antigo); return; }
  ligarCabecalho();
  const rota = lerRota();
  const { pagina, chave } = document.body.dataset;
  if (pagina === 'obras') return; // o catálogo tem o próprio script (obras.js)
  if (pagina !== 'busca' && rota.tipo === pagina && rota.chave === chave) ativarEstatico();
  else iniciarExplorador();
}

iniciar();
