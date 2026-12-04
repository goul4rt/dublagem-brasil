"""Dados extras das obras: Wikidata (CC0) e TMDB. Tudo opcional e incremental.

    uv run --group site python -m dublagem_brasil.enriquecer 2026-12            # tudo que falta ou venceu
    uv run --group site python -m dublagem_brasil.enriquecer 2026-12 --limite 200   # amostra

Para cada obra que ganha página no site: (1) o TMDB (chave em `TMDB_API_KEY`, no `.env` ou no ambiente) é consultado
pelo título, e só vale um resultado com o mesmo título (ou título original) e que não seja posterior à dublagem; ele traz
sinopse em português, nota, gêneros, países e o ID do IMDb. (2) O que o TMDB não casou (jogos, novelas, títulos raros) é
procurado no Wikidata pelo título da página na Wikipédia em português, e só vale se o item for mesmo uma obra audiovisual.
Sem chave, só o Wikidata roda.

O IMDb entra só como link (`https://www.imdb.com/title/<id>/`); nenhum dado do IMDb é copiado. Resultado em
`data/enriquecimento.json`. Entradas com mais de 90 dias são consultadas de novo (regra do TMDB para dados em cache), e
quem não casou é tentado de novo depois do mesmo prazo. Prefira dado ausente a dado errado: na dúvida, a obra fica sem.
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from .baixar import RAIZ
from .fotos import CTX, PASTA

MANIFESTO = PASTA / "enriquecimento.json"
VALIDADE_DIAS = 90
LOTE = 50
UA = {"User-Agent": "dublagem-brasil-dataset/1.0 (projeto de dados abertos; https://github.com/goul4rt/dublagem-brasil)"}
WD = "https://www.wikidata.org/w/api.php"
TMDB = "https://api.themoviedb.org/3"
# Tipos (P31) aceitos como obra audiovisual. Fora disto, a página da Wikipédia provavelmente é outra coisa
# (mangá, franquia, pessoa, desambiguação) e a obra fica sem dados em vez de ganhar dados errados.
TIPOS_OBRA = {
    "Q11424": "filme", "Q202866": "filme", "Q20650540": "filme", "Q506240": "filme", "Q229390": "filme", "Q24862": "filme",
    "Q5398426": "série", "Q581714": "série", "Q63952888": "série", "Q117467246": "série", "Q1259759": "série",
    "Q526877": "série", "Q21191270": "série", "Q15416": "série", "Q1107": "anime", "Q100269041": "série",
    "Q7889": "jogo", "Q16010345": "jogo", "Q4912637": "jogo",
}


def _get(url, cabecalhos=None, tentativas=4):
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={**UA, **(cabecalhos or {})})
            with urllib.request.urlopen(req, context=CTX, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503, 504) or t == tentativas - 1:
                raise
            time.sleep(8 * (t + 1))
        except (urllib.error.URLError, TimeoutError):
            if t == tentativas - 1:
                raise
            time.sleep(5)


def ler_chave():
    chave = os.environ.get("TMDB_API_KEY")
    if not chave:
        from .publicar import ler_env
        chave = ler_env(RAIZ / ".env").get("TMDB_API_KEY")
    return chave or None


def _ano(claim):
    try:
        return int(claim["mainsnak"]["datavalue"]["value"]["time"][1:5])
    except (KeyError, ValueError, TypeError):
        return None


def _qids(claims, prop):
    out = []
    for c in claims.get(prop, []):
        try:
            out.append(c["mainsnak"]["datavalue"]["value"]["id"])
        except (KeyError, TypeError):
            pass
    return out


def wikidata_por_titulo(titulos):
    """{título pedido: dados brutos} dos itens do Wikidata ligados a essas páginas da Wikipédia em português."""
    params = {"action": "wbgetentities", "format": "json", "sites": "ptwiki",
              "titles": "|".join(titulos), "props": "claims|labels|sitelinks", "languages": "pt|en"}
    dados = _get(WD + "?" + urllib.parse.urlencode(params)) or {}
    por_pagina = {}
    for e in (dados.get("entities") or {}).values():
        if "missing" in e:
            continue
        pagina = (e.get("sitelinks", {}).get("ptwiki") or {}).get("title")
        if pagina:
            por_pagina[pagina] = e
    return {t: por_pagina.get(t) for t in titulos}


def rotulos(qids):
    """{QID: rótulo em português (ou inglês)} em lotes."""
    saida, qids = {}, sorted(set(qids))
    for i in range(0, len(qids), LOTE):
        params = {"action": "wbgetentities", "format": "json", "ids": "|".join(qids[i:i + LOTE]),
                  "props": "labels", "languages": "pt|en"}
        for q, e in ((_get(WD + "?" + urllib.parse.urlencode(params)) or {}).get("entities") or {}).items():
            lab = e.get("labels", {})
            saida[q] = (lab.get("pt") or lab.get("en") or {}).get("value")
    return saida


def interpretar(entidade, ano_dub):
    """Dados úteis do item do Wikidata, ou None se não for uma obra audiovisual compatível com a dublagem."""
    claims = entidade.get("claims", {})
    tipos = _qids(claims, "P31")
    tipo = next((TIPOS_OBRA[q] for q in tipos if q in TIPOS_OBRA), None)
    if not tipo:
        return None
    anos = [a for a in (_ano(c) for c in claims.get("P577", []) + claims.get("P580", [])) if a]
    ano = min(anos) if anos else None
    if ano and ano_dub and ano > ano_dub + 1:  # a obra original não pode ser posterior à dublagem
        return None
    imdb = next((c["mainsnak"]["datavalue"]["value"] for c in claims.get("P345", [])
                 if re.fullmatch(r"tt\d{6,10}", c.get("mainsnak", {}).get("datavalue", {}).get("value", ""))), None)
    titulo = next((c["mainsnak"]["datavalue"]["value"].get("text") for c in claims.get("P1476", [])
                   if isinstance(c.get("mainsnak", {}).get("datavalue", {}).get("value"), dict)), None)
    return {"qid": entidade["id"], "imdb": imdb, "tipo": tipo, "ano": ano, "titulo_original": titulo,
            "_generos": _qids(claims, "P136"), "_paises": _qids(claims, "P495") or _qids(claims, "P17")}


def _norm(texto):
    from .paginas import norm
    return norm(texto)


def _ano_de(r):
    try:
        return int((r.get("release_date") or r.get("first_air_date") or "")[:4])
    except ValueError:
        return None


def tmdb_buscar(alvo, chave):
    """Obra do TMDB com o mesmo título e compatível com a dublagem, ou None. Prefere não casar a casar errado."""
    cab = {"Authorization": f"Bearer {chave}"}
    titulo = alvo["titulo"]
    if titulo.lower().startswith("lista de "):
        return None
    consulta = re.sub(r"\s*\([^)]*\)\s*$", "", titulo).strip()
    dica = re.search(r"\((\d{4})\)\s*$", titulo)
    dica = int(dica.group(1)) if dica else None
    secao = (alvo["secao"] or "").lower()
    permitidos = {"movie"} if secao.startswith("filme") else {"tv"} if secao.startswith("s") else {"movie", "tv"}
    res = (_get(f"{TMDB}/search/multi?query={urllib.parse.quote(consulta)}&language=pt-BR&include_adult=false", cab) or {}).get("results", [])
    cand = []
    for r in res:
        if r.get("media_type") not in permitidos:
            continue
        nomes = {_norm(r.get("title") or r.get("name") or ""), _norm(r.get("original_title") or r.get("original_name") or "")}
        ano = _ano_de(r)
        if _norm(consulta) not in nomes or not nomes - {""}:
            continue
        if ano and alvo["ano"] and ano > alvo["ano"] + 1:  # o original não pode ser posterior à dublagem
            continue
        if dica and ano and ano != dica:
            continue
        cand.append((r, ano))
    if not cand:
        return None
    if all(r["media_type"] == "movie" for r, _ in cand) and alvo["ano"]:
        # filmes homônimos (refilmagens): o mais próximo do ano da dublagem
        melhor = min(cand, key=lambda c: (abs(alvo["ano"] - c[1]) if c[1] else 99, -c[0].get("popularity", 0)))
    else:
        cand.sort(key=lambda c: -c[0].get("popularity", 0))
        if len(cand) > 1 and cand[0][0]["media_type"] == cand[1][0]["media_type"] and \
                cand[0][0].get("popularity", 0) < 1.5 * cand[1][0].get("popularity", 0):
            return None  # dois candidatos parecidos: ambíguo
        melhor = cand[0]
    r, ano = melhor
    tipo = r["media_type"]
    d = _get(f"{TMDB}/{tipo}/{r['id']}?language=pt-BR&append_to_response=external_ids", cab)
    if not d:
        return None
    imdb = d.get("imdb_id") or (d.get("external_ids") or {}).get("imdb_id")
    paises = [c["iso_3166_1"] for c in d.get("production_countries", [])] or d.get("origin_country", [])
    return {
        "fonte": "tmdb", "qid": None, "imdb": imdb if imdb and re.fullmatch(r"tt\d{6,10}", imdb) else None,
        "tipo": "filme" if tipo == "movie" else "série", "ano": ano,
        "titulo_original": d.get("original_title") or d.get("original_name"),
        "generos": [g["name"] for g in d.get("genres", [])], "paises": paises,
        "tmdb": {"id": d["id"], "tipo": tipo, "sinopse": (d.get("overview") or "").strip() or None,
                 "nota": round(d["vote_average"], 1) if d.get("vote_count", 0) >= 20 else None,
                 "votos": d.get("vote_count", 0)},
    }


def alvos_obras(dados_dir):
    """{slug: {titulo, nome, ano, n, secao}} das obras que ganham página no site (título = página na wiki)."""
    from .paginas import MIN_OBRA, Dados
    d = Dados.ler(dados_dir, 2027)
    saida = {}
    for s, lista in d.por_obra.items():
        if len(lista) < MIN_OBRA or not s.isascii():
            continue
        paginas = collections.Counter(c["obra_pagina"] for c in lista if c["obra_pagina"])
        if not paginas:
            continue
        # percentil 20 e não o mínimo: um crédito com ano errado na wiki não pode barrar a obra certa
        anos = [c["ano_ini"] for c in lista if c["ano_ini"] and d.ano_ok(c["ano_ini"])]
        secoes = collections.Counter(c["secao"] for c in lista if c["secao"])
        saida[s] = {"titulo": min(paginas, key=lambda k: (-paginas[k], k)), "nome": d.nome_obra[s],
                    "ano": sorted(anos)[len(anos) // 5] if anos else None, "n": len(lista),
                    "secao": secoes.most_common(1)[0][0] if secoes else None}
    return saida


def _vencido(entrada, hoje):
    try:
        return (hoje - datetime.date.fromisoformat(entrada)).days >= VALIDADE_DIAS
    except (TypeError, ValueError):
        return True


def coletar(alvos, manifesto, chave=None, limite=None, hoje=None):
    hoje = hoje or datetime.date.today()
    obras = manifesto.setdefault("obras", {})
    sem = manifesto.setdefault("_sem", {})
    pend = [s for s, a in sorted(alvos.items(), key=lambda kv: -kv[1]["n"])
            if (s not in obras or _vencido(obras[s].get("atualizado"), hoje)) and (s not in sem or _vencido(sem[s], hoje))]
    pend = pend[:limite] if limite else pend
    novas = 0
    restantes = []
    if chave:
        import concurrent.futures
        print(f"{len(pend)} obras para consultar no TMDB", file=sys.stderr, flush=True)

        def consultar(s):
            alvo = alvos[s]
            if (alvo["secao"] or "").lower().startswith(("game", "jogo")):
                return s, "jogo"
            try:
                return s, tmdb_buscar(alvo, chave)
            except Exception as ex:  # um erro de rede não pode perder o lote inteiro
                print(f"  {s}: {type(ex).__name__}", file=sys.stderr, flush=True)
                return s, "erro"

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            for n, (s, e) in enumerate(pool.map(consultar, pend), 1):
                if e == "erro":
                    continue
                if isinstance(e, dict):
                    e["atualizado"] = hoje.isoformat()
                    obras[s] = e
                    sem.pop(s, None)
                    novas += 1
                else:
                    restantes.append(s)
                if n % 250 == 0:
                    _gravar(manifesto)
                    print(f"  TMDB {n}/{len(pend)}, {novas} casadas", file=sys.stderr, flush=True)
    else:
        restantes = pend
    print(f"{len(restantes)} obras para tentar no Wikidata", file=sys.stderr, flush=True)
    achados = {}
    for i in range(0, len(restantes), LOTE):
        parte = restantes[i:i + LOTE]
        brutos = wikidata_por_titulo([alvos[s]["titulo"] for s in parte])
        for s in parte:
            e = brutos.get(alvos[s]["titulo"])
            dados = interpretar(e, alvos[s]["ano"]) if e else None
            if dados:
                achados[s] = dados
            else:
                sem[s] = hoje.isoformat()
        time.sleep(0.3)
    rot = rotulos([q for d in achados.values() for q in d["_generos"] + d["_paises"]])
    for s, d in achados.items():
        entrada = {k: v for k, v in d.items() if not k.startswith("_")}
        entrada["fonte"] = "wikidata"
        entrada["generos"] = sorted({rot[q] for q in d["_generos"] if rot.get(q)})
        entrada["paises"] = sorted({rot[q] for q in d["_paises"] if rot.get(q)})
        entrada["atualizado"] = hoje.isoformat()
        obras[s] = entrada
        sem.pop(s, None)
        novas += 1
    manifesto["gerado"] = hoje.isoformat()
    _gravar(manifesto)
    return novas


def _gravar(manifesto):
    PASTA.mkdir(parents=True, exist_ok=True)
    MANIFESTO.write_text(json.dumps(manifesto, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def carregar(pasta=None):
    """{slug da obra: dados} do manifesto, ou {} se não existir."""
    caminho = (pasta or PASTA) / "enriquecimento.json"
    return json.loads(caminho.read_text()).get("obras", {}) if caminho.exists() else {}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("edicao")
    p.add_argument("--dados", help="pasta com creditos.parquet (padrão: dist/<edição>)")
    p.add_argument("--limite", type=int)
    a = p.parse_args(argv)
    manifesto = json.loads(MANIFESTO.read_text()) if MANIFESTO.exists() else {}
    chave = ler_chave()
    if not chave:
        print("sem TMDB_API_KEY: só o Wikidata", file=sys.stderr)
    n = coletar(alvos_obras(a.dados or RAIZ / "dist" / a.edicao), manifesto, chave, a.limite)
    obras = manifesto["obras"]
    print(f"{n} obras novas; {len(obras)} no manifesto, {sum(1 for e in obras.values() if e.get('imdb'))} com IMDb, "
          f"{sum(1 for e in obras.values() if (e.get('tmdb') or {}).get('sinopse'))} com sinopse")
    return 0


if __name__ == "__main__":
    sys.exit(main())
