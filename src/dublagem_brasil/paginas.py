"""Gera o site estático: uma página por dublador, ator original e obra, mais sitemap e cabeçalhos.

    python -m dublagem_brasil.paginas 2026-12 --dados dist/2026-12 --saida dist/site
    python -m dublagem_brasil.paginas --servir dist/site        # servidor local, como a Cloudflare

Lê `creditos.parquet` e `dubladores.parquet` de `--dados` e escreve em `--saida` o HTML de cada
página, os arquivos de `site/` (CSS, JS, fontes), os Parquet em `dados/<edição>/`, `sitemap.xml`,
`robots.txt` e `_headers`. O resultado vai para a Cloudflare (`cf deploy dist/site`).

Ganham página própria: todo dublador, ator original com pelo menos `--min-ator` créditos e obra
com pelo menos `--min-obra`. O resto continua acessível pelo explorador (DuckDB-WASM no
navegador), que a Cloudflare entrega como página única quando o navegador pede um caminho sem arquivo.

Atores e obras são agrupados pelo slug: "Grey DeLisle" e "Grey Delisle" viram uma página só,
que lista as grafias que juntou. A regra do slug é a mesma em `app.js` e no SQL do explorador.
"""
import argparse
import base64
import collections
import datetime
import hashlib
import html
import http.server
import json
import pathlib
import re
import shutil
import sys
import unicodedata
import urllib.parse

import pyarrow.parquet as pq

from . import visual
from .baixar import RAIZ

SITE = RAIZ / "site"
URL_PADRAO = "https://dubladex.ogoulart.dev"
DATASET = "https://huggingface.co/datasets/snowlew/dublagem-brasil"
WIKI = "https://dublagem.fandom.com/"
LIMITE_ARQUIVOS = 20_000  # plano gratuito da Cloudflare (arquivos por Worker de assets)
MIN_ATOR = 5
MIN_OBRA = 10
ANO_MIN = 1900
EXEMPLOS = (("ator", "Samuel L. Jackson"), ("dublador", "Márcio Simões"), ("obra", "One Piece"))
ASSETS = ("estilo.css", "app.js", "busca.js", "tema.js", "favicon.svg", "amostra.json")
# Autoria, mostrada no rodapé e no JSON-LD do início. O LinkedIn só aparece quando preenchido (os testes tiram o endereço para checar os dois casos).
AUTOR = {"nome": "goul4rt", "site": "https://ogoulart.dev", "github": "https://github.com/goul4rt", "linkedin": "https://br.linkedin.com/in/aroldo-barros"}
FOTOS_DIR = RAIZ / "data"
RETIRADA = "https://github.com/goul4rt/dublagem-brasil/issues/new?template=pedido-de-pessoa.yml"
OG_TOP = 150  # cartões de compartilhamento próprios para as páginas mais acessadas de cada tipo
COLUNAS = ["dublador", "obra", "obra_pagina", "ano_ini", "ano_fim", "personagem", "ator_original",
           "generico", "nota", "estudio", "secao"]
CSP = "; ".join([
    "default-src 'self'",
    # jsDelivr serve o DuckDB-WASM; o .wasm passa de 25 MiB e passa do limite por arquivo dos assets.
    "script-src 'self' https://cdn.jsdelivr.net 'wasm-unsafe-eval'",
    "worker-src 'self' blob:",
    # O DuckDB-WASM baixa a extensão de Parquet de extensions.duckdb.org na primeira leitura.
    "connect-src 'self' https://cdn.jsdelivr.net https://extensions.duckdb.org",
    "style-src 'self'",
    "style-src-attr 'unsafe-inline'",  # largura das barras de proporção
    "font-src 'self'",
    "img-src 'self' data:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


class ErroPaginas(Exception):
    pass


# ---------- texto ----------

def _sem_marcas(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c)[0] != "M")


def slug(s):
    """Minúsculas, sem acento, letras e números unidos por hífen. Igual a `slug()` em app.js."""
    if not s:
        return ""
    s = "".join(c if unicodedata.category(c)[0] in "LN" else "-" for c in _sem_marcas(s))
    return re.sub(r"-+", "-", s).strip("-")


def norm(s):
    """Texto de busca: como `slug`, com espaço no lugar do hífen. Igual a `norm()` em app.js."""
    return slug(s).replace("-", " ")


def num(n):
    return "—" if n is None else f"{n:,}".replace(",", ".")


def pct(x):
    """Inteiro, como Intl pt-BR. Abaixo de 0,5% mostra "<1%" em vez de um "0%" enganoso."""
    return "<1%" if 0 < x < 0.005 else f"{round(x * 100)}%"


def pct2(x):
    return f"{x * 100:.2f}".replace(".", ",") + "%"


def plural(n, um, varios):
    return f"{num(n)} {um if n == 1 else varios}"


def anos(ini, fim):
    if ini is None:
        return "—"
    if fim is None:
        return f"{ini}–presente"
    return str(ini) if fim == ini else f"{ini}–{fim}"


def periodo(ini, fim):
    if ini is None:
        return "—"
    return str(ini) if fim is None or fim == ini else f"{ini}–{fim}"


def lista_pt(itens):
    itens = list(itens)
    if len(itens) <= 1:
        return "".join(itens)
    return ", ".join(itens[:-1]) + " e " + itens[-1]


E = lambda s: html.escape(str(s), quote=True)  # noqa: E731


# ---------- dados ----------

class Dados:
    """Créditos e dubladores, com os agrupamentos que as páginas usam."""

    def __init__(self, creditos, dubladores, ano_max):
        self.ano_max = ano_max
        self.creditos = creditos
        self.dubladores = {d["nome"]: d for d in dubladores}
        self.por_dublador = collections.defaultdict(list)
        self.por_ator = collections.defaultdict(list)
        self.por_obra = collections.defaultdict(list)
        for c in creditos:
            self.por_dublador[c["dublador"]].append(c)
            if c["ator_original"] and slug(c["ator_original"]):
                self.por_ator[slug(c["ator_original"])].append(c)
            if slug(c["obra"]):
                self.por_obra[slug(c["obra"])].append(c)
        self.nome_ator = {s: _grafia(l, "ator_original") for s, l in self.por_ator.items()}
        self.nome_obra = {s: _grafia(l, "obra") for s, l in self.por_obra.items()}

    @classmethod
    def ler(cls, pasta, ano_max):
        pasta = pathlib.Path(pasta)
        creditos = pq.read_table(pasta / "creditos.parquet", columns=COLUNAS).to_pylist()
        dubladores = pq.read_table(pasta / "dubladores.parquet").to_pylist()
        return cls(creditos, dubladores, ano_max)

    def ano_ok(self, a):
        return a is not None and ANO_MIN <= a <= self.ano_max

    def periodo_de(self, lista):
        ini = [c["ano_ini"] for c in lista if self.ano_ok(c["ano_ini"])]
        fim = [c["ano_fim"] if c["ano_fim"] is not None else c["ano_ini"] for c in lista]
        fim = [a for a in fim if self.ano_ok(a)]
        return (min(ini) if ini else None, max(fim) if fim else None)


def _grafia(lista, coluna):
    """Grafia mais usada; empate vai para a primeira em ordem alfabética."""
    cont = collections.Counter(c[coluna] for c in lista)
    return min(cont, key=lambda k: (-cont[k], k))


def _recentes(c):
    return (c["ano_ini"] is None, -(c["ano_ini"] or 0), c["obra"], c["personagem"] is None, c["personagem"] or "")


# ---------- pedaços de HTML (mesmas classes de app.js) ----------

def _apoio(texto):
    return f'<span class="apoio">{E(texto)}</span>' if texto else ""


def carregar_fotos(pasta=None):
    """Manifesto de fotos do Commons (data/fotos.json, de `python -m dublagem_brasil.fotos`), só com o que tem arquivo."""
    pasta = pathlib.Path(pasta or FOTOS_DIR)
    saida = {}
    # Ordem de prioridade: Commons primeiro e o wiki por cima, porque para dublador a foto do wiki vale mais.
    for nome in ("fotos.json", "fotos-wiki.json"):
        caminho = pasta / nome
        if not caminho.exists():
            continue
        for chave, f in json.loads(caminho.read_text()).items():
            if chave.startswith("_") or not (pasta / "fotos" / f["arquivo"]).exists():
                continue
            saida[chave] = {**f, "pasta": pasta}
    return saida


class Html:
    def __init__(self, dados, estaticas, fotos=None):
        self.d = dados
        self.estaticas = estaticas  # {"dublador": set(slugs), "ator": ..., "obra": ...}
        self.fotos = fotos or {}

    def retrato(self, tipo, nome, tamanho="g"):
        """Foto do Commons se houver, senão o monograma."""
        s = slug(nome)
        f = self.fotos.get(f"{tipo}:{s}")
        if f:
            b64 = base64.b64encode((f["pasta"] / "fotos" / f["arquivo"]).read_bytes()).decode()
            return visual.foto(b64, nome, tamanho)
        return visual.avatar(nome, s, tamanho)

    def credito(self, tipo, nome):
        """Linha de crédito da foto (autor, licença e origem), ou None sem foto. Exigência das licenças CC BY e BY-SA."""
        f = self.fotos.get(f"{tipo}:{slug(nome)}")
        if not f:
            return None
        if f.get("fonte") == "wiki":
            # O wiki não registra licença por arquivo: não afirmamos nenhuma, e deixamos o caminho para pedir retirada.
            pagina = f["pagina"] if str(f["pagina"]).startswith("https://dublapedia.com/wiki/") else None
            origem = f'<a href="{E(pagina)}" rel="noopener" target="_blank">Dublapédia</a>' if pagina else "Dublapédia"
            return (f'Foto: {origem}, enviada pela comunidade. <a href="{RETIRADA}" rel="noopener" target="_blank">Pedir retirada</a>')
        pagina = f["pagina"] if str(f["pagina"]).startswith("https://commons.wikimedia.org/") else None
        autor = f'<a href="{E(pagina)}" rel="noopener" target="_blank">{E(f["autor"])}</a>' if pagina else E(f["autor"])
        url = f.get("licenca_url") or ""
        licenca = (f'<a href="{E(url)}" rel="noopener license" target="_blank">{E(f["licenca"])}</a>'
                   if url.startswith("https://creativecommons.org/") else E(f["licenca"]))
        return f"Foto: {autor}, {licenca}, via Wikimedia Commons"

    def href(self, tipo, s):
        return f"/{tipo}/{urllib.parse.quote(s)}/"

    def link(self, tipo, nome, texto=None):
        s = slug(nome)
        t = E(nome if texto is None else texto)
        if not s:
            return t
        rel = "" if s in self.estaticas[tipo] else ' rel="nofollow"'
        return f'<a href="{self.href(tipo, s)}"{rel}>{t}</a>'

    def pessoa(self, tipo, nome, tamanho="p"):
        """Monograma colorido ao lado do link, para dubladores e atores originais."""
        s = slug(nome)
        return f'<span class="com-av">{visual.avatar(nome, s, tamanho)}{self.link(tipo, nome)}</span>'

    # Nas tabelas o texto é a grafia da linha; o endereço é o do grupo.
    def link_ator(self, nome):
        return self.link("ator", nome) if nome else '<span class="vazio-celula">—</span>'

    def link_obra(self, nome):
        return self.link("obra", nome)

    @staticmethod
    def celula(v):
        return '<span class="vazio-celula">—</span>' if v in (None, "") else E(v)

    @staticmethod
    def personagem(c):
        if not c["personagem"]:
            return '<span class="vazio-celula">sem personagem definido</span>'
        return f'<span class="generico">{E(c["personagem"])}</span>' if c["generico"] else E(c["personagem"])

    @staticmethod
    def cabeca(titulo, rotulo=None, lede=None, meta=(), avatar=None):
        partes = ['<header class="cabeca">']
        if rotulo:
            partes.append(f'<p class="rotulo">{E(rotulo)}</p>')
        h1 = f'<h1 tabindex="-1">{E(titulo)}</h1>'
        partes.append(f'<div class="cabeca-titulo">{avatar}{h1}</div>' if avatar else h1)
        if lede:
            partes.append(f'<p class="lede">{lede}</p>')
        meta = [m for m in meta if m]
        if meta:
            partes.append('<p class="meta">' + "".join(f"<span>{m}</span>" for m in meta) + "</p>")
        partes.append("</header>")
        return "".join(partes)

    @staticmethod
    def fichas(itens):
        partes = ['<div class="fichas">']
        for rotulo, valor, apoio in itens:
            partes.append(f'<div class="ficha"><span class="rotulo">{E(rotulo)}</span><strong class="ficha-valor">{E(valor)}</strong>')
            if apoio:
                partes.append(f'<span class="ficha-apoio">{E(apoio)}</span>')
            partes.append("</div>")
        partes.append("</div>")
        return "".join(partes)

    @staticmethod
    def lista_contagem(itens, rotulo_nome, unidade="créditos"):
        """itens: (nome_html, apoio_texto|None, valor_texto)."""
        linhas = "".join(
            f'<li><span class="lista-nome">{nome}{_apoio(apoio)}</span>'
            f'<span class="num mono">{E(valor)}<span class="sr"> {E(unidade)}</span></span></li>'
            for nome, apoio, valor in itens)
        return (f'<div class="lista-cabeca" aria-hidden="true"><span class="rotulo">{E(rotulo_nome)}</span>'
                f'<span class="rotulo">{E(unidade)}</span></div><ol class="lista">{linhas}</ol>')

    @staticmethod
    def lista_barras(itens, rotulo_nome, maximo, total, extra="", visiveis=None):
        """itens: (nome_html, apoio|None, n). Itens além de `visiveis` saem ocultos."""
        linhas = "".join(
            f'<li{" hidden" if visiveis is not None and i >= visiveis else ""}><span class="lista-nome">{nome}{_apoio(apoio)}</span>'
            f'<span class="barra" aria-hidden="true"><span style="width:{max(1, n / maximo * 100):.1f}%"></span></span>'
            f'<span class="num mono">{num(n)}<span class="sr"> créditos</span></span>'
            f'<span class="pct mono">{pct(n / total)}</span></li>'
            for i, (nome, apoio, n) in enumerate(itens))
        return (f'<div class="lista-cabeca" aria-hidden="true"><span class="rotulo">{E(rotulo_nome)}</span>'
                f'<span class="rotulo">créditos</span></div><ol class="lista vozes"{extra}>{linhas}</ol>')

    @staticmethod
    def tabela(colunas, linhas, legenda, inicial, unidade=("crédito", "créditos"), atributos=None):
        """Tabela completa no HTML. O app.js mostra `inicial` linhas e o botão "Mostrar mais"."""
        total = len(linhas)
        status = (f"Mostrando {num(min(inicial, total))} de {plural(total, *unidade)}."
                  if total > inicial else f"{plural(total, *unidade)}.")
        # data-ord: o app.js põe um botão de ordenar em cada cabeçalho (sem JS, o cabeçalho é só texto).
        cab = "".join(f'<th scope="col" data-ord="{"num" if cls and "col-ano" in cls else "texto"}">{E(t)}</th>'
                      for t, cls, _ in colunas)
        corpo = []
        for i, c in enumerate(linhas):
            attrs = (atributos(c) if atributos else "") + (" hidden" if i >= inicial else "")
            celulas = "".join(f'<td class="{cls}">{f(c)}</td>' if cls else f"<td>{f(c)}</td>" for _, cls, f in colunas)
            corpo.append(f"<tr{attrs}>{celulas}</tr>")
        return (f'<div class="secao" style="margin-top:0" data-paginada="{inicial}" data-unidade="{E(unidade[0])}|{E(unidade[1])}">'
                f'<p class="status-tabela" aria-live="polite" tabindex="-1">{E(status)}</p>'
                f'<div class="tabela-rolagem" role="region" aria-label="{E(legenda)}" tabindex="0"><table>'
                f'<caption class="sr">{E(legenda)}</caption><thead><tr>{cab}</tr></thead><tbody>{"".join(corpo)}</tbody></table></div>'
                f'<button type="button" class="botao mais"{" hidden" if total <= inicial else ""}>Mostrar mais</button></div>')


# ---------- páginas ----------

def _secao(html_interno):
    return f'<div class="secao">{html_interno}</div>' if html_interno else ""


def pagina_inicio(d, h):
    total = len(d.creditos)
    com_ator = sum(1 for c in d.creditos if c["ator_original"])
    obras = len({c["obra"] for c in d.creditos})
    atores = len({c["ator_original"] for c in d.creditos if c["ator_original"]})
    top_atores = sorted(d.por_ator.items(), key=lambda kv: (-len(kv[1]), d.nome_ator[kv[0]]))[:8]
    top_dub = sorted(d.por_dublador.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:8]
    exemplos = []
    for tipo, nome in EXEMPLOS:
        if slug(nome) in h.estaticas[tipo]:
            exemplos.append(h.link(tipo, nome))
    corpo = (
        '<section class="heroi"><h1 tabindex="-1">Quem dubla quem no Brasil</h1>'
        f'<p class="lede">{num(total)} créditos da dublagem brasileira, tirados da Dublapédia. '
        'Busque um dublador, um ator original, uma obra ou um personagem.</p>'
        '<form class="busca busca-grande" role="search" action="/busca/" method="get">'
        '<label for="q-inicio" class="rotulo">Dublador, ator original, obra ou personagem</label>'
        '<div class="busca-linha"><input id="q-inicio" name="q" type="search" autocomplete="off" spellcheck="false" '
        'placeholder="Ex.: Samuel L. Jackson, Márcio Simões, One Piece" required minlength="2">'
        '<button type="submit" class="botao-primario">Buscar</button></div></form>'
        + (f'<p class="exemplos">Para começar: {", ".join(exemplos)}.</p>' if exemplos else "")
        + "</section>"
        + h.fichas([
            ("Créditos", num(total), "dublador, personagem e obra"),
            ("Dubladores", num(len(d.dubladores)), "com página na wiki"),
            ("Obras", num(obras), "títulos distintos"),
            ("Atores originais", num(atores), "nomes distintos"),
        ])
        + '<div class="grade-2 secao">'
        + '<section class="cartao"><h3>Atores originais com mais créditos</h3>'
        + h.lista_contagem([(h.pessoa("ator", d.nome_ator[s]), plural(len({c["dublador"] for c in l}), "voz brasileira", "vozes brasileiras"), num(len(l)))
                            for s, l in top_atores], "Ator original")
        + '</section><section class="cartao"><h3>Dubladores com mais créditos</h3>'
        + h.lista_contagem([(h.pessoa("dublador", n), None, num(len(l))) for n, l in top_dub], "Dublador")
        + "</section></div>"
        + f'<p class="apoio secao">Um crédito é um dublador fazendo um personagem em uma obra. O ator original aparece em '
          f'{pct2(com_ator / total)} dos créditos, quando a wiki informa.</p>'
    )
    return {
        "titulo": "Dublagem Brasil: quem dubla quem no Brasil",
        "descricao": f"Consulte {num(total)} créditos da dublagem brasileira: quem dublou quem, em qual obra, em que ano. "
                     f"{num(len(d.dubladores))} dubladores e {num(obras)} obras, com dados abertos da Dublapédia.",
        "corpo": corpo,
        "jsonld": {"@context": "https://schema.org", "@type": "WebSite", "name": "Dublagem Brasil", "inLanguage": "pt-BR",
                   "description": "Consulta aos créditos da dublagem brasileira, com dados abertos da Dublapédia.",
                   "creator": _pessoa_autor(), "isBasedOn": WIKI, "license": "https://creativecommons.org/licenses/by-sa/3.0/deed.pt_BR",
                   "sameAs": [DATASET, "https://github.com/goul4rt/dublagem-brasil"]},
    }


def pagina_dublador(d, h, nome):
    info = d.dubladores.get(nome, {"nome": nome})
    lista = sorted(d.por_dublador.get(nome, []), key=_recentes)
    ini, fim = d.periodo_de(lista)
    obras = len({c["obra"] for c in lista})
    cont_ator = collections.Counter(slug(c["ator_original"]) for c in lista if c["ator_original"] and slug(c["ator_original"]))
    atores = sorted(cont_ator.items(), key=lambda kv: (-kv[1], d.nome_ator[kv[0]]))[:10]
    secoes = sorted(collections.Counter(c["secao"] for c in lista).items(), key=lambda kv: (-kv[1], kv[0] is None, kv[0] or ""))
    polo = info.get("polo") or info.get("polo_exterior")
    wiki = info.get("pagina_url") if str(info.get("pagina_url") or "").startswith(WIKI) else None

    meta = [f"Atua em {E(info['polos'])}" if info.get("polos") else None,
            f'<a href="{E(wiki)}" rel="noopener" target="_blank">Página na Dublapédia</a>' if wiki else None,
            h.credito("dublador", nome)]
    nome_completo = info.get("nome_completo")
    corpo = h.cabeca(nome, "Dublador", f"Nome completo: {E(nome_completo)}" if nome_completo and nome_completo != nome else None, meta,
                     avatar=h.retrato("dublador", nome, "g"))
    corpo += h.fichas([
        ("Créditos", num(len(lista)), None), ("Obras", num(obras), None),
        ("Período", periodo(ini, fim), "anos das obras"),
        ("Polo", polo or "—", f"situação: {info['situacao']}" if info.get("situacao") else None),
    ])
    if lista:
        corpo += _secao(visual.grafico_anos([c["ano_ini"] for c in lista], d.ano_max))
        cartao_atores = (h.lista_barras([(h.pessoa("ator", d.nome_ator[s]), None, n) for s, n in atores], "Ator original", atores[0][1], len(lista))
                         if atores else '<p class="apoio">A wiki não informa ator original nos créditos desta pessoa.</p>')
        botoes = "".join(
            f'<li><button type="button" class="botao-linha" aria-pressed="false" data-secao="{E(s or "")}">'
            f'<span class="botao-linha-nome">{E(s or "sem seção")}</span><span class="mono">{num(n)}</span></button></li>'
            for s, n in secoes[:8])
        corpo += ('<div class="grade-2 secao"><section class="cartao"><h3>Atores originais que mais dublou</h3>' + cartao_atores
                  + '</section><section class="cartao"><h3>Créditos por seção</h3><p class="apoio">Clique para filtrar a tabela.</p>'
                  f'<ul class="lista botoes-secao">{botoes}</ul></section></div>')
        opcoes = f'<option value="*">Todas as seções ({num(len(lista))})</option>' + "".join(
            f'<option value="{E(s or "")}">{E(s or "sem seção")} ({num(n)})</option>' for s, n in secoes)
        tabela = h.tabela(
            [("Ano", "col-ano mono", lambda c: anos(c["ano_ini"], c["ano_fim"])),
             ("Obra", None, lambda c: h.link_obra(c["obra"])),
             ("Personagem", None, h.personagem),
             ("Ator original", None, lambda c: h.link_ator(c["ator_original"])),
             ("Seção", "col-curta", lambda c: h.celula(c["secao"])),
             ("Nota", "col-curta", lambda c: h.celula(c["nota"]))],
            lista, f"Créditos de {nome}", 200,
            atributos=lambda c: f' data-busca="{E(norm(" ".join(filter(None, (c["obra"], c["personagem"], c["ator_original"])))))}" data-secao="{E(c["secao"] or "")}"')
        corpo += ('<section class="secao" data-filtravel><h2>Créditos</h2><div class="controles">'
                  '<div class="campo"><label for="filtro-texto" class="rotulo">Filtrar por obra, personagem ou ator original</label>'
                  '<input id="filtro-texto" type="search" autocomplete="off" placeholder="Ex.: Pulp Fiction, Nick Fury"></div>'
                  f'<div class="campo"><label for="filtro-secao" class="rotulo">Seção da página</label><select id="filtro-secao">{opcoes}</select></div>'
                  f'</div>{tabela}</section>')
    else:
        corpo += '<section class="secao"><h2>Créditos</h2><p class="vazio">Nenhum crédito nesta edição.</p></section>'

    destaque = lista_pt([d.nome_ator[s] for s, _ in atores[:3]])
    descricao = (f"{nome} tem {plural(len(lista), 'crédito', 'créditos')} de dublagem em {plural(obras, 'obra', 'obras')}"
                 + (f", de {periodo(ini, fim)}" if ini else "") + "."
                 + (f" Atores que mais dublou: {destaque}." if destaque else ""))
    jsonld = {"@context": "https://schema.org", "@type": "Person", "name": nome, "jobTitle": "Dublador"}
    if nome_completo and nome_completo != nome:
        jsonld["alternateName"] = nome_completo
    if wiki:
        jsonld["sameAs"] = [wiki]
    return {"titulo": f"{nome}: {plural(len(lista), 'crédito', 'créditos')} de dublagem · Dublagem Brasil",
            "descricao": descricao, "corpo": corpo, "jsonld": jsonld}


def _grafias(cont, rotulo):
    if len(cont) < 2:
        return None
    partes = [f"{E(n)} ({num(k)})" for n, k in sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))]
    return f"{rotulo}: {lista_pt(partes)}"


def pagina_ator(d, h, s):
    lista = d.por_ator[s]
    nome = d.nome_ator[s]
    ini, fim = d.periodo_de(lista)
    por_dub = collections.defaultdict(list)
    for c in lista:
        por_dub[c["dublador"]].append(c)
    vozes = sorted(((dub, len(l), *d.periodo_de(l)) for dub, l in por_dub.items()), key=lambda v: (-v[1], v[0]))
    total = len(lista)
    principal, n_principal = vozes[0][0], vozes[0][1]
    if len(vozes) == 1:
        lede = (f"{'O único crédito' if total == 1 else f'Todos os {num(total)} créditos'} com {nome} no original "
                f"{'é' if total == 1 else 'são'} de {principal}.")
    else:
        lede = (f"{principal} fez {num(n_principal)} dos {num(total)} créditos ({pct(n_principal / total)}). "
                f"Ao todo, {num(len(vozes))} dubladores fizeram papéis de {nome}.")
    obras = len({c["obra"] for c in lista})
    grafias = _grafias(collections.Counter(c["ator_original"] for c in lista), "Grafias na wiki")

    corpo = h.cabeca(f"Vozes brasileiras de {nome}", "Ator original", E(lede), [grafias, h.credito("ator", nome)],
                     avatar=h.retrato("ator", nome, "g"))
    corpo += h.fichas([("Créditos", num(total), None), ("Dubladores", num(len(vozes)), None),
                       ("Obras", num(obras), None), ("Período", periodo(ini, fim), "anos das obras")])
    # Destaque: a voz que mais fez este ator e a divisão entre todas as vozes.
    pilha = visual.pilha_vozes([(v[0], v[1]) for v in vozes], total, lambda n: h.link("dublador", n)) if len(vozes) > 1 else ""
    corpo += ('<section class="secao"><div class="cartao heroi-voz">'
              f'<div class="heroi-voz-topo">{h.retrato("dublador", principal, "gg")}<div class="heroi-voz-texto">'
              '<p class="rotulo">Voz principal no Brasil</p>'
              f'<p class="heroi-voz-nome">{h.link("dublador", principal)}</p>'
              f'<p class="apoio">{E(pct(n_principal / total))} dos {num(total)} créditos'
              f'{", em " + periodo(vozes[0][2], vozes[0][3]) if vozes[0][2] else ""}.</p>'
              + (f'<p class="apoio foto-credito">{h.credito("dublador", principal)}</p>' if h.credito("dublador", principal) else "")
              + "</div></div>"
              f'{pilha}</div></section>')
    corpo += _secao(visual.grafico_anos([c["ano_ini"] for c in lista], d.ano_max))
    corpo += ('<section class="secao"><h2>Quem dubla</h2><div class="cartao">'
              + h.lista_barras([(h.pessoa("dublador", v[0]), periodo(v[2], v[3]), v[1]) for v in vozes], "Dublador", n_principal, total,
                               extra=' data-vozes="30"', visiveis=30)
              + (f'<button type="button" class="botao mais" data-mostrar-vozes>Mostrar todas as {num(len(vozes))} vozes</button>' if len(vozes) > 30 else "")
              + "</div></section>")
    papeis = sorted(lista, key=lambda c: (c["ano_ini"] is None, -(c["ano_ini"] or 0), c["obra"], c["dublador"]))
    corpo += '<section class="secao"><h2>Papéis recentes</h2>' + h.tabela(
        [("Ano", "col-ano mono", lambda c: anos(c["ano_ini"], c["ano_fim"])),
         ("Obra", None, lambda c: h.link_obra(c["obra"])),
         ("Personagem", None, h.personagem),
         ("Dublador", None, lambda c: h.link("dublador", c["dublador"])),
         ("Nota", "col-curta", lambda c: h.celula(c["nota"]))],
        papeis, f"Papéis de {nome} e quem dublou", 50) + "</section>"
    jsonld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Vozes brasileiras de {nome}",
              "itemListElement": [{"@type": "ListItem", "position": i, "name": v[0],
                                   "url": h.href("dublador", slug(v[0]))} for i, v in enumerate(vozes[:10], 1)]}
    return {"titulo": f"Quem dubla {nome} no Brasil · Dublagem Brasil",
            "descricao": f"{lede} Veja quem fez cada papel, obra por obra.", "corpo": corpo, "jsonld": jsonld}


def pagina_obra(d, h, s):
    lista = d.por_obra[s]
    nome = d.nome_obra[s]
    ini, fim = d.periodo_de(lista)
    dubladores = len({c["dublador"] for c in lista})
    estudios = sorted({c["estudio"] for c in lista if c["estudio"]})
    paginas = collections.Counter(c["obra_pagina"] for c in lista if c["obra_pagina"])
    wiki = f"{WIKI}wiki/{urllib.parse.quote(_grafia_pagina(paginas).replace(' ', '_'), safe='')}" if paginas else None
    grafias = _grafias(collections.Counter(c["obra"] for c in lista), "Títulos na wiki")

    corpo = h.cabeca(nome, "Obra", None, [f'<a href="{E(wiki)}" rel="noopener" target="_blank">Página na Dublapédia</a>' if wiki else None, grafias],
                     avatar=visual.avatar(nome, s, "g", "obra"))
    corpo += h.fichas([("Dubladores", num(dubladores), None), ("Créditos", num(len(lista)), None),
                       ("Período", periodo(ini, fim), "anos das obras"),
                       ("Estúdios", num(len(estudios)) if estudios else "—", ", ".join(estudios) if estudios else "não informado na wiki")])
    corpo += _secao(visual.grafico_anos([c["ano_ini"] for c in lista], d.ano_max, "Créditos por ano de início"))
    elenco = sorted(lista, key=lambda c: (c["generico"], c["personagem"] is None, c["personagem"] or "",
                                          c["ano_ini"] is None, c["ano_ini"] or 0, c["dublador"]))
    corpo += '<section class="secao"><h2>Elenco</h2>' + h.tabela(
        [("Personagem", None, h.personagem),
         ("Dublador", None, lambda c: h.link("dublador", c["dublador"])),
         ("Ator original", None, lambda c: h.link_ator(c["ator_original"])),
         ("Ano", "col-ano mono", lambda c: anos(c["ano_ini"], c["ano_fim"])),
         ("Nota", "col-curta", lambda c: h.celula(c["nota"]))],
        elenco, f"Elenco de dublagem de {nome}", 200) + "</section>"
    jsonld = {"@context": "https://schema.org", "@type": "CreativeWork", "name": nome}
    if wiki:
        jsonld["sameAs"] = [wiki]
    return {"titulo": f"{nome}: elenco da dublagem brasileira · Dublagem Brasil",
            "descricao": f"Elenco de dublagem brasileira de {nome}: {plural(dubladores, 'dublador', 'dubladores')} "
                         f"em {plural(len(lista), 'crédito', 'créditos')}. Personagens, dubladores e atores originais.",
            "corpo": corpo, "jsonld": jsonld}


def _grafia_pagina(cont):
    return min(cont, key=lambda k: (-cont[k], k))


def pagina_busca():
    return {"titulo": "Busca · Dublagem Brasil", "descricao": "Busca nos créditos da dublagem brasileira.",
            "corpo": '<section class="carregando"><h1 tabindex="-1">Busca</h1><p class="lede">Carregando os dados para buscar.</p></section>',
            "robots": "noindex"}


# ---------- montagem ----------

def _versao(caminho):
    return hashlib.sha256(caminho.read_bytes()).hexdigest()[:10]


def _autor_html():
    links = [f'<a href="{E(AUTOR["site"])}" rel="author noopener">Site</a>',
             f'<a href="{E(AUTOR["github"])}" rel="me noopener">GitHub</a>']
    if AUTOR["linkedin"]:
        links.append(f'<a href="{E(AUTOR["linkedin"])}" rel="me noopener">LinkedIn</a>')
    return f'Feito por <a href="{E(AUTOR["site"])}" rel="author noopener">{E(AUTOR["nome"])}</a>. ' + " ".join(links)


def _pessoa_autor():
    mesmo = [AUTOR["site"], AUTOR["github"]] + ([AUTOR["linkedin"]] if AUTOR["linkedin"] else [])
    return {"@type": "Person", "name": AUTOR["nome"], "url": AUTOR["site"], "sameAs": mesmo}


def montar_html(modelo, pagina, *, tipo, chave, url, edicao, versoes, imagem=None, indice=""):
    jsonld = pagina.get("jsonld")
    if jsonld and "url" not in jsonld:
        jsonld = {**jsonld, "url": url}
    head = [f'<link rel="canonical" href="{E(url)}">' if pagina.get("robots") != "noindex" else "",
            f'<meta name="robots" content="{pagina["robots"]}">' if pagina.get("robots") else "",
            f'<meta property="og:title" content="{E(pagina["titulo"])}">',
            f'<meta property="og:description" content="{E(pagina["descricao"])}">',
            f'<meta property="og:url" content="{E(url)}">',
            '<meta property="og:type" content="website"><meta property="og:site_name" content="Dublagem Brasil">'
            '<meta property="og:locale" content="pt_BR">']
    if imagem:
        head.append(f'<meta property="og:image" content="{E(imagem)}"><meta property="og:image:width" content="1200">'
                    f'<meta property="og:image:height" content="630"><meta property="og:image:alt" content="{E(pagina["titulo"])}">'
                    '<meta name="twitter:card" content="summary_large_image">')
    else:
        head.append('<meta name="twitter:card" content="summary">')
    if jsonld:
        # "<" escapado para o JSON nunca fechar a tag <script>.
        head.append('<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace("<", "\\u003c") + "</script>")
    trocas = {
        "%%TITULO%%": E(pagina["titulo"]), "%%DESCRICAO%%": E(pagina["descricao"]), "%%HEAD%%": "\n".join(filter(None, head)),
        "%%PAGINA%%": tipo, "%%CHAVE%%": E(chave), "%%EDICAO%%": E(edicao), "%%INDICE%%": E(indice), "%%AUTOR%%": _autor_html(),
        "%%BUSCA_TOPO%%": " hidden" if tipo == "inicio" else "",
        "%%V_CSS%%": versoes["estilo.css"], "%%V_JS%%": versoes["app.js"], "%%V_BUSCA%%": versoes["busca.js"], "%%V_TEMA%%": versoes["tema.js"],
        "%%CORPO%%": pagina["corpo"],  # por último: o texto dos dados nunca passa por outra troca
    }
    saida = modelo
    for k, v in trocas.items():
        saida = saida.replace(k, v)
    return saida


def _headers():
    imutavel = "  Cache-Control: public, max-age=31536000, immutable"
    blocos = ["/*", f"  Content-Security-Policy: {CSP}", "  X-Content-Type-Options: nosniff",
              "  Referrer-Policy: strict-origin-when-cross-origin", "  X-Frame-Options: DENY",
              "  Permissions-Policy: camera=(), microphone=(), geolocation=(), browsing-topics=()", ""]
    for caminho in ("/estilo.css", "/app.js", "/busca.js", "/tema.js", "/fonts/*", "/dados/*"):
        blocos += [caminho, imutavel, ""]
    return "\n".join(blocos)


def gerar(dados_dir, saida, *, edicao, url_base=URL_PADRAO, min_ator=MIN_ATOR, min_obra=MIN_OBRA,
          limite=LIMITE_ARQUIVOS, data_extracao=None, site=SITE, ano_max=None, og_top=OG_TOP, fotos_dir=None):
    dados_dir, saida, site = pathlib.Path(dados_dir), pathlib.Path(saida), pathlib.Path(site)
    url_base = url_base.rstrip("/")
    ano_max = ano_max or datetime.date.today().year + 1
    d = Dados.ler(dados_dir, ano_max)

    # Só ganham arquivo os slugs ASCII; os outros ficam com o explorador.
    estaticas = {
        "dublador": {slug(n) for n in set(d.dubladores) | set(d.por_dublador) if slug(n).isascii() and slug(n)},
        "ator": {s for s, l in d.por_ator.items() if len(l) >= min_ator and s.isascii()},
        "obra": {s for s, l in d.por_obra.items() if len(l) >= min_obra and s.isascii()},
    }
    nomes_dub = {slug(n): n for n in set(d.dubladores) | set(d.por_dublador)}
    if len(nomes_dub) != len(set(d.dubladores) | set(d.por_dublador)):
        raise ErroPaginas("Dois dubladores com o mesmo slug: o endereço de um deles ficaria ambíguo.")

    assets_fontes = sorted((site / "fonts").glob("*"))
    # Cartões: os `og_top` maiores de cada tipo, mais o padrão do início. O teto de arquivos conta todos.
    topo = {
        "dublador": sorted(estaticas["dublador"], key=lambda x: (-len(d.por_dublador.get(nomes_dub[x], [])), x))[:og_top],
        "ator": sorted(estaticas["ator"], key=lambda x: (-len(d.por_ator[x]), x))[:og_top],
        "obra": sorted(estaticas["obra"], key=lambda x: (-len(d.por_obra[x]), x))[:og_top],
    } if og_top else {"dublador": [], "ator": [], "obra": []}
    n_og = (sum(len(v) for v in topo.values()) + 1) if og_top else 0
    total_arquivos = (sum(len(v) for v in estaticas.values()) + 2  # páginas + início + busca
                      + len(ASSETS) + len(assets_fontes) + 3 + 3  # parquet + índice, sitemap, robots, _headers
                      + n_og)
    if total_arquivos > limite:
        raise ErroPaginas(f"{total_arquivos} arquivos passam do limite de {limite}. Suba --min-ator ou --min-obra.")

    if saida.exists():
        shutil.rmtree(saida)
    saida.mkdir(parents=True)
    for nome in ASSETS:
        shutil.copy2(site / nome, saida / nome)
    (saida / "fonts").mkdir()
    for f in assets_fontes:
        shutil.copy2(f, saida / "fonts" / f.name)
    (saida / "dados" / edicao).mkdir(parents=True)
    for nome in ("creditos.parquet", "dubladores.parquet"):
        shutil.copy2(dados_dir / nome, saida / "dados" / edicao / nome)

    versoes = {n: _versao(site / n) for n in ("estilo.css", "app.js", "busca.js", "tema.js")}
    indice_json = json.dumps(_indice(d, estaticas, edicao), ensure_ascii=False, separators=(",", ":"))
    (saida / "dados" / edicao / "indice.json").write_text(indice_json)
    indice = f"/dados/{edicao}/indice.json?v={hashlib.sha256(indice_json.encode()).hexdigest()[:10]}"
    og = _cartoes(d, site, saida, topo, edicao, url_base) if og_top else {}
    modelo = (site / "modelo.html").read_text()
    h = Html(d, estaticas, carregar_fotos(fotos_dir))
    urls = []

    def escrever(caminho_rel, pagina, tipo, chave):
        url = url_base + caminho_rel
        imagem = og.get((tipo, chave)) or og.get(("inicio", ""))
        destino = saida / caminho_rel.strip("/") / "index.html" if caminho_rel != "/" else saida / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(montar_html(modelo, pagina, tipo=tipo, chave=chave, url=url, edicao=edicao, versoes=versoes,
                                       imagem=imagem, indice=indice))
        if pagina.get("robots") != "noindex":
            urls.append(url)

    escrever("/", pagina_inicio(d, h), "inicio", "")
    escrever("/busca/", pagina_busca(), "busca", "")
    for s in sorted(estaticas["dublador"]):
        escrever(f"/dublador/{s}/", pagina_dublador(d, h, nomes_dub[s]), "dublador", s)
    for s in sorted(estaticas["ator"]):
        escrever(f"/ator/{s}/", pagina_ator(d, h, s), "ator", s)
    for s in sorted(estaticas["obra"]):
        escrever(f"/obra/{s}/", pagina_obra(d, h, s), "obra", s)

    data = data_extracao or _data_extracao(dados_dir)
    (saida / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{E(u)}</loc><lastmod>{data}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    (saida / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /busca/\n\nSitemap: {url_base}/sitemap.xml\n")
    (saida / "_headers").write_text(_headers())

    arquivos = sum(1 for p in saida.rglob("*") if p.is_file())
    return {"paginas": {k: len(v) for k, v in estaticas.items()}, "arquivos": arquivos, "urls": len(urls)}


def _indice(d, estaticas, edicao):
    """Índice da busca instantânea: só o que tem página, como [nome, slug, créditos]. Compacto de propósito."""
    nomes_dub = {slug(n): n for n in set(d.dubladores) | set(d.por_dublador)}
    por_creditos = lambda itens: sorted(itens, key=lambda x: (-x[2], x[0]))  # noqa: E731
    return {
        "e": edicao,
        "d": por_creditos([nomes_dub[s], s, len(d.por_dublador.get(nomes_dub[s], []))] for s in estaticas["dublador"]),
        "a": por_creditos([d.nome_ator[s], s, len(d.por_ator[s])] for s in estaticas["ator"]),
        "o": por_creditos([d.nome_obra[s], s, len(d.por_obra[s])] for s in estaticas["obra"]),
    }


def _cartoes(d, site, saida, topo, edicao, url_base):
    """Gera os PNGs e devolve {(tipo, slug): url}. Sem Pillow, não gera nenhum e o site usa `summary`."""
    try:
        from .cartoes import cartao
    except ImportError:
        print("aviso: Pillow não instalado (uv sync --group site); sem cartões de compartilhamento", file=sys.stderr)
        return {}
    rodape = url_base.replace("https://", "").replace("http://", "")
    mapa = {}

    def fazer(chave, arquivo, **campos):
        if cartao(saida / "og" / arquivo, site=site, rodape=rodape, **campos):
            mapa[chave] = f"{url_base}/og/{arquivo}"

    total, dubs = len(d.creditos), len(d.dubladores)
    fazer(("inicio", ""), "padrao.png", rotulo="Dados abertos da dublagem brasileira", titulo="Quem dubla quem no Brasil",
          destaque=num(total), legenda=f"créditos · {num(dubs)} dubladores · edição {edicao}")
    nomes_dub = {slug(n): n for n in set(d.dubladores) | set(d.por_dublador)}
    for s in topo["dublador"]:
        lista = d.por_dublador.get(nomes_dub[s], [])
        ini, fim = d.periodo_de(lista)
        fazer(("dublador", s), f"dublador-{s}.png", rotulo="Dublador", titulo=nomes_dub[s],
              destaque=plural(len(lista), "crédito", "créditos"),
              legenda=f"{plural(len({c['obra'] for c in lista}), 'obra', 'obras')}" + (f" · {periodo(ini, fim)}" if ini else ""))
    for s in topo["ator"]:
        lista = d.por_ator[s]
        vozes = collections.Counter(c["dublador"] for c in lista)
        (voz, n), = vozes.most_common(1)
        fazer(("ator", s), f"ator-{s}.png", rotulo="Ator original", titulo=f"Quem dubla {d.nome_ator[s]}",
              destaque=f"{voz} · {pct(n / len(lista))}",
              legenda=f"{plural(len(lista), 'crédito', 'créditos')} · {plural(len(vozes), 'dublador', 'dubladores')}")
    for s in topo["obra"]:
        lista = d.por_obra[s]
        ini, fim = d.periodo_de(lista)
        fazer(("obra", s), f"obra-{s}.png", rotulo="Obra", titulo=d.nome_obra[s],
              destaque=plural(len({c["dublador"] for c in lista}), "dublador", "dubladores"),
              legenda=plural(len(lista), "crédito", "créditos") + (f" · {periodo(ini, fim)}" if ini else ""))
    return mapa


def _data_extracao(dados_dir):
    meta = pathlib.Path(dados_dir) / "edicao.json"
    if meta.exists():
        valor = json.loads(meta.read_text()).get("data_extracao")
        if valor:
            return str(valor)[:10]
    return datetime.date.today().isoformat()


# ---------- servidor local que imita a Cloudflare ----------

def _regras_headers(texto):
    regras, atual = [], None
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        if not linha.startswith(" "):
            atual = (linha.strip(), [])
            regras.append(atual)
        elif atual and ":" in linha:
            k, v = linha.strip().split(":", 1)
            atual[1].append((k.strip(), v.strip()))
    return regras


def servir(pasta, porta=8000):
    """Serve `pasta` com o `_headers` aplicado e a página inicial no lugar de caminhos inexistentes."""
    pasta = pathlib.Path(pasta).resolve()
    regras = _regras_headers((pasta / "_headers").read_text()) if (pasta / "_headers").exists() else []

    class Tratador(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(pasta), **k)

        def send_head(self):
            caminho = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            alvo = pasta / caminho.lstrip("/")
            if not (alvo.is_file() or (alvo.is_dir() and (alvo / "index.html").is_file())):
                self.path = "/index.html"  # como o Pages sem 404.html: entrega a página única
            return super().send_head()

        def end_headers(self):
            caminho = urllib.parse.urlsplit(self.path).path
            for padrao, cabecalhos in regras:
                if padrao == caminho or (padrao.endswith("*") and caminho.startswith(padrao[:-1])):
                    for k, v in cabecalhos:
                        self.send_header(k, v)
            super().end_headers()

    print(f"Servindo {pasta} em http://localhost:{porta}")
    http.server.ThreadingHTTPServer(("127.0.0.1", porta), Tratador).serve_forever()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("edicao", nargs="?")
    p.add_argument("--dados", help="pasta com creditos.parquet e dubladores.parquet (padrão: dist/<edição>)")
    p.add_argument("--saida", default=str(RAIZ / "dist" / "site"))
    p.add_argument("--url", default=URL_PADRAO, help=f"endereço público do site (padrão: {URL_PADRAO})")
    p.add_argument("--min-ator", type=int, default=MIN_ATOR)
    p.add_argument("--min-obra", type=int, default=MIN_OBRA)
    p.add_argument("--servir", metavar="PASTA", help="só serve uma pasta já gerada")
    p.add_argument("--porta", type=int, default=8000)
    a = p.parse_args(argv)
    if a.servir:
        servir(a.servir, a.porta)
        return 0
    if not a.edicao:
        p.error("informe a edição, como 2026-12")
    try:
        r = gerar(a.dados or RAIZ / "dist" / a.edicao, a.saida, edicao=a.edicao, url_base=a.url,
                  min_ator=a.min_ator, min_obra=a.min_obra)
    except ErroPaginas as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    print(f"{r['paginas']['dublador']} dubladores, {r['paginas']['ator']} atores, {r['paginas']['obra']} obras; "
          f"{r['arquivos']} arquivos em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
