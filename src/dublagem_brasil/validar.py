"""Confere `dist/<edição>/` contra `schema/datapackage.yaml` e as invariantes.

    uv run python -m dublagem_brasil.validar 2026-12

Sai com código 1 e lista os problemas, um por linha, se houver algum.
"""
import hashlib
import pathlib
import sqlite3
import sys
import tempfile

import pyarrow.parquet as pq

from . import construir, esquema, parser
from .baixar import BRUTO

PARQUETS = ("creditos", "dubladores")
SITUACOES = {"ativo", "inativo", "falecido", "desconhecido"}


def _sha256(caminho):
    return hashlib.sha256(pathlib.Path(caminho).read_bytes()).hexdigest()


def _conferir_parquet(dist, recurso, campos, problemas):
    arq = dist / f"{recurso}.parquet"
    if not arq.exists():
        problemas.append(f"{recurso}.parquet: arquivo falta")
        return None
    tabela = pq.read_table(arq)
    esperado = [f["name"] for f in campos]
    if tabela.column_names != esperado:
        problemas.append(f"{recurso}.parquet: colunas {tabela.column_names} diferem do dicionário {esperado}")
        return None
    for f in campos:
        tipo = str(tabela.schema.field(f["name"]).type)
        if tipo != esquema.TIPO_ARROW[f["type"]]:
            problemas.append(f"{recurso}.parquet: tipo de {f['name']} é {tipo}, o dicionário diz {f['type']}")
        if f.get("required") and tabela[f["name"]].null_count:
            problemas.append(f"{recurso}.parquet: {f['name']} é obrigatória e tem {tabela[f['name']].null_count} vazios")
        enum = f.get("constraints", {}).get("enum")
        if enum is not None:
            fora = sorted({str(v) for v in tabela[f["name"]].to_pylist() if v is not None and v not in enum})
            if fora:
                problemas.append(f"{recurso}.parquet: {f['name']} com valores fora de {enum}: {fora[:5]}")
    return tabela


def _conferir_sqlite(dist, campos_por_tabela, problemas):
    arq = dist / "dublagem-brasil.sqlite"
    if not arq.exists():
        problemas.append("dublagem-brasil.sqlite: arquivo falta")
        return {}
    db = sqlite3.connect(arq)
    contagens = {}
    for recurso, campos in campos_por_tabela.items():
        info = [(r[1], r[2], r[3]) for r in db.execute(f"PRAGMA table_info({recurso})")]
        esperado = [(f["name"], esquema.TIPO_SQL[f["type"]], int(bool(f.get("required")))) for f in campos]
        if info != esperado:
            problemas.append(f"dublagem-brasil.sqlite: tabela {recurso} diverge do dicionário: {info} != {esperado}")
        contagens[recurso] = db.execute(f"SELECT COUNT(*) FROM {recurso}").fetchone()[0]
    db.close()
    return contagens


def _invariantes(creditos, pessoas, problemas):
    chaves = [tuple(c[k] for k in parser.CHAVE_DUPLICATA) for c in creditos.select(parser.CHAVE_DUPLICATA).to_pylist()]
    repetidas = len(chaves) - len(set(chaves))
    if repetidas:
        problemas.append(f"creditos.parquet: {repetidas} duplicatas pela regra de T4e")
    invertidos = sum(1 for a, b in zip(creditos["ano_ini"].to_pylist(), creditos["ano_fim"].to_pylist())
                     if a is not None and b is not None and a > b)
    if invertidos:
        problemas.append(f"creditos.parquet: {invertidos} créditos com ano_ini maior que ano_fim")
    nomes = set(pessoas["nome"].to_pylist())
    sem_pagina = sorted({d for d in creditos["dublador"].to_pylist() if d not in nomes})
    if sem_pagina:
        problemas.append(f"creditos.parquet: {len(sem_pagina)} dubladores sem linha em dubladores, ex.: {sem_pagina[:3]}")


def _reproduzir(dist, bruto, problemas):
    with tempfile.TemporaryDirectory() as tmp:
        construir.construir(dist.name, bruto=bruto, dist=pathlib.Path(tmp))
        for recurso in PARQUETS:
            a, b = _sha256(dist / f"{recurso}.parquet"), _sha256(pathlib.Path(tmp) / dist.name / f"{recurso}.parquet")
            if a != b:
                problemas.append(f"{recurso}.parquet: nova construção dá outro shasum ({a[:12]} != {b[:12]})")


def validar(dist, bruto=None, caminho_esquema=esquema.ARQUIVO):
    """Lista de problemas (vazia se a edição está certa). Com `bruto`, reconstrói e compara o shasum."""
    dist = pathlib.Path(dist)
    campos = esquema.carregar(caminho_esquema)
    problemas = []
    tabelas = {r: _conferir_parquet(dist, r, campos[r], problemas) for r in PARQUETS}
    contagens = _conferir_sqlite(dist, campos, problemas)
    for recurso, tabela in tabelas.items():
        if tabela is not None and recurso in contagens and tabela.num_rows != contagens[recurso]:
            problemas.append(f"contagem de {recurso} difere: parquet {tabela.num_rows}, sqlite {contagens[recurso]}")
    if all(t is not None for t in tabelas.values()):
        _invariantes(tabelas["creditos"], tabelas["dubladores"], problemas)
    if not (dist / "linhas-nao-lidas.csv").exists():
        problemas.append("linhas-nao-lidas.csv: arquivo falta")
    if bruto is not None and (pathlib.Path(bruto) / "dubladores.jsonl").exists():
        _reproduzir(dist, bruto, problemas)
    return problemas


def main():
    edicao = sys.argv[1]
    dist = construir.DIST / edicao
    problemas = validar(dist, bruto=BRUTO)
    for p in problemas:
        print("ERRO:", p)
    if problemas:
        sys.exit(1)
    print(f"dist/{edicao}: ok (colunas e tipos, invariantes, contagens Parquet = SQLite, shasum reproduzido)")


if __name__ == "__main__":
    main()
