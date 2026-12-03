"""Números no formato brasileiro (padrão) ou inglês, para relatórios e blocos gerados."""


def milhar(n, lang="pt"):
    return f"{n:,}" if lang == "en" else f"{n:,}".replace(",", ".")


def pct(n, total, lang="pt"):
    if not total:
        return "0.00%" if lang == "en" else "0,00%"
    texto = f"{100 * n / total:.2f}"
    return texto + "%" if lang == "en" else texto.replace(".", ",") + "%"
