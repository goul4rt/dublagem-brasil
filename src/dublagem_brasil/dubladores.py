"""Tabela `dubladores`: uma linha por página da categoria, lida do infobox.

Só entram nome, nome completo, polo, situação e a origem da página (ADR 0002).
Nascimento, família, redes e imagem existem no infobox e ficam de fora.
"""
import re
import urllib.parse

URL_BASE = "https://dublagem.fandom.com/wiki/"
COLUNAS = ["nome", "nome_completo", "polo", "polo_exterior", "polos", "situacao", "pagina_url", "revisao_id"]
UFS = {"AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE",
       "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"}
# Cidades escritas sem UF na wiki de origem; só as que aparecem assim.
CIDADE_UF = {"são paulo": "SP", "rio de janeiro": "RJ", "belo horizonte": "MG", "porto alegre": "RS",
             "curitiba": "PR", "brasília": "DF", "campinas": "SP", "salvador": "BA", "recife": "PE"}

# Texto do campo `status` (minúsculo, sem espaços repetidos) -> situação.
# Texto fora desta tabela vira "desconhecido" e é listado no relatório.
SITUACAO = {
    "ativo": "ativo", "ativa": "ativo",
    "ativo em dublagem": "ativo", "ativa em dublagem": "ativo",
    "ativo na dublagem": "ativo", "ativa na dublagem": "ativo",
    "ocasionalmente ativo": "ativo", "ocasionalmente ativa": "ativo",
    "ativo ocasionalmente": "ativo", "ativa ocasionalmente": "ativo",
    "ocasionalmente ativo em dublagem": "ativo", "ocasionalmente ativa em dublagem": "ativo",
    "inativo": "inativo", "inativa": "inativo",
    "inativo em dublagem": "inativo", "inativa em dublagem": "inativo",
    "inativo em dublagem, excluindo papéis fixos": "inativo",
    "falecido": "falecido", "falecida": "falecido",
    "desconhecido": "desconhecido", "desconhecida": "desconhecido",
    "não identificado": "desconhecido", "não identificada": "desconhecido",
    "incerto": "desconhecido", "incerta": "desconhecido",
    "aposentado": "inativo", "aposentada": "inativo", "atualmente inativo": "inativo", "atualmente inativa": "inativo",
    "presumidamente inativo": "inativo", "presumidamente inativa": "inativo",
}
ESTADO_UF = {"acre": "AC", "alagoas": "AL", "amapá": "AP", "amazonas": "AM", "bahia": "BA", "ceará": "CE",
             "distrito federal": "DF", "espírito santo": "ES", "goiás": "GO", "maranhão": "MA", "mato grosso": "MT",
             "mato grosso do sul": "MS", "minas gerais": "MG", "pará": "PA", "paraíba": "PB", "paraná": "PR",
             "pernambuco": "PE", "piauí": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN",
             "rio grande do sul": "RS", "rondônia": "RO", "roraima": "RR", "santa catarina": "SC",
             "são paulo": "SP", "sergipe": "SE", "tocantins": "TO"}

MODELO = re.compile(r"\{\{[^{}]*\}\}")
LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")
TAG = re.compile(r"<[^>]+>")
SMALL = re.compile(r"<small>.*?</small>", re.S | re.I)
BR = re.compile(r"<br\s*/?>|<hr\s*/?>|\n", re.I)
NOTA_FINAL = re.compile(r"\s*\([^)]*\)\s*$|\s*\d+px\|?\s*$")


def infobox(texto):
    """Campos do primeiro modelo `{{Infobox ...}}` da página, por nome em minúsculas.

    Divide por `|` só no nível do próprio modelo, então vale tanto para o infobox
    em várias linhas quanto para o que vem inteiro numa linha só.
    """
    i = texto.find("{{Infobox")
    if i < 0:
        return {}
    campos, atual, prof, j = [], [], 0, i
    while j < len(texto):
        par = texto[j:j + 2]
        if par in ("{{", "[["):
            prof += 1
            atual.append(par)
            j += 2
        elif par in ("}}", "]]"):
            prof -= 1
            if prof == 0:
                break
            atual.append(par)
            j += 2
        elif texto[j] == "|" and prof == 1:
            campos.append("".join(atual))
            atual = []
            j += 1
        else:
            atual.append(texto[j])
            j += 1
    campos.append("".join(atual))
    saida = {}
    for c in campos[1:]:
        nome, igual, valor = c.partition("=")
        if igual:
            saida.setdefault(nome.strip().lower(), valor.strip())
    return saida


def limpar(valor):
    """Valor de infobox como texto: modelos, tags e notas somem, links viram o rótulo."""
    v = SMALL.sub("", valor or "")
    for _ in range(3):
        v = MODELO.sub("", v)
    v = LINK.sub(r"\1", TAG.sub("", v))
    return re.sub(r"\s+", " ", v).strip(" ,;") or None


def _normalizar_status(status):
    t = MODELO.sub("", status or "").replace("}}", "").replace("(?)", "")
    return re.sub(r"\s+", " ", t).strip().lower()


def situacao(status):
    return SITUACAO.get(_normalizar_status(status), "desconhecido")


def status_reconhecido(status):
    """True se o texto está na tabela; texto vazio ou solto não está."""
    return _normalizar_status(status) in SITUACAO


def lugares(bruto):
    """Campo `lugar_onde_exerce_dublagem` -> lugares na ordem da wiki."""
    saida = []
    for parte in BR.split(bruto or ""):
        lugar = limpar(parte)
        while lugar and NOTA_FINAL.search(lugar):
            lugar = NOTA_FINAL.sub("", lugar).strip(" ,;")
        if lugar:
            saida.append(lugar)
    return saida


def uf(lugar):
    """UF brasileira de um lugar: "Curitiba, PR", "Campinas, São Paulo" ou cidade conhecida sem UF."""
    ultimo = lugar.rpartition(",")[2].strip()
    if ultimo.upper() in UFS and len(ultimo) == 2:
        return ultimo.upper()
    return ESTADO_UF.get(ultimo.lower()) or CIDADE_UF.get(lugar.strip().lower())


# Nomes por extenso do exterior que aparecem no lugar, e cidades escritas sem sigla.
SIGLA_ESTRANGEIRA = {"arg": "AR", "argentina": "AR", "portugal": "PT", "flórida": "FL", "califórnia": "CA"}
CIDADE_ESTRANGEIRA = {"los angeles": "CA", "miami": "FL", "orlando": "FL", "buenos aires": "AR", "lisboa": "PT"}


def sigla_exterior(lugar):
    """Sigla de duas letras de um lugar fora do Brasil ("FL", "AR"); vazio se não houver."""
    if uf(lugar):
        return None
    ultimo = lugar.rpartition(",")[2].strip()
    if len(ultimo) == 2 and ultimo.isalpha():
        return ultimo.upper()
    return SIGLA_ESTRANGEIRA.get(ultimo.lower()) or CIDADE_ESTRANGEIRA.get(lugar.strip().lower())


def polo(lista):
    """UF brasileira do primeiro lugar listado; vazio se não há lugar ou ele é do exterior."""
    return uf(lista[0]) if lista else None


def polo_exterior(lista):
    """Sigla do primeiro lugar listado quando ele é fora do Brasil; vazio caso contrário."""
    return sigla_exterior(lista[0]) if lista else None


def url(titulo):
    return URL_BASE + urllib.parse.quote(titulo.replace(" ", "_"), safe="_(),!:'~*-.")


def linha(pagina):
    ib = infobox(pagina["texto"])
    onde = lugares(ib.get("lugar_onde_exerce_dublagem"))
    return {"nome": pagina["titulo"], "nome_completo": limpar(ib.get("nome_completo")),
            "polo": polo(onde), "polo_exterior": polo_exterior(onde), "polos": "; ".join(onde) or None,
            "situacao": situacao(limpar(ib.get("status"))),
            "pagina_url": url(pagina["titulo"]), "revisao_id": pagina["revid"]}


def tabela(paginas):
    """Uma linha por página do bruto, na ordem do bruto."""
    return [linha(p) for p in paginas.values()]
