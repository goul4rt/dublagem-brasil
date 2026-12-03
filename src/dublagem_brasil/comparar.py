"""Compara os créditos lidos do bruto novo com a base de referência do espelho.

    uv run python -m dublagem_brasil.comparar

A chave de comparação é (dublador, obra, personagem, ano_ini). Escreve
`docs/qualidade/comparacao-espelho.md`. A base de referência é só leitura.
"""
import collections
import pathlib
import sqlite3

from . import parser
from .baixar import BRUTO, RAIZ

REFERENCIA = pathlib.Path.home() / "orca/projects/dubladopedia/.cache/elenco/elenco.sqlite"
SAIDA = RAIZ / "docs/qualidade/comparacao-espelho.md"
EXEMPLOS = 3
SOBREPOSICAO_RENOMEADA = 0.5
AJUSTE_B = "4b: rótulo de versão vai para a nota"
AJUSTE_D = "4d: vozes adicionais com grafia única"


def _normalizar_referencia(personagem):
    """Aplica à referência os ajustes que mudam a chave: (personagem novo, ajuste ou None)."""
    if parser.VERSAO.match(personagem or ""):
        return None, AJUSTE_B
    if (v := parser.VOZES.match(personagem or "")) and personagem != parser.ROTULO_VOZES:
        return parser.ROTULO_VOZES, AJUSTE_D
    return personagem, None


def chave(dublador, obra, personagem, ano_ini):
    return (dublador, obra, personagem, ano_ini)


def _renomeadas(ref_por_dub, novos_por_dub, so_ref, so_novo):
    """{dublador antigo: dublador novo} quando os créditos se sobrepõem em metade ou mais."""
    sig_novo = {d: {k[1:] for k in novos_por_dub[d]} for d in so_novo}
    casos = {}
    for antigo in so_ref:
        sig = {k[1:] for k in ref_por_dub[antigo]}
        melhor, nota = None, 0.0
        for novo, s in sig_novo.items():
            nota_ = len(sig & s) / min(len(sig), len(s)) if sig and s else 0.0
            if nota_ > nota:
                melhor, nota = novo, nota_
        if melhor and nota >= SOBREPOSICAO_RENOMEADA:
            casos[antigo] = melhor
    return casos


def comparar(referencia, creditos, titulos):
    """referencia: tuplas-chave; creditos: dicts do parser; titulos: páginas do bruto."""
    ref, ajustados = [], {}
    for original in referencia:
        k = chave(*original)
        personagem, ajuste = _normalizar_referencia(k[2])
        if ajuste:
            g = ajustados.setdefault(ajuste, {"total": 0, "exemplos": []})
            g["total"] += 1
            if len(g["exemplos"]) < EXEMPLOS:
                g["exemplos"].append(k)
            k = (k[0], k[1], personagem, k[3])
        ref.append(k)
    novos = [chave(c["dublador"], c["obra"], c["personagem"], c["ano_ini"]) for c in creditos]
    conj_ref, conj_novo = set(ref), set(novos)
    ref_dubs, novo_dubs = {r[0] for r in ref}, {k[0] for k in novos} | set(titulos)
    ref_por_dub, novos_por_dub = collections.defaultdict(set), collections.defaultdict(set)
    for k in ref:
        ref_por_dub[k[0]].add(k)
    for k in novos:
        novos_por_dub[k[0]].add(k)
    so_ref = {d for d in ref_dubs if d not in titulos}
    so_novo = {d for d in novos_por_dub if d not in ref_dubs}
    renomes = _renomeadas(ref_por_dub, novos_por_dub, so_ref, so_novo)
    destinos = set(renomes.values())

    grupos = {"ausente": {}, "a_mais": {}}

    def somar(lado, causa, k):
        g = grupos[lado].setdefault(causa, {"total": 0, "exemplos": []})
        g["total"] += 1
        if len(g["exemplos"]) < EXEMPLOS:
            g["exemplos"].append(k)

    reencontrados = 0
    for k in ref:
        if k in conj_novo:
            reencontrados += 1
        elif k[0] in renomes:
            somar("ausente", "página renomeada", k)
        elif k[0] in so_ref:
            somar("ausente", "página removida", k)
        else:
            somar("ausente", "página editada", k)
    for k in novos:
        if k in conj_ref:
            continue
        if k[0] in destinos:
            somar("a_mais", "página renomeada", k)
        elif k[0] in so_novo:
            somar("a_mais", "página nova", k)
        else:
            somar("a_mais", "página editada", k)
    return {"referencia": len(ref), "reencontrados": reencontrados,
            "percentual": round(100 * reencontrados / len(ref), 2) if ref else 0.0,
            "grupos": {l: g for l, g in grupos.items() if g}, "ajustados": ajustados,
            "paginas_ref": len(ref_dubs), "paginas_novo": len(novo_dubs),
            "renomeadas": renomes}


def _pct(n, total):
    return f"{100 * n / total:.2f}".replace(".", ",") + "%" if total else "0,00%"


def _milhar(n):
    return f"{n:,}".replace(",", ".")


def _exemplos(g):
    return "; ".join(f"{d} · {o} · {p if p is not None else '(sem personagem)'} · {a}" for d, o, p, a in g["exemplos"])


def markdown(r, total_novo, duplicatas=0, ator_ref=None, ator_novo=None):
    ref = r["referencia"]
    md = ["# Comparação com a base de referência do espelho", "",
          "Gerado por `make comparar`. Chave de comparação: `dublador`, `obra`, `personagem`, `ano_ini`.", "",
          "| | Referência (espelho) | Extração nova |", "|---|---:|---:|",
          f"| Páginas de dublador | {_milhar(r['paginas_ref'])} | {_milhar(r['paginas_novo'])} |",
          f"| Créditos | {_milhar(ref)} | {_milhar(total_novo)} |", "",
          f"Créditos da referência reencontrados: **{_milhar(r['reencontrados'])} de {_milhar(ref)} "
          f"({_pct(r['reencontrados'], ref)})**.", ""]
    if ator_ref is not None:
        md += [f"Ajuste 4a (ator original): créditos com ator original, {_milhar(ator_ref)} na referência e "
               f"{_milhar(ator_novo)} na extração nova.",
               f"Ajuste 4e (duplicatas): {_milhar(duplicatas)} créditos repetidos removidos da extração nova "
               "(já descontados do total acima). Os ajustes 4a, 4c e 4e não mudam a chave de comparação.", ""]
    if r["ajustados"]:
        md += ["## Reconciliados pelos ajustes do parser", "",
               "Créditos da referência cuja chave mudou por decisão de projeto; foram comparados já com a regra nova.", "",
               "| Ajuste | Créditos | % da referência | Exemplos (grafia na referência) |", "|---|---:|---:|---|"]
        for aj, g in r["ajustados"].items():
            md.append(f"| {aj} | {_milhar(g['total'])} | {_pct(g['total'], ref)} | {_exemplos(g)} |")
        md.append("")
    titulos = {"ausente": "Na referência e ausentes da extração nova",
               "a_mais": "Na extração nova e ausentes da referência"}
    for lado, causas in r["grupos"].items():
        total_lado = ref if lado == "ausente" else total_novo
        md += [f"## {titulos[lado]}", "", "| Causa | Créditos | % do total | Exemplos |", "|---|---:|---:|---|"]
        for causa, g in sorted(causas.items(), key=lambda kv: -kv[1]["total"]):
            ex = _exemplos(g)
            md.append(f"| {causa} | {_milhar(g['total'])} | {_pct(g['total'], total_lado)} | {ex} |")
        md.append("")
    if r["renomeadas"]:
        md += ["## Páginas renomeadas detectadas", "", "Casadas pela sobreposição de obras, personagens e anos.", ""]
        md += [f"- {a} → {n}" for a, n in sorted(r["renomeadas"].items())[:20]] + [""]
    return "\n".join(md)


def main():
    lido = parser.ler_bruto(BRUTO / "dubladores.jsonl")
    creditos, titulos = lido["creditos"], set(lido["paginas"])
    db = sqlite3.connect(f"file:{REFERENCIA}?mode=ro", uri=True)
    referencia = db.execute("SELECT dublador, obra, personagem, ano_ini FROM elenco").fetchall()
    r = comparar(referencia, creditos, titulos)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    ator_ref = db.execute("SELECT COUNT(*) FROM elenco WHERE ator_original IS NOT NULL").fetchone()[0]
    ator_novo = sum(c["ator_original"] is not None for c in creditos)
    SAIDA.write_text(markdown(r, len(creditos), lido["duplicatas"], ator_ref, ator_novo))
    print(f"{r['reencontrados']}/{r['referencia']} reencontrados ({r['percentual']}%) -> {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
