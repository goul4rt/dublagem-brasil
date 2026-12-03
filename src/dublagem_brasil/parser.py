"""Lê a lista de trabalhos de uma página de dublador e devolve créditos.

`parsear` transforma o wikitext de uma página em créditos; `excluir_nao_atores` apaga o ator
original que é comprovadamente estúdio ou obra; `remover_duplicatas` tira o crédito repetido;
`ler_bruto` junta os três sobre o arquivo baixado da wiki de origem.
"""
import re

LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
# *[[Obra]] (1999-2004) - Personagem ...   (traço, en-dash ou travessão)
LINHA = re.compile(r"^\*+\s*(?P<obra>.+?)\s*\((?P<ano>[^()]*\d{4}[^()]*)\)\s*[-–—:]\s*(?P<resto>.+)$")
LINHA_SEM_ANO = re.compile(r"^\*+\s*(?P<obra>\[\[[^\]]+\]\])\s*[-–—:]\s*(?P<resto>.+)$")
# só obra e ano, sem personagem: ponta, narração, "vozes adicionais" implícito.
# Não é erro de leitura: conta à parte e não gera crédito.
SO_OBRA = re.compile(r"^\*+\s*[^-–—]+?\(\s*[^()]*\d{4}[^()]*\)\s*(<small>.*</small>)?\s*$", re.I)
# ator original em texto puro, sem link: "Franklin Richards (Jaden Michael)".
# Exige 2+ palavras capitalizadas e nenhum dígito, pra não pegar "(ep. 36)", "(jovem)".
ATOR_TEXTO = re.compile(r"^(?P<pers>.*?)\s*\((?P<ator>[A-ZÀ-Ý][\w.'-]+(?:\s+(?:d[aeo]s?|van|von|de la|[A-ZÀ-Ý][\w.'-]*))+)\)\s*$")
CABECALHO = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$")
ANOS = re.compile(r"\d{4}")
SMALL = re.compile(r"<small>.*?</small>", re.S | re.I)
REF = re.compile(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")
# "(... [[Ator]])" no fim de um personagem, fora de <small>: ator original inline
ATOR_INLINE = re.compile(r"^(?P<pers>.*?)\s*\(\s*\[\[(?P<ator>[^\]|#]+)(?:\|[^\]]*)?\]\]\s*\)\s*$")
# Papel genérico: crédito sem personagem definido.
GENERICO = re.compile(r"^(voz(?:es)? adicion|coro\b|\d+ª (re)?dublagem|redublagem|dublagem original|abertura|encerramento|músicas?\b|canç)", re.I)
# Rótulo de versão no começo do papel: não é personagem, é nota ("2ª Dublagem", "Redublagem Netflix").
VERSAO = re.compile(r"^(\d+ª\s*(re)?dublagem|redublagem|dublagem original)", re.I)
# Qualquer grafia de "vozes adicionais" (inclui typos: Adicionias, Adicionas) vira o rótulo único.
VOZES = re.compile(r"^voz(?:es)?\s+adicion\w*(?P<resto>.*)$", re.I)
ROTULO_VOZES = "Vozes adicionais"
MODELO = re.compile(r"\{\{[^|{}]*\|([^{}]*)\}\}")
# Cabeçalhos que agrupam por TIPO, não por ator. Qualquer cabeçalho que seja só
# um link e não esteja aqui é tratado como ator original (===[[Tom Hanks]]===).
SECOES_INICIO = ("trabalhos", "dublagem", "filmografia")


def plano(s):
    """Wikitext -> texto: links viram o rótulo, tags e negrito somem."""
    s = REF.sub("", s)
    s = LINK.sub(lambda m: (m.group(2) or m.group(1)).strip(), s)
    s = TAGS.sub("", s).replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", s).strip()


def sufixo(resto):
    """Sobra depois do rótulo: "{{Pequena|(BKS)}}" -> "BKS"; só pontuação -> None."""
    t = MODELO.sub(r"\1", resto).strip(" .-–—:;,()[]")
    return t if re.search(r"\w", t) else None


def alvo(s):
    """Primeiro [[link]] do trecho, ou None."""
    m = LINK.search(s)
    return m.group(1).strip().replace("_", " ") if m else None


def cabecalho_ator(txt):
    """'''[[Tom Hanks]]''' -> 'Tom Hanks'; cabeçalho que não é só um link -> None."""
    t = txt.replace("'''", "").strip()
    m = re.fullmatch(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]", t)
    return m.group(1).strip().replace("_", " ") if m else None


def parsear(titulo, texto):
    """Página de dublador -> (créditos, linhas não lidas, linhas só com obra)."""
    linhas, ruins = [], []
    sem_personagem = 0
    em_trabalhos = False
    nivel_ator, ator_secao, secao = None, None, None
    for bruta in texto.split("\n"):
        l = bruta.strip()
        c = CABECALHO.match(l)
        if c:
            nivel, rotulo = len(c.group(1)), c.group(2)
            if nivel == 2:
                em_trabalhos = any(rotulo.lower().replace("'", "").strip().startswith(p)
                                   or p in rotulo.lower() for p in SECOES_INICIO)
                nivel_ator, ator_secao, secao = None, None, None
                continue
            if nivel_ator is not None and nivel <= nivel_ator:
                nivel_ator, ator_secao = None, None
            ator = cabecalho_ator(rotulo)
            if ator and em_trabalhos:
                nivel_ator, ator_secao = nivel, ator
            else:
                secao = plano(rotulo)
            continue
        if not em_trabalhos or not l.startswith("*"):
            continue
        m = LINHA.match(l) or LINHA_SEM_ANO.match(l)
        if not m:
            if SO_OBRA.match(l):
                sem_personagem += 1
            else:
                ruins.append((titulo, l))
            continue
        anos = ANOS.findall(m.group("ano")) if "ano" in m.groupdict() and m.group("ano") else []
        ano_ini = int(anos[0]) if anos else None
        ano_fim = int(anos[-1]) if anos else None
        if anos and re.search(r"presente|atual", m.group("ano"), re.I):
            ano_fim = None
        elif anos and ano_ini > ano_fim:  # "2021-2014" na origem: lido como 2014-2021
            ano_ini, ano_fim = ano_fim, ano_ini
        obra_pagina = alvo(m.group("obra"))
        obra = obra_pagina or plano(m.group("obra"))
        estudio = alvo(" ".join(SMALL.findall(m.group("resto"))) or "") if SMALL.search(m.group("resto")) else None
        resto = SMALL.sub("", REF.sub("", m.group("resto"))).strip()
        # texto de <small> que não vira estúdio é nota: "(ep. 79)" -> "ep. 79"
        notas_small = [] if estudio else [n for n in (
            re.sub(r"^\((.*)\)$", r"\1", plano(t)) for t in SMALL.findall(m.group("resto"))) if n]
        # vários personagens na mesma linha: "A ([[Ator1]]), B ([[Ator2]])" ou "A / B"
        pedacos = [p for p in re.split(r"(?:[,;]\s*(?![^(]*\))|\s+/\s+|<br\s*/?>)(?![^\[]*\]\])", resto) if p.strip()]
        for p in pedacos:
            p = p.strip()
            ator, origem = ator_secao, "secao" if ator_secao else None
            mi = ATOR_INLINE.match(p)
            mt = None if mi else ATOR_TEXTO.match(plano(p))
            if mi and mi.group("pers").strip():
                p, ator, origem = mi.group("pers"), mi.group("ator").strip().replace("_", " "), "linha"
            elif mt and mt.group("pers").strip():
                p, ator, origem = mt.group("pers"), mt.group("ator").strip(), "linha"
            pers = plano(p)
            if not pers:
                continue
            notas, generico = list(notas_small), int(bool(GENERICO.match(pers)))
            if VERSAO.match(pers):
                notas.append(pers)
                pers, generico = None, 1
            elif (v := VOZES.match(pers)):
                if (sobra := sufixo(v.group("resto"))):
                    notas.append(sobra)
                pers, generico = ROTULO_VOZES, 1
            linhas.append(dict(dublador=titulo, obra=obra, obra_pagina=obra_pagina, ano_ini=ano_ini, ano_fim=ano_fim,
                               personagem=pers, personagem_pagina=None if pers is None else alvo(p),
                               ator_original=ator, origem=origem, generico=generico,
                               nota="; ".join(notas) or None, estudio=estudio, secao=secao, linha_original=l))
    return linhas, ruins, sem_personagem


# Quantas vezes um nome precisa aparecer como estúdio ou como obra para deixar de ser ator.
MIN_ESTUDIO = 3
MIN_OBRA = 3


def excluir_nao_atores(creditos, dubladores=()):
    """Apaga o ator original que é comprovadamente estúdio ou obra, nunca pessoa.

    "Personagem ([[Delart]])" e "===[[Naruto]]===" parecem ator e não são. Um nome só
    sai se aparece ao menos `MIN_ESTUDIO` vezes como estúdio ou `MIN_OBRA` vezes como
    obra, e nunca se é dublador (ex.: Alice Braga). Um nome que aparece uma ou duas
    vezes em `<small>` ou como obra (ex.: Ryan Reynolds) continua sendo pessoa.
    Altera os créditos no lugar e os devolve.
    """
    pessoas = set(dubladores) | {c["dublador"] for c in creditos}
    como_estudio, como_obra = {}, {}
    for c in creditos:
        if c["estudio"] is not None:
            como_estudio[c["estudio"]] = como_estudio.get(c["estudio"], 0) + 1
        como_obra[c["obra"]] = como_obra.get(c["obra"], 0) + 1
    nao_ator = {n for n, k in como_estudio.items() if k >= MIN_ESTUDIO} | \
               {n for n, k in como_obra.items() if k >= MIN_OBRA}
    nao_ator -= pessoas
    for c in creditos:
        if c["ator_original"] in nao_ator:
            c["ator_original"], c["origem"] = None, None
    return creditos


CHAVE_DUPLICATA = ("dublador", "obra", "personagem", "ator_original", "ano_ini", "ano_fim")


def remover_duplicatas(creditos):
    """Tira o crédito repetido: só quando os seis campos da chave coincidem.

    Mantém o primeiro e a ordem. Devolve (créditos, quantos foram removidos). "Carrie
    (Yukiji), Carrie (Megumi Han)" continua sendo dois créditos, porque o personagem ou o
    ator original difere.
    """
    vistos, unicos = set(), []
    for c in creditos:
        k = tuple(c[campo] for campo in CHAVE_DUPLICATA)
        if k not in vistos:
            vistos.add(k)
            unicos.append(c)
    return unicos, len(creditos) - len(unicos)


def ler_bruto(caminho):
    """`dubladores.jsonl` -> créditos prontos, na ordem do bruto.

    Aplica, nesta ordem, `parsear`, `excluir_nao_atores` e `remover_duplicatas`.
    Devolve um dict: `creditos`, `paginas` (linhas do bruto por título), `nao_lidas`
    (lista de (dublador, linha)), `so_obra` e `duplicatas` (quantas foram removidas).
    """
    import json
    paginas, creditos, nao_lidas, so_obra = {}, [], [], 0
    with open(caminho) as f:
        for linha in f:
            d = json.loads(linha)
            paginas[d["titulo"]] = d
            c, ruins, sem = parsear(d["titulo"], d["texto"])
            creditos += c
            nao_lidas += ruins
            so_obra += sem
    excluir_nao_atores(creditos, paginas)
    creditos, duplicatas = remover_duplicatas(creditos)
    return dict(creditos=creditos, paginas=paginas, nao_lidas=nao_lidas, so_obra=so_obra, duplicatas=duplicatas)
