"""Bruto fictício para os testes de construir, validar e relatorio."""
import json

import pytest

PAGINA_ANA = """{{Infobox de dublador
|nome_completo=Ana Fictícia de Souza
|lugar_onde_exerce_dublagem=São Paulo, SP
|status=Ativa
}}
==Trabalhos em Dublagem==
===[[Ator Fictício]]===
*[[Filme Um]] (2001) - Herói <small>([[Estúdio Fictício]])</small>
*[[Filme Um]] (2001) - Herói <small>([[Estúdio Fictício]])</small>
*[[Série Dois]] (1999-Presente) - Vozes Adicionais
*Série Três (2003-2005) - Vilã (Atriz Inventada)
*Linha sem formato que o parser não lê
"""

PAGINA_BIA = """{{Infobox de dublador
|lugar_onde_exerce_dublagem=Miami, FL
|status=Falecido
}}
==Trabalhos==
*[[Filme Um]] (2001) - Amigo
"""

PAGINA_SEM_INFOBOX = """==Trabalhos==
*[[Filme Quatro]] (2010) - Narrador
"""


@pytest.fixture
def bruto(tmp_path):
    """Pasta com `dubladores.jsonl` e `meta.json`, como `make baixar` deixa."""
    pasta = tmp_path / "bruto"
    pasta.mkdir()
    paginas = [("Ana Fictícia", PAGINA_ANA), ("Bia Inventada", PAGINA_BIA), ("Caio Sem Infobox", PAGINA_SEM_INFOBOX)]
    with (pasta / "dubladores.jsonl").open("w") as f:
        for i, (titulo, texto) in enumerate(paginas, 1):
            f.write(json.dumps({"titulo": titulo, "pageid": i, "revid": 100 + i,
                                "timestamp": "2026-12-01T00:00:00Z", "texto": texto}, ensure_ascii=False) + "\n")
    (pasta / "meta.json").write_text(json.dumps({"data_extracao": "2026-12-03", "total_paginas": 3}))
    return pasta
