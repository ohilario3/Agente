"""Render dos gráficos em ProRes 4444 com alfa, em pedaços: _in, _hold, _out.

O bloco de espera (_hold) é um quadro parado repetido; a montagem repete o
bloco quantas vezes precisar. Assim cada gráfico renderiza só a entrada, um
bloco e a saída, como no primogfx do Primo.

Uma lista com 3 itens gera: _in0 _hold0 _in1 _hold1 _in2 _hold2 _in3 _hold3 _out.
"""

from __future__ import annotations

import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from ..plataforma import prores_alfa
from ..tokens import Formato, t
from ..util import programa
from .componentes import Componente
from .desenho import Quadro


def fps_racional(fps: float) -> str:
    for alvo, txt in ((23.976, "24000/1001"), (29.97, "30000/1001"), (59.94, "60000/1001")):
        if abs(fps - alvo) < 0.01:
            return txt
    f = Fraction(fps).limit_denominator(1001)
    return f"{f.numerator}/{f.denominator}"


class Escritor:
    """Manda quadros RGBA para o ffmpeg codificar."""

    def __init__(self, caminho: Path, fmt: Formato, codec: list[str] | None = None):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho = caminho
        self.n = 0
        self.proc = subprocess.Popen(
            [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{fmt.w}x{fmt.h}", "-r", fps_racional(fmt.fps),
             "-i", "-", *(codec or prores_alfa()), str(caminho)],
            stdin=subprocess.PIPE,
        )

    def escrever(self, rgba: np.ndarray, vezes: int = 1) -> None:
        dados = np.ascontiguousarray(rgba).tobytes()
        for _ in range(vezes):
            self.proc.stdin.write(dados)
        self.n += vezes

    def fechar(self) -> None:
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError(f"o ffmpeg falhou ao gravar {self.caminho}")


def estado_inteiro(comp: Componente, ate: int) -> list[float]:
    return [1.0 if k <= ate else 0.0 for k in range(comp.passos)]


def limites(comp: Componente):
    """Caixa onde o componente desenha (fora o scrim), com folga para sombra e movimento.

    Calculada uma vez, a partir de cada estado parado; as camadas com sombra
    (desenho.camada) ficam restritas a ela. O pixel sai igual ao do quadro inteiro.
    """
    lim = getattr(comp, "_limites", None)
    if lim is not None:
        return lim
    import skia

    from .desenho import desenhando

    f = comp.fmt
    y0 = x0 = 10 ** 9
    y1 = x1 = -1
    if comp.area_viva:  # o quadro final não diz até onde o movimento vai
        x0, y0, x1, y1 = comp.area_viva
    with desenhando(None, sem_scrim=True):
        for k in range(comp.passos):
            q = Quadro(f)
            q.limpar()
            comp.desenhar(q, estado_inteiro(comp, k), 0.0)
            a = q.rgba()[..., 3]
            ys, xs = np.flatnonzero(a.any(axis=1)), np.flatnonzero(a.any(axis=0))
            if len(ys):
                y0, y1, x0, x1 = min(y0, ys[0]), max(y1, ys[-1]), min(x0, xs[0]), max(x1, xs[-1])
    if y1 < 0:
        lim = skia.Rect.MakeWH(f.w, f.h)
    else:
        sb = t("efeitos.sombra_do_texto")
        m = f.px(max(t("movimento.entrada.subida"), t("movimento.tag_desliza")) + 3 * sb["desfoque"] + abs(sb["y"]) + 24)
        lim = skia.Rect.MakeLTRB(max(0, x0 - m), max(0, y0 - m), min(f.w, x1 + 1 + m), min(f.h, y1 + 1 + m))
    comp._limites = lim
    return lim


def quadro(comp: Componente, e: list[float], o: float, fundo: np.ndarray | None = None) -> Quadro:
    from .desenho import desenhando

    lim = limites(comp)
    q = Quadro(comp.fmt)
    q.limpar()
    if fundo is not None:
        import skia

        img = skia.Image.fromarray(np.ascontiguousarray(fundo), colorType=skia.kRGBA_8888_ColorType)
        q.canvas.drawImage(img, 0, 0)
    from ..tokens import usando_destaque

    with usando_destaque(getattr(comp, "_destaque", None)), desenhando(lim):
        comp.desenhar(q, e, o)
    return q


def duracoes(fmt: Formato, comp: Componente | None = None) -> dict:
    return {
        "in": fmt.q(t("movimento.entrada.quadros")),
        "out": 0 if comp is not None and comp.saida_seca else fmt.q(t("movimento.saida.quadros")),
        "hold": fmt.q(t("movimento.bloco_de_espera")),
    }


def render_pedacos(comp: Componente, pasta: Path, nome: str) -> dict:
    """Grava os pedaços do gráfico e devolve {pedaco: (arquivo, quadros)}."""
    fmt = comp.fmt
    d = duracoes(fmt, comp)
    saida = {}
    for k in range(comp.passos):
        w = Escritor(pasta / f"{nome}_in{k}.mov", fmt)
        for i in range(d["in"]):
            e = estado_inteiro(comp, k - 1)
            e[k] = (i + 1) / d["in"]
            w.escrever(quadro(comp, e, 0.0).rgba())
        w.fechar()
        saida[f"in{k}"] = (w.caminho.name, w.n)
        w = Escritor(pasta / f"{nome}_hold{k}.mov", fmt)
        w.escrever(quadro(comp, estado_inteiro(comp, k), 0.0).rgba(), d["hold"])
        w.fechar()
        saida[f"hold{k}"] = (w.caminho.name, w.n)
    if d["out"]:
        w = Escritor(pasta / f"{nome}_out.mov", fmt)
        for i in range(d["out"]):
            w.escrever(quadro(comp, estado_inteiro(comp, comp.passos - 1), (i + 1) / d["out"]).rgba())
        w.fechar()
        saida["out"] = (w.caminho.name, w.n)
    return saida


def render_vazio(fmt: Formato, caminho: Path) -> int:
    """Bloco transparente para preencher a trilha entre gráficos."""
    n = fmt.q(t("movimento.bloco_de_espera"))
    w = Escritor(caminho, fmt)
    w.escrever(np.zeros((fmt.h, fmt.w, 4), np.uint8), n)
    w.fechar()
    return n


def previa(comp: Componente, fundo: np.ndarray | None, caminho: Path) -> None:
    """PNG do estado final sobre um quadro da filmagem, para conferir à vista."""
    quadro(comp, estado_inteiro(comp, comp.passos - 1), 0.0, fundo).salvar_png(caminho)
