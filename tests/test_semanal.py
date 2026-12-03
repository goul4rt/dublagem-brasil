"""Rotina semanal: nome da edição candidata, decisão de abrir issue e orquestração com tudo falso."""
import datetime
import json
import shutil

import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import mudancas
from dublagem_brasil import semanal as s


def test_proxima_edicao_e_o_mes_atual_se_ainda_nao_publicado():
    assert s.proxima_edicao(["2026-11"], datetime.date(2026, 12, 3)) == "2026-12"


def test_proxima_edicao_vira_o_mes_seguinte_se_o_atual_ja_saiu():
    assert s.proxima_edicao(["2026-12"], datetime.date(2026, 12, 3)) == "2027-01"
    assert s.proxima_edicao(["2026-12", "2027-01"], datetime.date(2026, 12, 20)) == "2027-02"


def test_ultima_publicada_ignora_tags_que_nao_sao_edicao():
    assert s.ultima_publicada(["v1", "2026-12", "2026-09", "teste"]) == "2026-12"
    assert s.ultima_publicada(["v1"]) is None


def diff(creditos_novos=0, creditos_removidos=0, dubladores_novos=(), dubladores_removidos=()):
    return {"creditos_novos": creditos_novos, "creditos_removidos": creditos_removidos,
            "dubladores_novos": list(dubladores_novos), "dubladores_removidos": list(dubladores_removidos),
            "situacao_mudou": 0}


def test_pouca_mudanca_nao_gera_candidata():
    assert not s.relevante(diff(creditos_novos=10, dubladores_novos=["A"]))


def test_muita_mudanca_de_creditos_gera_candidata():
    assert s.relevante(diff(creditos_novos=s.LIMITE_CREDITOS))
    assert s.relevante(diff(creditos_novos=s.LIMITE_CREDITOS // 2, creditos_removidos=s.LIMITE_CREDITOS // 2))


def test_varios_dubladores_novos_geram_candidata():
    assert s.relevante(diff(dubladores_novos=[f"D{i}" for i in range(s.LIMITE_DUBLADORES)]))


def test_corpo_da_issue_traz_edicao_anterior_e_instrucoes():
    n = diff(creditos_novos=800, dubladores_novos=["Duda Nova"])
    n.update(antes={"creditos": 5, "dubladores": 3}, depois={"creditos": 805, "dubladores": 4},
             dubladores_com_mudanca=1, variacoes=[("Duda Nova", 800)])
    md = s.corpo_da_issue("2027-01", "2026-12", n)
    assert "2027-01" in md and "2026-12" in md and "Duda Nova" in md and "publica" in md.lower()


def test_rodar_com_clientes_falsos(bruto, tmp_path):
    """Primeira edição publicada = o próprio bruto; a candidata = bruto com uma página nova e muitos créditos."""
    anterior = tmp_path / "anterior"
    c.construir("2026-12", bruto=bruto, dist=anterior)
    novo = tmp_path / "bruto2"
    novo.mkdir()
    shutil.copy(bruto / "meta.json", novo / "meta.json")
    linhas = (bruto / "dubladores.jsonl").read_text().splitlines()
    extra = "{{Infobox de dublador\n|status=Ativa\n}}\n==Trabalhos==\n" + "".join(
        f"*[[Obra {i}]] (2020) - Papel {i}\n" for i in range(s.LIMITE_CREDITOS))
    linhas.append(json.dumps({"titulo": "Duda Nova", "pageid": 99, "revid": 99, "timestamp": "t", "texto": extra}))
    (novo / "dubladores.jsonl").write_text("\n".join(linhas) + "\n")

    r = s.rodar(raiz=tmp_path, hoje=datetime.date(2026, 12, 10), tags=lambda: ["2026-12"],
                baixar_anterior=lambda tag, destino: shutil.copytree(anterior / tag, destino),
                baixar_wiki=lambda: novo, saida=tmp_path / "dist")
    assert r["edicao"] == "2027-01" and r["anterior"] == "2026-12" and r["relevante"] is True
    assert (tmp_path / "dist/2027-01/creditos.parquet").exists() and "Duda Nova" in r["corpo"]


def test_rodar_sem_edicao_publicada_nao_compara(bruto, tmp_path):
    r = s.rodar(raiz=tmp_path, hoje=datetime.date(2026, 12, 10), tags=lambda: [],
                baixar_anterior=lambda tag, destino: pytest.fail("não deveria baixar"),
                baixar_wiki=lambda: bruto, saida=tmp_path / "dist")
    assert r["anterior"] is None and r["relevante"] is True and r["edicao"] == "2026-12"
