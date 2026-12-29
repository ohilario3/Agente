"""Leitura de marca/tokens.json: a única fonte de valores do sistema.

Unidades dos tokens: px num canvas 4K (3840x2160) e quadros a 59,94 fps.
Este módulo converte para a resolução e o fps de cada vídeo.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache

from .util import RAIZ, falhar, ler_json

FPS_DOS_TOKENS = 59.94


@lru_cache(maxsize=1)
def tokens() -> dict:
    return ler_json(RAIZ / "marca" / "tokens.json")


def t(caminho: str):
    """Acessa um token por caminho com pontos: t('movimento.entrada.quadros')."""
    no = tokens()
    for parte in caminho.split("."):
        if not isinstance(no, dict) or parte not in no:
            falhar(f"token inexistente: {caminho}")
        no = no[parte]
    return no


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# Qual papel responde por "destaque" agora: o principal (Vermelho Turbo) ou,
# num gráfico ou episódio marcado `destaque: alternativo`, o Elétrico Claro.
_DESTAQUE = ["destaque"]
DESTAQUES = {None: "destaque", "principal": "destaque", "alternativo": "destaque_alternativo"}


@contextmanager
def usando_destaque(qual: str | None):
    if qual not in DESTAQUES:
        falhar(f"destaque desconhecido: {qual!r} (use principal ou alternativo).")
    antes = _DESTAQUE[0]
    _DESTAQUE[0] = DESTAQUES[qual]
    try:
        yield
    finally:
        _DESTAQUE[0] = antes


def cor(nome: str) -> tuple[int, int, int]:
    """RGB de um papel de cor (branco, tinta, destaque, ...)."""
    if nome == "destaque":
        nome = _DESTAQUE[0]
    return hex_rgb(t(f"cor.{nome}.hex"))


def segundos(quadros_5994: float) -> float:
    return quadros_5994 / FPS_DOS_TOKENS


def quadros(quadros_5994: float, fps: float) -> int:
    """Converte uma duração em quadros a 59,94 para o fps do vídeo, mantendo os segundos."""
    return max(1, round(quadros_5994 / FPS_DOS_TOKENS * fps))


@dataclass(frozen=True)
class Formato:
    """Tamanho de saída e fator de escala dos tokens 4K."""

    w: int
    h: int
    fps: float
    vertical: bool = False

    @property
    def s(self) -> float:
        base = t("canvas.vertical.w") if self.vertical else t("canvas.horizontal.h")
        lado = self.w if self.vertical else self.h
        return lado / base

    def px(self, valor_4k: float) -> float:
        return valor_4k * self.s

    def q(self, quadros_5994: float) -> int:
        return quadros(quadros_5994, self.fps)


def formato(w: int, h: int, fps: float) -> Formato:
    return Formato(w=w, h=h, fps=fps, vertical=h > w)
