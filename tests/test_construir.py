"""Construção da edição a partir de um bruto fictício."""
import csv
import json
import sqlite3

import pyarrow.parquet as pq
import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import esquema


@pytest.fixture
def dist(bruto, tmp_path):
    destino = tmp_path / "dist"
    c.construir("2026-12", bruto=bruto, dist=destino)
    return destino / "2026-12"


def test_grava_os_arquivos_da_edicao_e_o_resumo(dist):
    nomes = sorted(p.name for p in dist.iterdir())
    assert nomes == ["creditos.parquet", "dubladores.parquet", "dublagem-brasil.sqlite", "edicao.json",
                     "linhas-nao-lidas.csv"]


def test_colunas_do_parquet_seguem_o_dicionario(dist):
    for recurso, campos in esquema.carregar().items():
        tabela = pq.read_table(dist / f"{recurso}.parquet")
        assert tabela.column_names == [f["name"] for f in campos]
        assert [str(t) for t in tabela.schema.types] == [esquema.TIPO_ARROW[f["type"]] for f in campos]


def test_contagens_dos_creditos_e_dos_dubladores(dist):
    creditos = pq.read_table(dist / "creditos.parquet").to_pylist()
    assert len(creditos) == 5  # um duplicado removido: 6 linhas lidas, 5 créditos
    assert {c["dublador"] for c in creditos} == {"Ana Fictícia", "Bia Inventada", "Caio Sem Infobox"}
    assert pq.read_table(dist / "dubladores.parquet").num_rows == 3


def test_credito_traz_linha_original_e_generico(dist):
    creditos = pq.read_table(dist / "creditos.parquet").to_pylist()
    vozes = next(c for c in creditos if c["personagem"] == "Vozes adicionais")
    assert vozes["generico"] == 1 and vozes["ano_fim"] is None
    assert vozes["linha_original"].startswith("*[[Série Dois]]")
    assert all("origem" not in c for c in creditos)


def test_sqlite_tem_as_duas_tabelas_e_os_tres_indices(dist):
    db = sqlite3.connect(dist / "dublagem-brasil.sqlite")
    assert db.execute("SELECT COUNT(*) FROM creditos").fetchone()[0] == 5
    assert db.execute("SELECT COUNT(*) FROM dubladores").fetchone()[0] == 3
    colunas_indexadas = set()
    for _, nome, *_ in db.execute("PRAGMA index_list(creditos)").fetchall():
        colunas_indexadas |= {r[2] for r in db.execute(f"PRAGMA index_info({nome})")}
    assert {"dublador", "obra", "ator_original"} <= colunas_indexadas


def test_sqlite_declara_tipos_e_obrigatoriedade_do_dicionario(dist):
    db = sqlite3.connect(dist / "dublagem-brasil.sqlite")
    for recurso, campos in esquema.carregar().items():
        info = {r[1]: (r[2], r[3]) for r in db.execute(f"PRAGMA table_info({recurso})")}
        for f in campos:
            assert info[f["name"]] == (esquema.TIPO_SQL[f["type"]], int(bool(f.get("required"))))


def test_linhas_nao_lidas_vao_para_csv_com_cabecalho(dist):
    with (dist / "linhas-nao-lidas.csv").open(newline="") as f:
        linhas = list(csv.reader(f))
    assert linhas[0] == ["dublador", "linha"]
    assert linhas[1:] == [["Ana Fictícia", "*Linha sem formato que o parser não lê"]]


def test_resumo_da_edicao(dist):
    r = json.loads((dist / "edicao.json").read_text())
    assert r["edicao"] == "2026-12" and r["data_extracao"] == "2026-12-03"
    assert r["creditos"] == 5 and r["dubladores"] == 3
    assert r["duplicatas_removidas"] == 1 and r["linhas_nao_lidas"] == 1
    assert r["status_nao_reconhecidos"] == {}


def test_status_fora_da_tabela_entra_no_resumo(bruto, tmp_path):
    with (bruto / "dubladores.jsonl").open("a") as f:
        texto = "{{Infobox de dublador\n|status=Ativo como audiodescritor\n}}\n==Trabalhos==\n*[[X]] (2000) - Y\n"
        f.write(json.dumps({"titulo": "Duda Inventada", "pageid": 9, "revid": 109, "timestamp": "t", "texto": texto}) + "\n")
    c.construir("2026-12", bruto=bruto, dist=tmp_path / "d")
    r = json.loads((tmp_path / "d/2026-12/edicao.json").read_text())
    assert r["status_nao_reconhecidos"] == {"Ativo como audiodescritor": 1}


def test_duas_construcoes_dao_parquet_identico(bruto, tmp_path):
    for nome in ("a", "b"):
        c.construir("2026-12", bruto=bruto, dist=tmp_path / nome)
    for arq in ("creditos.parquet", "dubladores.parquet"):
        assert (tmp_path / "a/2026-12" / arq).read_bytes() == (tmp_path / "b/2026-12" / arq).read_bytes()


def test_reconstruir_substitui_o_sqlite_antigo(bruto, tmp_path):
    for _ in range(2):
        c.construir("2026-12", bruto=bruto, dist=tmp_path / "d")
    db = sqlite3.connect(tmp_path / "d/2026-12/dublagem-brasil.sqlite")
    assert db.execute("SELECT COUNT(*) FROM creditos").fetchone()[0] == 5
