"""Cliente da API da wiki de origem, com HTTP falso. Nomes fictícios."""
import json
import urllib.parse

import pytest

from dublagem_brasil import baixar as b


class HttpFalso:
    """Responde por função da query; guarda as chamadas e os cochilos."""

    def __init__(self, responder):
        self.responder = responder
        self.chamadas = []
        self.cochilos = []

    def pegar(self, url, cabecalhos):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.chamadas.append((q, cabecalhos))
        status, headers, corpo = self.responder(q, len(self.chamadas))
        return status, headers, json.dumps(corpo).encode()

    def dormir(self, s):
        self.cochilos.append(s)


def cliente(http):
    return b.Cliente(pegar=http.pegar, dormir=http.dormir, relogio=lambda: 0.0)


MEMBROS = [{"pageid": i, "title": f"Dublador Fictício {i}"} for i in range(1, 121)]


def wiki(q, n):
    """Wiki falsa: categoria com 120 membros em páginas de 50; revisões por pageid."""
    if q.get("list") == "categorymembers":
        ini = int(q.get("cmcontinue", "0"))
        lote = MEMBROS[ini:ini + 50]
        corpo = {"query": {"categorymembers": lote}}
        if ini + 50 < len(MEMBROS):
            corpo["continue"] = {"cmcontinue": str(ini + 50), "continue": "-||"}
        return 200, {}, corpo
    ids = [int(x) for x in q["pageids"].split("|")]
    paginas = [{"pageid": i, "title": f"Dublador Fictício {i}",
                "revisions": [{"revid": 1000 + i, "timestamp": "2026-12-01T00:00:00Z",
                               "slots": {"main": {"content": f"texto {i}"}}}]} for i in reversed(ids)]
    return 200, {}, {"query": {"pages": paginas}}


def test_paginacao_da_categoria():
    http = HttpFalso(wiki)
    membros = b.listar_categoria(cliente(http))
    assert [m["pageid"] for m in membros] == list(range(1, 121))
    assert len(http.chamadas) == 3
    assert http.chamadas[1][0]["cmcontinue"] == "50"


def test_parametros_de_etiqueta():
    http = HttpFalso(wiki)
    b.listar_categoria(cliente(http))
    q, cab = http.chamadas[0]
    assert q["maxlag"] == "5" and q["format"] == "json" and q["cmtitle"] == "Categoria:Dubladores"
    assert cab["User-Agent"].startswith("dublagem-brasil/")


def test_paginas_em_lotes_de_50_na_ordem_da_categoria():
    http = HttpFalso(wiki)
    c = cliente(http)
    paginas = list(b.baixar_paginas(c, MEMBROS))
    lotes = [q["pageids"].count("|") + 1 for q, _ in http.chamadas]
    assert lotes == [50, 50, 20]
    assert [p["pageid"] for p in paginas] == list(range(1, 121))
    assert paginas[0] == {"titulo": "Dublador Fictício 1", "pageid": 1, "revid": 1001,
                          "timestamp": "2026-12-01T00:00:00Z", "texto": "texto 1"}


def test_uma_requisicao_por_segundo():
    t = [0.0]
    http = HttpFalso(wiki)
    c = b.Cliente(pegar=http.pegar, dormir=lambda s: (http.cochilos.append(s), t.__setitem__(0, t[0] + s)),
                  relogio=lambda: t[0])
    b.listar_categoria(c)
    assert http.cochilos == [1.0, 1.0]


@pytest.mark.parametrize("falha", [
    (429, {"Retry-After": "7"}, {}),
    (503, {"Retry-After": "7"}, {}),
    (200, {"Retry-After": "7"}, {"error": {"code": "maxlag", "info": "lag"}}),
])
def test_repete_esperando_retry_after(falha):
    def resp(q, n):
        return falha if n <= 2 else wiki(q, n)
    http = HttpFalso(resp)
    membros = b.listar_categoria(cliente(http))
    assert len(membros) == 120
    assert http.cochilos.count(7.0) == 2


def test_desiste_depois_de_3_repeticoes():
    http = HttpFalso(lambda q, n: (503, {"Retry-After": "2"}, {}))
    with pytest.raises(b.ErroAPI):
        b.listar_categoria(cliente(http))
    assert len(http.chamadas) == 4


def test_403_nao_repete():
    http = HttpFalso(lambda q, n: (403, {}, {}))
    with pytest.raises(b.ErroAPI):
        b.listar_categoria(cliente(http))
    assert len(http.chamadas) == 1


def test_grava_jsonl_e_meta_e_usa_o_cache(tmp_path):
    http = HttpFalso(wiki)
    meta = b.baixar(tmp_path, cliente=cliente(http), hoje="2026-12-03")
    linhas = (tmp_path / "dubladores.jsonl").read_text().splitlines()
    assert len(linhas) == 120 and json.loads(linhas[0])["titulo"] == "Dublador Fictício 1"
    assert meta["total_paginas"] == 120 and meta["requisicoes"] == 6
    assert json.loads((tmp_path / "meta.json").read_text())["data_extracao"] == "2026-12-03"
    assert not list(tmp_path.glob("*.tmp"))

    http2 = HttpFalso(wiki)
    meta2 = b.baixar(tmp_path, cliente=cliente(http2), hoje="2026-12-04")
    assert http2.chamadas == []
    assert meta2["requisicoes_ultima_execucao"] == 0 and meta2["requisicoes"] == 6
    assert meta2["data_extracao"] == "2026-12-03"

    http3 = HttpFalso(wiki)
    b.baixar(tmp_path, cliente=cliente(http3), forcar=True, hoje="2026-12-05")
    assert len(http3.chamadas) == 6


def test_falha_no_meio_nao_deixa_cache_pela_metade(tmp_path):
    def resp(q, n):
        return (403, {}, {}) if "pageids" in q else wiki(q, n)
    with pytest.raises(b.ErroAPI):
        b.baixar(tmp_path, cliente=cliente(HttpFalso(resp)))
    assert not (tmp_path / "dubladores.jsonl").exists()
