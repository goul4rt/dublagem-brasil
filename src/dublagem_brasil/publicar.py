"""Publica a edição no GitHub e no Hugging Face. Sempre ensaio, a menos que `--publica`.

    uv run --group publicar python -m dublagem_brasil.publicar 2026-12            # ensaio
    uv run --group publicar python -m dublagem_brasil.publicar 2026-12 --publica  # envia de verdade

Publicar é decisão do mantenedor: este módulo só envia com `--publica`, que o Makefile
passa apenas com `PUBLICA=1`. O token do Hugging Face vem de `HUGGING_FACE` no `.env`
(ignorado pelo git) ou do ambiente. Antes de qualquer envio: a edição precisa passar em
`validar`, a árvore do git precisa estar limpa e o token precisa ser da conta dona do repositório.
Ordem: confere o token, cria o repositório no GitHub e sobe o código, marca a tag e a release,
depois cria o dataset no Hugging Face, sobe os arquivos e marca a mesma tag.
"""
import os
import pathlib
import subprocess
import sys

from . import relatorio, validar
from .baixar import RAIZ

REPO_GITHUB = "goul4rt/dublagem-brasil"
REPO_HF = "snowlew/dublagem-brasil"
DESCRICAO = "Dataset aberto dos créditos da dublagem brasileira, extraído da Dublapédia (CC BY-SA 3.0)"
VARIAVEL = "HUGGING_FACE"
ARQUIVOS_HF = ("creditos.parquet", "dubladores.parquet", "dublagem-brasil.sqlite")
ARQUIVOS_RELEASE = ARQUIVOS_HF + ("linhas-nao-lidas.csv", "edicao.json")


class ErroPublicar(Exception):
    pass


def ler_env(caminho):
    """`.env` simples: CHAVE=valor por linha, `#` comenta, aspas externas saem. Arquivo ausente = vazio."""
    caminho = pathlib.Path(caminho)
    if not caminho.exists():
        return {}
    saida = {}
    for linha in caminho.read_text().splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        saida[chave.strip()] = valor.strip().strip("\"'")
    return saida


def plano_hf(raiz, edicao):
    """[(arquivo local, caminho no repositório)] do Hugging Face; recusa edição que não valida."""
    raiz = pathlib.Path(raiz)
    dist = raiz / "dist" / edicao
    problemas = validar.validar(dist)
    if problemas:
        raise ErroPublicar("a edição não valida, nada a publicar:\n  " + "\n  ".join(problemas))
    ficha = raiz / "hf" / "README.md"
    if not ficha.exists():
        raise ErroPublicar("hf/README.md não existe")
    return [(ficha, "README.md")] + [(dist / a, a) for a in ARQUIVOS_HF]


def comandos_github(raiz, edicao, repo, notas, existe=False):
    """Comandos do GitHub. Se o repositório já existe (edições seguintes), só sobe o código, a tag e a release."""
    raiz, dist = pathlib.Path(raiz), pathlib.Path(raiz) / "dist" / edicao
    abrir = ["git", "push", "origin", "main"] if existe else \
        ["gh", "repo", "create", repo, "--public", "--description", DESCRICAO, "--source", str(raiz),
         "--remote", "origin", "--push"]
    return [
        abrir,
        ["git", "tag", edicao],
        ["git", "push", "origin", edicao],
        ["gh", "release", "create", edicao, *(str(dist / a) for a in ARQUIVOS_RELEASE), "--repo", repo,
         "--title", f"Edição {edicao}", "--notes", notas],
    ]


def notas_da_edicao(raiz, edicao):
    n = relatorio.calcular(pathlib.Path(raiz) / "dist" / edicao)
    return (f"Edição {edicao} do dataset Dublagem Brasil. Dados extraídos da Dublapédia "
            f"(https://dublagem.fandom.com) sob CC BY-SA 3.0; código sob MIT.\n\n" + relatorio.bloco_numeros(n))


class HfReal:
    """Cliente fino sobre `huggingface_hub`, para o resto do módulo não depender dele."""

    def __init__(self, token):
        from huggingface_hub import HfApi
        self.api = HfApi(token=token)

    def whoami(self):
        return self.api.whoami()["name"]

    def criar_repo(self, repo_id):
        self.api.create_repo(repo_id, repo_type="dataset", private=False, exist_ok=True)

    def enviar(self, repo_id, itens, mensagem):
        from huggingface_hub import CommitOperationAdd
        ops = [CommitOperationAdd(path_in_repo=destino, path_or_fileobj=str(origem)) for origem, destino in itens]
        self.api.create_commit(repo_id, operations=ops, repo_type="dataset", commit_message=mensagem)

    def marcar(self, repo_id, tag):
        self.api.create_tag(repo_id, tag=tag, repo_type="dataset")


def publicar(raiz, edicao, repo_github, repo_hf, hf, executar, confirmar, token, arvore_limpa,
             repo_existe=lambda: False):
    """Ensaio (devolve o roteiro) ou publicação (`confirmar=True`). Falha antes de enviar qualquer coisa."""
    itens = plano_hf(raiz, edicao)
    notas = notas_da_edicao(raiz, edicao)
    github = comandos_github(raiz, edicao, repo_github, notas, existe=repo_existe())
    roteiro = ["GitHub:"] + ["  " + " ".join(c[:5]) + (" …" if len(c) > 5 else "") for c in github] + \
              [f"Hugging Face ({repo_hf}, dataset público):"] + \
              [f"  {destino}  <-  {origem.relative_to(raiz) if origem.is_relative_to(raiz) else origem}"
               for origem, destino in itens] + [f"  tag {edicao}"]
    if not confirmar:
        return "ENSAIO: nada foi enviado. Roteiro:\n" + "\n".join(roteiro) + "\nPara publicar de verdade: PUBLICA=1 make publicar"
    if not token:
        raise ErroPublicar(f"{VARIAVEL} vazio: coloque o token de escrita do Hugging Face no .env")
    if not arvore_limpa():
        raise ErroPublicar("há mudanças sem commit; faça o commit antes de publicar, para a tag apontar para o que sobe")
    dono = repo_hf.split("/")[0]
    conta = hf.whoami()
    if conta != dono:
        raise ErroPublicar(f"o token é da conta '{conta}', mas o repositório do Hugging Face é de '{dono}'")
    for comando in github:
        executar(comando)
    hf.criar_repo(repo_hf)
    hf.enviar(repo_hf, itens, f"Edição {edicao}")
    hf.marcar(repo_hf, edicao)
    return "PUBLICADO:\n" + "\n".join(roteiro)


def main():
    args = sys.argv[1:]
    edicao = next(a for a in args if not a.startswith("--"))
    confirmar = "--publica" in args
    token = ler_env(RAIZ / ".env").get(VARIAVEL) or os.environ.get(VARIAVEL, "")
    try:
        hf = HfReal(token) if confirmar and token else None
        print(publicar(
            RAIZ, edicao, REPO_GITHUB, REPO_HF, hf=hf, confirmar=confirmar, token=token,
            executar=lambda cmd: subprocess.run(cmd, check=True, cwd=RAIZ),
            repo_existe=lambda: subprocess.run(["gh", "repo", "view", REPO_GITHUB], capture_output=True).returncode == 0,
            arvore_limpa=lambda: not subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True,
                                                    text=True, check=True).stdout.strip()))
    except ErroPublicar as e:
        print("ERRO:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
