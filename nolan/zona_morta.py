"""Zona morta do vertical: onde a interface do Instagram cobre ou corta o vídeo.

Nenhum texto, legenda, gráfico, cartão ou câmera entra nela; só fundo, grade
discreta e filmagem podem sangrar. As medidas vêm de prints reais do app e moram
em `canvas.zona_morta_vertical` (px do canvas vertical dos tokens).
"""

from __future__ import annotations

import numpy as np

from .tokens import Formato, t


def limites(fmt: Formato) -> dict:
    """Bordas da área livre, em px da saída. A coluna de botões só existe de `coluna_y` para baixo."""
    z = t("canvas.zona_morta_vertical")
    return {"esquerda": fmt.px(z["lateral"]), "direita": fmt.w - fmt.px(z["lateral"]),
            "topo": fmt.px(z["topo"]), "base": fmt.h - fmt.px(z["base"]),
            "coluna_x": fmt.w - fmt.px(z["coluna"]["largura"]), "coluna_y": fmt.px(z["coluna"]["desde"])}


def cabe(fmt: Formato, x0: float, y0: float, x1: float, y1: float) -> bool:
    """O retângulo inteiro fica fora da zona morta?"""
    z = limites(fmt)
    direita = z["coluna_x"] if y1 > z["coluna_y"] else z["direita"]
    return x0 >= z["esquerda"] and x1 <= direita and y0 >= z["topo"] and y1 <= z["base"]


def largura_centrada(fmt: Formato, y1: float) -> float:
    """Largura livre para um bloco centrado no quadro cuja base chega a `y1`."""
    z = limites(fmt)
    direita = z["coluna_x"] if y1 > z["coluna_y"] else z["direita"]
    return 2 * min(fmt.w / 2 - z["esquerda"], direita - fmt.w / 2)


def mascara(fmt: Formato) -> np.ndarray:
    """Quadro booleano: True onde nada pode aparecer."""
    z = {k: round(v) for k, v in limites(fmt).items()}
    m = np.ones((fmt.h, fmt.w), bool)
    m[z["topo"]:z["base"], z["esquerda"]:z["direita"]] = False
    m[z["coluna_y"]:, z["coluna_x"]:] = True
    return m


class Fiscal:
    """Acha conteúdo dentro da zona morta pelo contraste local.

    Fundo liso, degradê, sombra e a grade discreta não têm borda forte; letra,
    ícone, foto e contorno de cartão têm. Recebe RGB opaco ou RGBA.
    """

    def __init__(self, fmt: Formato, altura: int | None = None):
        import cv2

        self.cv2, self.c = cv2, t("canvas.zona_morta_vertical.fiscal")
        self.nucleo = np.ones((3, 3), np.uint8)
        # Recua a máscara: a borda de quem encosta na linha, do lado de fora, não conta.
        m = cv2.erode(mascara(fmt).astype(np.uint8), np.ones((5, 5), np.uint8))
        self.m = m[: altura or fmt.h].astype(bool)
        self.minimo = max(1, self.c["pixels_min"] * (fmt.w / 1080) ** 2)
        self.z = limites(fmt)

    def invasao(self, im: np.ndarray) -> str | None:
        """None se está limpo; senão, onde o conteúdo invade."""
        if im.shape[2] == 4:  # alfa reto: compõe sobre preto e fiscaliza também o recorte
            a = im[..., 3:4].astype(np.uint16)
            im = np.dstack([(im[..., :3] * a // 255).astype(np.uint8), im[..., 3]])
        borda = self.cv2.morphologyEx(np.ascontiguousarray(im), self.cv2.MORPH_GRADIENT, self.nucleo).max(axis=2)
        ys, xs = np.nonzero((borda > self.c["contraste_min"]) & self.m)
        if len(ys) < self.minimo:
            return None
        z = self.z
        faixas = {"topo (barra do sistema, Reels/Amigos)": ys < z["topo"],
                  "base (perfil e descrição)": ys >= z["base"],
                  "coluna de botões": (xs >= z["coluna_x"]) & (ys >= z["coluna_y"]) & (ys < z["base"]),
                  "lateral cortada": (xs < z["esquerda"]) | (xs >= z["direita"])}
        nome = max(faixas, key=lambda k: int(faixas[k].sum()))
        f = faixas[nome]
        return f"{nome}: x {xs[f].min()}–{xs[f].max()}, y {ys[f].min()}–{ys[f].max()}"
