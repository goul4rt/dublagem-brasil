"""O que mudou entre duas edições, e o CHANGELOG.md.

    uv run python -m dublagem_brasil.mudancas 2026-12                              # primeira edição
    uv run python -m dublagem_brasil.mudancas 2027-01 --anterior caminho/2026-12   # diferença

`calcular` compara dois `dist/<edição>/` pela chave de duplicata (dublador, obra, personagem,
ator original, anos); `entrada` escreve a seção do CHANGELOG; `inserir` a põe no topo,
trocando a seção da mesma edição se ela já existir.
"""
import collections
import json
import pathlib
import re
import sys

import pyarrow.parquet as pq

from . import parser, relatorio
from .baixar import RAIZ
from .construir import DIST
from .formato import milhar

TOPO = 10
CHANGELOG = RAIZ / "CHANGELOG.md"


def _ler(pasta):
    pasta = pathlib.Path(pasta)
    creditos = pq.read_table(pasta / "creditos.parquet", columns=list(parser.CHAVE_DUPLICATA)).to_pylist()
    pessoas = pq.read_table(pasta / "dubladores.parquet", columns=["nome", "situacao"]).to_pylist()
    return {tuple(c[k] for k in parser.CHAVE_DUPLICATA) for c in creditos}, {p["nome"]: p["situacao"] for p in pessoas}


def calcular(anterior, atual):
    ca, pa = _ler(anterior)
    cb, pb = _ler(atual)
    novos, removidos = cb - ca, ca - cb
    delta = collections.Counter()
    for k in novos:
        delta[k[0]] += 1
    for k in removidos:
        delta[k[0]] -= 1
    variacoes = sorted(((d, v) for d, v in delta.items() if v), key=lambda kv: (-abs(kv[1]), kv[0]))
    return {
        "antes": {"creditos": len(ca), "dubladores": len(pa)}, "depois": {"creditos": len(cb), "dubladores": len(pb)},
        "creditos_novos": len(novos), "creditos_removidos": len(removidos),
        "dubladores_novos": sorted(set(pb) - set(pa)), "dubladores_removidos": sorted(set(pa) - set(pb)),
        "situacao_mudou": sum(1 for n in set(pa) & set(pb) if pa[n] != pb[n]),
        "dubladores_com_mudanca": len(delta), "variacoes": variacoes[:TOPO],
    }


def houve_mudanca(n):
    return bool(n["creditos_novos"] or n["creditos_removidos"] or n["dubladores_novos"]
                or n["dubladores_removidos"] or n["situacao_mudou"])


def _nomes(lista, limite=10):
    if not lista:
        return "nenhum"
    mostra = ", ".join(lista[:limite])
    return mostra + (f" e mais {milhar(len(lista) - limite)}" if len(lista) > limite else "")


def entrada(edicao, anterior, n, data=None, codigo=None):
    """Seção do CHANGELOG para uma edição que tem anterior."""
    cab = f"## {edicao}" + (f" ({data})" if data else "")
    md = [cab, "", f"Diferença em relação à edição `{anterior}`.", "", "### Dados", "",
          f"- Créditos: {milhar(n['antes']['creditos'])} → {milhar(n['depois']['creditos'])} "
          f"(+{milhar(n['creditos_novos'])} novos, −{milhar(n['creditos_removidos'])} removidos ou alterados na leitura).",
          f"- Dubladores: {milhar(n['antes']['dubladores'])} → {milhar(n['depois']['dubladores'])}.",
          f"- Dubladores novos: {_nomes(n['dubladores_novos'])}.",
          f"- Dubladores que saíram: {_nomes(n['dubladores_removidos'])}.",
          f"- Dubladores com situação diferente: {milhar(n['situacao_mudou'])}.",
          f"- Dubladores com créditos diferentes: {milhar(n['dubladores_com_mudanca'])}."]
    if n["variacoes"]:
        md += ["", "Maiores variações de créditos por dublador:", ""]
        md += [f"- {d}: {'+' if v > 0 else '−'}{milhar(abs(v))}" for d, v in n["variacoes"]]
    md += ["", "### Código e pipeline", "", codigo or "Sem mudanças registradas no parser.", ""]
    return "\n".join(md)


def entrada_primeira(edicao, n, data=None):
    """Seção do CHANGELOG da primeira edição (não há anterior)."""
    cab = f"## {edicao}" + (f" ({data})" if data else "")
    return "\n".join([cab, "", "Primeira edição.", "", "### Dados", "", relatorio.bloco_numeros(n), "",
                      "### Código e pipeline", "",
                      "Extrator da API da wiki de origem, parser de wikitext, tabela de dubladores, "
                      "dicionário de dados validado e relatório de qualidade.", ""])


def inserir(texto, edicao, secao):
    ini, fim = "<!-- edicoes:inicio -->", "<!-- edicoes:fim -->"
    i, j = texto.find(ini), texto.find(fim)
    if i < 0 or j < i:
        raise ValueError(f"CHANGELOG sem os marcadores {ini} e {fim}")
    corpo = texto[i + len(ini):j]
    secoes = re.split(r"(?m)^(?=## )", corpo)
    mantidas = [s for s in secoes if s.strip() and not s.startswith(f"## {edicao} ") and not s.startswith(f"## {edicao}\n")]
    novo = secao.rstrip("\n") + "\n\n" + "".join(s.rstrip("\n") + "\n\n" for s in mantidas)
    return texto[:i + len(ini)] + "\n" + novo.rstrip("\n") + "\n" + texto[j:]


def main():
    args = sys.argv[1:]
    edicao = args[0]
    opcao = lambda nome: args[args.index(nome) + 1] if nome in args else None
    anterior, codigo = opcao("--anterior"), opcao("--codigo")
    atual = DIST / edicao
    resumo = json.loads((atual / "edicao.json").read_text())
    ano, mes, dia = (resumo["data_extracao"] or "").split("-") if resumo["data_extracao"] else ("", "", "")
    data = f"{dia}/{mes}/{ano}" if ano else None
    if anterior:
        n = calcular(anterior, atual)
        secao = entrada(edicao, pathlib.Path(anterior).name, n, data, codigo)
    else:
        secao = entrada_primeira(edicao, relatorio.calcular(atual), data)
    CHANGELOG.write_text(inserir(CHANGELOG.read_text(), edicao, secao))
    print(f"{CHANGELOG.relative_to(RAIZ)}: seção {edicao}")


if __name__ == "__main__":
    main()
