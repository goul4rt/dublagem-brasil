"""Relatório de qualidade e blocos gerados. Bruto fictício."""
import csv

import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import esquema
from dublagem_brasil import relatorio as r


@pytest.fixture
def dist(bruto, tmp_path):
    c.construir("2026-12", bruto=bruto, dist=tmp_path / "dist")
    return tmp_path / "dist/2026-12"


def test_totais_e_pares(dist):
    n = r.calcular(dist)
    assert n["creditos"] == 5 and n["dubladores"] == 3 and n["edicao"] == "2026-12"
    assert n["obras"] == 4  # Filme Um, Série Dois, Série Três, Filme Quatro
    assert n["pares"][0] == ("Ator Fictício", "Ana Fictícia", 2)
    assert n["duplicatas_removidas"] == 1 and n["linhas_nao_lidas"] == 1


def test_preenchimento_por_coluna(dist):
    n = r.calcular(dist)
    cred = {c["coluna"]: c for c in n["colunas"]["creditos"]}
    assert cred["dublador"]["preenchidas"] == 5
    assert cred["ator_original"]["preenchidas"] == 3  # 2 do cabeçalho de seção + 1 inline
    assert [c["coluna"] for c in n["colunas"]["dubladores"]] == [f["name"] for f in esquema.carregar()["dubladores"]]


def test_genericos_contam_rotulos(dist):
    n = r.calcular(dist)
    assert n["genericos"] == 1 and n["rotulos_genericos"][0] == ("Vozes adicionais", 1)


def test_valores_nao_reconhecidos_e_polo(dist):
    n = r.calcular(dist)
    assert n["situacoes"] == {"ativo": 1, "falecido": 1, "desconhecido": 1}
    assert n["polo"]["brasil"] == 1 and n["polo"]["exterior"] == 1 and n["polo"]["sem_lugar"] == 1


def test_relatorio_markdown_tem_as_secoes_e_o_par(dist):
    md = r.relatorio_md(r.calcular(dist))
    for titulo in ("# Relatório de qualidade da edição 2026-12", "## Totais", "## Preenchimento por coluna",
                   "## Papéis genéricos", "## Duplicatas removidas", "## Linhas não lidas",
                   "## Valores não reconhecidos", "## Pares ator original → dublador"):
        assert titulo in md
    assert "Ator Fictício" in md and "Ana Fictícia" in md


def test_no_maximo_vinte_exemplos_de_linha_nao_lida(dist):
    with (dist / "linhas-nao-lidas.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dublador", "linha"])
        w.writerows([["D", f"*linha {i}"] for i in range(25)])
    n = r.calcular(dist)
    md = r.relatorio_md(n)
    assert n["linhas_nao_lidas"] == 25 and md.count("*linha ") == 20


def test_numero_em_portugues():
    assert r.milhar(265133) == "265.133" and r.pct(1, 3) == "33,33%" and r.pct(0, 0) == "0,00%"


def test_substituir_bloco_troca_so_o_miolo():
    texto = "antes\n<!-- numeros:inicio -->\nvelho\n<!-- numeros:fim -->\ndepois\n"
    novo = r.substituir_bloco(texto, "numeros", "novo")
    assert novo == "antes\n<!-- numeros:inicio -->\nnovo\n<!-- numeros:fim -->\ndepois\n"
    assert r.substituir_bloco(novo, "numeros", "novo") == novo


def test_substituir_bloco_sem_marcador_falha():
    with pytest.raises(ValueError, match="numeros"):
        r.substituir_bloco("sem marcador", "numeros", "x")


def test_bloco_dicionario_vem_do_yaml(dist):
    md = r.bloco_dicionario(r.calcular(dist), esquema.carregar())
    assert "### `creditos`" in md and "### `dubladores`" in md and "| `polo_exterior` | string |" in md


def test_bloco_numeros_traz_edicao_e_totais(dist):
    md = r.bloco_numeros(r.calcular(dist))
    assert "2026-12" in md and "03/12/2026" in md and "5" in md


def test_limitacoes_medidas(dist):
    n = r.calcular(dist)
    lim = n["limitacoes"]
    assert lim["estudios_como_ator"] == 0 and lim["personagem_com_link"] == 0 and lim["polo_exterior_bh"] == 0
    assert lim["cobertura_estudio"] == {"preenchidas": 1, "total": 5}


def test_bloco_limitacoes_cobre_cada_limitacao_da_ficha(dist):
    md = r.bloco_limitacoes(r.calcular(dist))
    for trecho in ("sem nenhum crédito", "`personagem_pagina`", "redublagem não modelada", "`estudio`",
                   "`situacao` desconhecida", "`polo_exterior` igual a `BH`"):
        assert trecho in md


def test_blocos_em_ingles_usam_rotulos_numeros_e_descricoes_em_ingles(dist):
    n = r.calcular(dist)
    campos = esquema.carregar()
    assert "| Column | Type | Required | Filled | Description |" in r.bloco_dicionario(n, campos, "en")
    assert "Title of the voice actor's page" in r.bloco_dicionario(n, campos, "en")
    assert "Credits" in r.bloco_numeros(n, "en") and "extracted on 2026-12-03" in r.bloco_numeros(n, "en")
    assert "Duplicate credits removed" in r.bloco_limitacoes(n, "en")
    assert r.milhar(265133, "en") == "265,133" and r.pct(1, 3, "en") == "33.33%"


def test_todo_campo_do_dicionario_tem_descricao_em_ingles():
    for tabela, campos in esquema.carregar().items():
        for f in campos:
            assert f.get("description_en"), f"{tabela}.{f['name']} sem description_en"
