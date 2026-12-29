"""Primitivos de desenho dos gráficos, em skia-python.

Por que skia: a tipografia (HarfBuzz) vem embutida na mesma biblioteca no Mac e
no Windows, então a Clash Display sai com o mesmo kerning nas duas máquinas.
O Pillow no Windows cai no layout básico, sem kerning GPOS.

Tudo aqui recebe valores dos tokens em unidades 4K e escala pelo Formato.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import skia

from ..instalar import FONTES, clash_instalada
from ..tokens import Formato, cor, t
from ..util import falhar

PESOS = {"Regular": 400, "Medium": 500, "Semibold": 600}


@lru_cache(maxsize=1)
def colecao() -> skia.textlayout.FontCollection:
    if not clash_instalada():
        falhar("a Clash Display não está instalada nesta máquina. Rode `uv run nolan instalar`.")
    prov = skia.textlayout.TypefaceFontProvider()
    arquivos = [
        FONTES / "clash-display" / "ClashDisplay-Medium.otf",
        FONTES / "clash-display" / "ClashDisplay-Semibold.otf",
        FONTES / "jetbrains-mono" / "JetBrainsMono-Regular.ttf",
        FONTES / "jetbrains-mono" / "JetBrainsMono-Medium.ttf",
    ]
    for arq in arquivos:
        tf = skia.Typeface.MakeFromFile(str(arq))
        if tf is None:
            falhar(f"não consegui abrir a fonte {arq}")
        prov.registerTypeface(tf)
    fc = skia.textlayout.FontCollection()
    fc.setDefaultFontManager(prov)
    return fc


@lru_cache(maxsize=1)
def _unicode():
    return skia.Unicode.ICU_Make()


def rgba(rgb: tuple[int, int, int], alfa: int = 255) -> int:
    r, g, b = rgb
    return skia.ColorSetARGB(int(alfa), r, g, b)


@dataclass
class Estilo:
    familia: str
    peso: int
    tamanho: float
    cor: tuple[int, int, int]
    alfa: int = 255
    tracking: float = 0.0
    caixa_alta: bool = False
    entrelinha: float | None = None


def estilo(nome: str, fmt: Formato, **troca) -> Estilo:
    e = dict(t(f"tipo.estilos.{nome}"))
    e.update(troca)
    familia = "JetBrains Mono" if e.get("familia") == "mono" else "Clash Display"
    return Estilo(
        familia=familia,
        peso=PESOS[e.get("peso", "Medium")],
        tamanho=fmt.px(e["tamanho"]),
        cor=cor(e.get("cor", "branco")) if isinstance(e.get("cor", "branco"), str) else e["cor"],
        alfa=int(e.get("alfa", 255)),
        tracking=fmt.px(e.get("tracking", 0)),
        caixa_alta=e.get("caixa") == "alta",
        entrelinha=e.get("entrelinha"),
    )


def _text_style(e: Estilo, cor_rgb=None, alfa=None) -> skia.textlayout.TextStyle:
    ts = skia.textlayout.TextStyle()
    ts.setFontFamilies([e.familia])
    ts.setFontSize(e.tamanho)
    ts.setFontStyle(skia.FontStyle(e.peso, skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant))
    p = skia.Paint()
    p.setAntiAlias(True)
    p.setColor(rgba(cor_rgb or e.cor, e.alfa if alfa is None else alfa))
    ts.setForegroundPaint(p)
    if e.tracking:
        ts.setLetterSpacing(e.tracking)
    if e.entrelinha:
        ts.setHeight(e.entrelinha)
        ts.setHeightOverride(True)
    return ts


class Texto:
    """Um parágrafo pronto: mede e pinta. `trechos` permite cor por palavra (legenda)."""

    def __init__(self, trechos: list[tuple[str, Estilo, tuple | None]], largura: float = 1e6, centro: bool = False):
        ps = skia.textlayout.ParagraphStyle()
        ps.setTextStyle(_text_style(trechos[0][1]))
        if centro:
            ps.setTextAlign(skia.textlayout.TextAlign.kCenter)
        b = skia.textlayout.ParagraphBuilder.make(ps, colecao(), _unicode())
        for texto, e, c in trechos:
            b.pushStyle(_text_style(e, c))
            b.addText(texto.upper() if e.caixa_alta else texto)
            b.pop()
        self.p = b.Build()
        self.p.layout(largura)
        self.estilo = trechos[0][1]

    @property
    def largura(self) -> float:
        return self.p.LongestLine

    @property
    def altura(self) -> float:
        return self.p.Height

    @property
    def base(self) -> float:
        return self.p.AlphabeticBaseline

    def pintar(self, canvas: skia.Canvas, x: float, y: float) -> None:
        self.p.paint(canvas, x, y)


def texto(conteudo: str, e: Estilo, largura: float = 1e6, centro: bool = False) -> Texto:
    return Texto([(conteudo, e, None)], largura, centro)


def encolher(conteudo: str, nome_estilo: str, fmt: Formato, largura_max: float, linhas_max: int = 1) -> Texto:
    """Título que encolhe até caber (tokens: tamanho → mínimo).

    Primeiro tenta uma linha, encolhendo até o mínimo. Com linhas_max > 1 (cartela
    de capítulo), se nem no mínimo couber numa linha, quebra em até linhas_max
    linhas, de novo do tamanho cheio para baixo.
    """
    base = t(f"tipo.estilos.{nome_estilo}")
    minimo = base.get("minimo", base["tamanho"])
    for linhas in range(1, linhas_max + 1):
        tam = base["tamanho"]
        while tam >= minimo:
            if linhas == 1:
                tx = texto(conteudo, estilo(nome_estilo, fmt, tamanho=tam))
                if tx.largura <= largura_max:
                    return tx
            else:
                e = estilo(nome_estilo, fmt, tamanho=tam)
                tx = texto(conteudo, e, largura_max)
                uma = texto("Hg", e).altura
                if round(tx.altura / uma) <= linhas and tx.p.LongestLine <= largura_max:
                    return tx
            tam -= 4
    falhar(f"“{conteudo}” não cabe na coluna nem no tamanho mínimo: encurte (máx. ~4 palavras).")


def _sombra(fmt: Formato) -> skia.ImageFilter:
    s = t("efeitos.sombra_do_texto")
    sigma = fmt.px(s["desfoque"])
    return skia.ImageFilters.DropShadow(0, fmt.px(s["y"]), sigma, sigma, skia.ColorSetARGB(s["alfa"], 0, 0, 0))


# Limites da camada do componente em desenho (render.quadro preenche): a sombra
# desfoca só essa área, não o quadro inteiro (78 ms → poucos ms por quadro).
_LIMITES: list = [None]
_SEM_SCRIM: list = [False]


@contextlib.contextmanager
def desenhando(limites=None, sem_scrim: bool = False):
    antes = _LIMITES[0], _SEM_SCRIM[0]
    _LIMITES[0], _SEM_SCRIM[0] = limites, sem_scrim
    try:
        yield
    finally:
        _LIMITES[0], _SEM_SCRIM[0] = antes


@contextlib.contextmanager
def camada(canvas: skia.Canvas, fmt: Formato, alfa: float = 1.0, dx: float = 0.0, dy: float = 0.0, sombra: bool = True):
    """Tudo desenhado dentro sai com a mesma opacidade, deslocamento e sombra."""
    p = skia.Paint()
    p.setAlphaf(max(0.0, min(1.0, alfa)))
    if sombra:
        p.setImageFilter(_sombra(fmt))
    canvas.saveLayer(_LIMITES[0], p)
    canvas.translate(dx, dy)
    try:
        yield
    finally:
        canvas.restore()


def caixa(canvas: skia.Canvas, x: float, y: float, w: float, h: float, raio: float, rgb, alfa: int = 255) -> None:
    p = skia.Paint(AntiAlias=True)
    p.setColor(rgba(rgb, alfa))
    canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), raio, raio), p)


def scrim(canvas: skia.Canvas, fmt: Formato, alfa: float = 1.0) -> None:
    """Gradiente preto do lado do texto: α(x) = pico · (1 − x)^expoente."""
    if _SEM_SCRIM[0]:
        return
    if fmt.vertical:
        s = t("efeitos.scrim_vertical")
        comp = fmt.px(s["altura"])
        p0, p1 = skia.Point(0, fmt.h), skia.Point(0, fmt.h - comp)
        rect = skia.Rect.MakeXYWH(0, fmt.h - comp, fmt.w, comp)
    else:
        s = t("efeitos.scrim")
        comp = fmt.px(s["largura"])
        p0, p1 = skia.Point(0, 0), skia.Point(comp, 0)
        rect = skia.Rect.MakeXYWH(0, 0, comp, fmt.h)
    n = 64
    pos = [i / (n - 1) for i in range(n)]
    cores = [skia.ColorSetARGB(round(255 * alfa * s["alfa_pico"] * (1 - x) ** s["expoente"]), 0, 0, 0) for x in pos]
    p = skia.Paint(Dither=True)
    p.setShader(skia.GradientShader.MakeLinear([p0, p1], cores, pos))
    canvas.drawRect(rect, p)


class Quadro:
    """Superfície RGBA do tamanho da saída."""

    def __init__(self, fmt: Formato):
        self.fmt = fmt
        self.surface = skia.Surface(fmt.w, fmt.h)

    @property
    def canvas(self) -> skia.Canvas:
        return self.surface.getCanvas()

    def limpar(self, rgb=None, alfa: int = 0) -> None:
        self.canvas.clear(rgba(rgb or (0, 0, 0), alfa))

    def rgba(self) -> np.ndarray:
        """Pixels RGBA 8-bit com alfa reto (não pré-multiplicado), como o ffmpeg espera."""
        img = self.surface.makeImageSnapshot()
        return img.toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType)

    def salvar_png(self, caminho) -> None:
        self.surface.makeImageSnapshot().save(str(caminho), skia.kPNG)
