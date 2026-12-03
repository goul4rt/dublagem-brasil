"""Constrói `dist/<edição>/` a partir do bruto.

    uv run python -m dublagem_brasil.construir 2026-12

Grava `creditos.parquet`, `dubladores.parquet`, `dublagem-brasil.sqlite`,
`linhas-nao-lidas.csv` e `edicao.json` (números da edição, lidos pelo relatório).
A saída é determinística: o mesmo bruto dá os mesmos bytes nos Parquet.
"""
import collections
import csv
import json
import pathlib
import sqlite3
import sys

import pyarrow as pa
import pyarrow.parquet as pq

from . import dubladores, esquema, parser
from .baixar import BRUTO, RAIZ

DIST = RAIZ / "dist"
INDICES = {"creditos": ("dublador", "obra", "ator_original")}


def _status_nao_reconhecidos(paginas):
    """(texto de `status` fora da tabela de situação com contagem, quantas páginas têm status vazio)."""
    contagem, vazios = collections.Counter(), 0
    for p in paginas.values():
        texto = dubladores.limpar(dubladores.infobox(p["texto"]).get("status"))
        if not texto:
            vazios += 1
        elif not dubladores.status_reconhecido(texto):
            contagem[texto] += 1
    return dict(sorted(contagem.items(), key=lambda kv: (-kv[1], kv[0]))), vazios


def _gravar_parquet(caminho, linhas, campos):
    tabela = pa.Table.from_pylist([{f["name"]: l[f["name"]] for f in campos} for l in linhas],
                                  schema=esquema.schema_arrow(campos))
    pq.write_table(tabela, caminho, compression="zstd", compression_level=9)


def _gravar_sqlite(caminho, tabelas):
    caminho.unlink(missing_ok=True)
    db = sqlite3.connect(caminho)
    for nome, (linhas, campos) in tabelas.items():
        colunas = ", ".join(f"{f['name']} {esquema.TIPO_SQL[f['type']]}{' NOT NULL' if f.get('required') else ''}"
                            for f in campos)
        db.execute(f"CREATE TABLE {nome} ({colunas})")
        marcas = ", ".join("?" for _ in campos)
        db.executemany(f"INSERT INTO {nome} VALUES ({marcas})",
                       ([l[f["name"]] for f in campos] for l in linhas))
        for coluna in INDICES.get(nome, ()):
            db.execute(f"CREATE INDEX {nome}_{coluna} ON {nome} ({coluna})")
    db.commit()
    db.close()


def construir(edicao, bruto=BRUTO, dist=DIST):
    """Grava a edição e devolve o resumo (o mesmo de `edicao.json`)."""
    bruto, saida = pathlib.Path(bruto), pathlib.Path(dist) / edicao
    lido = parser.ler_bruto(bruto / "dubladores.jsonl")
    campos = esquema.carregar()
    creditos, pessoas = lido["creditos"], dubladores.tabela(lido["paginas"])
    saida.mkdir(parents=True, exist_ok=True)
    _gravar_parquet(saida / "creditos.parquet", creditos, campos["creditos"])
    _gravar_parquet(saida / "dubladores.parquet", pessoas, campos["dubladores"])
    _gravar_sqlite(saida / "dublagem-brasil.sqlite",
                   {"creditos": (creditos, campos["creditos"]), "dubladores": (pessoas, campos["dubladores"])})
    with (saida / "linhas-nao-lidas.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dublador", "linha"])
        w.writerows(lido["nao_lidas"])
    nao_reconhecidos, status_vazios = _status_nao_reconhecidos(lido["paginas"])
    meta_arq = bruto / "meta.json"
    meta = json.loads(meta_arq.read_text()) if meta_arq.exists() else {}
    resumo = {"edicao": edicao, "data_extracao": meta.get("data_extracao"),
              "creditos": len(creditos), "dubladores": len(pessoas),
              "duplicatas_removidas": lido["duplicatas"], "linhas_so_com_obra": lido["so_obra"],
              "linhas_nao_lidas": len(lido["nao_lidas"]),
              "status_nao_reconhecidos": nao_reconhecidos, "status_vazios": status_vazios}
    (saida / "edicao.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n")
    return resumo


if __name__ == "__main__":
    edicao = sys.argv[1]
    r = construir(edicao)
    print(f"{r['creditos']} créditos, {r['dubladores']} dubladores -> dist/{edicao}/")
