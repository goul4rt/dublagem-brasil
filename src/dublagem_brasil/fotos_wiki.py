"""Fotos de dubladores que já estão no nosso wiki (dublapedia.com), a partir do campo `imagem` do infobox.

    uv run --group site python -m dublagem_brasil.fotos_wiki

O nome do arquivo vem de `.cache/bruto/dubladores.jsonl` (o infobox de cada página de dublador). A miniatura é pedida ao
nosso próprio wiki (API `imageinfo`, 256 px) e recortada igual à do Commons. Grava em `data/fotos-wiki.json` e
`data/fotos/wiki-dublador-<slug>.jpg`, num manifesto separado do `fotos.json` para as duas coletas não se atropelarem.

Atenção: as páginas de arquivo do wiki não registram licença nem autor (vieram do Fandom com o acervo). Por isso o
crédito diz só "Dublapédia, enviada pela comunidade" e as páginas trazem o link para pedir retirada. Imagens que se repetem
em vários dubladores (ícone de "desconhecido", ponto de interrogação) e galerias não contam como foto.
"""
import collections
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from .baixar import RAIZ
from .fotos import CTX, PASTA, UA, recortar

WIKI = "https://dublapedia.com"
BRUTO = RAIZ / ".cache" / "bruto" / "dubladores.jsonl"
MANIFESTO = PASTA / "fotos-wiki.json"
EXTENSOES = (".jpg", ".jpeg", ".png", ".webp", ".gif")
MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_REPETIDO = 3  # o mesmo arquivo em mais dubladores que isto é imagem padrão, não foto
LOTE = 50


def limpar_arquivo(valor):
    """Nome do arquivo no campo `imagem`, ou None se não é um nome de arquivo de imagem."""
    v = re.sub(r"^\[\[", "", (valor or "").strip())
    v = re.sub(r"^(Arquivo|File|Imagem|Image):", "", v, flags=re.I)
    v = re.sub(r"(\]\]|\}\})+$", "", v).strip().replace("_", " ")
    if not v.lower().endswith(EXTENSOES) or re.search(r"[\[\]{}<>|]", v):
        return None
    return v


def imagens_do_infobox(caminho=BRUTO):
    """{título da página: arquivo} só dos que parecem foto própria."""
    brutos = {}
    for linha in open(caminho):
        r = json.loads(linha)
        m = re.search(r"\|\s*(?:imagem|image)\s*=\s*([^\n|]*)", r["texto"], re.I)
        arq = limpar_arquivo(m.group(1)) if m else None
        if arq:
            brutos[r["titulo"]] = arq
    uso = collections.Counter(brutos.values())
    return {t: a for t, a in brutos.items() if uso[a] <= MAX_REPETIDO}


def _get(url, tentativas=4, espera=0.15):
    for t in range(tentativas):
        time.sleep(espera)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), context=CTX, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or t == tentativas - 1:
                raise
            print(f"  HTTP {e.code}; espera {10 * (t + 1)} s", file=sys.stderr, flush=True)
            time.sleep(10 * (t + 1))
        except (urllib.error.URLError, TimeoutError):
            if t == tentativas - 1:
                raise
            time.sleep(5)


def miniaturas(arquivos):
    """{arquivo pedido: {url, mime, titulo}} para os que existem no wiki, seguindo redirecionamentos."""
    params = {"action": "query", "format": "json", "redirects": "1", "prop": "imageinfo", "iiprop": "url|mime",
              "iiurlwidth": "256", "titles": "|".join(f"Arquivo:{a}" for a in arquivos)}
    dados = json.loads(_get(WIKI + "/api.php?" + urllib.parse.urlencode(params)))["query"]
    destino = {}  # título pedido -> título final
    for lista in (dados.get("normalized", []), dados.get("redirects", [])):
        for x in lista:
            destino[x["from"]] = x["to"]
    por_titulo = {p["title"]: p for p in dados.get("pages", {}).values() if "missing" not in p and p.get("imageinfo")}
    saida = {}
    for a in arquivos:
        titulo = f"Arquivo:{a}"
        for _ in range(3):  # normaliza e depois segue o redirecionamento
            titulo = destino.get(titulo, titulo)
        p = por_titulo.get(titulo)
        info = p["imageinfo"][0] if p else None
        if info and info.get("mime") in MIMES and info.get("thumburl"):
            saida[a] = {"url": info["thumburl"], "titulo": titulo}
    return saida


def coletar(limite=None):
    from .paginas import slug
    manifesto = json.loads(MANIFESTO.read_text()) if MANIFESTO.exists() else {}
    feitos = {k for k in manifesto if not k.startswith("_")} | set(manifesto.get("_sem_foto", []))
    alvos = []
    for titulo, arq in sorted(imagens_do_infobox().items()):
        s = slug(titulo)
        if s and s.isascii() and f"dublador:{s}" not in feitos:
            alvos.append((titulo, s, arq))
    alvos = alvos[:limite] if limite else alvos
    print(f"{len(alvos)} dubladores com imagem no infobox para buscar", file=sys.stderr, flush=True)
    (PASTA / "fotos").mkdir(parents=True, exist_ok=True)
    novas = 0
    for i in range(0, len(alvos), LOTE):
        parte = alvos[i:i + LOTE]
        achados = miniaturas(sorted({a for _, _, a in parte}))
        vistos = manifesto.setdefault("_sem_foto", [])
        for titulo, s, arq in parte:
            m = achados.get(arq)
            chave = f"dublador:{s}"
            if not m:
                vistos.append(chave)
                continue
            try:
                jpg = recortar(_get(m["url"]))
            except Exception as e:  # imagem corrompida ou formato que o Pillow não lê
                print(f"  pulou {titulo}: {type(e).__name__}", file=sys.stderr, flush=True)
                vistos.append(chave)
                continue
            nome = f"wiki-dublador-{s}.jpg"
            (PASTA / "fotos" / nome).write_bytes(jpg)
            manifesto[chave] = {"nome": titulo, "fonte": "wiki", "arquivo": nome, "autor": "Dublapédia",
                                "licenca": "", "licenca_url": "",
                                "pagina": f"{WIKI}/wiki/{urllib.parse.quote('Arquivo:' + m['titulo'].split(':', 1)[1].replace(' ', '_'), safe=':')}"}
            novas += 1
        MANIFESTO.write_text(json.dumps(dict(sorted(manifesto.items())), ensure_ascii=False, indent=1) + "\n")
        print(f"  {min(i + LOTE, len(alvos))}/{len(alvos)}, {novas} fotos novas", file=sys.stderr, flush=True)
    return novas


def main():
    n = coletar(int(sys.argv[1]) if len(sys.argv) > 1 else None)
    print(f"{n} fotos do wiki; manifesto em {MANIFESTO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
