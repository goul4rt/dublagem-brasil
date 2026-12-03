"""Publicação: ensaio por padrão; só envia com a confirmação explícita. Tudo com clientes falsos."""
import pytest

from dublagem_brasil import construir as c
from dublagem_brasil import publicar as p

REPO = "dono/dublagem-brasil"
REPO_HF = "dono-hf/dublagem-brasil"


class HfFalso:
    def __init__(self, usuario="dono-hf"):
        self.usuario, self.chamadas = usuario, []

    def whoami(self):
        self.chamadas.append("whoami")
        return self.usuario

    def criar_repo(self, repo_id):
        self.chamadas.append(("criar_repo", repo_id))

    def enviar(self, repo_id, itens, mensagem):
        self.chamadas.append(("enviar", repo_id, [d for _, d in itens], mensagem))

    def marcar(self, repo_id, tag):
        self.chamadas.append(("marcar", repo_id, tag))


@pytest.fixture
def raiz(bruto, tmp_path):
    r = tmp_path / "repo"
    (r / "hf").mkdir(parents=True)
    (r / "hf/README.md").write_text("---\nlicense: cc-by-sa-3.0\n---\n# ficha\n")
    c.construir("2026-12", bruto=bruto, dist=r / "dist")
    return r


def test_ler_env_ignora_comentario_e_tira_aspas(tmp_path):
    arq = tmp_path / ".env"
    arq.write_text('# comentário\nHUGGING_FACE="hf_abc"\n\nOUTRA=1\n')
    assert p.ler_env(arq) == {"HUGGING_FACE": "hf_abc", "OUTRA": "1"}
    assert p.ler_env(tmp_path / "nao-existe") == {}


def test_plano_hf_lista_ficha_e_tres_arquivos(raiz):
    itens = p.plano_hf(raiz, "2026-12")
    assert [d for _, d in itens] == ["README.md", "creditos.parquet", "dubladores.parquet", "dublagem-brasil.sqlite"]
    assert all(o.exists() for o, _ in itens)


def test_plano_recusa_edicao_que_nao_valida(raiz):
    (raiz / "dist/2026-12/creditos.parquet").unlink()
    with pytest.raises(p.ErroPublicar, match="creditos.parquet"):
        p.plano_hf(raiz, "2026-12")


def test_ensaio_nao_toca_a_rede(raiz):
    hf, comandos = HfFalso(), []
    texto = p.publicar(raiz, "2026-12", REPO, REPO_HF, hf=hf, executar=comandos.append, confirmar=False, token="x",
                       arvore_limpa=lambda: True)
    assert hf.chamadas == [] and comandos == [] and "ensaio" in texto.lower()


def test_publica_na_ordem_certa(raiz):
    hf, comandos = HfFalso(), []
    p.publicar(raiz, "2026-12", REPO, REPO_HF, hf=hf, executar=comandos.append, confirmar=True, token="hf_x",
               arvore_limpa=lambda: True)
    assert [c[0] if isinstance(c, tuple) else c for c in hf.chamadas] == ["whoami", "criar_repo", "enviar", "marcar"]
    assert hf.chamadas[-1] == ("marcar", REPO_HF, "2026-12")
    assert comandos[0][:3] == ["gh", "repo", "create"] and "--public" in comandos[0]
    assert any(c[:3] == ["gh", "release", "create"] for c in comandos)
    # GitHub primeiro (o README aponta para ele), Hugging Face depois
    assert comandos and hf.chamadas[0] == "whoami"


def test_sem_token_nao_envia_nada(raiz):
    hf, comandos = HfFalso(), []
    with pytest.raises(p.ErroPublicar, match="HUGGING_FACE"):
        p.publicar(raiz, "2026-12", REPO, REPO_HF, hf=hf, executar=comandos.append, confirmar=True, token="",
                   arvore_limpa=lambda: True)
    assert hf.chamadas == [] and comandos == []


def test_token_de_outra_conta_nao_envia_nada(raiz):
    hf, comandos = HfFalso(usuario="outro"), []
    with pytest.raises(p.ErroPublicar, match="outro"):
        p.publicar(raiz, "2026-12", REPO, REPO_HF, hf=hf, executar=comandos.append, confirmar=True, token="hf_x",
                   arvore_limpa=lambda: True)
    assert hf.chamadas == ["whoami"] and comandos == []


def test_arvore_suja_nao_publica(raiz):
    hf, comandos = HfFalso(), []
    with pytest.raises(p.ErroPublicar, match="commit"):
        p.publicar(raiz, "2026-12", REPO, REPO_HF, hf=hf, executar=comandos.append, confirmar=True, token="hf_x",
                   arvore_limpa=lambda: False)
    assert hf.chamadas == [] and comandos == []


def test_comandos_do_github_levam_a_tag_e_os_arquivos(raiz):
    cmds = p.comandos_github(raiz, "2026-12", REPO, "Notas")
    assert cmds[0][:4] == ["gh", "repo", "create", REPO]
    assert ["git", "tag", "2026-12"] in cmds and ["git", "push", "origin", "2026-12"] in cmds
    release = next(c for c in cmds if c[:3] == ["gh", "release", "create"])
    assert "2026-12" in release and any(a.endswith("creditos.parquet") for a in release)
    assert any(a.endswith("edicao.json") for a in release)


def test_repositorio_existente_nao_tenta_criar_de_novo(raiz):
    cmds = p.comandos_github(raiz, "2026-12", REPO, "Notas", existe=True)
    assert cmds[0] == ["git", "push", "origin", "main"] and not any(c[:3] == ["gh", "repo", "create"] for c in cmds)
    assert ["git", "tag", "2026-12"] in cmds
