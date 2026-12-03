"""Números no formato brasileiro, para relatórios e blocos gerados."""


def milhar(n):
    return f"{n:,}".replace(",", ".")


def pct(n, total):
    return f"{100 * n / total:.2f}".replace(".", ",") + "%" if total else "0,00%"
