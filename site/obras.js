// Catálogo de obras (/obras/): filtros, ordenação e "mostrar mais" sobre o índice compacto /dados/<edição>/obras.json.
// Sem JavaScript a página continua útil: a lista e a paginação (/obras/pagina/N/) já vêm no HTML.
(() => {
  const raiz = document.getElementById('obras');
  const form = document.getElementById('filtros');
  if (!raiz || !form) return;

  const MATIZES = [8, 28, 48, 100, 160, 185, 210, 240, 275, 325];
  const PARTICULAS = new Set(['de', 'da', 'do', 'dos', 'das', 'e', 'di', 'du', 'del', 'van', 'von', 'la', 'le']);
  const POR = 48;
  const nf = new Intl.NumberFormat('pt-BR');
  const norm = (s) => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const $ = (id) => document.getElementById(id);
  const campos = { q: $('f-q'), secao: $('f-secao'), genero: $('f-genero'), decada: $('f-decada'), ordem: $('f-ordem'), poster: $('f-poster') };
  const lista = $('obras-lista');
  const contagem = $('f-contagem');
  const limpar = $('f-limpar');
  const maisInfo = $('f-mais-info');
  let dados = null;
  let resultado = [];
  let mostrados = 0;

  // Mesma regra de iniciais() e matiz() em visual.py: o monograma sai igual no servidor e aqui.
  function iniciais(nome) {
    const palavras = nome.match(/[\p{L}]+/gu) || [];
    const uteis = palavras.filter((p) => !PARTICULAS.has(p.toLowerCase()));
    const l = uteis.length ? uteis : palavras;
    if (!l.length) return '?';
    return l.length === 1 ? l[0][0].toUpperCase() : (l[0][0] + l[l.length - 1][0]).toUpperCase();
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
  function el(tag, props, ...filhos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) if (v != null) e.setAttribute(k, v);
    e.append(...filhos.filter((f) => f != null));
    return e;
  }

  function cartao(o) {
    const [slug, nome, n, ano, , poster, , nota] = o;
    const img = poster
      ? el('img', { class: 'poster poster-capa', src: `${dados.i}obra-${encodeURIComponent(slug)}.jpg`, width: 160, height: 226, alt: `Imagem de ${nome}`, loading: 'lazy', decoding: 'async' })
      : el('span', { class: 'poster-capa sem-poster', style: `--h:${MATIZES[crc32(slug) % MATIZES.length]}`, 'aria-hidden': 'true' }, iniciais(nome));
    const capaImg = el('span', { class: 'capa-img' }, img, nota ? el('span', { class: 'nota', title: 'Nota no TMDB' }, `★ ${nota.toFixed(1).replace('.', ',')}`) : null);
    return el('li', null, el('a', { class: 'capa', href: `/obra/${encodeURIComponent(slug)}/` }, capaImg, el('span', { class: 'capa-nome' }, nome), el('span', { class: 'apoio meta-capa' }, el('span', null, `${nf.format(n)} ${n === 1 ? 'crédito' : 'créditos'}`), ano ? el('span', null, String(ano)) : null)));
  }

  function ler() {
    const q = new URLSearchParams(location.search);
    campos.q.value = q.get('q') || '';
    campos.secao.value = q.get('secao') || '';
    if (campos.genero) campos.genero.value = q.get('genero') || '';
    campos.decada.value = q.get('decada') || '';
    campos.ordem.value = q.get('ordem') || 'creditos';
    campos.poster.checked = q.get('poster') === '1';
  }
  function gravar() {
    const q = new URLSearchParams();
    if (campos.q.value.trim()) q.set('q', campos.q.value.trim());
    if (campos.secao.value) q.set('secao', campos.secao.value);
    if (campos.genero && campos.genero.value) q.set('genero', campos.genero.value);
    if (campos.decada.value) q.set('decada', campos.decada.value);
    if (campos.ordem.value !== 'creditos') q.set('ordem', campos.ordem.value);
    if (campos.poster.checked) q.set('poster', '1');
    history.replaceState(null, '', location.pathname + (q.toString() ? `?${q}` : ''));
    return q.toString() !== '';
  }

  const ORDENS = {
    creditos: (a, b) => b[2] - a[2] || a[1].localeCompare(b[1], 'pt'),
    recentes: (a, b) => (b[3] ?? -1) - (a[3] ?? -1) || b[2] - a[2],
    antigas: (a, b) => (a[3] ?? 9999) - (b[3] ?? 9999) || b[2] - a[2],
    nota: (a, b) => (b[7] ?? -1) - (a[7] ?? -1) || b[2] - a[2],
    az: (a, b) => a[1].localeCompare(b[1], 'pt'),
  };

  function filtrar() {
    const t = norm(campos.q.value);
    const secao = campos.secao.value ? dados.s.indexOf(campos.secao.value) : null;
    const genero = campos.genero && campos.genero.value ? dados.g.indexOf(campos.genero.value) : null;
    const decada = campos.decada.value ? Number(campos.decada.value) : null;
    resultado = dados.o.filter((o) =>
      (!t || o.n.includes(t)) &&
      (secao === null || o[4] === secao) &&
      (genero === null || o[6].includes(genero)) &&
      (decada === null || (o[3] != null && o[3] >= decada && o[3] < decada + 10)) &&
      (!campos.poster.checked || o[5]));
    resultado.sort(ORDENS[campos.ordem.value] || ORDENS.creditos);
  }

  function desenhar(mais) {
    if (!mais) { lista.replaceChildren(); mostrados = 0; }
    const fim = Math.min(mostrados + POR, resultado.length);
    lista.append(...resultado.slice(mostrados, fim).map(cartao));
    mostrados = fim;
    const filtrando = gravar();
    contagem.hidden = false;
    contagem.textContent = resultado.length
      ? `${nf.format(resultado.length)} ${resultado.length === 1 ? 'obra' : 'obras'}${mostrados < resultado.length ? `, mostrando ${nf.format(mostrados)}` : ''}.`
      : 'Nenhuma obra com esses filtros. Tente tirar um filtro ou buscar só parte do título.';
    limpar.hidden = !filtrando;
    maisInfo.hidden = mostrados >= resultado.length;
    if (!maisInfo.hidden) {
      maisInfo.replaceChildren(el('button', { type: 'button', class: 'botao-sec', id: 'f-mais' }, `Mostrar mais ${nf.format(Math.min(POR, resultado.length - mostrados))}`));
      $('f-mais').addEventListener('click', () => desenhar(true));
    }
  }

  function aplicar() { filtrar(); desenhar(false); }
  let adiar;
  const aplicarLogo = () => { clearTimeout(adiar); adiar = setTimeout(aplicar, 120); };

  async function iniciar() {
    form.hidden = false;
    const nav = $('paginacao');
    contagem.hidden = false;
    contagem.textContent = 'Carregando o catálogo completo…';
    try {
      const r = await fetch(raiz.dataset.indice);
      if (!r.ok) throw new Error(r.status);
      dados = await r.json();
    } catch {
      form.hidden = true;
      contagem.hidden = true;
      return; // a lista e a paginação do HTML continuam valendo
    }
    for (const o of dados.o) o.n = norm(o[1]);
    if (nav) nav.hidden = true;
    ler();
    aplicar();
    form.addEventListener('submit', (e) => e.preventDefault());
    for (const c of Object.values(campos)) if (c) c.addEventListener(c === campos.q ? 'input' : 'change', c === campos.q ? aplicarLogo : aplicar);
    limpar.addEventListener('click', () => {
      campos.q.value = ''; campos.secao.value = ''; if (campos.genero) campos.genero.value = '';
      campos.decada.value = ''; campos.ordem.value = 'creditos'; campos.poster.checked = false;
      aplicar();
    });
  }
  iniciar();
})();
