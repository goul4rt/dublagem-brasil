"""Cartões de compartilhamento (Open Graph) em PNG, para os links ficarem bonitos no WhatsApp e no Instagram.

Pillow lê as fontes `.woff2` de `site/fonts/` direto. Só os caracteres latinos estão nessas fontes; um nome
com outro alfabeto sairia com quadradinhos, e por isso o gerador pula o cartão desse nome (a página usa o padrão).
"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

LARGURA, ALTURA = 1200, 630
FUNDO, SUPERFICIE, TEXTO, TEXTO_2, VERDE, BORDA = "#101311", "#161a17", "#eaeee9", "#a8b1aa", "#7fd9a8", "#2b322d"
MARGEM = 72


def _fonte(site, arquivo, tamanho):
    return ImageFont.truetype(str(pathlib.Path(site) / "fonts" / arquivo), tamanho)


def _cabe(fonte, texto):
    """False se algum caractere não existe na fonte (o Pillow desenharia o glifo vazio)."""
    return all(c.isspace() or fonte.getmask(c).getbbox() is not None for c in texto)


def _quebrar(desenho, texto, fonte, largura, max_linhas):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if desenho.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        while desenho.textlength(linhas[-1] + "…", font=fonte) > largura and len(linhas[-1]) > 1:
            linhas[-1] = linhas[-1][:-1]
        linhas[-1] = linhas[-1].rstrip() + "…"
    return linhas


def _simbolo(d, x, y, escala=1.0):
    """O balão com três barras de áudio, igual ao do cabeçalho do site (viewBox 32x34)."""
    e = escala
    d.pieslice([x + 4 * e, y + 4 * e, x + 28 * e, y + 28 * e], -90, 90, fill=VERDE)
    d.rectangle([x + 5 * e, y + 4 * e, x + 16 * e, y + 28 * e], fill=VERDE)
    d.polygon([(x + 5 * e, y + 28 * e), (x + 10 * e, y + 28 * e), (x + 5 * e, y + 32.5 * e)], fill=VERDE)
    for bx, by, bh in ((10.75, 12.5, 7), (14.75, 9.5, 13), (18.75, 11.5, 9)):
        d.rounded_rectangle([x + bx * e, y + by * e, x + (bx + 2.5) * e, y + (by + bh) * e], radius=1.25 * e, fill=FUNDO)


def cartao(destino, *, site, rotulo, titulo, destaque, legenda, rodape):
    """Escreve um PNG 1200x630. Devolve False (sem escrever) se o título tiver caractere que a fonte não tem."""
    titulo_f = _fonte(site, "space-grotesk-latin-700-normal.woff2", 76)
    if not _cabe(titulo_f, titulo) or not _cabe(titulo_f, destaque):
        return False
    img = Image.new("RGB", (LARGURA, ALTURA), FUNDO)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 10, ALTURA], fill=VERDE)

    _simbolo(d, MARGEM, 56, 1.4)
    marca = _fonte(site, "space-grotesk-latin-700-normal.woff2", 32)
    d.text((MARGEM + 58, 62), "Dublagem Brasil", font=marca, fill=TEXTO)

    rot = _fonte(site, "inter-latin-500-normal.woff2", 30)
    d.text((MARGEM, 168), rotulo, font=rot, fill=TEXTO_2)

    for tam in (76, 64, 54):
        titulo_f = _fonte(site, "space-grotesk-latin-700-normal.woff2", tam)
        linhas = _quebrar(d, titulo, titulo_f, LARGURA - 2 * MARGEM, 2)
        if len(linhas) <= 2 and all(d.textlength(t, font=titulo_f) <= LARGURA - 2 * MARGEM for t in linhas):
            break
    y = 214
    for t in linhas:
        d.text((MARGEM, y), t, font=titulo_f, fill=TEXTO)
        y += int(titulo_f.size * 1.12)

    d.line([MARGEM, 426, LARGURA - MARGEM, 426], fill=BORDA, width=2)
    grande = _fonte(site, "space-grotesk-latin-700-normal.woff2", 64)
    while d.textlength(destaque, font=grande) > LARGURA - 2 * MARGEM and grande.size > 36:
        grande = _fonte(site, "space-grotesk-latin-700-normal.woff2", grande.size - 4)
    d.text((MARGEM, 446), destaque, font=grande, fill=VERDE)
    peq = _fonte(site, "inter-latin-500-normal.woff2", 30)
    d.text((MARGEM, 446 + int(grande.size * 1.2)), legenda, font=peq, fill=TEXTO_2)

    rod = _fonte(site, "inter-latin-400-normal.woff2", 26)
    d.text((MARGEM, ALTURA - 50), rodape, font=rod, fill=TEXTO_2)

    destino = pathlib.Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, "PNG", optimize=True)
    return True
