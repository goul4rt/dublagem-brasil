"""Comparação com a base de referência. Nomes fictícios."""
from dublagem_brasil import comparar as c


def ref(dublador, obra, personagem="P", ano=2000):
    return (dublador, obra, personagem, ano)


def cred(dublador, obra, personagem="P", ano=2000):
    return {"dublador": dublador, "obra": obra, "personagem": personagem, "ano_ini": ano}


def test_chave_e_percentual_reencontrado():
    r = c.comparar([ref("Ana", "A"), ref("Ana", "B")], [cred("Ana", "A"), cred("Ana", "B")], {"Ana"})
    assert r["referencia"] == 2 and r["reencontrados"] == 2 and r["percentual"] == 100.0
    assert r["grupos"] == {}


def test_pagina_removida():
    r = c.comparar([ref("Ana", "A"), ref("Bia", "B")], [cred("Ana", "A")], {"Ana"})
    g = r["grupos"]["ausente"]["página removida"]
    assert g["total"] == 1 and g["exemplos"] == [ref("Bia", "B")]


def test_pagina_nova():
    r = c.comparar([ref("Ana", "A")], [cred("Ana", "A"), cred("Caio", "C")], {"Ana", "Caio"})
    g = r["grupos"]["a_mais"]["página nova"]
    assert g["total"] == 1 and g["exemplos"] == [ref("Caio", "C")]


def test_pagina_renomeada_casa_pelas_obras():
    antigos = [ref("Duda Velho", f"Obra {i}") for i in range(4)]
    novos = [cred("Duda Novo", f"Obra {i}") for i in range(4)] + [cred("Duda Novo", "Obra extra")]
    r = c.comparar(antigos, novos, {"Duda Novo"})
    assert r["grupos"]["ausente"]["página renomeada"]["total"] == 4
    assert "página removida" not in r["grupos"]["ausente"]
    assert r["grupos"]["a_mais"]["página renomeada"]["total"] == 5
    assert r["reencontrados"] == 0


def test_pagina_editada():
    r = c.comparar([ref("Ana", "A"), ref("Ana", "B")], [cred("Ana", "A"), cred("Ana", "C")], {"Ana"})
    assert r["grupos"]["ausente"]["página editada"]["exemplos"] == [ref("Ana", "B")]
    assert r["grupos"]["a_mais"]["página editada"]["exemplos"] == [ref("Ana", "C")]


def test_no_maximo_tres_exemplos_e_total_correto():
    antigos = [ref("Ana", f"O{i}") for i in range(10)]
    r = c.comparar(antigos, [], {"Ana"})
    g = r["grupos"]["ausente"]["página editada"]
    assert g["total"] == 10 and len(g["exemplos"]) == 3


def test_relatorio_markdown_traz_totais_percentual_e_grupos():
    r = c.comparar([ref("Ana", "A"), ref("Bia", "B")], [cred("Ana", "A")], {"Ana"})
    md = c.markdown(r, total_novo=1)
    assert "50,00%" in md and "página removida" in md and "Bia" in md


# --- um grupo por ajuste do parser ---
def test_rotulo_de_versao_na_referencia_e_reconciliado_pelo_ajuste_b():
    r = c.comparar([ref("Ana", "A", "2ª Dublagem")], [cred("Ana", "A", None)], {"Ana"})
    assert r["reencontrados"] == 1 and r["grupos"] == {}
    g = r["ajustados"][c.AJUSTE_B]
    assert g["total"] == 1 and g["exemplos"] == [ref("Ana", "A", "2ª Dublagem")]


def test_grafia_de_vozes_adicionais_na_referencia_e_reconciliada_pelo_ajuste_d():
    r = c.comparar([ref("Ana", "A", "vozes adicionais"), ref("Ana", "B", "Vozes Adicionais")],
                   [cred("Ana", "A", "Vozes adicionais"), cred("Ana", "B", "Vozes adicionais")], {"Ana"})
    assert r["reencontrados"] == 2 and r["ajustados"][c.AJUSTE_D]["total"] == 2


def test_grafia_ja_canonica_nao_conta_como_ajustada():
    r = c.comparar([ref("Ana", "A", "Vozes adicionais")], [cred("Ana", "A", "Vozes adicionais")], {"Ana"})
    assert r["ajustados"] == {}


def test_ajuste_nao_esconde_pagina_removida():
    r = c.comparar([ref("Bia", "A", "Redublagem")], [], set())
    assert list(r["grupos"]["ausente"]) == ["página removida"]


def test_markdown_traz_ajustes_duplicatas_e_ator_original():
    r = c.comparar([ref("Ana", "A", "Redublagem")], [cred("Ana", "A", None)], {"Ana"})
    md = c.markdown(r, total_novo=1, duplicatas=7, ator_ref=10, ator_novo=12)
    assert "4b" in md and "duplicatas" in md.lower() and "ator original" in md.lower() and "(vazio)" not in md
