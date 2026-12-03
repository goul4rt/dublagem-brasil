"""Cópia de preservação: ensaio por padrão; chaves do Internet Archive só no .env."""
import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import preservar as p


@pytest.fixture
def raiz(bruto, tmp_path):
    r = tmp_path / "repo"
    (r / "hf").mkdir(parents=True)
    (r / "hf/README.md").write_text("# ficha\n")
    (r / "ATTRIBUTION.md").write_text("# atribuição\n")
    c.construir("2026-12", bruto=bruto, dist=r / "dist")
    return r


class Falsos:
    def __init__(self, wayback_ok=True):
        self.uploads, self.salvos, self.wayback_ok = [], [], wayback_ok

    def upload(self, identificador, arquivos, metadados, access, secret):
        self.uploads.append((identificador, sorted(arquivos), metadados, access, secret))

    def salvar(self, url):
        self.salvos.append(url)
        return self.wayback_ok


def rodar(raiz, f, confirmar, chaves):
    return p.preservar(raiz, "2026-12", confirmar=confirmar, chaves=chaves, ia_upload=f.upload, wayback=f.salvar,
                       dormir=lambda s: None)


def test_plano_lista_dados_ficha_e_atribuicao(raiz):
    plano = p.plano_ia(raiz, "2026-12")
    assert plano["identificador"] == "dublagem-brasil-2026-12"
    assert sorted(plano["arquivos"]) == ["ATTRIBUTION.md", "README.md", "creditos.parquet", "dubladores.parquet",
                                         "dublagem-brasil.sqlite", "linhas-nao-lidas.csv"]
    m = plano["metadados"]
    assert m["mediatype"] == "data" and "by-sa/3.0" in m["licenseurl"] and m["language"] == "por"
    assert "Dublapédia" in m["description"] and m["date"] == "2026-12-03"


def test_plano_recusa_edicao_inexistente(tmp_path):
    with pytest.raises(p.ErroPreservar, match="2026-12"):
        p.plano_ia(tmp_path, "2026-12")


def test_ensaio_nao_envia_nem_salva_nada(raiz):
    f = Falsos()
    texto = rodar(raiz, f, confirmar=False, chaves=("a", "b"))
    assert f.uploads == [] and f.salvos == [] and "ensaio" in texto.lower()


def test_envia_arquivos_e_salva_as_paginas(raiz):
    f = Falsos()
    texto = rodar(raiz, f, confirmar=True, chaves=("acesso", "segredo"))
    assert len(f.uploads) == 1 and f.uploads[0][0] == "dublagem-brasil-2026-12"
    assert f.uploads[0][3:] == ("acesso", "segredo")
    assert any("huggingface.co/datasets/snowlew/dublagem-brasil" in u for u in f.salvos)
    assert any("releases/tag/2026-12" in u for u in f.salvos) and "archive.org/details/dublagem-brasil-2026-12" in texto


def test_sem_chaves_pula_o_upload_mas_salva_as_paginas(raiz):
    f = Falsos()
    texto = rodar(raiz, f, confirmar=True, chaves=("", ""))
    assert f.uploads == [] and f.salvos and "IA_ACCESS_KEY" in texto


def test_falha_do_wayback_e_relatada_sem_derrubar(raiz):
    f = Falsos(wayback_ok=False)
    texto = rodar(raiz, f, confirmar=True, chaves=("a", "b"))
    assert "não salvou" in texto and len(f.uploads) == 1
