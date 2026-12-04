"""Imagens de obras e de personagens que já estão no nosso wiki (dublapedia.com), a partir do infobox da página.

    uv run --group site python -m dublagem_brasil.imagens_wiki 2026-12 --elenco ../dubladopedia/.cache/elenco/elenco.sqlite
    uv run --group site python -m dublagem_brasil.imagens_wiki 2026-12 --limite 60      # teste pequeno

Obras: a página é `obra_pagina` do dataset (só as obras que ganham página no site). Personagens: a página é
`personagem_pagina` da base de elenco do wiki, por isso o `--elenco`. A primeira imagem do infobox vira uma miniatura
de no máximo 256 px, sem recorte (pôsteres ficam em pé). Grava em `data/imagens/` e no manifesto `data/imagens.json`:

    "obra:one-piece": {"nome", "arquivo", "pagina"}
    "personagem:monkey-d-luffy": {"nome", "arquivo", "pagina"}
    "_personagens": {"<slug da obra>\\t<slug do personagem>": "<slug da página do personagem>"}

Como as fotos do wiki, estas imagens não têm licença registrada por arquivo: o site credita "Dublapédia, enviada pela
comunidade" e traz o link para pedir retirada. Obras e personagens são, em geral, arte de estúdio.
"""
import argparse
import collections
import io
import json
import pathlib
import sqlite3
import sys
import time
import urllib.parse

from .baixar import RAIZ
from .fotos import PASTA
from .fotos_wiki import MIMES, WIKI, _get, limpar_arquivo, miniaturas

PASTA_IMG = PASTA / "imagens"
MANIFESTO = PASTA / "imagens.json"
LADO_MAX = 256
MAX_REPETIDO = 3  # a mesma imagem em mais páginas que isto é padrão ("sem imagem"), não arte da obra
LOTE = 50


def primeira_imagem(infoboxes_json):
    """Nome do arquivo da primeira imagem do infobox (PortableInfobox), ou None."""
    try:
        blocos = json.loads(infoboxes_json)
    except (TypeError, ValueError):
        return None
    for bloco in blocos:
        for item in bloco.get("data", []):
            if item.get("type") == "media" and item.get("data"):
                m = item["data"][0]
                if m.get("isImage") and m.get("name"):
                    return limpar_arquivo(m["name"])
    return None


def imagens_das_paginas(titulos):
    """{título pedido: arquivo} para as páginas que existem e têm imagem no infobox."""
    import urllib.request  # noqa: F401  (o _get do fotos_wiki já cuida de TLS)
    saida = {}
    for i in range(0, len(titulos), LOTE):
        parte = titulos[i:i + LOTE]
        params = {"action": "query", "format": "json", "redirects": "1", "prop": "pageprops",
                  "ppprop": "infoboxes", "titles": "|".join(parte)}
        dados = json.loads(_get(WIKI + "/api.php?" + urllib.parse.urlencode(params)))
        q = dados.get("query")
        if not q:
            continue
        destino = {}
        for lista in (q.get("normalized", []), q.get("redirects", [])):
            for x in lista:
                destino[x["from"]] = x["to"]
        por_titulo = {p["title"]: p for p in q.get("pages", {}).values() if "missing" not in p}
        for t in parte:
            f = t
            for _ in range(3):
                f = destino.get(f, f)
            p = por_titulo.get(f)
            if not p:
                continue
            arq = primeira_imagem(p.get("pageprops", {}).get("infoboxes"))
            if arq:
                saida[t] = arq
    return saida


def reduzir(imagem_bytes):
    """Miniatura de até LADO_MAX px no maior lado, sem recorte, em JPEG (transparência vira fundo branco)."""
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(imagem_bytes)))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        fundo = Image.new("RGB", img.size, (255, 255, 255))
        fundo.paste(img, mask=img.split()[-1])
        img = fundo
    else:
        img = img.convert("RGB")
    img.thumbnail((LADO_MAX, LADO_MAX), Image.LANCZOS)
    saida = io.BytesIO()
    img.save(saida, "JPEG", quality=70, optimize=True, progressive=True)
    return saida.getvalue()


def alvos_obras(dados_dir):
    from .paginas import MIN_OBRA, Dados, _grafia, slug
    d = Dados.ler(dados_dir, 2027)
    saida = {}
    for s, lista in d.por_obra.items():
        if len(lista) < MIN_OBRA or not s.isascii():
            continue
        paginas = collections.Counter(c["obra_pagina"] for c in lista if c["obra_pagina"])
        if paginas:
            saida[s] = (d.nome_obra[s], min(paginas, key=lambda k: (-paginas[k], k)))
    return saida


def alvos_personagens(elenco):
    """({slug da página: título}, {"obra\\tpersonagem": slug da página}) a partir da base de elenco do wiki."""
    from .paginas import slug
    con = sqlite3.connect(f"file:{elenco}?mode=ro", uri=True)
    paginas, mapa = {}, {}
    for obra, pers, pagina in con.execute(
            "SELECT obra, personagem, personagem_pagina FROM elenco "
            "WHERE personagem_pagina IS NOT NULL AND personagem_pagina <> '' AND generico = 0"):
        sp = slug(pagina)
        if not sp or not sp.isascii():
            continue
        paginas[sp] = pagina
        so, sc = slug(obra), slug(pers)
        if so and sc:
            mapa[f"{so}\t{sc}"] = sp
    return paginas, mapa


def coletar(alvos, tipo, manifesto, limite=None):
    """alvos: {slug: (nome, título da página no wiki)}. Devolve quantas imagens novas gravou."""
    feitos = {k for k in manifesto if k.startswith(tipo + ":")} | set(manifesto.get("_sem_imagem", []))
    pend = [(s, n, t) for s, (n, t) in sorted(alvos.items()) if f"{tipo}:{s}" not in feitos]
    pend = pend[:limite] if limite else pend
    print(f"{tipo}: {len(pend)} páginas para consultar", file=sys.stderr, flush=True)
    PASTA_IMG.mkdir(parents=True, exist_ok=True)
    novas = 0
    for i in range(0, len(pend), 200):
        lote = pend[i:i + 200]
        por_titulo = imagens_das_paginas([t for _, _, t in lote])
        uso = collections.Counter(por_titulo.values())
        # uma foto usada por muitas páginas deste lote é imagem padrão; o teto vale para o acervo todo no fim
        arquivos = sorted({a for a in por_titulo.values()})
        achados = {}
        for j in range(0, len(arquivos), LOTE):
            achados.update(miniaturas(arquivos[j:j + LOTE]))
        sem = manifesto.setdefault("_sem_imagem", [])
        for s, nome, titulo in lote:
            chave = f"{tipo}:{s}"
            arq = por_titulo.get(titulo)
            m = achados.get(arq) if arq else None
            if not m or uso[arq] > MAX_REPETIDO:
                sem.append(chave)
                continue
            try:
                jpg = reduzir(_get(m["url"]))
            except Exception as e:  # arquivo corrompido ou formato que o Pillow não lê
                print(f"  pulou {titulo}: {type(e).__name__}", file=sys.stderr, flush=True)
                sem.append(chave)
                continue
            nome_arq = f"{tipo}-{s}.jpg"
            (PASTA_IMG / nome_arq).write_bytes(jpg)
            manifesto[chave] = {"nome": nome, "arquivo": nome_arq,
                                "pagina": f"{WIKI}/wiki/{urllib.parse.quote('Arquivo:' + m['titulo'].split(':', 1)[1].replace(' ', '_'), safe=':')}"}
            novas += 1
        MANIFESTO.write_text(json.dumps(dict(sorted(manifesto.items())), ensure_ascii=False, indent=1) + "\n")
        print(f"  {min(i + 200, len(pend))}/{len(pend)}, {novas} imagens novas", file=sys.stderr, flush=True)
        time.sleep(0.1)
    return novas


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("edicao")
    p.add_argument("--dados", help="pasta com creditos.parquet (padrão: dist/<edição>)")
    p.add_argument("--elenco", help="elenco.sqlite do wiki, para as imagens de personagens")
    p.add_argument("--limite", type=int)
    a = p.parse_args(argv)
    manifesto = json.loads(MANIFESTO.read_text()) if MANIFESTO.exists() else {}
    n = coletar(alvos_obras(a.dados or RAIZ / "dist" / a.edicao), "obra", manifesto, a.limite)
    if a.elenco:
        paginas, mapa = alvos_personagens(a.elenco)
        manifesto["_personagens"] = mapa
        n += coletar({s: (t, t) for s, t in paginas.items()}, "personagem", manifesto, a.limite)
        MANIFESTO.write_text(json.dumps(dict(sorted(manifesto.items())), ensure_ascii=False, indent=1) + "\n")
    print(f"{n} imagens novas; manifesto em {MANIFESTO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
