"""Números em pt-BR, no padrão da tela: 3.800 · R$ 10 milhões · 99,9% · −23%.

É a única formatação numérica do sistema. Gráfico nenhum escreve número à mão
quando ele vem de um dado: passa por aqui.

    numero(3800)                          → "3.800"
    numero(2_000_000, moeda="USD")        → "US$ 2 milhões"
    numero(1_500_000, moeda="BRL")        → "R$ 1,5 milhão"
    numero(99.9, percentual=True)         → "99,9%"
    numero(-23, percentual=True)          → "−23%"
    numero(12, percentual=True, sinal=True) → "+12%"
"""

from __future__ import annotations

MENOS = "−"  # sinal de menos real, nunca o hífen
SIMBOLO = {"BRL": "R$", "USD": "US$", "EUR": "€", "CNY": "CN¥", None: ""}
ESCALAS = [
    (1e9, "bilhão", "bilhões"),
    (1e6, "milhão", "milhões"),
]


def _local(v: float, casas: int) -> str:
    s = f"{abs(v):,.{casas}f}"  # 1,234.5
    s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return s


def _sinal(v: float, sinal: bool) -> str:
    if v < 0:
        return MENOS
    if sinal and v > 0:
        return "+"
    return ""


def numero(
    valor: float,
    *,
    moeda: str | None = None,
    percentual: bool = False,
    decimais: int | None = None,
    sinal: bool = False,
    por_extenso: bool = True,
) -> str:
    if moeda not in SIMBOLO:
        raise ValueError(f"moeda desconhecida: {moeda}")
    pre = _sinal(valor, sinal)
    if percentual:
        casas = decimais if decimais is not None else (0 if float(valor).is_integer() else 1)
        return f"{pre}{_local(valor, casas)}%"
    simbolo = SIMBOLO[moeda]
    sufixo = ""
    v = abs(valor)
    casas = decimais if decimais is not None else (0 if float(valor).is_integer() else 1)
    if por_extenso:
        for limite, singular, plural in ESCALAS:
            if v >= limite:
                v = v / limite
                casas = decimais if decimais is not None else (0 if round(v, 1).is_integer() else 1)
                sufixo = " " + (singular if round(v, casas) < 2 else plural)
                break
    corpo = _local(v, casas)
    return f"{pre}{simbolo + ' ' if simbolo else ''}{corpo}{sufixo}"
