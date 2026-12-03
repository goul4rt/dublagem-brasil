"""Os asserts de demo() do parser original, um teste para cada."""
from dublagem_brasil.parser import parsear

PAGINA = """==Trabalhos em Dublagem==
===[[Tom Hanks]]===
=====Filmes=====
*[[Forrest Gump: O Contador de Histórias]] (1994) - Forrest Gump <small>([[VTI]])</small>
*[[Toy Story 2]] (1999) - [[Woody]]
===Séries===
*[[Os Simpsons: O Filme]] (2007) - Otto Mann ([[Harry Shearer]]), Cletus Spuckler ([[Hank Azaria]])
*[[Bob Esponja Calça Quadrada|Bob Esponja]] (1999-Presente) - [[Bob Esponja (personagem)|Bob Esponja]]
*Aeroporto 77 (1977) - Philip Stevens (James Stewart)
*[[O Rei Leão]] (1994)
*X (2001) - Garoto (jovem)
==Curiosidades==
*[[Naruto]] (2002) - Isso não é trabalho
"""


def _pagina():
    return parsear("X", PAGINA)


def test_personagens_e_atores_da_pagina():
    l, _, _ = _pagina()
    assert [(x["personagem"], x["ator_original"]) for x in l] == [
        ("Forrest Gump", "Tom Hanks"), ("Woody", "Tom Hanks"),
        ("Otto Mann", "Harry Shearer"), ("Cletus Spuckler", "Hank Azaria"),
        ("Bob Esponja", None), ("Philip Stevens", "James Stewart"), ("Garoto (jovem)", None)]


def test_linha_so_com_obra_conta_a_parte():
    _, _, sem = _pagina()
    assert sem == 1


def test_barra_dentro_de_link_nao_divide():
    l3 = parsear("X", "==Trabalhos==\n*[[A]] (2001) - [[Wolverine|Logan / Wolverine]] / Outro")[0]
    assert [x["personagem"] for x in l3] == ["Logan / Wolverine", "Outro"]


def test_ator_em_texto_e_papel_generico_na_mesma_linha():
    l2 = parsear("X", "==Trabalhos==\n*[[A]] (2001) - Michio (Kōji Yusa); Vozes Adicionais")[0]
    assert [(x["personagem"], x["ator_original"], x["generico"]) for x in l2] == [
        ("Michio", "Kōji Yusa", 0), ("Vozes Adicionais", None, 1)]


def test_vozes_adicionais_sozinho_e_generico():
    assert parsear("X", "==Trabalhos==\n*[[A]] (2000) - Vozes Adicionais")[0][0]["generico"] == 1


def test_estudio_e_pagina_do_personagem():
    l, _, _ = _pagina()
    assert l[0]["estudio"] == "VTI" and l[1]["personagem_pagina"] == "Woody"


def test_anos_ate_presente_e_obra_pelo_alvo_do_link():
    l, _, _ = _pagina()
    assert l[4]["ano_ini"] == 1999 and l[4]["ano_fim"] is None and l[4]["obra"] == "Bob Esponja Calça Quadrada"


def test_secao_e_nenhuma_linha_ruim():
    l, r, _ = _pagina()
    assert l[2]["secao"] == "Séries" and r == []
