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
        ("Michio", "Kōji Yusa", 0), ("Vozes adicionais", None, 1)]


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


# --- T4a: ator original só descarta estúdio ou obra comprovados, nunca pessoa ---
from dublagem_brasil.parser import excluir_nao_atores


def _c(dublador="Ana", obra="Obra", ator=None, estudio=None):
    return dict(dublador=dublador, obra=obra, ator_original=ator, origem="linha" if ator else None, estudio=estudio)


def _atores(creditos):
    return [c["ator_original"] for c in excluir_nao_atores(creditos)]


def test_ator_que_tambem_e_dublador_continua_ator():
    assert _atores([_c(ator="Bia Fictícia"), _c(dublador="Bia Fictícia", obra="Outra")]) == ["Bia Fictícia", None]


def test_nome_que_aparece_uma_vez_como_obra_continua_ator():
    assert _atores([_c(ator="Caio Fictício"), _c(obra="Caio Fictício")]) == ["Caio Fictício", None]


def test_obra_recorrente_deixa_de_ser_ator():
    creditos = [_c(ator="Saga Fictícia")] + [_c(dublador=f"D{i}", obra="Saga Fictícia") for i in range(3)]
    assert _atores(creditos)[0] is None


def test_estudio_recorrente_deixa_de_ser_ator():
    creditos = [_c(ator="Estúdio Fictício")] + [_c(dublador=f"D{i}", estudio="Estúdio Fictício") for i in range(3)]
    assert _atores(creditos)[0] is None


def test_pessoa_citada_em_small_poucas_vezes_continua_ator():
    creditos = [_c(ator="Duda Fictícia")] + [_c(dublador=f"D{i}", estudio="Duda Fictícia") for i in range(2)]
    assert _atores(creditos)[0] == "Duda Fictícia"


def test_dublador_com_muito_estudio_continua_ator():
    creditos = [_c(ator="Edu Fictício")] + [_c(dublador="Edu Fictício", estudio="Edu Fictício") for _ in range(5)]
    assert _atores(creditos)[0] == "Edu Fictício"


# --- T4b: nota ---
def _um(linha):
    return parsear("X", "==Trabalhos==\n" + linha)[0]


def test_small_sem_estudio_vira_nota():
    [c] = _um("*[[A]] (2001) - Heitor <small>(ep. 79)</small>")
    assert c["nota"] == "ep. 79" and c["estudio"] is None


def test_small_com_estudio_nao_vira_nota():
    [c] = _um("*[[A]] (2001) - Heitor <small>([[VTI]])</small>")
    assert c["nota"] is None and c["estudio"] == "VTI"


def test_varios_small_juntam_as_notas():
    [c] = _um("*[[A]] (2001) - Heitor <small>(ep. 18)</small> <small>(ep. 19)</small>")
    assert c["nota"] == "ep. 18; ep. 19"


def test_sem_small_nota_vazia():
    assert _um("*[[A]] (2001) - Heitor")[0]["nota"] is None


def test_rotulo_de_versao_vai_para_nota_e_sai_do_personagem():
    for rotulo in ("1ª Dublagem", "2ª dublagem", "Redublagem", "Dublagem original"):
        [c] = _um(f"*[[A]] (2001) - {rotulo}")
        assert c["personagem"] is None and c["nota"] == rotulo and c["generico"] == 1


def test_rotulo_com_resto_vai_inteiro_para_nota():
    [c] = _um("*[[A]] (2001) - Redublagem Netflix")
    assert c["personagem"] is None and c["nota"] == "Redublagem Netflix"


def test_rotulo_soma_com_nota_do_small():
    [c] = _um("*[[A]] (2001) - 2ª Dublagem <small>(ep. 3)</small>")
    assert c["nota"] == "ep. 3; 2ª Dublagem"


def test_personagem_normal_nao_e_tocado_pelo_rotulo():
    [c] = _um("*[[A]] (2001) - Redutor")
    assert c["personagem"] == "Redutor" and c["nota"] is None


# --- T4c: página da obra ---
def test_obra_linkada_traz_a_pagina_do_alvo():
    [c] = _um("*[[Bob Esponja Calça Quadrada|Bob Esponja]] (1999) - Bob")
    assert c["obra_pagina"] == "Bob Esponja Calça Quadrada" and c["obra"] == "Bob Esponja Calça Quadrada"


def test_obra_em_texto_deixa_pagina_vazia():
    [c] = _um("*Aeroporto 77 (1977) - Philip")
    assert c["obra_pagina"] is None and c["obra"] == "Aeroporto 77"


def test_obra_com_ancora_e_underline_normaliza_o_alvo():
    [c] = _um("*[[Toy_Story_2#Elenco]] (1999) - Woody")
    assert c["obra_pagina"] == "Toy Story 2"


# --- T4d: papel genérico "Vozes adicionais" ---
import pytest


@pytest.mark.parametrize("grafia", [
    "Vozes Adicionais", "vozes adicionais", "Vozes adicionais", "vozes Adicionais",
    "Vozes Adicionias", "Vozes Adicionas", "Vozes Adicionai", "Voz adicional", "Vozes Adicionais.",
])
def test_grafias_de_vozes_adicionais_viram_um_rotulo(grafia):
    [c] = _um(f"*[[A]] (2001) - {grafia}")
    assert c["personagem"] == "Vozes adicionais" and c["generico"] == 1 and c["nota"] is None


@pytest.mark.parametrize("grafia,nota", [
    ("Vozes Adicionais {{Pequena|(Chulengo)}}", "Chulengo"),
    ("Vozes Adicionais {{Pequena2|(BKS)}}", "BKS"),
    ("Vozes Adicionais - Delart", "Delart"),
    ("Vozes Adicionais (Turquia)", "Turquia"),
    ("vozes adicionais [Redublagem]", "Redublagem"),
])
def test_sufixo_de_vozes_adicionais_vai_para_nota(grafia, nota):
    [c] = _um(f"*[[A]] (2001) - {grafia}")
    assert c["personagem"] == "Vozes adicionais" and c["nota"] == nota


@pytest.mark.parametrize("grafia", ["Vozes Adicionais ()", "Vozes Adicionais (?)"])
def test_sufixo_sem_texto_e_descartado(grafia):
    assert _um(f"*[[A]] (2001) - {grafia}")[0]["nota"] is None


def test_outros_genericos_ficam_como_estao():
    [c] = _um("*[[A]] (2001) - Coro")
    assert c["personagem"] == "Coro" and c["generico"] == 1


def test_vozes_adicionais_soma_com_nota_do_small():
    [c] = _um("*[[A]] (2001) - Vozes Adicionais <small>(ep. 3)</small>")
    assert c["nota"] == "ep. 3"


# --- T4e: duplicatas ---
from dublagem_brasil.parser import remover_duplicatas


def test_credito_identico_e_removido_e_contado():
    linha = "*[[A]] (2001) - Heitor (Ator Fictício)"
    creditos = parsear("X", "==Trabalhos==\n" + linha + "\n" + linha)[0]
    unicos, removidos = remover_duplicatas(creditos)
    assert len(unicos) == 1 and removidos == 1


def test_carrie_yukiji_e_carrie_megumi_han_continuam_dois_creditos():
    creditos = _um("*[[Anime Fictício]] (2001) - Carrie (Yukiji), Carrie (Megumi Han)")
    unicos, removidos = remover_duplicatas(creditos)
    assert len(creditos) == 2 and len(unicos) == 2 and removidos == 0


def test_ano_diferente_ou_dublador_diferente_nao_e_duplicata():
    a = dict(dublador="X", obra="O", personagem="P", ator_original=None, ano_ini=2000, ano_fim=2000)
    unicos, removidos = remover_duplicatas([a, {**a, "ano_ini": 2001}, {**a, "dublador": "Y"}, {**a, "ano_fim": None}])
    assert len(unicos) == 4 and removidos == 0


def test_ator_diferente_nao_e_duplicata():
    a = dict(dublador="X", obra="O", personagem="P", ator_original="A B", ano_ini=2000, ano_fim=2000)
    assert remover_duplicatas([a, {**a, "ator_original": "C D"}])[1] == 0


def test_mantem_o_primeiro_e_a_ordem():
    a = dict(dublador="X", obra="O", personagem="P", ator_original=None, ano_ini=2000, ano_fim=2000, nota="primeiro")
    unicos, _ = remover_duplicatas([a, {**a, "nota": "segundo"}, {**a, "personagem": "Q"}])
    assert unicos[0]["nota"] == "primeiro"
    assert [u["personagem"] for u in unicos] == ["P", "Q"]


# --- T6: intervalo de anos escrito de trás para frente na origem ---
def test_anos_invertidos_na_origem_sao_reordenados():
    [c] = _um("*[[A]] (2021-2014) - Heitor")
    assert (c["ano_ini"], c["ano_fim"]) == (2014, 2021)


def test_anos_em_ordem_e_ano_unico_nao_mudam():
    [a] = _um("*[[A]] (2014-2021) - Heitor")
    [b] = _um("*[[A]] (2014) - Heitor")
    assert (a["ano_ini"], a["ano_fim"]) == (2014, 2021) and (b["ano_ini"], b["ano_fim"]) == (2014, 2014)


def test_presente_continua_sem_ano_fim():
    [c] = _um("*[[A]] (2014-Presente) - Heitor")
    assert (c["ano_ini"], c["ano_fim"]) == (2014, None)
