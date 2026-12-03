"""Tabela `dubladores`. Páginas e nomes fictícios."""
import pytest

from dublagem_brasil import dubladores as d

COLUNAS = ["nome", "nome_completo", "polo", "polo_exterior", "polos", "situacao", "pagina_url", "revisao_id"]


def pagina(titulo="Dublador Fictício", infobox="", revid=42, texto=None):
    corpo = texto if texto is not None else "{{Infobox de dublador\n" + infobox + "\n}}\n'''Dublador''' é um dublador."
    return {"titulo": titulo, "pageid": 1, "revid": revid, "timestamp": "2026-12-01T00:00:00Z", "texto": corpo}


# --- infobox ---
def test_infobox_em_varias_linhas():
    ib = d.infobox(pagina(infobox="|nome=Fulano\n|status=Ativo\n|imdb=nm1")["texto"])
    assert ib["nome"] == "Fulano" and ib["status"] == "Ativo" and ib["imdb"] == "nm1"


def test_infobox_numa_linha_so_nao_vaza_o_campo_vizinho():
    t = "{{Infobox de dublador|lugar_onde_exerce_dublagem=São Paulo, SP {{Bandeira|SP}}|status=Inativa|imdb=nm1}}Texto"
    ib = d.infobox(t)
    assert ib["lugar_onde_exerce_dublagem"] == "São Paulo, SP {{Bandeira|SP}}" and ib["status"] == "Inativa"


def test_infobox_ignora_barra_dentro_de_link_e_modelo():
    ib = d.infobox("{{Infobox de dublador\n|familia=[[A|B]] (irmã)<br>{{x|y}}\n|status=Ativo\n}}")
    assert ib["familia"] == "[[A|B]] (irmã)<br>{{x|y}}" and ib["status"] == "Ativo"


def test_sem_infobox_devolve_vazio():
    assert d.infobox("Só texto, sem modelo.") == {}


# --- situação: um teste por valor da tabela ---
@pytest.mark.parametrize("texto,esperado", sorted(d.SITUACAO.items()))
def test_tabela_de_situacao_um_teste_por_valor(texto, esperado):
    assert d.situacao(texto) == esperado


@pytest.mark.parametrize("texto", ["Ativo em dublagem", "ATIVA EM DUBLAGEM", " Ativa  em Dublagem ", "Ativa em dublagem}}"])
def test_situacao_ignora_caixa_espacos_e_restos_de_modelo(texto):
    assert d.situacao(texto) == "ativo"


@pytest.mark.parametrize("texto", ["", "???", "Em coma", "Ativo como audiodescritor"])
def test_texto_nao_reconhecido_vira_desconhecido(texto):
    assert d.situacao(texto) == "desconhecido"


def test_tabela_so_tem_os_quatro_valores():
    assert set(d.SITUACAO.values()) == {"ativo", "inativo", "falecido", "desconhecido"}


# --- lugares e polo ---
def test_lugares_na_ordem_da_wiki_sem_modelos_e_notas():
    bruto = ("Rio de Janeiro, RJ {{Bandeira|RJ}}<br>{{traço}}São Paulo, SP {{Bandeira|SP}}"
             "<br><small>(ocasionalmente)</small><br>{{traço}}Campinas, SP {{Bandeira|Campinas}}")
    assert d.lugares(bruto) == ["Rio de Janeiro, RJ", "São Paulo, SP", "Campinas, SP"]


def test_polo_e_a_uf_do_primeiro_lugar():
    assert d.polo(["Porto Alegre, RS", "São Paulo, SP"]) == "RS"


@pytest.mark.parametrize("lugares", [[], ["Lugar Fictício"], ["Canadá"], ["Miami, FL"], ["Buenos Aires, AR"], ["Los Angeles"]])
def test_polo_so_vale_para_uf_brasileira(lugares):
    assert d.polo(lugares) is None


@pytest.mark.parametrize("lugar,sigla", [("Miami, FL", "FL"), ("Buenos Aires, AR", "AR"), ("Tóquio, JP", "JP"),
                                         ("Buenos Aires, ARG", "AR"), ("Miami, Flórida", "FL"),
                                         ("Lisboa, Portugal", "PT"), ("Los Angeles", "CA"), ("Lisboa", "PT")])
def test_polo_exterior_e_a_sigla_de_duas_letras(lugar, sigla):
    assert d.polo_exterior([lugar]) == sigla


@pytest.mark.parametrize("lugares", [[], ["Lugar Fictício"], ["Canadá"], ["Curitiba, PR"], ["Belém, PA"], ["São Paulo"]])
def test_polo_exterior_vazio_sem_sigla_ou_quando_o_lugar_e_brasileiro(lugares):
    assert d.polo_exterior(lugares) is None


def test_so_o_primeiro_lugar_conta_nos_dois_polos():
    assert d.polo(["Miami, FL", "São Paulo, SP"]) is None and d.polo_exterior(["Miami, FL", "São Paulo, SP"]) == "FL"
    assert d.polo(["São Paulo, SP", "Miami, FL"]) == "SP" and d.polo_exterior(["São Paulo, SP", "Miami, FL"]) is None


def test_polo_e_polo_exterior_nunca_vem_juntos():
    for lugares in (["Belém, PA"], ["Miami, FL"], ["Lisboa"], ["Curitiba, PR"], []):
        assert d.polo(lugares) is None or d.polo_exterior(lugares) is None


def test_polo_aceita_virgula_sem_espaco_e_minuscula():
    assert d.polo(["Rio de Janeiro,RJ"]) == "RJ"


def test_polo_de_cidade_sem_uf_pela_lista_de_capitais():
    assert d.polo(["São Paulo"]) == "SP" and d.polo(["Rio de Janeiro"]) == "RJ"


# --- linha da tabela ---
def test_linha_completa():
    p = pagina("Dublador Fictício (dublador)", "|nome_completo=Fulano de Tal [[Silva]]\n"
               "|lugar_onde_exerce_dublagem=Curitiba, PR {{Bandeira|PR}}<br>São Paulo, SP\n|status=Ativa em dublagem\n"
               "|nascimento=1 de janeiro de 1970\n|família=[[Alguém]] (pai)", revid=777)
    assert d.linha(p) == {"nome": "Dublador Fictício (dublador)", "nome_completo": "Fulano de Tal Silva",
                          "polo": "PR", "polo_exterior": None, "polos": "Curitiba, PR; São Paulo, SP", "situacao": "ativo",
                          "pagina_url": "https://dublagem.fandom.com/wiki/Dublador_Fict%C3%ADcio_(dublador)",
                          "revisao_id": 777}


def test_pagina_sem_infobox_ainda_gera_linha():
    r = d.linha(pagina(texto="Só texto"))
    assert r["situacao"] == "desconhecido" and r["polo"] is None and r["polo_exterior"] is None and r["polos"] is None and r["nome_completo"] is None


def test_linha_so_tem_as_colunas_da_adr_0002():
    r = d.linha(pagina(infobox="|nascimento=1 de janeiro de 1970\n|família=x\n|imdb=nm1\n|imagem=a.jpg\n|status=Ativo"))
    assert list(r) == COLUNAS


def test_tabela_tem_uma_linha_por_pagina_e_so_as_colunas_da_lista():
    paginas = {f"D{i}": pagina(f"D{i}") for i in range(5)}
    tabela = d.tabela(paginas)
    assert len(tabela) == 5 and all(list(l) == COLUNAS for l in tabela) and d.COLUNAS == COLUNAS


def test_url_codifica_caracteres_especiais():
    assert d.linha(pagina("Zé & Cia"))["pagina_url"] == "https://dublagem.fandom.com/wiki/Z%C3%A9_%26_Cia"


# --- casos vistos nos dados reais ---
def test_lugares_separados_por_quebra_de_linha():
    assert d.lugares("Rio de Janeiro, RJ {{Bandeira|RJ}}\n{{traço}}São Paulo, SP {{Bandeira|SP}}") == ["Rio de Janeiro, RJ", "São Paulo, SP"]


@pytest.mark.parametrize("bruto,esperado", [
    ("São Paulo, SP (ocasionalmente)", ["São Paulo, SP"]),
    ("Rio de Janeiro, RJ(1938-1951)", ["Rio de Janeiro, RJ"]),
    ("São Paulo, SP<br>(ocasionalmente)", ["São Paulo, SP"]),
    ("São Paulo, SP 20px|", ["São Paulo, SP"]),
    ("(Até 2020)", []),
])
def test_notas_soltas_nao_viram_lugar(bruto, esperado):
    assert d.lugares(bruto) == esperado


def test_estado_por_extenso_vale_como_uf():
    assert d.polo(["Campinas, São Paulo"]) == "SP" and d.polo(["Belo Horizonte, Minas Gerais"]) == "MG"


@pytest.mark.parametrize("texto,esperado", [
    ("Ativa (?)", "ativo"), ("Inativo (?)", "inativo"), ("Falecida (?)", "falecido"),
    ("Aposentado", "inativo"), ("Aposentada", "inativo"), ("Atualmente inativa", "inativo"),
    ("Presumidamente inativo", "inativo"), ("Presumidamente inativa", "inativo"),
])
def test_status_com_duvida_e_aposentadoria(texto, esperado):
    assert d.situacao(texto) == esperado


def test_lugares_separados_por_hr_e_br_maiusculo():
    assert d.lugares("São Paulo, SP {{Bandeira|SP}}<hr>Buenos Aires, AR<Br> Curitiba, PR") == [
        "São Paulo, SP", "Buenos Aires, AR", "Curitiba, PR"]


@pytest.mark.parametrize("texto,reconhecido", [("Ativa em dublagem", True), ("Ativa (?)", True), ("", False),
                                               ("Em coma", False), ("Desconhecido", True)])
def test_status_reconhecido_separa_tabela_de_texto_solto(texto, reconhecido):
    assert d.status_reconhecido(texto) is reconhecido


def test_linha_de_dublador_no_exterior():
    r = d.linha(pagina(infobox="|lugar_onde_exerce_dublagem=Miami, FL {{Bandeira|FL}}<br>São Paulo, SP\n|status=Ativo"))
    assert r["polo"] is None and r["polo_exterior"] == "FL" and r["polos"] == "Miami, FL; São Paulo, SP"
