"""Pedaços visuais gerados no build, sem JavaScript: monograma, gráfico de créditos por ano e
barra empilhada de vozes. Cada função devolve HTML ou SVG como texto; o CSS está em site/estilo.css.

`iniciais` e `matiz` têm a mesma regra em site/busca.js: o monograma de uma pessoa sai igual na
página e nas sugestões da busca.
"""
import collections
import html
import re
import zlib

E = lambda s: html.escape(str(s), quote=True)  # noqa: E731

ANO_MIN = 1900
# Tons do monograma. Poucos, para o conjunto ficar coeso; o CSS dá o brilho e o contraste de cada tema.
MATIZES = (8, 28, 48, 100, 160, 185, 210, 240, 275, 325)
PARTICULAS = frozenset({"de", "da", "do", "dos", "das", "e", "di", "du", "del", "van", "von", "la", "le"})
# Um ano de crédito é "isolado" quando fica a pelo menos tantos anos de qualquer outro e tem poucos créditos.
ISOLADO_LACUNA = 15
ISOLADO_MAX = 3


def _num(n):
    return f"{n:,}".replace(",", ".")


def _plural(n, um, varios):
    return f"{_num(n)} {um if n == 1 else varios}"


def _pct(x):
    return "<1%" if 0 < x < 0.005 else f"{round(x * 100)}%"


# ---------- monograma ----------

def iniciais(nome):
    """Primeira e última palavra do nome, sem partículas ("de", "da"...). Uma palavra só: a inicial."""
    palavras = re.findall(r"[^\W\d_]+", nome)
    uteis = [p for p in palavras if p.lower() not in PARTICULAS] or palavras
    if not uteis:
        return "?"
    if len(uteis) == 1:
        return uteis[0][0].upper()
    return (uteis[0][0] + uteis[-1][0]).upper()


def matiz(chave):
    return MATIZES[zlib.crc32(chave.encode("utf-8")) % len(MATIZES)]


def avatar(nome, chave, tamanho="p", forma="pessoa"):
    """Círculo (ou quadrado arredondado, para obras) com as iniciais. `chave` é o slug."""
    obra = " av-obra" if forma == "obra" else ""
    return f'<span class="av av-{tamanho}{obra}" style="--h:{matiz(chave)}" aria-hidden="true">{E(iniciais(nome))}</span>'


def foto(b64, nome, tamanho="p", forma="pessoa"):
    """Foto embutida (data URI), no mesmo molde do monograma. O crédito vai em texto, perto dela."""
    lado = {"p": 32, "g": 56, "gg": 72}[tamanho]
    obra = " av-obra" if forma == "obra" else ""
    return (f'<img class="av av-{tamanho}{obra} foto" src="data:image/jpeg;base64,{b64}" width="{lado}" height="{lado}" '
            f'alt="Foto de {E(nome)}" decoding="async">')


# ---------- gráfico de créditos por ano ----------

def _isolados(cont):
    anos = sorted(cont)
    achados = []
    for a in anos:
        if cont[a] > ISOLADO_MAX:
            continue
        distancia = min((abs(a - o) for o in anos if o != a), default=0)
        if distancia >= ISOLADO_LACUNA:
            achados.append(a)
    return achados


def grafico_anos(anos, ano_max, titulo="Créditos por ano", minimo=5):
    """Gráfico de barras em SVG: um crédito por barra-ano. `anos` traz o ano de cada crédito (ou None).

    Créditos sem ano ou com ano fora de 1900..ano_max não entram nas barras e são contados na nota:
    na wiki, anos como 8996 são erro de digitação. Anos válidos mas isolados (a 15 anos ou mais de
    qualquer outro, com até 3 créditos) saem em outra cor e são citados, porque também costumam ser erro.
    Devolve "" quando há poucos créditos ou um ano só: não haveria o que mostrar.
    """
    validos = [a for a in anos if a is not None and ANO_MIN <= a <= ano_max]
    cont = collections.Counter(validos)
    if len(validos) < minimo or len(cont) < 2:
        return ""
    sem = sum(1 for a in anos if a is None)
    fora = sum(1 for a in anos if a is not None and not (ANO_MIN <= a <= ano_max))
    a0, a1 = min(cont), max(cont)
    pico_ano, pico = max(cont.items(), key=lambda kv: (kv[1], -kv[0]))
    isolados = set(_isolados(cont))
    n = a1 - a0 + 1

    barras = []
    for ano in range(a0, a1 + 1):
        c = cont.get(ano)
        if not c:
            continue
        altura = round(c / pico * 100, 1)
        classe = ' class="fora"' if ano in isolados else ""
        barras.append(f'<rect x="{(ano - a0) * 10 + 1}" y="{100 - altura}" width="8" height="{altura}"{classe}>'
                      f'<title>{ano}: {_plural(c, "crédito", "créditos")}</title></rect>')
    rotulo = (f"Gráfico de barras com os créditos por ano, de {a0} a {a1}. "
              f"Pico em {pico_ano}, com {_plural(pico, 'crédito', 'créditos')}.")
    svg = (f'<svg class="grafico-svg" viewBox="0 0 {n * 10} 100" preserveAspectRatio="none" role="img" '
           f'aria-label="{E(rotulo)}" focusable="false">{"".join(barras)}</svg>')
    marcas = [a0, a1] if n <= 6 else [a0, (a0 + a1) // 2, a1]
    eixo = '<div class="grafico-eixo" aria-hidden="true">' + "".join(f"<span>{a}</span>" for a in marcas) + "</div>"

    notas = [f"Pico em {pico_ano}: {_plural(pico, 'crédito', 'créditos')}."]
    if fora or sem:
        notas.append(f"{_plural(fora + sem, 'crédito', 'créditos')} sem ano ou com ano fora de {ANO_MIN} a {ano_max} "
                     "(erro da wiki) não aparecem.")
    if isolados:
        itens = ", ".join(f"{a} ({_plural(cont[a], 'crédito', 'créditos')})" for a in sorted(isolados)[:4])
        notas.append(f"Em destaque, anos isolados que podem ser erro da wiki: {itens}.")
    # --n limita a largura: poucos anos não viram barras gigantes.
    return (f'<section class="cartao grafico"><h3>{E(titulo)}</h3><div class="grafico-corpo" style="--n:{n}">{svg}{eixo}</div>'
            f'<p class="apoio grafico-nota">{E(" ".join(notas))}</p></section>')


# ---------- barra empilhada de vozes ----------

def pilha_vozes(vozes, total, link, maximo=5):
    """Barra com a fatia de cada voz. `vozes`: [(nome, n)] da maior para a menor; `link(nome)` devolve o HTML do nome.

    Mostra as `maximo` maiores e junta o resto em "Outras". Sem texto dentro das fatias: a legenda abaixo diz tudo.
    """
    topo = vozes[:maximo]
    resto = total - sum(n for _, n in topo)
    fatias = [(link(nome), n, f"seg-{i}") for i, (nome, n) in enumerate(topo)]
    if resto > 0:
        fatias.append(("Outras vozes", resto, "seg-o"))
    resumo = "; ".join(f"{re.sub('<[^>]+>', '', nome)} {_pct(n / total)}" for nome, n, _ in fatias)
    barra = (f'<div class="pilha" role="img" aria-label="{E("Divisão dos créditos: " + resumo)}">'
             + "".join(f'<span class="seg {cls}" style="flex-grow:{n}"></span>' for _, n, cls in fatias) + "</div>")
    legenda = ('<ul class="legenda">'
               + "".join(f'<li><span class="ponto {cls}" aria-hidden="true"></span>{nome} <span class="mono">{_pct(n / total)}</span></li>'
                         for nome, n, cls in fatias) + "</ul>")
    return barra + legenda
