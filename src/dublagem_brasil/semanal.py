"""Rotina semanal: baixa a wiki, constrói a edição candidata e compara com a última publicada.

    uv run --group publicar python -m dublagem_brasil.semanal

Roda no GitHub Actions toda semana (`.github/workflows/semanal.yml`) e também à mão. Nunca
publica: se a diferença for relevante, escreve o resumo em `dist/semanal.md` e avisa o
workflow (`relevante=true` em `$GITHUB_OUTPUT`), que abre ou atualiza uma issue para o
mantenedor decidir. A edição candidata é a do mês atual, ou a do mês seguinte se o mês atual
já tiver edição publicada (uma edição por mês, imutável).
"""
import datetime
import os
import pathlib
import re
import shutil
import sys
import tempfile

from . import construir, mudancas, validar
from . import baixar as baixar_modulo
from .baixar import RAIZ
from .formato import milhar

REPO_HF = "snowlew/dublagem-brasil"
LIMITE_CREDITOS = 500   # créditos novos + removidos para a diferença valer uma edição
LIMITE_DUBLADORES = 5   # dubladores novos + removidos
EDICAO = re.compile(r"^\d{4}-\d{2}$")


def ultima_publicada(tags):
    edicoes = sorted(t for t in tags if EDICAO.match(t))
    return edicoes[-1] if edicoes else None


def proxima_edicao(publicadas, hoje):
    """Mês atual (`2026-12`), ou o seguinte se esse já saiu."""
    ano, mes = hoje.year, hoje.month
    while f"{ano:04d}-{mes:02d}" in publicadas:
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return f"{ano:04d}-{mes:02d}"


def relevante(n):
    return (n["creditos_novos"] + n["creditos_removidos"] >= LIMITE_CREDITOS
            or len(n["dubladores_novos"]) + len(n["dubladores_removidos"]) >= LIMITE_DUBLADORES)


def corpo_da_issue(edicao, anterior, n):
    return "\n".join([
        f"# Edição candidata `{edicao}`", "",
        f"A rotina semanal leu a wiki de origem e achou diferença relevante em relação à edição publicada `{anterior}` "
        f"(limites: {LIMITE_CREDITOS} créditos ou {LIMITE_DUBLADORES} dubladores).", "",
        mudancas.entrada(edicao, anterior, n).split("\n", 2)[2], "",
        "## O que fazer", "",
        "Nada é publicado sozinho. Para publicar, na sua máquina:", "",
        "```", "make baixar FORCAR=1", f"make construir validar relatorio EDICAO={edicao}",
        f"make changelog EDICAO={edicao} ANTERIOR=<pasta da {anterior}>", "```", "",
        "Depois confira o relatório e diga \"publica\" (`PUBLICA=1 make publicar`). "
        "Esta issue é atualizada toda semana enquanto a edição não sair.", ""])


def rodar(raiz=RAIZ, hoje=None, tags=None, baixar_anterior=None, baixar_wiki=None, saida=None):
    """Orquestra a rotina. Os quatro clientes são injetáveis para teste; devolve o resumo."""
    hoje = hoje or datetime.date.today()
    saida = pathlib.Path(saida or construir.DIST)
    publicadas = tags()
    edicao, anterior = proxima_edicao(publicadas, hoje), ultima_publicada(publicadas)
    bruto = baixar_wiki()
    construir.construir(edicao, bruto=bruto, dist=saida)
    problemas = validar.validar(saida / edicao, bruto=bruto)
    if problemas:
        raise SystemExit("a edição candidata não valida:\n  " + "\n  ".join(problemas))
    if anterior is None:
        return {"edicao": edicao, "anterior": None, "relevante": True, "n": None,
                "corpo": f"# Edição candidata `{edicao}`\n\nAinda não há edição publicada para comparar.\n"}
    with tempfile.TemporaryDirectory() as tmp:
        pasta = pathlib.Path(tmp) / anterior
        baixar_anterior(anterior, pasta)
        n = mudancas.calcular(pasta, saida / edicao)
    return {"edicao": edicao, "anterior": anterior, "relevante": relevante(n), "n": n,
            "corpo": corpo_da_issue(edicao, anterior, n)}


def _tags_hf():
    from huggingface_hub import HfApi
    return [t.name for t in HfApi().list_repo_refs(REPO_HF, repo_type="dataset").tags]


def _baixar_anterior_hf(tag, destino):
    from huggingface_hub import snapshot_download
    pasta = snapshot_download(REPO_HF, repo_type="dataset", revision=tag,
                              allow_patterns=["creditos.parquet", "dubladores.parquet"])
    shutil.copytree(pasta, destino)


def _baixar_wiki():
    baixar_modulo.baixar(forcar=True)
    return baixar_modulo.BRUTO


def main():
    r = rodar(tags=_tags_hf, baixar_anterior=_baixar_anterior_hf, baixar_wiki=_baixar_wiki)
    corpo = pathlib.Path(construir.DIST) / "semanal.md"
    corpo.write_text(r["corpo"])
    print(f"edição candidata {r['edicao']}; anterior {r['anterior']}; relevante: {r['relevante']}")
    if r["n"]:
        n = r["n"]
        print(f"créditos +{milhar(n['creditos_novos'])} −{milhar(n['creditos_removidos'])}; "
              f"dubladores +{len(n['dubladores_novos'])} −{len(n['dubladores_removidos'])}")
    saida_gh = os.environ.get("GITHUB_OUTPUT")
    if saida_gh:
        with open(saida_gh, "a") as f:
            f.write(f"edicao={r['edicao']}\nanterior={r['anterior'] or ''}\nrelevante={str(r['relevante']).lower()}\n")


if __name__ == "__main__":
    main()
