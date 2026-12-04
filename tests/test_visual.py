"""Monograma, gráfico de créditos por ano e barra de vozes."""
from dublagem_brasil import visual


def test_iniciais_ignoram_particulas_e_pontuacao():
    assert visual.iniciais("Márcio Simões") == "MS"
    assert visual.iniciais("Márcio de Freitas Simões") == "MS"
    assert visual.iniciais("Samuel L. Jackson") == "SJ"
    assert visual.iniciais("Madonna") == "M"
    assert visual.iniciais("de da") == "DD"  # só partículas: usa as palavras que tem
    assert visual.iniciais("???") == "?"


def test_matiz_e_estavel_e_vem_da_lista():
    assert visual.matiz("marcio-simoes") == visual.matiz("marcio-simoes")
    assert {visual.matiz(s) for s in "abcdefgh"} <= set(visual.MATIZES)


def test_avatar_escapa_e_marca_obra():
    html = visual.avatar("<b>X</b> Y", "x-y", "g", "obra")
    assert "<b>" not in html and "av-obra" in html and "av-g" in html


def test_grafico_marca_ano_isolado_e_conta_anos_impossiveis():
    anos = [2001] * 4 + [2002, 2003, 2010, 1950] + [8996, None]
    html = visual.grafico_anos(anos, 2027)
    assert 'class="fora"' in html  # 1950 está a 51 anos do resto e tem 1 crédito
    assert "<title>1950: 1 crédito</title>" in html
    assert "2 créditos sem ano ou com ano fora de 1900 a 2027" in html
    assert "Pico em 2001: 4 créditos." in html
    assert "<title>8996" not in html


def test_grafico_vazio_quando_nao_ha_o_que_mostrar():
    assert visual.grafico_anos([2001] * 10, 2027) == ""            # um ano só
    assert visual.grafico_anos([2001, 2002, 2003], 2027) == ""     # poucos créditos
    assert visual.grafico_anos([None, 8996, 2001, 2002], 2027) == ""


def test_pilha_soma_o_resto_em_outras_vozes():
    vozes = [(f"V{i}", n) for i, n in enumerate([50, 20, 10, 5, 4, 3, 2])]
    html = visual.pilha_vozes(vozes, 94, lambda n: n)
    assert html.count('class="seg ') == 6  # cinco maiores + "Outras vozes"
    assert "Outras vozes" in html and "seg-o" in html
    assert "V0 53%" in html  # no aria-label
