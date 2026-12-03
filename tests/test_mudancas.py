"""Diferença entre duas edições e CHANGELOG. Bruto fictício."""
import json
import shutil

import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import mudancas as m

NOVA = ("Duda Nova", "{{Infobox de dublador\n|status=Ativa\n}}\n==Trabalhos==\n*[[Filme Cinco]] (2020) - Heroína\n")


def reescrever(bruto, destino, tirar=(), trocar=None, acrescentar=()):
    destino.mkdir()
    shutil.copy(bruto / "meta.json", destino / "meta.json")
    paginas = [json.loads(l) for l in (bruto / "dubladores.jsonl").read_text().splitlines()]
    paginas = [p for p in paginas if p["titulo"] not in tirar]
    for p in paginas:
        for de, para in (trocar or {}).get(p["titulo"], []):
            p["texto"] = p["texto"].replace(de, para)
    for i, (titulo, texto) in enumerate(acrescentar, 100):
        paginas.append({"titulo": titulo, "pageid": i, "revid": i, "timestamp": "t", "texto": texto})
    (destino / "dubladores.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in paginas))


@pytest.fixture
def duas(bruto, tmp_path):
    novo = tmp_path / "bruto2"
    reescrever(bruto, novo, tirar=("Caio Sem Infobox",), trocar={"Bia Inventada": [("Falecido", "Ativo")]},
               acrescentar=[NOVA])
    c.construir("2026-12", bruto=bruto, dist=tmp_path / "d")
    c.construir("2027-01", bruto=novo, dist=tmp_path / "d")
    return tmp_path / "d/2026-12", tmp_path / "d/2027-01"


def test_dubladores_e_creditos_novos_e_removidos(duas):
    n = m.calcular(*duas)
    assert n["dubladores_novos"] == ["Duda Nova"] and n["dubladores_removidos"] == ["Caio Sem Infobox"]
    assert n["creditos_novos"] == 1 and n["creditos_removidos"] == 1
    assert n["antes"] == {"creditos": 5, "dubladores": 3} and n["depois"] == {"creditos": 5, "dubladores": 3}


def test_mudanca_de_situacao_conta(duas):
    n = m.calcular(*duas)
    assert n["situacao_mudou"] == 1


def test_maiores_variacoes_por_dublador(duas):
    n = m.calcular(*duas)
    assert dict(n["variacoes"]) == {"Duda Nova": 1, "Caio Sem Infobox": -1}


def test_edicao_igual_nao_tem_mudanca(bruto, tmp_path):
    c.construir("a", bruto=bruto, dist=tmp_path)
    c.construir("b", bruto=bruto, dist=tmp_path)
    n = m.calcular(tmp_path / "a", tmp_path / "b")
    assert not m.houve_mudanca(n) and n["creditos_novos"] == 0 and n["dubladores_novos"] == []


def test_entrada_markdown_traz_numeros_e_titulo(duas):
    n = m.calcular(*duas)
    md = m.entrada("2027-01", "2026-12", n, codigo="Parser reordena anos invertidos.")
    assert md.startswith("## 2027-01") and "2026-12" in md and "Duda Nova" in md
    assert "Parser reordena anos invertidos." in md and "+1" in md


def test_primeira_edicao_nao_tem_anterior(bruto, tmp_path):
    from dublagem_brasil import relatorio
    c.construir("2026-12", bruto=bruto, dist=tmp_path)
    md = m.entrada_primeira("2026-12", relatorio.calcular(tmp_path / "2026-12"))
    assert md.startswith("## 2026-12") and "Primeira edição" in md


CHANGELOG = "# Changelog\n\n<!-- edicoes:inicio -->\n## 2026-12 (03/12/2026)\n\nvelha\n<!-- edicoes:fim -->\n"


def test_inserir_entrada_nova_vai_para_o_topo():
    novo = m.inserir(CHANGELOG, "2027-01", "## 2027-01 (x)\n\nnova\n")
    assert novo.index("2027-01") < novo.index("2026-12") and "velha" in novo


def test_inserir_de_novo_a_mesma_edicao_substitui():
    uma = m.inserir(CHANGELOG, "2026-12", "## 2026-12 (03/12/2026)\n\nrefeita\n")
    duas = m.inserir(uma, "2026-12", "## 2026-12 (03/12/2026)\n\nrefeita\n")
    assert uma == duas and "velha" not in uma and uma.count("## 2026-12") == 1


def test_inserir_sem_marcador_falha():
    with pytest.raises(ValueError, match="edicoes"):
        m.inserir("# Changelog\n", "2027-01", "x")
