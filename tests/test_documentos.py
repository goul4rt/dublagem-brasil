"""README, ficha e atribuição seguem o padrão de repositório e de ficha do projeto."""
import pathlib
import re

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[1]
README = (RAIZ / "README.md").read_text()
README_EN = (RAIZ / "README.en.md").read_text()
FICHA = (RAIZ / "hf/README.md").read_text()
ATRIBUICAO = (RAIZ / "ATTRIBUTION.md").read_text()
BLOCOS = ("numeros", "dicionario", "limitacoes")
FRASE = ("Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de editores, "
         "sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom.")


def secoes(texto):
    sem_codigo = re.sub(r"```.*?```", "", texto, flags=re.S)
    return re.findall(r"^## (.+)$", sem_codigo, flags=re.M)


def em_ordem(esperadas, achadas):
    posicoes = [next(i for i, a in enumerate(achadas) if a.startswith(e)) for e in esperadas]
    return posicoes == sorted(posicoes)


def sem_blocos(texto):
    texto = re.sub(r"```.*?```", "", texto, flags=re.S)
    return re.sub(r"<!-- (\w+):inicio -->.*?<!-- \1:fim -->", "", texto, flags=re.S)


def test_secoes_do_readme_na_ordem_do_padrao():
    assert em_ordem(["Números da edição", "Arquivos", "Dicionário de dados", "Como usar", "Limitações conhecidas",
                     "Como regenerar", "Edições e atualização automática", "Como citar", "Contribuindo", "Apoie o projeto",
                     "Licença e atribuição"], secoes(README))


def test_secoes_da_ficha_na_ordem_do_padrao():
    assert em_ordem(["Resumo", "Origem", "Usos", "Estrutura", "Criação", "Dados de pessoa", "Vieses e limitações",
                     "Licença e atribuição", "Como citar", "Contato"], secoes(FICHA))


def test_yaml_da_ficha_carrega_com_os_campos_do_padrao():
    meta = yaml.safe_load(FICHA.split("---")[1])
    assert meta["license"] == "cc-by-sa-3.0" and meta["language"] == ["pt"]
    for campo in ("pretty_name", "size_categories", "task_categories", "tags", "source_datasets", "configs"):
        assert campo in meta
    assert [c["config_name"] for c in meta["configs"]] == ["creditos", "dubladores"]
    assert meta["configs"][0]["default"] is True


def test_os_dois_textos_tem_os_blocos_gerados():
    for texto in (README, README_EN, FICHA):
        for nome in BLOCOS:
            assert f"<!-- {nome}:inicio -->" in texto and f"<!-- {nome}:fim -->" in texto


def test_texto_fora_dos_blocos_nao_cita_contagem():
    for texto in (README, README_EN, FICHA):
        fora = sem_blocos(texto)
        # o "%" de endereço codificado dos badges (%2B, %20) não é percentual
        assert not re.search(r"\b\d{1,3}(?:[.,]\d{3})+\b|\d+(?:,\d+)?%(?![0-9A-Fa-f]{2})", fora)


def test_atribuicao_traz_a_frase_do_padrao_e_as_duas_licencas():
    for texto in (ATRIBUICAO, README, FICHA):
        assert FRASE in texto
    assert "MIT" in ATRIBUICAO and "CC BY-SA 3.0" in ATRIBUICAO


def test_resumo_da_ficha_abre_em_ingles():
    resumo = FICHA.split("## Resumo")[1].split("##")[0]
    assert "open dataset" in resumo.split("\n\n")[1]


def test_secoes_do_readme_em_ingles_espelham_as_do_portugues():
    assert em_ordem(["Edition numbers", "Files", "Data dictionary", "How to use", "Known limitations",
                     "How to regenerate", "Editions and automatic updates", "How to cite", "Contributing",
                     "Support the project", "License and attribution"],
                    secoes(README_EN))
    assert len(secoes(README_EN)) == len(secoes(README))


def test_os_dois_readmes_se_apontam_e_o_en_traz_a_atribuicao_em_ingles():
    assert "(./README.en.md)" in README and "(./README.md)" in README_EN
    assert "not affiliated with the Dublapédia or Fandom" in README_EN


def test_arquivos_de_saude_e_citacao_existem():
    for caminho in ("CITATION.cff", "SECURITY.md", "CODE_OF_CONDUCT.md", "CHANGELOG.md", "CONTRIBUTING.md",
                    ".github/pull_request_template.md", ".github/workflows/ci.yml", ".github/workflows/semanal.yml", ".github/workflows/preservar.yml",
                    ".github/ISSUE_TEMPLATE/dado-errado.yml", ".github/ISSUE_TEMPLATE/erro-do-parser.yml",
                    ".github/ISSUE_TEMPLATE/pedido-de-pessoa.yml", ".github/ISSUE_TEMPLATE/pedido-de-imagem.yml", ".github/FUNDING.yml"):
        assert (RAIZ / caminho).exists(), caminho


def test_citation_cff_aponta_as_urls_e_a_licenca_do_dado():
    cff = yaml.safe_load((RAIZ / "CITATION.cff").read_text())
    assert cff["license"] == "CC-BY-SA-3.0" and cff["type"] == "dataset"
    assert "goul4rt/dublagem-brasil" in cff["repository-code"] and "snowlew/dublagem-brasil" in cff["url"]


def test_workflows_e_modelos_de_issue_sao_yaml_valido():
    for caminho in (RAIZ / ".github").rglob("*.yml"):
        assert isinstance(yaml.safe_load(caminho.read_text()), dict), caminho


def test_workflow_semanal_nunca_publica():
    texto = (RAIZ / ".github/workflows/semanal.yml").read_text()
    for proibido in ("make publicar", "PUBLICA=1", "HUGGING_FACE", "gh release", "git push", "contents: write"):
        assert proibido not in texto, proibido
    assert "contents: read" in texto


def test_changelog_tem_a_primeira_edicao_entre_os_marcadores():
    texto = (RAIZ / "CHANGELOG.md").read_text()
    assert "<!-- edicoes:inicio -->" in texto and "## 2026-12" in texto and "Primeira edição" in texto


def test_workflow_de_preservacao_usa_segredos_e_nao_publica():
    texto = (RAIZ / ".github/workflows/preservar.yml").read_text()
    assert "secrets.IA_ACCESS_KEY" in texto and "secrets.IA_SECRET_KEY" in texto and "ENVIA=1" in texto
    for proibido in ("make publicar", "PUBLICA=1", "HUGGING_FACE", "contents: write"):
        assert proibido not in texto, proibido
