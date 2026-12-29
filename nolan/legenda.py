"""Legendas: o SRT do YouTube e a legenda queimada do reels.

Blocos de até 54 caracteres e 5 s, fechando em pausa de 0,4 s ou em pontuação
depois de 34 caracteres; quebra de linha acima de 32. Texto com as correções
(Claude, não Cloud). Vídeo longo: SRT. Reels: queimada, com a palavra dita em
destaque, desenhada pelo compositor no render da imagem (`legenda.queimar`).
"""

from __future__ import annotations

from pathlib import Path

from .episodio import Episodio
from .fala import editada
from .tokens import t
from .util import ok

PONT = (".", ",", "?", "!", ";", ":", "…")


def blocos(palavras: list[dict], max_palavras: int | None = None) -> list[dict]:
    """Blocos de legenda. max_palavras: teto de palavras por bloco (legenda queimada
    do vertical: `tipo.estilos.legenda_vertical.palavras_por_bloco`)."""
    L = t("legenda")
    out, atual = [], []

    def fechar():
        if atual:
            out.append({"i": atual[0]["i"], "f": atual[-1]["f"], "palavras": list(atual)})
            atual.clear()

    for w in palavras:
        if atual:
            texto = " ".join(x["p"] for x in atual + [w])
            if (len(texto) > L["bloco_max_caracteres"] or w["f"] - atual[0]["i"] > L["bloco_max_s"]
                    or w["i"] - atual[-1]["f"] > L["fecha_pausa_s"]
                    or (max_palavras and len(atual) >= max_palavras)):
                fechar()
        atual.append(w)
        curto = max_palavras is not None
        if w["p"].endswith(PONT) and (curto or len(" ".join(x["p"] for x in atual)) > L["fecha_com_pontuacao_acima_de"]):
            fechar()
    fechar()
    return _segurar(out, L)


# palavra que pede a próxima: não termina bloco de legenda
PENDURADAS = set("""a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela pra para com sem e ou
que se ao aos à às mais muito bem seu sua teu tua meu minha ele ela você eu me te é não só todo toda quem""".split())


def blocos_por_sentido(palavras: list[dict], cabe, maximo: int) -> list[dict]:
    """Blocos da legenda queimada do `reels-avatar`: uma linha só, até `maximo` palavras.

    `cabe(palavras)` diz se o bloco fica em uma linha na cena em que ele aparece. Fecha sempre na pontuação e na pausa; entre
    elas escolhe os cortes que não deixam palavra pendurada nem bloco curto demais para ler.
    """
    L, out, frase = t("legenda"), [], []

    def custo(ws, ultimo):
        c = 1.0
        if not ultimo and ws[-1]["p"].lower().strip("".join(PONT)) in PENDURADAS:
            c += 3.0
        dur = ws[-1]["f"] - ws[0]["i"]
        if dur < 0.36:
            c += 2.5 * (0.36 - dur) / 0.36 + 0.6
        if len(ws) == 1 and len(ws[0]["p"]) <= 3:
            c += 1.5
        return c

    def fechar():
        n = len(frase)
        melhor = [(0.0, 0)] + [(float("inf"), 0)] * n
        for fim in range(1, n + 1):
            for ini in range(max(0, fim - maximo), fim):
                ws = frase[ini:fim]
                if len(ws) > 1 and not cabe(ws):
                    continue
                c = melhor[ini][0] + custo(ws, fim == n)
                if c < melhor[fim][0]:
                    melhor[fim] = (c, ini)
        cortes, fim = [], n
        while fim:
            cortes.append((melhor[fim][1], fim))
            fim = melhor[fim][1]
        for ini, fim in reversed(cortes):
            ws = frase[ini:fim]
            out.append({"i": ws[0]["i"], "f": ws[-1]["f"], "palavras": ws})
        frase.clear()

    for w in palavras:
        if frase and w["i"] - frase[-1]["f"] > L["fecha_pausa_s"]:
            fechar()
        frase.append(w)
        if w["p"].endswith(PONT):
            fechar()
    if frase:
        fechar()
    return _segurar(out, L)


def _segurar(out: list[dict], L: dict) -> list[dict]:
    for k, b in enumerate(out):
        prox = out[k + 1]["i"] - L["folga_s"] if k + 1 < len(out) else b["f"] + L["segura_s"]
        b["f"] = min(max(b["f"] + L["segura_s"], b["i"] + L["min_s"]), max(prox, b["f"]))
    return out


def _linhas(texto: str) -> str:
    if len(texto) <= t("legenda.quebra_acima_de"):
        return texto
    meio = len(texto) / 2
    espacos = [i for i, c in enumerate(texto) if c == " "]
    if not espacos:
        return texto
    i = min(espacos, key=lambda k: abs(k - meio))
    return texto[:i] + "\n" + texto[i + 1:]


def _tc(s: float) -> str:
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(ep: Episodio) -> Path:
    bl = blocos(editada(ep))
    linhas = []
    for k, b in enumerate(bl, start=1):
        texto = " ".join(w["p"] for w in b["palavras"])
        linhas += [str(k), f"{_tc(b['i'])} --> {_tc(b['f'])}", _linhas(texto), ""]
    p = ep.saida / f"{ep.slug}.srt"
    p.write_text("\n".join(linhas), "utf-8")
    ok(f"{len(bl)} blocos de legenda → {p.relative_to(ep.pasta)}")
    return p
