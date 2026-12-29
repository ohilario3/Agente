"""Gráficos e legenda queimada aplicados quadro a quadro, dentro do render da câmera.

Os mesmos componentes que geram os pedaços ProRes (para revisar no Resolve)
desenham aqui direto no quadro: pixel idêntico, sem um segundo passo de
sobreposição no ffmpeg (que custava mais que o render inteiro).

Estado de espera (todos os passos inteiros, sem saída) é desenhado uma vez e
guardado; só entrada e saída são desenhadas quadro a quadro. A mistura é feita
só na caixa onde o gráfico tem alfa.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .episodio import Episodio
from .gfx.render import duracoes
from .tokens import t
from .zona_morta import mascara


@dataclass
class Camada:
    y0: int
    y1: int
    x0: int
    x1: int
    cor_a: np.ndarray  # rgb·alfa/255, uint8 (pré-multiplicado)
    inv: np.ndarray  # 255 − alfa, uint8, 3 canais


def _camada(rgba: np.ndarray) -> Camada | None:
    a = rgba[..., 3]
    linhas = np.flatnonzero(a.any(axis=1))
    if not len(linhas):
        return None
    cols = np.flatnonzero(a.any(axis=0))
    y0, y1, x0, x1 = linhas[0], linhas[-1] + 1, cols[0], cols[-1] + 1
    sub = rgba[y0:y1, x0:x1].astype(np.uint16)
    al = sub[..., 3:4]
    cor_a = ((sub[..., :3] * al + 127) // 255).astype(np.uint8)
    inv = np.repeat((255 - al).astype(np.uint8), 3, axis=2)
    return Camada(y0, y1, x0, x1, np.ascontiguousarray(cor_a), np.ascontiguousarray(inv))


def misturar(quadro: np.ndarray, c: Camada | None) -> None:
    """quadro·(1 − α) + gráfico·α, com o OpenCV (SIMD, várias threads)."""
    import cv2

    if c is None:
        return
    roi = quadro[c.y0:c.y1, c.x0:c.x1]
    fundo = cv2.multiply(roi, c.inv, scale=1 / 255)
    roi[:] = cv2.add(fundo, c.cor_a)


def centro_legenda(fmt, tipo: str, legenda_y: float | None = None) -> float:
    """Centro da legenda do reels-avatar: na divisa da tela dividida, ou na altura da cena cheia."""
    if tipo.startswith("dividida_"):
        return round(fmt.h * t("reels_avatar.legenda_centro_divisao"))
    return fmt.h * (legenda_y or t("reels_avatar.legenda_centro_rosto_cheio"))


class Compositor:
    def __init__(self, ep: Episodio, legenda: bool):
        from .graficos import montar_graficos

        self.fmt = ep.fmt
        self.ep = ep
        res = montar_graficos(ep, so_resolver=True)
        ordem = {"principal": 0, "tag": 1}
        self.inst = sorted(res["instancias"], key=lambda i: (ordem.get(i.trilha, 2), i.passos_q[0]))
        d = duracoes(self.fmt)
        self.d_in = d["in"]
        self.d_out = {i.id: (0 if i.comp.saida_seca else d["out"]) for i in self.inst}
        self.espera: dict = {}
        self.zona_morta = mascara(self.fmt) if self.fmt.vertical else None
        self.blocos = []
        perfil = ep.cfg.get("formato") == "reels-avatar"
        self.espaco = t("reels_avatar.legenda_espaco_palavra") if perfil else 0.0
        if legenda:
            from .fala import editada
            from .legenda import blocos, blocos_por_sentido

            fps = self.fmt.fps
            maximo = t("tipo.estilos.legenda_vertical.palavras_por_bloco")[1] if self.fmt.vertical else None
            if perfil:  # a faixa da dividida só aceita uma linha
                self.cenas_leg = [(c["ini"] / fps, c["fim"] / fps, centro_legenda(self.fmt, c["tipo"], c.get("legenda_y")))
                                  for c in ep.ler("cenas_avatar.json")["cenas"]]
                lista = blocos_por_sentido(editada(ep), self._uma_linha, maximo)
            else:
                lista = blocos(editada(ep), maximo)
            for k, b in enumerate(lista):
                ws = b["palavras"]
                marcas = [int(round(w["i"] * fps)) for w in ws] + [int(round(b["f"] * fps))]
                marcas[0] = int(round(b["i"] * fps))
                self.blocos.append((k, ws, marcas))
            # o SRT deixa uma folga entre blocos; queimada, ela vira piscada: emenda vão curto
            emenda = int(round(0.25 * fps))
            for (_, _, m), (_, _, prox) in zip(self.blocos, self.blocos[1:]):
                if 0 < prox[0] - m[-1] <= emenda:
                    m[-1] = prox[0]
            if perfil:  # a legenda de uma cena não atravessa o corte para a seguinte
                for corte in (c["ini"] for c in ep.ler("cenas_avatar.json")["cenas"]):
                    for _, _, m in self.blocos:
                        if m[0] < corte < m[-1] and corte > m[-2]:
                            m[-1] = corte
        self.cache_legenda: dict = {}
        self._k = 0
        self.fins = {i.id: i.fim_q + self.d_out[i.id] for i in self.inst}

    def _uma_linha(self, ws: list[dict]) -> bool:
        from .gfx.componentes import largura_da_legenda, legenda

        # O bloco obedece à cena mais estreita em que ele aparece.
        larg = min((largura_da_legenda(self.fmt, centro) for a, b, centro in self.cenas_leg
                    if a < ws[-1]["f"] and ws[0]["i"] < b), default=None)
        caixa = [w["p"].upper() for w in ws]
        return legenda(self.fmt, caixa, 0, self.espaco, larg).altura <= legenda(self.fmt, ["A"], 0).altura * 1.2

    def _estado(self, ins, q):
        s = ins.passos_q
        fim, dout = ins.fim_q, self.d_out[ins.id]
        if q < s[0] or q >= fim + dout:
            return None
        e = tuple(0.0 if q < sk else min(1.0, (q - sk + 1) / self.d_in) for sk in s)
        o = 0.0 if q < fim else min(1.0, (q - fim + 1) / max(1, dout))
        if ins.comp.entrada_seca:
            e = tuple(1.0 if x > 0 else 0.0 for x in e)
        return e, o

    def _desenhar(self, comp, e, o) -> Camada | None:
        from .gfx.render import quadro

        return _camada(quadro(comp, list(e), o).rgba())

    @staticmethod
    def _viva(comp) -> Camada:
        x0, y0, x1, y1 = comp.area_viva
        im = comp.quadro_vivo()
        return Camada(y0, y1, x0, x1, np.ascontiguousarray(im[..., :3]), np.repeat(255 - im[..., 3:], 3, axis=2))

    def aplicar(self, q: int, img: np.ndarray, *, centro_legenda=None, altura_legenda=None) -> np.ndarray:
        """Desenha no próprio quadro (que precisa ser gravável) e devolve ele.

        No vertical a legenda queimada sai de cena enquanto um gráfico está na
        tela: os dois disputam a mesma faixa abaixo do rosto.
        """
        grafico_na_tela = False
        for ins in self.inst:
            st = self._estado(ins, q)
            if st is None:
                if q == self.fins[ins.id]:  # saiu: libera a memória dos estados de espera
                    for chave in [c for c in self.espera if c[0] == ins.id]:
                        del self.espera[chave]
                continue
            e, o = st
            grafico_na_tela = grafico_na_tela or ins.tipo != "tag"
            if ins.comp.vivo:
                ins.comp.quadro = q - ins.passos_q[0]
            parado = o == 0.0 and all(x in (0.0, 1.0) for x in e)
            if parado:
                chave = (ins.id, e)
                if chave not in self.espera:
                    ins.comp.so_texto = ins.comp.vivo  # o que se mexe entra por cima; o resto é desenhado uma vez
                    self.espera[chave] = self._desenhar(ins.comp, e, o)
                    ins.comp.so_texto = False
                misturar(img, self.espera[chave])
                if ins.comp.vivo:
                    misturar(img, self._viva(ins.comp))
            else:
                misturar(img, self._desenhar(ins.comp, e, o))
        if self.blocos:
            leg = self._legenda(q, centro_legenda, altura_legenda)  # avança o bloco atual mesmo quando não desenha
            if not (self.fmt.vertical and grafico_na_tela):
                misturar(img, leg)
        return img

    def _legenda(self, q: int, centro=None, altura=None):
        from .gfx.componentes import largura_da_legenda, legenda, pintar_legenda
        from .gfx.desenho import Quadro

        while self._k < len(self.blocos) and q >= self.blocos[self._k][2][-1]:
            self._k += 1
        if self._k >= len(self.blocos):
            return None
        k, ws, marcas = self.blocos[self._k]
        if q < marcas[0]:
            return None
        j = max(i for i in range(len(ws)) if q >= marcas[i]) if q >= marcas[0] else 0
        chave = (k, j, centro, altura)
        if chave not in self.cache_legenda:
            self.cache_legenda.clear()  # um bloco por vez: memória constante
            quadro = Quadro(self.fmt)
            quadro.limpar()
            textos = [w["p"].upper() if self.fmt.vertical else w["p"] for w in ws]
            from .tokens import usando_destaque

            with usando_destaque(self.ep.cfg.get("destaque")):
                tx = legenda(self.fmt, textos, j, self.espaco, largura_da_legenda(self.fmt, centro))
                if altura is not None and tx.altura > altura:
                    from .util import falhar

                    falhar(f"A legenda “{' '.join(textos)}” não cabe na faixa; ajuste o bloco.")
                pintar_legenda(quadro, tx, centro_vertical=centro)
            rgba = quadro.rgba()
            if self.fmt.vertical and np.any((rgba[..., 3] > 128) & self.zona_morta):
                from .util import falhar

                falhar(f"A legenda “{' '.join(textos)}” entra na zona morta do Instagram; ajuste legenda_y.")
            self.cache_legenda[chave] = _camada(rgba)
        return self.cache_legenda[chave]

