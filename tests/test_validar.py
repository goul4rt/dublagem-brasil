"""Validação da edição: cada invariante tem um arquivo adulterado que ela pega."""
import shutil
import sqlite3

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import validar as v


@pytest.fixture
def dist(bruto, tmp_path):
    c.construir("2026-12", bruto=bruto, dist=tmp_path / "dist")
    return tmp_path / "dist/2026-12"


def problemas(dist, bruto=None, **kw):
    return v.validar(dist, bruto=bruto, **kw)


def regravar(dist, recurso, alterar):
    """Lê o Parquet, aplica `alterar(lista de dicts)` e grava de volta com o mesmo esquema."""
    arq = dist / f"{recurso}.parquet"
    tabela = pq.read_table(arq)
    linhas = tabela.to_pylist()
    alterar(linhas)
    frouxo = pa.schema([pa.field(f.name, f.type) for f in tabela.schema])  # aceita nulos, para adulterar
    pq.write_table(pa.Table.from_pylist(linhas, schema=frouxo), arq)


def test_edicao_correta_passa(dist, bruto):
    assert problemas(dist, bruto=bruto) == []


def test_coluna_faltando_no_parquet(dist):
    arq = dist / "creditos.parquet"
    pq.write_table(pq.read_table(arq).drop_columns(["nota"]), arq)
    assert any("creditos.parquet" in p and "nota" in p for p in problemas(dist))


def test_tipo_errado_no_parquet(dist):
    arq = dist / "dubladores.parquet"
    t = pq.read_table(arq)
    t = t.set_column(t.column_names.index("revisao_id"), "revisao_id", t["revisao_id"].cast(pa.string()))
    pq.write_table(t, arq)
    assert any("revisao_id" in p and "tipo" in p for p in problemas(dist))


def test_coluna_a_mais_no_sqlite(dist):
    db = sqlite3.connect(dist / "dublagem-brasil.sqlite")
    db.execute("ALTER TABLE dubladores ADD COLUMN extra TEXT")
    db.commit()
    assert any("sqlite" in p and "extra" in p for p in problemas(dist))


def test_situacao_fora_dos_quatro_valores(dist):
    def estragar(linhas):
        linhas[0]["situacao"] = "aposentado"
    regravar(dist, "dubladores", estragar)
    assert any("situacao" in p for p in problemas(dist))


def test_ano_ini_maior_que_ano_fim(dist):
    def estragar(linhas):
        for l in linhas:
            if l["obra"] == "Filme Um":
                l["ano_ini"], l["ano_fim"] = 2010, 2001
                return
    regravar(dist, "creditos", estragar)
    assert any("ano_ini" in p and "ano_fim" in p for p in problemas(dist))


def test_duplicata_pela_regra_de_t4e(dist):
    regravar(dist, "creditos", lambda linhas: linhas.append(dict(linhas[0])))
    assert any("duplicat" in p for p in problemas(dist))


def test_contagem_diferente_entre_parquet_e_sqlite(dist):
    db = sqlite3.connect(dist / "dublagem-brasil.sqlite")
    db.execute("DELETE FROM creditos WHERE rowid = 1")
    db.commit()
    assert any("contagem" in p and "creditos" in p for p in problemas(dist))


def test_campo_obrigatorio_vazio(dist):
    def estragar(linhas):
        linhas[0]["linha_original"] = None
    regravar(dist, "creditos", estragar)
    assert any("linha_original" in p and "obrigat" in p for p in problemas(dist))


def test_dublador_de_credito_sem_pagina(dist):
    def estragar(linhas):
        linhas[0]["dublador"] = "Fulano Que Não Existe"
    regravar(dist, "creditos", estragar)
    assert any("Fulano Que Não Existe" in p for p in problemas(dist))


def test_arquivo_ausente(dist):
    (dist / "creditos.parquet").unlink()
    assert any("creditos.parquet" in p and "falta" in p for p in problemas(dist))


def test_construcao_nao_reprodutivel_e_acusada(dist, bruto, monkeypatch):
    original = c.construir

    def alterada(edicao, bruto=None, dist=None):
        r = original(edicao, bruto=bruto, dist=dist)
        arq = dist / edicao / "dubladores.parquet"
        t = pq.read_table(arq)
        pq.write_table(t, arq, compression="gzip")
        return r
    monkeypatch.setattr(c, "construir", alterada)
    assert any("shasum" in p or "sha256" in p for p in problemas(dist, bruto=bruto))


def test_sem_bruto_pula_a_reproducao_sem_falhar(dist, tmp_path):
    assert problemas(dist, bruto=tmp_path / "nao-existe") == []
