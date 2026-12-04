"""Coletor de dados extras (Wikidata e TMDB), sem rede: as respostas são simuladas."""
import datetime

from dublagem_brasil import enriquecer
from dublagem_brasil.enriquecer import coletar, interpretar, tmdb_buscar

ALVO = {"titulo": "Os Simpsons", "nome": "Os Simpsons", "ano": 1989, "n": 500, "secao": "Séries"}


def resultado(**kw):
    base = {"media_type": "tv", "id": 456, "name": "Os Simpsons", "original_name": "The Simpsons", "first_air_date": "1989-12-17", "popularity": 300}
    return base | kw


def falso_get(resultados, detalhe=None):
    detalhe = detalhe or {"id": 456, "original_name": "The Simpsons", "overview": " Uma família. ", "vote_average": 8.03, "vote_count": 9000,
                          "genres": [{"name": "Animação"}], "origin_country": ["US"], "external_ids": {"imdb_id": "tt0096697"}}

    def _get(url, cabecalhos=None, tentativas=4):
        return {"results": resultados} if "/search/multi" in url else detalhe
    return _get


def test_tmdb_aceita_mesmo_titulo_e_ano_compativel(monkeypatch):
    monkeypatch.setattr(enriquecer, "_get", falso_get([resultado()]))
    e = tmdb_buscar(ALVO, "x")
    assert e["imdb"] == "tt0096697" and e["tipo"] == "série" and e["ano"] == 1989 and e["generos"] == ["Animação"]
    assert e["tmdb"]["sinopse"] == "Uma família." and e["tmdb"]["nota"] == 8.0 and e["paises"] == ["US"]


def test_tmdb_recusa_titulo_diferente_obra_posterior_e_lista(monkeypatch):
    monkeypatch.setattr(enriquecer, "_get", falso_get([resultado(name="Outra", original_name="Another")]))
    assert tmdb_buscar(ALVO, "x") is None
    monkeypatch.setattr(enriquecer, "_get", falso_get([resultado(first_air_date="2005-01-01")]))
    assert tmdb_buscar(ALVO, "x") is None  # posterior à dublagem
    assert tmdb_buscar({**ALVO, "titulo": "Lista de Filmes e Especiais de One Piece"}, "x") is None


def test_tmdb_recusa_ambiguidade_e_prefere_filme_do_ano_certo(monkeypatch):
    dois = [resultado(id=1, popularity=100), resultado(id=2, popularity=90)]
    monkeypatch.setattr(enriquecer, "_get", falso_get(dois))
    assert tmdb_buscar(ALVO, "x") is None
    filmes = [resultado(media_type="movie", id=1, title="Heroi", name=None, original_title="Hero", release_date="1990-01-01", first_air_date=None, popularity=10),
              resultado(media_type="movie", id=2, title="Heroi", name=None, original_title="Hero", release_date="2010-01-01", first_air_date=None, popularity=90)]
    monkeypatch.setattr(enriquecer, "_get", falso_get(filmes, {"id": 1, "original_title": "Hero", "vote_count": 0, "genres": [], "production_countries": [], "imdb_id": None}))
    e = tmdb_buscar({"titulo": "Heroi", "nome": "Heroi", "ano": 1991, "n": 20, "secao": "Filmes"}, "x")
    assert e["ano"] == 1990 and e["tmdb"]["id"] == 1  # a refilmagem de 2010 é posterior à dublagem


def test_wikidata_so_aceita_obra_audiovisual_e_nao_posterior():
    item = {"id": "Q1", "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q5398426"}}}}],
                                   "P577": [{"mainsnak": {"datavalue": {"value": {"time": "+1999-01-01T00:00:00Z"}}}}],
                                   "P345": [{"mainsnak": {"datavalue": {"value": "tt1234567"}}}]}}
    e = interpretar(item, 2001)
    assert e["tipo"] == "série" and e["ano"] == 1999 and e["imdb"] == "tt1234567"
    assert interpretar(item, 1990) is None  # a obra original sairia depois da dublagem
    manga = {"id": "Q2", "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q21198342"}}}}]}}
    assert interpretar(manga, 2001) is None


def test_coletar_e_incremental_e_guarda_quem_nao_casou(monkeypatch, tmp_path):
    monkeypatch.setattr(enriquecer, "PASTA", tmp_path)
    monkeypatch.setattr(enriquecer, "MANIFESTO", tmp_path / "enriquecimento.json")
    chamadas = []

    def buscar(alvo, chave):
        chamadas.append(alvo["titulo"])
        return {"fonte": "tmdb", "imdb": None, "tipo": "série", "ano": 1989, "generos": [], "paises": [], "tmdb": {"id": 1, "tipo": "tv"}} if alvo["titulo"] == "A" else None

    monkeypatch.setattr(enriquecer, "tmdb_buscar", buscar)
    monkeypatch.setattr(enriquecer, "wikidata_por_titulo", lambda titulos: {t: None for t in titulos})
    alvos = {"a": {"titulo": "A", "nome": "A", "ano": 2000, "n": 9, "secao": "Séries"}, "b": {"titulo": "B", "nome": "B", "ano": 2000, "n": 5, "secao": "Séries"},
             "g": {"titulo": "G", "nome": "G", "ano": 2000, "n": 3, "secao": "Games"}}
    hoje = datetime.date(2026, 12, 4)
    m = {}
    assert coletar(alvos, m, "chave", hoje=hoje) == 1
    assert set(m["obras"]) == {"a"} and set(m["_sem"]) == {"b", "g"} and "G" not in chamadas  # jogo não vai ao TMDB
    chamadas.clear()
    coletar(alvos, m, "chave", hoje=hoje + datetime.timedelta(days=10))
    assert chamadas == []  # tudo dentro da validade: nada é consultado de novo
    coletar(alvos, m, "chave", hoje=hoje + datetime.timedelta(days=91))
    assert sorted(chamadas) == ["A", "B"]  # venceu: consulta de novo
