"""Escolha da pessoa no Wikidata, licença do Commons e recorte da foto."""
import io

import pytest

from dublagem_brasil import fotos


def linha(item, label="Chris Evans", sl=10, occs=("Q33999",), cits=("Q30",), img="A.jpg"):
    return {"label": label, "item": item, "img": img, "sl": sl, "occs": set(occs), "cits": set(cits)}


def test_licenca_livre_aceita_so_o_que_permite_uso_comercial_e_derivados():
    for ok in ("CC BY-SA 4.0", "CC BY 2.0", "CC BY 3.0 BR", "CC0", "CC0 1.0", "Public domain", "PD-USGov"):
        assert fotos.licenca_livre(ok), ok
    for ruim in ("CC BY-NC 4.0", "CC BY-ND 2.0", "CC BY-NC-SA 3.0", "Fair use", "", None, "All rights reserved"):
        assert not fotos.licenca_livre(ruim), ruim


def test_limpar_autor_tira_html_e_limita():
    assert fotos.limpar_autor('<a href="x">Gage  Skidmore</a>') == "Gage Skidmore"
    assert fotos.limpar_autor("A &amp; B") == "A & B"
    assert fotos.limpar_autor(None) == ""
    assert len(fotos.limpar_autor("x" * 500)) == 90


def test_escolher_unico_candidato():
    assert fotos.escolher("ator", "Chris Evans", [linha("Q1")])["item"] == "Q1"
    assert fotos.escolher("ator", "Outro Nome", [linha("Q1")]) is None  # rótulo diferente


def test_escolher_exige_ocupacao_de_ator():
    assert fotos.escolher("ator", "Chris Evans", [linha("Q1", occs=("Q177220",))]) is None  # cantor


def test_escolher_dublador_exige_dublador_e_brasileiro():
    ok = linha("Q1", label="Fulano", occs=("Q2405480",), cits=("Q155",))
    assert fotos.escolher("dublador", "Fulano", [ok])
    assert fotos.escolher("dublador", "Fulano", [linha("Q2", label="Fulano", occs=("Q2405480",), cits=("Q30",))]) is None
    assert fotos.escolher("dublador", "Fulano", [linha("Q3", label="Fulano", occs=("Q33999",), cits=("Q155",))]) is None
    assert fotos.escolher("dublador", "Fulano", [linha("Q4", label="Fulano", occs=("Q2405480",), cits=())]) is None


def test_escolher_homonimos_so_com_vencedor_claro():
    famoso, obscuro = linha("Q1", sl=99), linha("Q2", sl=4)
    assert fotos.escolher("ator", "Chris Evans", [obscuro, famoso])["item"] == "Q1"
    assert fotos.escolher("ator", "Chris Evans", [linha("Q1", sl=30), linha("Q2", sl=20)]) is None  # parecidos: não arrisca
    assert fotos.escolher("ator", "Chris Evans", [linha("Q1", sl=15), linha("Q2", sl=1)]) is None  # vencedor pouco conhecido


def test_a_mesma_entidade_em_pt_e_en_nao_conta_como_homonimo():
    assert fotos.escolher("ator", "Chris Evans", [linha("Q1"), linha("Q1")])["item"] == "Q1"


def test_recortar_gera_jpeg_quadrado_do_tamanho_certo():
    from PIL import Image
    img = Image.new("RGB", (400, 600), "red")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    saida = Image.open(io.BytesIO(fotos.recortar(buf.getvalue())))
    assert saida.size == (fotos.LADO, fotos.LADO) and saida.format == "JPEG"
