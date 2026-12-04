"""Fotos de dubladores e atores originais, do Wikimedia Commons, só com licença livre.

    uv run --group site python -m dublagem_brasil.fotos 2026-12            # coleta e grava em data/
    uv run --group site python -m dublagem_brasil.fotos 2026-12 --limite 200

Segue docs/midia/metodologia-imagens.md do projeto de origem: Wikidata liga o nome à pessoa e à foto (P18),
o Commons diz a licença e o autor. Só entra foto CC0, CC BY, CC BY-SA ou domínio público, com autor registrado.

Casamento com a pessoa, de propósito conservador (uma foto errada é pior que nenhuma):
- o rótulo da entidade no Wikidata é igual ao nome, em português ou inglês;
- é um ser humano com ocupação de ator (ator original) ou de dublador *e* cidadania brasileira (dublador);
- se mais de uma entidade bate, só vale a que tem pelo menos 20 artigos em outras línguas e 5 vezes mais
  que a segunda ("Chris Evans" o ator, não o jogador de futebol americano). Senão, fica sem foto.

Resultado: `data/fotos.json` (quem, de onde, autor, licença) e `data/fotos/<tipo>-<slug>.jpg` (recorte quadrado de
128 px). A coleta é retomável: o que já está no manifesto não é buscado de novo. As páginas embutem a foto no HTML
(data URI), então não ocupam arquivos do Worker; o crédito aparece junto da foto.
"""
import argparse
import html
import io
import json
import pathlib
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


from .baixar import RAIZ

PASTA = RAIZ / "data"
MANIFESTO = PASTA / "fotos.json"
LADO = 128
SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
# Nada que identifique quem roda: o cliente se apresenta de forma genérica.
UA = {"User-Agent": "open-dataset-photo-fetcher/1.0", "Accept": "application/json"}
try:  # certifi só existe em algumas máquinas (o Python do macOS não acha as autoridades sozinho)
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()
Q_ATUACAO = {"Q33999", "Q10800557", "Q10798782", "Q2405480", "Q2259451"}  # ator, de cinema, de TV, dublador, de teatro
Q_DUBLADOR = "Q2405480"
Q_BRASIL = "Q155"
MIN_ARTIGOS, MIN_RAZAO = 20, 5
# Licenças aceitas. "CC BY-NC" e "CC BY-ND" ficam de fora de propósito (só versões com número, sem NC/ND).
LIVRE = re.compile(r"^(CC0( 1\.0)?|CC BY(-SA)? \d\.\d( \w+)?|Public domain|PD[- ].*)$", re.I)


def _get(url, dados=None, tentativas=5, espera=1.0):
    for t in range(tentativas):
        time.sleep(espera)
        try:
            req = urllib.request.Request(url, data=dados, headers=UA)
            with urllib.request.urlopen(req, context=CTX, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or t == tentativas - 1:
                raise
            print(f"  HTTP {e.code} em {urllib.parse.urlsplit(url).netloc}; espera {15 * (t + 1)} s", file=sys.stderr, flush=True)
            time.sleep(15 * (t + 1))
        except (urllib.error.URLError, TimeoutError):
            if t == tentativas - 1:
                raise
            time.sleep(10)


# ---------- nomes que ganham página ----------

def nomes(dados_dir, edicao_min_ator=5):
    """{(tipo, slug): nome} de quem ganha página no site: todo dublador de slug ASCII e ator com créditos suficientes."""
    from .paginas import Dados, slug
    d = Dados.ler(dados_dir, 2100)
    saida = {}
    for n in set(d.dubladores) | set(d.por_dublador):
        s = slug(n)
        if s and s.isascii():
            saida[("dublador", s)] = n
    for s, lista in d.por_ator.items():
        if len(lista) >= edicao_min_ator and s.isascii():
            saida[("ator", s)] = d.nome_ator[s]
    return saida


# ---------- Wikidata ----------

def consultar(lote):
    """lote: nomes. Devolve linhas {label, item, img, sl, occs, cits} de seres humanos com foto."""
    valores = " ".join(f'"{n.replace(chr(92), "").replace(chr(34), "")}"@{lg}' for n in lote for lg in ("pt", "en"))
    q = f"""SELECT ?item ?label ?img ?sl
  (GROUP_CONCAT(DISTINCT STRAFTER(STR(?occ), "entity/"); separator=",") AS ?occs)
  (GROUP_CONCAT(DISTINCT STRAFTER(STR(?cit), "entity/"); separator=",") AS ?cits) WHERE {{
  VALUES ?label {{ {valores} }}
  ?item rdfs:label ?label . ?item wdt:P31 wd:Q5 . ?item wdt:P18 ?img . ?item wikibase:sitelinks ?sl .
  ?item wdt:P106 ?occ .
  OPTIONAL {{ ?item wdt:P27 ?cit }}
}} GROUP BY ?item ?label ?img ?sl"""
    bruto = _get(SPARQL, urllib.parse.urlencode({"query": q, "format": "json"}).encode())
    linhas = []
    for b in json.loads(bruto)["results"]["bindings"]:
        linhas.append({
            "label": b["label"]["value"], "item": b["item"]["value"].rsplit("/", 1)[1],
            "img": urllib.parse.unquote(b["img"]["value"].rsplit("/", 1)[1]), "sl": int(b["sl"]["value"]),
            "occs": set(b["occs"]["value"].split(",")), "cits": set(filter(None, b.get("cits", {}).get("value", "").split(","))),
        })
    return linhas


def escolher(tipo, nome, linhas):
    """A linha do Wikidata que é esta pessoa, ou None se não der para ter certeza."""
    candidatos = {}
    for l in linhas:
        if l["label"].casefold() != nome.casefold():
            continue
        if tipo == "dublador":
            ok = Q_DUBLADOR in l["occs"] and Q_BRASIL in l["cits"]
        else:
            ok = bool(l["occs"] & Q_ATUACAO)
        if ok:
            candidatos[l["item"]] = l  # a mesma entidade pode vir em pt e en
    ordem = sorted(candidatos.values(), key=lambda l: -l["sl"])
    if not ordem:
        return None
    if len(ordem) == 1:
        return ordem[0]
    primeiro, segundo = ordem[0], ordem[1]
    if primeiro["sl"] >= MIN_ARTIGOS and primeiro["sl"] >= MIN_RAZAO * max(segundo["sl"], 1):
        return primeiro
    return None


# ---------- Commons ----------

def licenca_livre(curta):
    return bool(curta and LIVRE.match(curta.strip()))


def limpar_autor(artist):
    texto = html.unescape(re.sub(r"<[^>]+>", "", artist or "")).strip()
    texto = re.sub(r"\s+", " ", texto)
    return texto[:90]


def metadados(arquivos):
    """{arquivo: {autor, licenca, licenca_url, pagina, miniatura}} só dos que têm licença livre e autor."""
    saida = {}
    for i in range(0, len(arquivos), 40):
        lote = arquivos[i:i + 40]
        params = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "extmetadata|url",
                  "iiurlwidth": "250", "titles": "|".join(f"File:{a}" for a in lote)}
        dados = json.loads(_get(COMMONS + "?" + urllib.parse.urlencode(params)))
        for p in dados.get("query", {}).get("pages", {}).values():
            info = (p.get("imageinfo") or [{}])[0]
            em = info.get("extmetadata") or {}
            curta = (em.get("LicenseShortName") or {}).get("value", "")
            autor = limpar_autor((em.get("Artist") or {}).get("value", ""))
            dominio = bool(re.match(r"^(CC0|Public domain|PD)", curta, re.I))
            if not licenca_livre(curta) or (not autor and not dominio) or not info.get("thumburl"):
                continue
            if (em.get("NonFree") or {}).get("value", "").lower() in ("true", "1"):
                continue
            nome = p["title"].removeprefix("File:")
            saida[nome.replace(" ", "_")] = {
                "autor": autor or "domínio público", "licenca": curta.strip(),
                "licenca_url": (em.get("LicenseUrl") or {}).get("value", ""),
                "pagina": info.get("descriptionshorturl") or f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(nome)}",
                "miniatura": info["thumburl"],
            }
    return saida


def recortar(imagem_bytes):
    """Recorte quadrado de LADO px, puxado para o alto (retratos têm o rosto na parte de cima), em JPEG."""
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(imagem_bytes))).convert("RGB")
    w, h = img.size
    lado = min(w, h)
    esq = (w - lado) // 2
    img = img.crop((esq, 0, esq + lado, lado)).resize((LADO, LADO), Image.LANCZOS)
    saida = io.BytesIO()
    img.save(saida, "JPEG", quality=68, optimize=True, progressive=True)
    return saida.getvalue()


# ---------- coleta ----------

def ler_manifesto():
    return json.loads(MANIFESTO.read_text()) if MANIFESTO.exists() else {}


def gravar_manifesto(m):
    PASTA.mkdir(exist_ok=True)
    MANIFESTO.write_text(json.dumps(dict(sorted(m.items())), ensure_ascii=False, indent=1) + "\n")


def coletar(dados_dir, limite=None, lote=120):
    manifesto = ler_manifesto()
    alvos = {k: v for k, v in nomes(dados_dir).items() if f"{k[0]}:{k[1]}" not in manifesto}
    # Quem já foi consultado e não tem foto também fica registrado, para a coleta seguinte pular.
    ja_vistos = set(manifesto.get("_sem_foto", []))
    alvos = {k: v for k, v in alvos.items() if f"{k[0]}:{k[1]}" not in ja_vistos}
    itens = sorted(alvos.items())[:limite] if limite else sorted(alvos.items())
    print(f"{len(itens)} nomes para consultar", file=sys.stderr)
    achados = 0
    (PASTA / "fotos").mkdir(parents=True, exist_ok=True)
    for i in range(0, len(itens), lote):
        parte = itens[i:i + lote]
        linhas = consultar(sorted({n for _, n in parte}))
        por_nome = {}
        for l in linhas:
            por_nome.setdefault(l["label"].casefold(), []).append(l)
        escolhidos = {}
        for (tipo, s), n in parte:
            l = escolher(tipo, n, por_nome.get(n.casefold(), []))
            if l:
                escolhidos[(tipo, s)] = (n, l)
        meta = metadados(sorted({l["img"].replace(" ", "_") for _, l in escolhidos.values()}))
        vistos = manifesto.setdefault("_sem_foto", [])
        for (tipo, s), (n, l) in escolhidos.items():
            m = meta.get(l["img"].replace(" ", "_"))
            if not m:
                vistos.append(f"{tipo}:{s}")
                continue
            try:
                jpg = recortar(_get(m["miniatura"], espera=1.0))
            except Exception as e:  # imagem corrompida ou formato que o Pillow não lê
                print(f"  pulou {n}: {type(e).__name__}", file=sys.stderr)
                vistos.append(f"{tipo}:{s}")
                continue
            arquivo = f"{tipo}-{s}.jpg"
            (PASTA / "fotos" / arquivo).write_bytes(jpg)
            manifesto[f"{tipo}:{s}"] = {"nome": n, "wikidata": l["item"], "arquivo": arquivo, "autor": m["autor"],
                                        "licenca": m["licenca"], "licenca_url": m["licenca_url"], "pagina": m["pagina"],
                                        "desempate": l["sl"]}
            achados += 1
        vistos.extend(f"{t}:{s}" for (t, s), _ in parte if f"{t}:{s}" not in manifesto and f"{t}:{s}" not in vistos)
        gravar_manifesto(manifesto)
        print(f"  {min(i + lote, len(itens))}/{len(itens)} consultados, {achados} fotos novas", file=sys.stderr)
    return achados


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("edicao")
    p.add_argument("--dados", help="pasta com os Parquet (padrão: dist/<edição>)")
    p.add_argument("--limite", type=int, help="consulta só os N primeiros nomes (teste)")
    a = p.parse_args(argv)
    n = coletar(a.dados or RAIZ / "dist" / a.edicao, a.limite)
    print(f"{n} fotos novas; manifesto em {MANIFESTO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
