"""Relatório de qualidade da edição e blocos gerados do README e da ficha.

    uv run python -m dublagem_brasil.relatorio 2026-12

Lê só `dist/<edição>/` e `schema/datapackage.yaml`. Escreve `docs/qualidade/<edição>.md` e
troca o miolo dos blocos `<!-- nome:inicio -->`…`<!-- nome:fim -->` do `README.md` e do
`hf/README.md`, quando esses arquivos existem. Nenhum número do texto é digitado à mão.
"""
import collections
import csv
import json
import pathlib
import re
import sys

import pyarrow.parquet as pq

from . import esquema, parser
from .baixar import RAIZ
from .construir import DIST
from .formato import milhar, pct

EXEMPLOS = 20
TOPO = 10
ESTUDIOS_CONHECIDOS = ("Keywords Studios", "Maximal Studio")
VERSAO_NO_PAPEL = re.compile(r"\d+ª\s*(?:re)?dublagem|redublagem", re.I)
TRES = ("numeros", "dicionario", "limitacoes")
BLOCOS = {"README.md": ("pt", TRES), "README.en.md": ("en", TRES), "hf/README.md": ("pt", TRES)}


def _data(iso):
    if not iso:
        return "data desconhecida"
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def _colunas(tabela, campos):
    total = tabela.num_rows
    return [{"coluna": f["name"], "preenchidas": total - tabela[f["name"]].null_count, "total": total}
            for f in campos]


def calcular(dist):
    """Todos os números do relatório, lidos dos arquivos de `dist` (nada vem do bruto)."""
    dist = pathlib.Path(dist)
    resumo = json.loads((dist / "edicao.json").read_text())
    campos = esquema.carregar()
    creditos, pessoas = pq.read_table(dist / "creditos.parquet"), pq.read_table(dist / "dubladores.parquet")
    col = {nome: creditos[nome].to_pylist() for nome in creditos.column_names if nome != "linha_original"}
    ator, personagem, nota = col["ator_original"], col["personagem"], col["nota"]

    pares = collections.Counter((a, d) for a, d in zip(ator, col["dublador"]) if a)
    topo = sorted(pares.items(), key=lambda kv: (-kv[1], kv[0]))[:TOPO]
    rotulos = collections.Counter(p for p, g in zip(personagem, col["generico"]) if g)
    sem_personagem = rotulos.pop(None, 0)

    p = {nome: pessoas[nome].to_pylist() for nome in pessoas.column_names}
    brasil = sum(x is not None for x in p["polo"])
    exterior = sum(x is not None for x in p["polo_exterior"])
    sem_lugar = sum(x is None for x in p["polos"])
    sem_sigla = collections.Counter(
        polos.split("; ")[0] for polos, a, b in zip(p["polos"], p["polo"], p["polo_exterior"])
        if polos and a is None and b is None)

    with (dist / "linhas-nao-lidas.csv").open(newline="") as f:
        nao_lidas = [tuple(l) for l in list(csv.reader(f))[1:]]
    return {
        "edicao": resumo["edicao"], "data_extracao": resumo["data_extracao"],
        "creditos": creditos.num_rows, "dubladores": pessoas.num_rows,
        "dubladores_com_credito": len(set(col["dublador"])),
        "obras": len(set(col["obra"])), "obras_com_pagina": len(set(x for x in col["obra_pagina"] if x)),
        "atores_originais": len(set(x for x in ator if x)),
        "duplicatas_removidas": resumo["duplicatas_removidas"], "linhas_so_com_obra": resumo["linhas_so_com_obra"],
        "linhas_nao_lidas": len(nao_lidas), "exemplos_nao_lidas": nao_lidas[:EXEMPLOS],
        "colunas": {"creditos": _colunas(creditos, campos["creditos"]),
                    "dubladores": _colunas(pessoas, campos["dubladores"])},
        "genericos": sum(col["generico"]), "rotulos_genericos": rotulos.most_common(TOPO),
        "rotulos_genericos_distintos": len(rotulos), "sem_personagem": sem_personagem,
        "situacoes": dict(collections.Counter(p["situacao"]).most_common()),
        "polo": {"brasil": brasil, "exterior": exterior, "sem_lugar": sem_lugar,
                 "lugar_sem_sigla": sum(sem_sigla.values())},
        "lugares_sem_sigla": sorted(sem_sigla.items(), key=lambda kv: (-kv[1], kv[0])),
        "status_nao_reconhecidos": resumo["status_nao_reconhecidos"], "status_vazios": resumo["status_vazios"],
        "pares": [(a, d, k) for (a, d), k in topo],
        "limitacoes": {
            "estudios_como_ator": sum(x in ESTUDIOS_CONHECIDOS for x in ator),
            "personagem_com_link": sum(bool(x and "http" in x) for x in personagem),
            "versao_no_papel": sum(bool(x and VERSAO_NO_PAPEL.search(x)) for x in personagem),
            "versao_na_nota": sum(bool(x and parser.VERSAO.match(x)) for x in nota),
            "polo_exterior_bh": sum(x == "BH" for x in p["polo_exterior"]),
            "cobertura_estudio": {"preenchidas": sum(x is not None for x in col["estudio"]), "total": creditos.num_rows},
            "sem_ano": sum(x is None for x in col["ano_ini"]),
            "obra_sem_pagina": sum(x is None for x in col["obra_pagina"]),
            "status_fora_da_tabela": sum(resumo["status_nao_reconhecidos"].values()),
        },
    }


def _tabela(cabecalho, linhas, alinhar=None):
    alinhar = alinhar or ["---"] * len(cabecalho)
    return ["| " + " | ".join(cabecalho) + " |", "|" + "|".join(alinhar) + "|"] + \
           ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]


def _celula(texto, limite=140):
    t = str(texto).replace("|", "\\|").replace("`", "'").replace("\n", " ")
    return t if len(t) <= limite else t[:limite - 1] + "…"


def relatorio_md(n):
    c, lim = n["creditos"], n["limitacoes"]
    md = [f"# Relatório de qualidade da edição {n['edicao']}", "",
          f"Gerado por `make relatorio EDICAO={n['edicao']}` a partir de `dist/{n['edicao']}/`. "
          f"Extração de {_data(n['data_extracao'])}.", "",
          "## Totais", ""]
    md += _tabela(["", "Total"], [
        ("Créditos", milhar(c)), ("Dubladores (páginas)", milhar(n["dubladores"])),
        ("Dubladores com ao menos um crédito", milhar(n["dubladores_com_credito"])),
        ("Obras distintas", milhar(n["obras"])), ("Páginas de obra distintas", milhar(n["obras_com_pagina"])),
        ("Atores originais distintos", milhar(n["atores_originais"]))], ["---", "---:"])
    md += ["", "## Preenchimento por coluna", ""]
    for tabela, linhas in n["colunas"].items():
        md += [f"### `{tabela}`", ""]
        md += _tabela(["Coluna", "Preenchidas", "%"],
                      [(f"`{x['coluna']}`", milhar(x["preenchidas"]), pct(x["preenchidas"], x["total"])) for x in linhas],
                      ["---", "---:", "---:"])
        md.append("")
    md += ["## Papéis genéricos", "",
           f"{milhar(n['genericos'])} créditos genéricos ({pct(n['genericos'], c)}), em "
           f"{milhar(n['rotulos_genericos_distintos'])} rótulos distintos; {milhar(n['sem_personagem'])} deles sem "
           "personagem (só o rótulo de versão, que vai para `nota`). Os mais frequentes:", ""]
    md += _tabela(["Rótulo", "Créditos"], [(_celula(r), milhar(k)) for r, k in n["rotulos_genericos"]], ["---", "---:"])
    md += ["", "## Duplicatas removidas", "",
           f"{milhar(n['duplicatas_removidas'])} créditos repetidos foram removidos (regra: mesmo dublador, obra, "
           "personagem, ator original e anos; fica o primeiro).", "",
           "## Linhas não lidas", "",
           f"{milhar(n['linhas_nao_lidas'])} linhas de trabalho não viraram crédito e estão em "
           f"`linhas-nao-lidas.csv`; outras {milhar(n['linhas_so_com_obra'])} só trazem obra e ano, sem personagem, "
           f"e não geram crédito. Os primeiros {len(n['exemplos_nao_lidas'])} exemplos do arquivo:", ""]
    md += _tabela(["Dublador", "Linha"], [(_celula(d), _celula(l)) for d, l in n["exemplos_nao_lidas"]])
    md += ["", "## Valores não reconhecidos", "",
           "Situação dos dubladores na data da extração:", ""]
    md += _tabela(["Situação", "Dubladores"], [(s, milhar(k)) for s, k in n["situacoes"].items()], ["---", "---:"])
    ok = sum(n["status_nao_reconhecidos"].values())
    md += ["", f"Textos de `status` fora da tabela (viram `desconhecido`): {milhar(ok)} em "
           f"{milhar(len(n['status_nao_reconhecidos']))} textos; outros {milhar(n['status_vazios'])} estão vazios.", ""]
    md += _tabela(["Texto", "Páginas"], [(_celula(t), milhar(k)) for t, k in n["status_nao_reconhecidos"].items()],
                  ["---", "---:"])
    po = n["polo"]
    md += ["", "Polo dos dubladores: "
           f"{milhar(po['brasil'])} com UF brasileira, {milhar(po['exterior'])} com sigla do exterior, "
           f"{milhar(po['sem_lugar'])} sem lugar informado e {milhar(po['lugar_sem_sigla'])} com lugar sem UF nem sigla"
           + (". Lugares sem sigla:" if n["lugares_sem_sigla"] else "."), ""]
    if n["lugares_sem_sigla"]:
        md += _tabela(["Lugar", "Dubladores"], [(_celula(t), milhar(k)) for t, k in n["lugares_sem_sigla"]], ["---", "---:"])
        md.append("")
    md += ["## Pares ator original → dublador mais frequentes", ""]
    md += _tabela(["Ator original", "Dublador", "Créditos"], [(a, d, milhar(k)) for a, d, k in n["pares"]],
                  ["---", "---", "---:"])
    md += ["", "## Limitações medidas", ""]
    md += _tabela(["Limitação", "Créditos ou linhas"], [
        ("Estúdio lido como ator original (" + ", ".join(ESTUDIOS_CONHECIDOS) + ")", milhar(lim["estudios_como_ator"])),
        ("`personagem` com endereço de internet dentro", milhar(lim["personagem_com_link"])),
        ("Rótulo de versão no meio do papel, fora da `nota`", milhar(lim["versao_no_papel"])),
        ("Créditos com rótulo de versão na `nota`", milhar(lim["versao_na_nota"])),
        ("Créditos com `estudio` preenchido", f"{milhar(lim['cobertura_estudio']['preenchidas'])} de "
                                              f"{milhar(lim['cobertura_estudio']['total'])}"),
        ("Créditos sem ano", milhar(lim["sem_ano"])), ("Créditos com obra só em texto, sem página", milhar(lim["obra_sem_pagina"])),
        ("Dubladores com `polo_exterior` igual a `BH` (erro de grafia da origem)", milhar(lim["polo_exterior_bh"])),
        ("Páginas com `status` fora da tabela", milhar(lim["status_fora_da_tabela"]))], ["---", "---:"])
    md.append("")
    return "\n".join(md)


def _data_en(iso):
    return iso or "unknown date"


def bloco_numeros(n, lang="pt"):
    L = lambda pt, en: pt if lang == "pt" else en
    ator = next(x["preenchidas"] for x in n["colunas"]["creditos"] if x["coluna"] == "ator_original")
    data = _data(n["data_extracao"]) if lang == "pt" else _data_en(n["data_extracao"])
    return "\n".join(_tabela(["", ""], [
        (L("Edição", "Edition"), f"`{n['edicao']}`, " + L(f"extraída em {data}", f"extracted on {data}")),
        (L("Créditos", "Credits"), milhar(n["creditos"], lang)),
        (L("Dubladores", "Voice actors"), milhar(n["dubladores"], lang)),
        (L("Obras distintas", "Distinct works"), milhar(n["obras"], lang)),
        (L("Atores originais distintos", "Distinct original actors"), milhar(n["atores_originais"], lang)),
        (L("Créditos com ator original", "Credits with an original actor"), pct(ator, n["creditos"], lang)),
        (L("Dubladores com polo (UF ou exterior)", "Voice actors with a hub (Brazilian state or abroad)"),
         pct(n["polo"]["brasil"] + n["polo"]["exterior"], n["dubladores"], lang))]))


def bloco_dicionario(n, campos, lang="pt"):
    L = lambda pt, en: pt if lang == "pt" else en
    preenchida = {t: {x["coluna"]: x for x in linhas} for t, linhas in n["colunas"].items()}
    md = []
    for tabela, lista in campos.items():
        md += [f"### `{tabela}`", "",
               L("| Coluna | Tipo | Obrigatória | Preenchida | Descrição |", "| Column | Type | Required | Filled | Description |"),
               "|---|---|---|---:|---|"]
        for f in lista:
            x = preenchida[tabela][f["name"]]
            descricao = f["description"] if lang == "pt" else f.get("description_en", f["description"])
            obrig = L("sim", "yes") if f.get("required") else L("não", "no")
            md.append(f"| `{f['name']}` | {f['type']} | {obrig} | {pct(x['preenchidas'], x['total'], lang)} | {descricao} |")
        md.append("")
    return "\n".join(md).rstrip()


def _preenchida(n, tabela, coluna, lang="pt"):
    x = next(x for x in n["colunas"][tabela] if x["coluna"] == coluna)
    return pct(x["preenchidas"], x["total"], lang)


def bloco_limitacoes(n, lang="pt"):
    """Uma linha por limitação da ficha: a conta que a sustenta."""
    L = lambda pt, en: pt if lang == "pt" else en
    lim, m = n["limitacoes"], lambda v: milhar(v, lang)
    return "\n".join(_tabela([L("O que mede", "What it measures"), L("Quantos", "How many")], [
        (L("Dubladores com página e sem nenhum crédito", "Voice actors with a page and no credits"),
         m(n["dubladores"] - n["dubladores_com_credito"])),
        (L("Créditos com `personagem_pagina` preenchida", "Credits with `personagem_pagina` filled"),
         _preenchida(n, "creditos", "personagem_pagina", lang)),
        (L("Créditos com `obra_pagina` preenchida", "Credits with `obra_pagina` filled"),
         _preenchida(n, "creditos", "obra_pagina", lang)),
        (L("Créditos com rótulo de versão na `nota` (redublagem não modelada)",
           "Credits with a version label in `nota` (redubbing is not modelled)"), m(lim["versao_na_nota"])),
        (L("Créditos com rótulo de versão no meio de `personagem`",
           "Credits with a version label in the middle of `personagem`"), m(lim["versao_no_papel"])),
        (L("Créditos com `estudio` preenchido", "Credits with `estudio` filled"),
         pct(lim["cobertura_estudio"]["preenchidas"], lim["cobertura_estudio"]["total"], lang)),
        (L("Créditos com estúdio (Keywords Studios, Maximal Studio) lido como ator original",
           "Credits where a studio (Keywords Studios, Maximal Studio) was read as the original actor"),
         m(lim["estudios_como_ator"])),
        (L("Créditos com endereço de internet dentro de `personagem`", "Credits with a web address inside `personagem`"),
         m(lim["personagem_com_link"])),
        (L("Créditos sem ano", "Credits without a year"), m(lim["sem_ano"])),
        (L("Dubladores com `situacao` desconhecida", "Voice actors with unknown `situacao`"),
         m(n["situacoes"].get("desconhecido", 0))),
        (L("Páginas com `status` fora da tabela de situação", "Pages with a `status` outside the status table"),
         m(lim["status_fora_da_tabela"])),
        (L("Dubladores com `polo_exterior` igual a `BH`", "Voice actors with `polo_exterior` equal to `BH`"),
         m(lim["polo_exterior_bh"])),
        (L("Linhas de trabalho não lidas", "Work lines not read"), m(n["linhas_nao_lidas"])),
        (L("Créditos repetidos removidos", "Duplicate credits removed"), m(n["duplicatas_removidas"]))],
        ["---", "---:"]))


def substituir_bloco(texto, nome, conteudo):
    ini, fim = f"<!-- {nome}:inicio -->", f"<!-- {nome}:fim -->"
    i, j = texto.find(ini), texto.find(fim)
    if i < 0 or j < i:
        raise ValueError(f"bloco '{nome}' sem marcadores {ini} e {fim}")
    return texto[:i + len(ini)] + "\n" + conteudo + "\n" + texto[j:]


def atualizar_blocos(raiz, n, campos):
    """Troca os blocos gerados nos READMEs e na ficha; devolve os arquivos tocados."""
    tocados = []
    for arq, (lang, nomes) in BLOCOS.items():
        caminho = pathlib.Path(raiz) / arq
        if not caminho.exists():
            continue
        conteudos = {"numeros": bloco_numeros(n, lang), "dicionario": bloco_dicionario(n, campos, lang),
                     "limitacoes": bloco_limitacoes(n, lang)}
        texto = caminho.read_text()
        for nome in nomes:
            texto = substituir_bloco(texto, nome, conteudos[nome])
        caminho.write_text(texto)
        tocados.append(arq)
    return tocados


def main():
    edicao = sys.argv[1]
    n = calcular(DIST / edicao)
    saida = RAIZ / "docs" / "qualidade" / f"{edicao}.md"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(relatorio_md(n))
    tocados = atualizar_blocos(RAIZ, n, esquema.carregar())
    print(f"{saida.relative_to(RAIZ)}" + "".join(f", {t}" for t in tocados))


if __name__ == "__main__":
    main()
