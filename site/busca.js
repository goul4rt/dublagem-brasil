// Busca instantânea e atalhos de teclado. Roda em todas as páginas.
// O índice (/dados/<edição>/indice.json) traz só nomes: dubladores, atores originais e obras que têm página.
// Personagens e nomes sem página continuam na busca completa (/busca/), que usa o DuckDB-WASM.

const MATIZES = [8, 28, 48, 100, 160, 185, 210, 240, 275, 325];
const PARTICULAS = new Set(['de', 'da', 'do', 'dos', 'das', 'e', 'di', 'du', 'del', 'van', 'von', 'la', 'le']);
const GRUPOS = [
  { chave: 'd', tipo: 'dublador', titulo: 'Dubladores', max: 4 },
  { chave: 'a', tipo: 'ator', titulo: 'Atores originais', max: 4 },
  { chave: 'o', tipo: 'obra', titulo: 'Obras', max: 3 },
];

const norm = (s) => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const nf = new Intl.NumberFormat('pt-BR');

// Mesma regra de iniciais() e matiz() em visual.py: o monograma é igual na página e aqui.
function iniciais(nome) {
  const palavras = nome.match(/[\p{L}]+/gu) || [];
  const uteis = palavras.filter((p) => !PARTICULAS.has(p.toLowerCase()));
  const lista = uteis.length ? uteis : palavras;
  if (!lista.length) return '?';
  return lista.length === 1 ? lista[0][0].toUpperCase() : (lista[0][0] + lista[lista.length - 1][0]).toUpperCase();
}
function crc32(texto) {
  let c, crc = 0xffffffff;
  for (const b of new TextEncoder().encode(texto)) {
    c = (crc ^ b) & 0xff;
    for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
    crc = (crc >>> 8) ^ c;
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function h(tag, props, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const f of filhos.flat()) if (f != null && f !== false) el.append(f instanceof Node ? f : String(f));
  return el;
}

/* ---------- índice ---------- */

let promessaIndice = null;
function carregarIndice() {
  if (promessaIndice) return promessaIndice;
  const url = document.body.dataset.indice;
  if (!url) return Promise.resolve(null);
  promessaIndice = fetch(url)
    .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
    .then((ind) => {
      // Guarda a versão normalizada de cada nome para comparar sem refazer a conta a cada tecla.
      for (const g of GRUPOS) ind[g.chave] = ind[g.chave].map(([nome, slug, n]) => ({ nome, slug, n, q: norm(nome) }));
      return ind;
    })
    .catch(() => { promessaIndice = null; return null; });
  return promessaIndice;
}

// Pontuação: nome exato, começa com o termo, uma palavra começa com o termo, contém. Empate: mais créditos.
function pontuar(item, q) {
  if (item.q === q) return 4;
  if (item.q.startsWith(q)) return 3;
  if (item.q.includes(' ' + q)) return 2;
  return item.q.includes(q) ? 1 : 0;
}
function buscar(ind, termo) {
  const q = norm(termo);
  if (q.length < 2) return [];
  const partes = q.split(' ');
  const saida = [];
  for (const g of GRUPOS) {
    const achados = [];
    for (const item of ind[g.chave]) {
      // Cada palavra digitada precisa aparecer no nome, em qualquer ordem.
      if (!partes.every((p) => item.q.includes(p))) continue;
      achados.push({ item, p: pontuar(item, q) });
    }
    achados.sort((a, b) => b.p - a.p || b.item.n - a.item.n);
    if (achados.length) saida.push({ grupo: g, total: achados.length, itens: achados.slice(0, g.max).map((x) => x.item) });
  }
  return saida;
}

/* ---------- caixa de sugestões ---------- */

let contador = 0;
function ligarBusca(input) {
  const form = input.form;
  if (!form || input.dataset.sugestoes) return;
  input.dataset.sugestoes = '1';
  const id = `sug-${++contador}`;
  const lista = h('div', { class: 'sugestoes', id, role: 'listbox', 'aria-label': 'Sugestões', hidden: true });
  form.classList.add('com-sugestoes');
  form.append(lista);
  input.setAttribute('role', 'combobox');
  input.setAttribute('aria-expanded', 'false');
  input.setAttribute('aria-controls', id);
  input.setAttribute('aria-autocomplete', 'list');

  let opcoes = [];
  let ativa = -1;
  let ultimo = 0;

  function fechar() {
    lista.hidden = true; input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant'); ativa = -1;
  }
  function marcar(i) {
    opcoes.forEach((o, k) => o.el.setAttribute('aria-selected', String(k === i)));
    ativa = i;
    if (i >= 0) { input.setAttribute('aria-activedescendant', opcoes[i].el.id); opcoes[i].el.scrollIntoView({ block: 'nearest' }); }
    else input.removeAttribute('aria-activedescendant');
  }
  function desenhar(grupos, termo) {
    lista.replaceChildren();
    opcoes = [];
    for (const { grupo, total, itens } of grupos) {
      lista.append(h('p', { class: 'sugestoes-grupo', role: 'presentation' }, grupo.titulo));
      for (const item of itens) {
        const el = h('a', {
          class: 'sugestao', role: 'option', id: `${id}-${opcoes.length}`, 'aria-selected': 'false',
          href: `/${grupo.tipo}/${encodeURIComponent(item.slug)}/`,
        },
        h('span', { class: `av av-p${grupo.tipo === 'obra' ? ' av-obra' : ''}`, style: `--h:${MATIZES[crc32(item.slug) % MATIZES.length]}`, 'aria-hidden': 'true' }, iniciais(item.nome)),
        h('span', { class: 'sugestao-nome' }, item.nome),
        h('span', { class: 'sugestao-n mono' }, nf.format(item.n)));
        // Sem isso o clique tira o foco do campo e a lista some antes de o link ser seguido.
        el.addEventListener('mousedown', (e) => e.preventDefault());
        opcoes.push({ el, href: el.href });
        lista.append(el);
      }
    }
    const tudo = h('a', { class: 'sugestao sugestao-tudo', role: 'option', id: `${id}-${opcoes.length}`, 'aria-selected': 'false', href: `/busca/?q=${encodeURIComponent(termo)}` },
      h('span', { class: 'sugestao-nome' }, `Buscar “${termo}” em tudo, inclusive personagens`));
    tudo.addEventListener('mousedown', (e) => e.preventDefault());
    opcoes.push({ el: tudo, href: tudo.href });
    lista.append(tudo);
    lista.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    ativa = -1;
  }

  async function atualizar() {
    const termo = input.value.trim();
    if (norm(termo).length < 2) { fechar(); return; }
    const vez = ++ultimo;
    const ind = await carregarIndice();
    if (vez !== ultimo || !ind) return; // sem índice, o formulário segue para a busca completa
    const grupos = buscar(ind, termo);
    if (!grupos.length) {
      lista.replaceChildren(h('p', { class: 'sugestoes-vazio' }, `Nada com “${termo}” nos nomes com página. `),
        h('a', { class: 'sugestao sugestao-tudo', href: `/busca/?q=${encodeURIComponent(termo)}` }, 'Buscar em tudo, inclusive personagens'));
      opcoes = []; lista.hidden = false; input.setAttribute('aria-expanded', 'true'); return;
    }
    desenhar(grupos, termo);
  }

  input.addEventListener('focus', carregarIndice, { once: true });
  input.addEventListener('input', atualizar);
  input.addEventListener('blur', () => setTimeout(fechar, 120));
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { if (!lista.hidden) { fechar(); e.preventDefault(); } return; }
    if (lista.hidden || !opcoes.length) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); marcar((ativa + 1) % opcoes.length); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); marcar(ativa <= 0 ? opcoes.length - 1 : ativa - 1); }
    else if (e.key === 'Enter' && ativa >= 0) { e.preventDefault(); location.href = opcoes[ativa].href; }
  });
}

for (const input of document.querySelectorAll('#q-topo, #q-inicio')) ligarBusca(input);

/* ---------- atalhos ---------- */

// "/" ou Ctrl/Cmd+K focam a busca; "t" alterna o tema. Nada disso vale dentro de campos de texto.
const emCampo = (el) => el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
function campoVisivel() {
  const grande = document.getElementById('q-inicio');
  const topo = document.getElementById('q-topo');
  return [grande, topo].find((el) => el && el.offsetParent !== null) || null;
}
document.addEventListener('keydown', (e) => {
  if (e.defaultPrevented || e.altKey) return;
  const cmdK = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k';
  if (cmdK || (e.key === '/' && !e.ctrlKey && !e.metaKey && !emCampo(e.target))) {
    const campo = campoVisivel();
    if (!campo) return;
    e.preventDefault();
    campo.focus(); campo.select();
  } else if (e.key.toLowerCase() === 't' && !e.ctrlKey && !e.metaKey && !e.shiftKey && !emCampo(e.target)) {
    document.getElementById('botao-tema')?.click();
  }
});

// Dica do atalho no campo, só onde há teclado de verdade.
if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
  const topo = document.getElementById('q-topo');
  if (topo) topo.placeholder = 'Buscar  ( / )';
}
