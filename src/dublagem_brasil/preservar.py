"""Cópia de preservação da edição no Internet Archive. Sempre ensaio, a menos que `--envia`.

    uv run --group publicar python -m dublagem_brasil.preservar 2026-12           # ensaio
    uv run --group publicar python -m dublagem_brasil.preservar 2026-12 --envia   # envia

Duas coisas, independentes:
- **Item no archive.org** com os arquivos da edição, a ficha e a atribuição (identificador
  `dublagem-brasil-<edição>`). Precisa de `IA_ACCESS_KEY` e `IA_SECRET_KEY` no `.env`
  (chaves em https://archive.org/account/s3.php); sem elas o upload é pulado.
- **Wayback Machine** (Save Page Now, anônimo) das páginas públicas do GitHub e do Hugging Face.
"""
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

from . import validar
from .baixar import RAIZ, agente
from .publicar import REPO_GITHUB, REPO_HF, ler_env

ARQUIVOS = ("creditos.parquet", "dubladores.parquet", "dublagem-brasil.sqlite", "linhas-nao-lidas.csv")
LICENCA = "https://creativecommons.org/licenses/by-sa/3.0/"
ATRIBUICAO = ("Conteúdo extraído da Dublapédia (https://dublagem.fandom.com), escrita por sua comunidade de "
              "editores, sob CC BY-SA 3.0. Este dataset não é afiliado à Dublapédia nem ao Fandom.")


class ErroPreservar(Exception):
    pass


def plano_ia(raiz, edicao):
    raiz = pathlib.Path(raiz)
    dist = raiz / "dist" / edicao
    if not (dist / "edicao.json").exists():
        raise ErroPreservar(f"não há dist/{edicao}/; rode `make construir EDICAO={edicao}`")
    problemas = validar.validar(dist)
    if problemas:
        raise ErroPreservar("a edição não valida:\n  " + "\n  ".join(problemas))
    resumo = json.loads((dist / "edicao.json").read_text())
    arquivos = {a: dist / a for a in ARQUIVOS}
    for nome, origem in (("README.md", raiz / "hf" / "README.md"), ("ATTRIBUTION.md", raiz / "ATTRIBUTION.md")):
        if origem.exists():
            arquivos[nome] = origem
    return {
        "identificador": f"dublagem-brasil-{edicao}", "arquivos": arquivos,
        "metadados": {
            "title": f"Dublagem Brasil — edição {edicao}", "creator": "goul4rt", "mediatype": "data",
            "language": "por", "date": resumo["data_extracao"], "licenseurl": LICENCA,
            "subject": ["dublagem", "dubbing", "voice actors", "credits", "Brazilian Portuguese", "open data"],
            "description": ("Dataset aberto dos créditos da dublagem brasileira (dublador, personagem, obra e ano), "
                            "em Parquet e SQLite. " + ATRIBUICAO),
            "source": f"https://huggingface.co/datasets/{REPO_HF}"}}


def urls_para_salvar(edicao):
    return [f"https://github.com/{REPO_GITHUB}", f"https://github.com/{REPO_GITHUB}/releases/tag/{edicao}",
            f"https://huggingface.co/datasets/{REPO_HF}"]


def preservar(raiz, edicao, confirmar, chaves, ia_upload, wayback, dormir=time.sleep):
    plano = plano_ia(raiz, edicao)
    urls = urls_para_salvar(edicao)
    roteiro = [f"Internet Archive: item {plano['identificador']} com {len(plano['arquivos'])} arquivos "
               f"({', '.join(plano['arquivos'])})", "Wayback Machine (Save Page Now):"] + [f"  {u}" for u in urls]
    if not confirmar:
        return "ENSAIO: nada foi enviado. Roteiro:\n" + "\n".join(roteiro) + "\nPara enviar: ENVIA=1 make preservar"
    saida = []
    acesso, segredo = chaves
    if acesso and segredo:
        ia_upload(plano["identificador"], plano["arquivos"], plano["metadados"], acesso, segredo)
        saida.append(f"Internet Archive: enviado, https://archive.org/details/{plano['identificador']}")
    else:
        saida.append("Internet Archive: upload pulado, faltam IA_ACCESS_KEY e IA_SECRET_KEY no .env")
    for i, url in enumerate(urls):
        if i:
            dormir(5)
        saida.append(f"Wayback: {'salvo' if wayback(url) else 'não salvou'} {url}")
    return "\n".join(saida)


def _ia_upload(identificador, arquivos, metadados, acesso, segredo):
    from internetarchive import upload
    resposta = upload(identificador, files={k: str(v) for k, v in arquivos.items()}, metadata=metadados,
                      access_key=acesso, secret_key=segredo, retries=3)
    if not all(r.status_code == 200 for r in resposta):
        raise ErroPreservar("o Internet Archive recusou algum arquivo")


def _wayback(url):
    req = urllib.request.Request("https://web.archive.org/save/" + url, headers={"User-Agent": agente()})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def main():
    args = sys.argv[1:]
    edicao = next(a for a in args if not a.startswith("--"))
    env = {**ler_env(RAIZ / ".env"), **os.environ}
    try:
        print(preservar(RAIZ, edicao, confirmar="--envia" in args,
                        chaves=(env.get("IA_ACCESS_KEY", ""), env.get("IA_SECRET_KEY", "")),
                        ia_upload=_ia_upload, wayback=_wayback))
    except ErroPreservar as e:
        print("ERRO:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
