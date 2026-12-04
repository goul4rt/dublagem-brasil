"""Gerador do site estático, com uma edição fictícia mínima."""
import re

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from dublagem_brasil import paginas
from dublagem_brasil.paginas import ErroPaginas, gerar, norm, pct, slug


def credito(dublador, obra, ator=None, personagem="Herói", ano=2001, fim=2001, generico=0, secao="Filmes", nota=None, estudio=None):
    return {"dublador": dublador, "obra": obra, "obra_pagina": obra, "ano_ini": ano, "ano_fim": fim,
            "personagem": personagem, "ator_original": ator, "generico": generico, "nota": nota,
            "estudio": estudio, "secao": secao}


@pytest.fixture
def edicao(tmp_path):
    pasta = tmp_path / "dados"
    pasta.mkdir()
    creditos = (
        [credito("Ana Fictícia", f"Filme {i}", "Grey DeLisle", ano=2000 + i, fim=2000 + i) for i in range(4)]
        + [credito("Bia Inventada", "Filme 9", "Grey Delisle"),  # outra grafia, mesmo slug
           credito("Bia Inventada", "Série <Teste>", "Ator <script>alert(1)</script>", ano=2010, fim=None),
           credito("Ana Fictícia", "Ranma ½", "Ator Raro", generico=1, personagem="Vozes adicionais", secao=None),
           credito("Ana Fictícia", "Filme 1", None, ano=8996, fim=8996)]
    )
    dubladores = [
        {"nome": "Ana Fictícia", "nome_completo": "Ana Fictícia de Souza", "polo": "SP", "polo_exterior": None,
         "polos": "São Paulo, SP", "situacao": "ativo", "pagina_url": "https://dublagem.fandom.com/wiki/Ana_Fict%C3%ADcia", "revisao_id": 1},
        {"nome": "Bia Inventada", "nome_completo": None, "polo": None, "polo_exterior": "FL",
         "polos": "Miami, FL", "situacao": "falecido", "pagina_url": "https://exemplo.com/fora-da-wiki", "revisao_id": 2},
        {"nome": "Caio Sem Créditos", "nome_completo": None, "polo": "RJ", "polo_exterior": None,
         "polos": "Rio de Janeiro, RJ", "situacao": "ativo", "pagina_url": "https://dublagem.fandom.com/wiki/Caio", "revisao_id": 3},
    ]
    pq.write_table(pa.Table.from_pylist(creditos), pasta / "creditos.parquet")
    pq.write_table(pa.Table.from_pylist(dubladores), pasta / "dubladores.parquet")
    return pasta


def rodar(edicao, tmp_path, **kw):
    saida = tmp_path / "site"
    opcoes = {"edicao": "2026-12", "url_base": "https://exemplo.pages.dev/", "min_ator": 5, "min_obra": 1,
              "data_extracao": "2026-12-03", "ano_max": 2027, "fotos_dir": tmp_path / "sem_fotos"} | kw
    return saida, gerar(edicao, saida, **opcoes)


def test_slug_e_norm():
    assert slug("Márcio Simões") == "marcio-simoes"
    assert slug("Homem-Aranha: Sem Volta") == "homem-aranha-sem-volta"
    assert slug("  Samuel L. Jackson ") == "samuel-l-jackson"
    assert slug("?") == ""
    assert slug(None) == ""
    assert slug("Ranma ½") == "ranma-½"
    assert norm("Homem-Aranha") == "homem aranha"


def test_pct_nunca_mostra_zero_para_valor_positivo():
    assert pct(7 / 1973) == "<1%"
    assert pct(0) == "0%"
    assert pct(87 / 144) == "60%"


def test_gera_paginas_com_corte_e_agrupamento(edicao, tmp_path):
    saida, r = rodar(edicao, tmp_path)
    assert r["paginas"] == {"dublador": 3, "ator": 1, "obra": 6}
    # As duas grafias de Grey DeLisle somam 5 créditos e viram uma página que lista as grafias.
    ator = (saida / "ator" / "grey-delisle" / "index.html").read_text()
    assert "Vozes brasileiras de Grey DeLisle" in ator
    assert "Grafias na wiki: Grey DeLisle (4) e Grey Delisle (1)" in ator
    assert "Ana Fictícia fez 4 dos 5 créditos (80%)" in ator
    # Ator com menos créditos que o corte não ganha arquivo, e o link para ele leva nofollow.
    assert not (saida / "ator" / "ator-raro").exists()
    assert 'href="/ator/ator-raro/" rel="nofollow"' in (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    # Dublador sem créditos também tem página.
    assert "Nenhum crédito nesta edição." in (saida / "dublador" / "caio-sem-creditos" / "index.html").read_text()


def test_slug_fora_do_ascii_fica_com_o_explorador(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    assert not any("ranma" in p.name for p in (saida / "obra").iterdir())


def test_escapa_texto_dos_dados(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path, min_ator=1)
    html = (saida / "dublador" / "bia-inventada" / "index.html").read_text()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "Série &lt;Teste&gt;" in html


def test_link_da_wiki_so_para_a_wiki_de_origem(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    assert "Página na Dublapédia" in (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    bia = (saida / "dublador" / "bia-inventada" / "index.html").read_text()
    assert "exemplo.com" not in bia


def test_periodo_ignora_ano_impossivel_mas_a_tabela_mostra(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert ">2000–2003<" in ana
    assert ">8996<" in ana


def test_seo_sitemap_robots_e_cabecalhos(edicao, tmp_path):
    saida, r = rodar(edicao, tmp_path)
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert '<link rel="canonical" href="https://exemplo.pages.dev/dublador/ana-ficticia/">' in ana
    assert '"@type": "Person"' in ana and '"jobTitle": "Dublador"' in ana
    assert "<title>Ana Fictícia: 6 créditos de dublagem · Dublagem Brasil</title>" in ana
    busca = (saida / "busca" / "index.html").read_text()
    assert 'content="noindex"' in busca and "canonical" not in busca
    sitemap = (saida / "sitemap.xml").read_text()
    assert sitemap.count("<url>") == r["urls"] == 1 + 3 + 1 + 6 + 1  # início, dubladores, ator, obras, catálogo
    assert "/busca/" not in sitemap
    assert "Sitemap: https://exemplo.pages.dev/sitemap.xml" in (saida / "robots.txt").read_text()
    headers = (saida / "_headers").read_text()
    assert "Content-Security-Policy: default-src 'self'" in headers
    assert "/dados/*\n  Cache-Control: public, max-age=31536000, immutable" in headers
    assert (saida / "dados" / "2026-12" / "creditos.parquet").exists()
    assert not (saida / "404.html").exists()  # sem 404.html o Pages entrega a página única


def test_linhas_alem_do_limite_saem_ocultas(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert ana.count("<tr data-busca=") == 6 and not re.search(r"<tr[^>]* hidden>", ana)
    html = paginas.Html.tabela([("A", None, lambda c: c)], ["x", "y", "z"], "t", 2)
    assert html.count("<tr hidden>") == 1
    assert "Mostrando 2 de 3 créditos." in html


def test_teto_de_arquivos(edicao, tmp_path):
    with pytest.raises(ErroPaginas, match="Suba --min-ator ou --min-obra"):
        rodar(edicao, tmp_path, limite=10)


def test_indice_da_busca_so_tem_o_que_tem_pagina(edicao, tmp_path):
    import json
    saida, _ = rodar(edicao, tmp_path)
    ind = json.loads((saida / "dados" / "2026-12" / "indice.json").read_text())
    assert ind["e"] == "2026-12"
    assert [x[1] for x in ind["a"]] == ["grey-delisle"] and ind["a"][0][2] == 5
    assert ["Ana Fictícia", "ana-ficticia", 6] in ind["d"]
    assert ind["d"][0][0] == "Ana Fictícia"  # ordenado por créditos
    assert not any("ranma" in x[1] for x in ind["o"])
    home = (saida / "index.html").read_text()
    assert 'data-indice="/dados/2026-12/indice.json?v=' in home


def test_ator_tem_destaque_grafico_e_monogramas(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    ator = (saida / "ator" / "grey-delisle" / "index.html").read_text()
    assert "Voz principal no Brasil" in ator and "80% dos 5 créditos" in ator
    assert 'class="pilha"' in ator and 'class="av av-gg"' in ator
    assert 'class="grafico-svg"' in ator
    assert 'data-ord="num">Ano<' in ator


def test_cartoes_de_compartilhamento(edicao, tmp_path):
    pytest.importorskip("PIL")
    saida, _ = rodar(edicao, tmp_path)
    assert (saida / "og" / "padrao.png").stat().st_size > 1000
    assert (saida / "og" / "dublador-ana-ficticia.png").exists()
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert 'og:image" content="https://exemplo.pages.dev/og/dublador-ana-ficticia.png"' in ana
    assert 'twitter:card" content="summary_large_image"' in ana
    # Sem cartão próprio, a página usa o padrão.
    saida2, _ = rodar(edicao, tmp_path / "b", og_top=1)
    obra = (saida2 / "obra" / "filme-3" / "index.html").read_text()
    assert 'og:image" content="https://exemplo.pages.dev/og/padrao.png"' in obra


def test_sem_cartoes_volta_ao_card_simples(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path, og_top=0)
    assert not (saida / "og").exists()
    assert 'twitter:card" content="summary"' in (saida / "index.html").read_text()


def test_rodape_e_json_ld_citam_o_autor(edicao, tmp_path, monkeypatch):
    monkeypatch.setitem(paginas.AUTOR, "linkedin", None)
    saida, _ = rodar(edicao, tmp_path)
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert 'class="rodape-icones"' in ana
    assert 'href="https://ogoulart.dev" rel="author noopener"' in ana
    assert 'href="https://github.com/goul4rt" rel="me noopener"' in ana
    assert "LinkedIn" not in ana  # sem endereço configurado, nada de link quebrado
    home = (saida / "index.html").read_text()
    assert '"@type": "WebSite"' in home and '"creator": {"@type": "Person", "name": "goul4rt"' in home
    monkeypatch.setitem(paginas.AUTOR, "linkedin", "https://www.linkedin.com/in/exemplo")
    saida2, _ = rodar(edicao, tmp_path / "b")
    home2 = (saida2 / "index.html").read_text()
    assert 'href="https://www.linkedin.com/in/exemplo" rel="me noopener" aria-label="LinkedIn de goul4rt"' in home2
    assert '"https://www.linkedin.com/in/exemplo"' in home2  # também no sameAs


@pytest.fixture
def fotos_dir(tmp_path):
    import json
    from PIL import Image
    pasta = tmp_path / "fotos_data"
    (pasta / "fotos").mkdir(parents=True)
    Image.new("RGB", (128, 128), "blue").save(pasta / "fotos" / "ator-grey-delisle.jpg", "JPEG")
    Image.new("RGB", (128, 128), "green").save(pasta / "fotos" / "dublador-ana-ficticia.jpg", "JPEG")
    (pasta / "fotos.json").write_text(json.dumps({
        "ator:grey-delisle": {"nome": "Grey DeLisle", "wikidata": "Q1", "arquivo": "ator-grey-delisle.jpg", "autor": "Fulana <b>de Tal</b>",
                              "licenca": "CC BY-SA 4.0", "licenca_url": "https://creativecommons.org/licenses/by-sa/4.0",
                              "pagina": "https://commons.wikimedia.org/wiki/File:Grey.jpg"},
        "dublador:ana-ficticia": {"nome": "Ana Fictícia", "wikidata": "Q2", "arquivo": "dublador-ana-ficticia.jpg", "autor": "Beltrano",
                                  "licenca": "CC BY 2.0", "licenca_url": "javascript:alert(1)", "pagina": "https://exemplo.com/outro"},
        "dublador:sumiu": {"nome": "X", "wikidata": "Q3", "arquivo": "nao-existe.jpg", "autor": "Y", "licenca": "CC0", "pagina": ""},
        "_sem_foto": ["ator:fulano"],
    }))
    return pasta


def test_foto_embutida_com_credito(edicao, tmp_path, fotos_dir):
    saida, _ = rodar(edicao, tmp_path, fotos_dir=fotos_dir)
    ator = (saida / "ator" / "grey-delisle" / "index.html").read_text()
    assert 'class="av av-g foto" src="data:image/jpeg;base64,' in ator and 'alt="Foto de Grey DeLisle"' in ator
    assert "Fulana &lt;b&gt;de Tal&lt;/b&gt;" in ator  # o autor vem do Commons: sempre escapado
    assert 'href="https://creativecommons.org/licenses/by-sa/4.0"' in ator and "via Wikimedia Commons" in ator
    # A voz principal (Ana Fictícia) ganha a foto no destaque, com o crédito dela.
    assert 'class="av av-gg foto"' in ator and "Beltrano" in ator
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert 'av-g foto' in ana
    # Link de licença que não é da Creative Commons e página fora do Commons viram texto.
    assert "javascript:" not in ana and "exemplo.com/outro" not in ana and "CC BY 2.0" in ana


def test_sem_foto_fica_o_monograma(edicao, tmp_path, fotos_dir):
    saida, _ = rodar(edicao, tmp_path, fotos_dir=fotos_dir)
    bia = (saida / "dublador" / "bia-inventada" / "index.html").read_text()
    assert "foto" not in bia.split('<div id="app">')[1].split("</header>")[0] and 'class="av av-g"' in bia
    saida2, _ = rodar(edicao, tmp_path / "b", fotos_dir=tmp_path / "vazio")
    assert "data:image/jpeg" not in (saida2 / "ator" / "grey-delisle" / "index.html").read_text()


def test_foto_do_wiki_tem_prioridade_e_nao_afirma_licenca(edicao, tmp_path, fotos_dir):
    import json
    from PIL import Image
    Image.new("RGB", (128, 128), "red").save(fotos_dir / "fotos" / "wiki-dublador-ana-ficticia.jpg", "JPEG")
    (fotos_dir / "fotos-wiki.json").write_text(json.dumps({
        "dublador:ana-ficticia": {"nome": "Ana Fictícia", "fonte": "wiki", "arquivo": "wiki-dublador-ana-ficticia.jpg", "autor": "Dublapédia",
                                  "licenca": "", "licenca_url": "", "pagina": "https://dublapedia.com/wiki/Arquivo:Ana.jpg"}}))
    saida, _ = rodar(edicao, tmp_path, fotos_dir=fotos_dir)
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert "enviada pela comunidade" in ana and "Pedir retirada" in ana and "template=pedido-de-pessoa.yml" in ana
    assert "Beltrano" not in ana  # a do Commons perde para a do wiki
    assert "CC BY" not in ana.split("</header>")[0]
    # Link de wiki fora do domínio vira texto.
    (fotos_dir / "fotos-wiki.json").write_text(json.dumps({
        "dublador:ana-ficticia": {"nome": "Ana Fictícia", "fonte": "wiki", "arquivo": "wiki-dublador-ana-ficticia.jpg", "autor": "Dublapédia",
                                  "licenca": "", "licenca_url": "", "pagina": "https://exemplo.com/x"}}))
    saida2, _ = rodar(edicao, tmp_path / "b", fotos_dir=fotos_dir)
    assert "exemplo.com/x" not in (saida2 / "dublador" / "ana-ficticia" / "index.html").read_text()


@pytest.fixture
def imagens_dir(tmp_path):
    import json
    from PIL import Image
    pasta = tmp_path / "img"
    (pasta / "imagens").mkdir(parents=True)
    for nome in ("obra-filme-1.jpg", "personagem-heroi-pagina.jpg"):
        Image.new("RGB", (64, 90), "blue").save(pasta / "imagens" / nome, "JPEG")
    (pasta / "imagens.json").write_text(json.dumps({
        "obra:filme-1": {"nome": "Filme 1", "arquivo": "obra-filme-1.jpg", "pagina": "https://dublapedia.com/wiki/Arquivo:F.jpg"},
        "obra:filme-2": {"nome": "Filme 2", "arquivo": "obra-filme-2.jpg", "pagina": "x"},  # arquivo ausente: ignorado
        "personagem:heroi-pagina": {"nome": "Herói", "arquivo": "personagem-heroi-pagina.jpg", "pagina": "x"},
        "_personagens": {"filme-1\theroi": "heroi-pagina", "filme-2\theroi": "heroi-pagina"},
        "_sem_imagem": ["obra:filme-3"],
    }))
    return pasta


def test_imagens_de_obra_e_personagem_vem_do_dominio_de_imagens(edicao, tmp_path, imagens_dir):
    saida, _ = rodar(edicao, tmp_path, fotos_dir=imagens_dir)
    obra = (saida / "obra" / "filme-1" / "index.html").read_text()
    assert 'class="poster" src="https://img.ogoulart.dev/obra-filme-1.jpg"' in obra
    assert 'class="av av-p foto mini" src="https://img.ogoulart.dev/personagem-heroi-pagina.jpg"' in obra
    assert "enviadas pela comunidade" in obra and "template=pedido-de-imagem.yml" in obra
    # Sem arquivo da imagem, a obra fica com o monograma e sem crédito de imagem.
    filme2 = (saida / "obra" / "filme-2" / "index.html").read_text()
    assert 'class="poster"' not in filme2 and "obra-filme-2.jpg" not in filme2
    # O dublador também mostra a miniatura do personagem, e a CSP libera só o domínio de imagens.
    ana = (saida / "dublador" / "ana-ficticia" / "index.html").read_text()
    assert "personagem-heroi-pagina.jpg" in ana and "Imagens de obras e personagens" in ana
    assert "img-src 'self' data: https://img.ogoulart.dev;" in (saida / "_headers").read_text()


def test_sem_manifesto_de_imagens_nada_muda(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path, fotos_dir=tmp_path / "vazio")
    obra = (saida / "obra" / "filme-1" / "index.html").read_text()
    assert "img.ogoulart.dev/" not in obra and "Imagens de obras e personagens" not in obra


def test_inicio_mostra_capas_e_fotos_nas_listas(edicao, tmp_path, imagens_dir, fotos_dir):
    import shutil
    shutil.copytree(fotos_dir / "fotos", imagens_dir / "fotos")
    shutil.copy(fotos_dir / "fotos.json", imagens_dir / "fotos.json")
    saida, _ = rodar(edicao, tmp_path, fotos_dir=imagens_dir)
    home = (saida / "index.html").read_text()
    assert "Obras com mais créditos" in home and 'class="capas"' in home
    assert 'class="poster poster-capa" src="https://img.ogoulart.dev/obra-filme-1.jpg"' in home and 'loading="lazy"' in home
    assert "data:image/jpeg;base64," in home.split("Atores originais com mais créditos")[1]  # foto no lugar do monograma
    sem = (rodar(edicao, tmp_path / "b", fotos_dir=tmp_path / "vazio")[0] / "index.html").read_text()
    assert "Obras com mais créditos" not in sem


def test_rodape_tem_colunas_e_icones_sem_recurso_externo(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    home = (saida / "index.html").read_text()
    rodape = home.split('<footer class="rodape">')[1].split("</footer>")[0]
    assert "rodape-grade" in rodape and "Dados e código" in rodape and "Sobre os dados" in rodape
    assert rodape.count("<svg") >= 8 and rodape.count("<img") == 1 and 'src="/tmdb.svg"' in rodape and "http://" not in rodape
    assert "Feito por" in rodape and 'rel="author noopener"' in rodape


def test_capas_da_inicio_tem_ver_mais_sem_javascript(edicao, tmp_path):
    from dublagem_brasil.paginas import Dados, Html, _obras_em_destaque
    d = Dados.ler(edicao, 2027)
    imgs = {f"obra:{s}": {"arquivo": f"obra-{s}.jpg"} for s in d.por_obra}
    h = Html(d, {"obra": set(d.por_obra)}, imagens=imgs)
    html = _obras_em_destaque(d, h, quantas=2, extras=3)
    assert html.count('class="capas"') == 2 and '<details class="capas-mais">' in html and "Ver mais obras" in html
    assert html.count('class="capa"') == 5 and "<script" not in html
    # Sem obras além das à vista, não há botão.
    assert "capas-mais" not in _obras_em_destaque(d, h, quantas=50, extras=0)
    assert _obras_em_destaque(d, Html(d, {"obra": set()}, imagens=imgs)) == ""


ENRIQ = {"filme-1": {"fonte": "tmdb", "imdb": "tt0111161", "tipo": "filme", "ano": 1999, "titulo_original": "Movie <One>",
                     "generos": ["Ação", "Drama"], "paises": ["US", "JP"], "atualizado": "2026-12-04",
                     "tmdb": {"id": 550, "tipo": "movie", "sinopse": "Uma <b>sinopse</b> de teste.", "nota": 8.4, "votos": 12345}},
         "filme-2": {"fonte": "wikidata", "imdb": "nao-e-id", "tipo": "série", "ano": 2001, "titulo_original": None,
                     "generos": ["Comédia"], "paises": ["Brasil"], "atualizado": "2026-12-04"}}


@pytest.fixture
def enriq_dir(tmp_path):
    import json
    pasta = tmp_path / "enriq"
    pasta.mkdir()
    (pasta / "enriquecimento.json").write_text(json.dumps({"obras": ENRIQ, "_sem": {}}))
    return pasta


def test_obra_mostra_sobre_com_links_e_escapa(edicao, tmp_path, enriq_dir):
    saida, _ = rodar(edicao, tmp_path, fotos_dir=enriq_dir)
    obra = (saida / "obra" / "filme-1" / "index.html").read_text()
    assert "Sobre a obra" in obra and "Uma &lt;b&gt;sinopse&lt;/b&gt; de teste." in obra and "<b>sinopse</b>" not in obra
    assert 'href="https://www.imdb.com/title/tt0111161/"' in obra and 'href="https://www.themoviedb.org/movie/550"' in obra
    assert "8,4/10 (12.345 votos)" in obra and "Estados Unidos e Japão" in obra and "Movie &lt;One&gt;" in obra
    assert '"genre": ["Ação", "Drama"]' in obra and "https://www.imdb.com/title/tt0111161/" in obra.split("application/ld+json")[1]
    # ID de IMDb inválido não vira link; sem TMDB, a fonte é o Wikidata.
    f2 = (saida / "obra" / "filme-2" / "index.html").read_text()
    assert "imdb.com" not in f2 and "Wikidata (CC0)" in f2 and "Ver no TMDB" not in f2
    # Sem dados extras, a página não tem o bloco.
    f3 = (saida / "obra" / "filme-3" / "index.html").read_text()
    assert "Sobre a obra" not in f3


def test_catalogo_de_obras_tem_lista_filtros_graficos_e_paginas(edicao, tmp_path, enriq_dir, monkeypatch):
    monkeypatch.setattr(paginas, "POR_PAGINA_OBRAS", 4)
    saida, r = rodar(edicao, tmp_path, fotos_dir=enriq_dir)
    c1 = (saida / "obras" / "index.html").read_text()
    assert "Obras dubladas no Brasil" in c1 and 'id="filtros"' in c1 and 'id="f-genero"' in c1 and "Gêneros mais comuns" in c1
    assert c1.count('class="capa"') == 4 and 'rel="next" href="/obras/pagina/2/"' in c1
    assert '<script src="/obras.js?v=' in c1 and 'data-indice="/dados/2026-12/obras.json?v=' in c1
    assert "Obras por seção" in c1 and "Obras por ano em que a dublagem começou" in c1
    c2 = (saida / "obras" / "pagina" / "2" / "index.html").read_text()
    assert "página 2" in c2 and 'id="filtros"' not in c2 and 'rel="prev" href="/obras/"' in c2
    assert 'rel="canonical"' in c2 or 'rel="canonical" href="https://exemplo.pages.dev/obras/pagina/2/"' in c2
    import json
    indice = json.loads((saida / "dados" / "2026-12" / "obras.json").read_text())
    assert len(indice["o"]) == 6 and indice["i"].startswith("https://img.") and "Ação" in indice["g"]
    assert "/obras/pagina/2/" in (saida / "sitemap.xml").read_text()
    assert "/obras.js" in (saida / "_headers").read_text() and (saida / "obras.js").exists()
    assert 'href="/obras/">Obras</a>' in (saida / "index.html").read_text()


def test_rodape_cita_tmdb(edicao, tmp_path):
    saida, _ = rodar(edicao, tmp_path)
    home = (saida / "index.html").read_text()
    assert "Este produto usa a API do TMDB, mas não é endossado nem certificado por ele" in home
