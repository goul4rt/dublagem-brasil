"""Baixa as páginas de dublador da wiki de origem para `.cache/bruto/`.

    uv run python -m dublagem_brasil.baixar [--forcar]

Lista a `Categoria:Dubladores` e grava uma página por linha em `dubladores.jsonl`
(`titulo`, `pageid`, `revid`, `timestamp`, `texto`), mais `meta.json`. Com o cache
presente não toca a rede; `--forcar` rebaixa.

Etiqueta da API: lotes de 50 páginas, uma requisição por segundo, `maxlag=5`;
em 429, 503 ou erro de `maxlag`, espera o `Retry-After` e repete até 3 vezes.
"""
import datetime
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from importlib.metadata import version

API = "https://dublagem.fandom.com/api.php"
CATEGORIA = "Categoria:Dubladores"
RAIZ = pathlib.Path(__file__).resolve().parents[2]
BRUTO = RAIZ / ".cache" / "bruto"
REPETICOES = 3
LOTE = 50


class ErroAPI(Exception):
    pass


def agente():
    try:
        v = version("dublagem-brasil")
    except Exception:  # noqa: BLE001 — rodando fora do pacote instalado
        v = "0"
    return f"dublagem-brasil/{v}"


def pegar_http(url, cabecalhos):
    """GET de verdade: devolve (status, cabeçalhos, corpo) sem lançar em erro HTTP."""
    req = urllib.request.Request(url, headers=cabecalhos)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class Cliente:
    def __init__(self, pegar=pegar_http, dormir=time.sleep, relogio=time.monotonic, intervalo=1.0):
        self.pegar, self.dormir, self.relogio, self.intervalo = pegar, dormir, relogio, intervalo
        self.requisicoes = 0
        self._ultima = None

    def _espacar(self):
        if self._ultima is not None:
            espera = self.intervalo - (self.relogio() - self._ultima)
            if espera > 0:
                self.dormir(espera)

    def chamar(self, **params):
        params.update(format="json", formatversion="2", maxlag="5")
        url = API + "?" + urllib.parse.urlencode(params)
        for tentativa in range(REPETICOES + 1):
            self._espacar()
            status, headers, corpo = self.pegar(url, {"User-Agent": agente()})
            self._ultima = self.relogio()
            self.requisicoes += 1
            dados = None
            if status == 200:
                dados = json.loads(corpo)
                if dados.get("error", {}).get("code") != "maxlag":
                    if "error" in dados:
                        raise ErroAPI(f"erro da API: {dados['error']}")
                    return dados
            elif status not in (429, 503):
                raise ErroAPI(f"HTTP {status} em {url}")
            if tentativa == REPETICOES:
                raise ErroAPI(f"desisti depois de {REPETICOES} repetições (HTTP {status}) em {url}")
            espera = float({k.lower(): v for k, v in headers.items()}.get("retry-after", 5))
            print(f"  HTTP {status}{' maxlag' if dados else ''}; esperando {espera:.0f}s", file=sys.stderr)
            self.dormir(espera)


def listar_categoria(cliente):
    membros, cont = [], {}
    while True:
        r = cliente.chamar(action="query", list="categorymembers", cmtitle=CATEGORIA,
                           cmnamespace=0, cmlimit=500, **cont)
        membros += [{"pageid": m["pageid"], "title": m["title"]} for m in r["query"]["categorymembers"]]
        if "continue" not in r:
            return membros
        cont = {k: v for k, v in r["continue"].items()}


def baixar_paginas(cliente, membros):
    """Gera as páginas na ordem da categoria, 50 por requisição."""
    for i in range(0, len(membros), LOTE):
        ids = [m["pageid"] for m in membros[i:i + LOTE]]
        r = cliente.chamar(action="query", prop="revisions", rvprop="ids|timestamp|content",
                           rvslots="main", pageids="|".join(map(str, ids)))
        por_id = {p["pageid"]: p for p in r["query"]["pages"]}
        for pid in ids:
            p = por_id.get(pid)
            if not p or "revisions" not in p:
                continue
            rev = p["revisions"][0]
            yield {"titulo": p["title"], "pageid": pid, "revid": rev["revid"],
                   "timestamp": rev["timestamp"], "texto": rev["slots"]["main"]["content"]}


def baixar(destino=BRUTO, cliente=None, forcar=False, hoje=None):
    destino = pathlib.Path(destino)
    jsonl, meta_arq = destino / "dubladores.jsonl", destino / "meta.json"
    if jsonl.exists() and meta_arq.exists() and not forcar:
        meta = json.loads(meta_arq.read_text())
        meta["requisicoes_ultima_execucao"] = 0
        meta_arq.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
        return meta
    cliente = cliente or Cliente()
    destino.mkdir(parents=True, exist_ok=True)
    membros = listar_categoria(cliente)
    print(f"{len(membros)} páginas na {CATEGORIA}", file=sys.stderr)
    tmp = jsonl.with_suffix(".jsonl.tmp")
    total = 0
    try:
        with tmp.open("w") as f:
            for p in baixar_paginas(cliente, membros):
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
                total += 1
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(jsonl)  # cache pela metade nunca passa por cache bom
    meta = {"data_extracao": hoje or datetime.date.today().isoformat(), "api": API,
            "categoria": CATEGORIA, "membros_categoria": len(membros), "total_paginas": total,
            "requisicoes": cliente.requisicoes, "requisicoes_ultima_execucao": cliente.requisicoes}
    meta_arq.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    return meta


if __name__ == "__main__":
    m = baixar(forcar="--forcar" in sys.argv[1:])
    print(json.dumps(m, ensure_ascii=False))
