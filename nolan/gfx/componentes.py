"""Os componentes da tela. Um vocabulário só de movimento: fade + subida curta.

Cada componente sabe desenhar um estado:
    e[k] = progresso da entrada do passo k (0 = ainda não entrou, 1 = inteiro)
    o    = progresso da saída (0 = na tela, 1 = sumiu)

Passo é uma revelação: a palavra-chave tem 1 passo; a lista tem o cabeçalho
(passo 0) e um passo por item; as barras, um passo por linha.

Medidas em unidades 4K, vindas de marca/tokens.json. Quando um número aqui não
é token, ele foi medido nos quadros de referência publicados pelo Primo e está
explicado no comentário (ajuste fino de espaçamento, não identidade).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import skia

from ..tokens import Formato, cor, t
from ..util import falhar
from ..zona_morta import largura_centrada, limites
from .desenho import Quadro, Texto, caixa, camada, encolher, estilo, rgba, scrim, texto


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


@dataclass
class Componente:
    fmt: Formato
    lado: bool = True  # ocupa a coluna esquerda: a câmera abre espaço levando o rosto para a direita
    passos: int = 1
    sons: list = field(default_factory=list)  # [(passo, nome_do_sfx, antecipa: bool)]
    saida_seca: bool = False
    entrada_seca: bool = False
    vivo: bool = False  # tem movimento próprio: o compositor redesenha a cada quadro
    area_viva: tuple | None = None  # (x0, y0, x1, y1) por onde esse movimento passa
    quadro: int | None = None  # quadros desde a entrada, só para o que é vivo; None = quadro final
    so_texto: bool = False  # o QA mede o contraste do texto, não o do desenho

    # --- ajudas comuns ---------------------------------------------------
    @property
    def x0(self) -> float:
        if self.fmt.vertical:
            return limites(self.fmt)["esquerda"]
        return self.fmt.px(t("canvas.coluna_de_texto.x0"))

    @property
    def largura(self) -> float:
        if self.fmt.vertical:
            return limites(self.fmt)["coluna_x"] - self.x0  # o texto desce até a coluna de botões
        return self.fmt.px(t("canvas.coluna_de_texto.largura_max"))

    def topo_centrado(self, altura: float) -> float:
        """Topo de um bloco de `altura` centrado na linha de leitura, dentro da área segura."""
        f = self.fmt
        if f.vertical:
            base = f.h - f.px(t("canvas.area_segura.vertical.base"))
            return max(limites(f)["topo"], base - altura)
        y = f.h * t("canvas.coluna_de_texto.centro_vertical") - altura / 2
        topo = f.px(t("canvas.area_segura.horizontal.topo"))
        base = f.h - f.px(t("canvas.area_segura.horizontal.base"))
        return min(max(y, topo), base - altura)

    def alfa(self, e: float, o: float) -> float:
        return ease(e) * (1 - ease(o))

    def subida(self, e: float) -> float:
        return self.fmt.px(t("movimento.entrada.subida")) * (1 - ease(e))

    def com_scrim(self, q: Quadro, e: list[float], o: float) -> None:
        scrim(q.canvas, self.fmt, self.alfa(e[0], o))

    def quadro_vivo(self):  # pragma: no cover
        """RGBA já multiplicado pelo alfa, do tamanho de `area_viva`, no quadro `self.quadro`."""
        raise NotImplementedError

    def desenhar(self, q: Quadro, e: list[float], o: float) -> None:  # pragma: no cover
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Tag do canal: uma vez, nos primeiros segundos, no canto inferior esquerdo.
# ---------------------------------------------------------------------------
@dataclass
class Tag(Componente):
    texto: str = ""

    def __post_init__(self):
        self.lado = False
        self.texto = self.texto or t("marca.tag_do_video")
        self.tx = texto(self.texto, estilo("tag", self.fmt))
        self.sons = [(0, "entrada", True)]

    def desenhar(self, q, e, o):
        f, c = self.fmt, t("efeitos.caixa_da_tag")
        a = self.alfa(e[0], o)
        dx = -f.px(t("movimento.tag_desliza")) * (1 - ease(e[0]))
        bw, bh = f.px(c["barra"]["w"]), f.px(c["barra"]["h"])
        h = bh + 2 * f.px(c["folga_y"])
        w = f.px(c["folga_x"]) + bw + f.px(c["vao"]) + self.tx.largura + f.px(c["folga_direita"])
        x = max(f.px(c["x"]), limites(f)["esquerda"]) if f.vertical else f.px(c["x"])
        y = (limites(f)["base"] if f.vertical else f.h - f.px(c["base"])) - h
        with camada(q.canvas, f, a, dx=dx, sombra=False):
            caixa(q.canvas, x, y, w, h, f.px(c["raio"]), cor(c["cor"]), c["alfa"])
            bx = x + f.px(c["folga_x"])
            caixa(q.canvas, bx, y + (h - bh) / 2, bw, bh, bw / 2, cor(c["barra"]["cor"]))
            self.tx.pintar(q.canvas, bx + bw + f.px(c["vao"]), y + (h - self.tx.altura) / 2)


# ---------------------------------------------------------------------------
# Palavra-chave: o número, termo ou valor que precisa ficar na cabeça.
# ---------------------------------------------------------------------------
@dataclass
class PalavraChave(Componente):
    label: str = ""
    titulo: str = ""
    sub: str = ""
    dinheiro: bool = False

    def __post_init__(self):
        f = self.fmt
        if not self.titulo:
            falhar("palavra_chave sem `titulo`.")
        self.lb = texto(self.label, estilo("label", f)) if self.label else None
        self.tt = encolher(self.titulo, "titulo", f, self.largura)
        self.sb = texto(self.sub, estilo("sub", f), self.largura) if self.sub else None
        # Espaço entre label e título: 16 px a 4K, medido no quadro de referência.
        self.vao = f.px(16)
        self.altura = sum(p.altura for p in (self.lb, self.tt, self.sb) if p) + (self.vao if self.lb else 0)
        self.sons = [(0, "dinheiro" if self.dinheiro else "entrada", True)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        y = self.topo_centrado(self.altura)
        with camada(q.canvas, self.fmt, self.alfa(e[0], o), dy=self.subida(e[0])):
            if self.lb:
                self.lb.pintar(q.canvas, self.x0, y)
                y += self.lb.altura + self.vao
            self.tt.pintar(q.canvas, self.x0, y)
            y += self.tt.altura
            if self.sb:
                self.sb.pintar(q.canvas, self.x0, y)


# ---------------------------------------------------------------------------
# Lista numerada cumulativa: cabeçalho = a pergunta; itens entram na sua palavra.
# ---------------------------------------------------------------------------
@dataclass
class Lista(Componente):
    titulo: str = ""
    itens: list = field(default_factory=list)

    def __post_init__(self):
        f = self.fmt
        if not 1 <= len(self.itens) <= 5:
            falhar("lista precisa de 1 a 5 itens (~4 palavras cada).")
        self.passos = 1 + len(self.itens)
        self.cab = texto(self.titulo, estilo("label", f)) if self.titulo else None
        self.nums = [texto(f"{i + 1:02d}", estilo("numero_lista", f)) for i in range(len(self.itens))]
        self.larg_num = max(n.largura for n in self.nums)
        # Vão número → item: 0,36 em, medido no quadro de referência (01 · App de desktop).
        self.vao_num = f.px(t("tipo.estilos.item_lista.tamanho")) * 0.36
        larg_item = self.largura - self.larg_num - self.vao_num
        self.txt = [texto(i, estilo("item_lista", f), larg_item) for i in self.itens]
        for i, tx in enumerate(self.txt):
            if tx.p.LongestLine > larg_item or tx.altura > self.nums[i].altura * 1.5:
                falhar(f"item “{self.itens[i]}” quebra em duas linhas: encurte.")
        self.avanco = f.px(t("tipo.estilos.item_lista.tamanho")) * t("tipo.estilos.item_lista.avanco")
        # Cabeçalho → primeiro item: 158 px a 4K (medido).
        self.vao_cab = f.px(158) - self.cab.altura if self.cab else 0
        self.altura = (self.cab.altura + self.vao_cab if self.cab else 0) + self.avanco * (len(self.itens) - 1) + self.txt[0].altura
        self.sons = [(0, "entrada", True)] + [(k, "item", False) for k in range(2, self.passos)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        y0 = self.topo_centrado(self.altura)
        c = q.canvas
        if self.cab:
            with camada(c, self.fmt, self.alfa(e[0], o), dy=self.subida(e[0])):
                self.cab.pintar(c, self.x0, y0)
            y0 += self.cab.altura + self.vao_cab
        apagado = t("movimento.lista_alfa_anteriores") / 255
        for i, (num, tx) in enumerate(zip(self.nums, self.txt)):
            k = i + 1
            if e[k] <= 0:
                continue
            depois = max(e[k + 1:], default=0.0)
            dim = 1 - (1 - apagado) * ease(depois)
            y = y0 + i * self.avanco
            with camada(c, self.fmt, self.alfa(e[k], o) * dim, dy=self.subida(e[k])):
                num.pintar(c, self.x0, y + (tx.base - num.base))
                tx.pintar(c, self.x0 + self.larg_num + self.vao_num, y)


# ---------------------------------------------------------------------------
# Barras: comparação numérica. Valor escrito, barra, leitura e fonte.
# ---------------------------------------------------------------------------
@dataclass
class Barras(Componente):
    label: str = ""
    leitura: str = ""
    linhas: list = field(default_factory=list)  # [{rotulo, valor, fracao}]
    fonte: str = ""

    def __post_init__(self):
        f = self.fmt
        if not 1 <= len(self.linhas) <= 3:
            falhar("barras precisam de 1 a 3 linhas.")
        self.passos = len(self.linhas)
        self.lb = texto(self.label, estilo("label", f)) if self.label else None
        self.le = texto(self.leitura, estilo("leitura", f), self.largura) if self.leitura else None
        self.fo = texto(f"Fonte: {self.fonte}", estilo("fonte_do_dado", f), self.largura) if self.fonte else None
        self.rot = [texto(l["rotulo"], estilo("rotulo_valor", f)) for l in self.linhas]
        self.val = [texto(str(l["valor"]), estilo("valor", f)) for l in self.linhas]
        b = t("efeitos.barra")
        self.bw, self.bh, self.br = f.px(b["w"]), f.px(b["h"]), f.px(b["raio"])
        self.fr = [max(0.0, min(1.0, float(l["fracao"]))) for l in self.linhas]
        # Linha a linha: 470 px a 4K (medido entre “iOS” e “Android”).
        self.avanco = f.px(470)
        self.alt_linha = self.rot[0].altura + self.val[0].altura + f.px(30) + self.bh
        cab = (self.lb.altura if self.lb else 0) + (self.le.altura if self.le else 0)
        self.vao_cab = f.px(70)
        self.altura = cab + self.vao_cab + self.avanco * (len(self.linhas) - 1) + self.alt_linha + (self.fo.altura + f.px(60) if self.fo else 0)
        self.sons = [(0, "entrada", True)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        y = self.topo_centrado(self.altura)
        with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0])):
            if self.lb:
                self.lb.pintar(c, self.x0, y)
                y += self.lb.altura
            if self.le:
                self.le.pintar(c, self.x0, y)
                y += self.le.altura
        y += self.vao_cab
        for i in range(len(self.linhas)):
            if e[i] <= 0:
                continue
            yi = y + i * self.avanco
            with camada(c, f, self.alfa(e[i], o), dy=self.subida(e[i])):
                self.rot[i].pintar(c, self.x0, yi)
                yv = yi + self.rot[i].altura
                self.val[i].pintar(c, self.x0, yv)
                yb = yv + self.val[i].altura + f.px(30)
                caixa(c, self.x0, yb, self.bw, self.bh, self.br, cor("branco"), t("efeitos.barra.alfa_trilho"))
                caixa(c, self.x0, yb, max(self.bh, self.bw * self.fr[i]), self.bh, self.br, cor(t("efeitos.barra.cor")))
        if self.fo:
            yf = y + self.avanco * (len(self.linhas) - 1) + self.alt_linha + f.px(60)
            with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0])):
                self.fo.pintar(c, self.x0, yf)


# ---------------------------------------------------------------------------
# Citação: tweet, manchete, frase de CEO.
# ---------------------------------------------------------------------------
@dataclass
class Citacao(Componente):
    texto: str = ""
    autor: str = ""

    def __post_init__(self):
        f = self.fmt
        # Coluna da citação: 1100 px a 4K; o Primo quebra a frase em linhas curtas.
        larg = f.px(1100)
        self.aspas = texto("“", estilo("citacao", f, tamanho=300, peso="Semibold", cor="destaque", entrelinha=None))
        self.tx = texto(self.texto, estilo("citacao", f), larg)
        if self.tx.altura > f.px(t("tipo.estilos.citacao.tamanho")) * t("tipo.estilos.citacao.entrelinha") * t("tipo.estilos.citacao.linhas_max") * 1.05:
            falhar("citação passa de 4 linhas: corte para o trecho que importa.")
        self.au = texto(f"— {self.autor}", estilo("label", f)) if self.autor else None
        # As aspas da Clash têm muito espaço acima do glifo: recorta 45% da caixa.
        self.alt_aspas = self.aspas.altura * 0.55
        self.altura = self.alt_aspas + self.tx.altura + (f.px(30) + self.au.altura if self.au else 0)
        self.sons = [(0, "entrada", True)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        y = self.topo_centrado(self.altura)
        with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0])):
            self.aspas.pintar(c, self.x0 - f.px(6), y - self.aspas.altura * 0.18)
            y += self.alt_aspas
            self.tx.pintar(c, self.x0, y)
            y += self.tx.altura + f.px(30)
            if self.au:
                self.au.pintar(c, self.x0, y)


# ---------------------------------------------------------------------------
# Versus: A × B com 2–3 pontos de cada lado.
# ---------------------------------------------------------------------------
@dataclass
class Versus(Componente):
    a: str = ""
    b: str = ""
    pontos_a: list = field(default_factory=list)
    pontos_b: list = field(default_factory=list)
    marcadores: bool = False  # True: marcador do lado A em positivo e do B em negativo

    def __post_init__(self):
        f = self.fmt
        self.ta = texto(self.a, estilo("versus_titulo", f))
        self.tb = texto(self.b, estilo("versus_titulo", f))
        self.vs = texto("vs", estilo("label", f, caixa=None))
        # Colunas: B começa 794 px depois de A; o “vs” a 665 px (medido).
        self.dx_b, self.dx_vs = f.px(794), f.px(665)
        larg = self.dx_b - f.px(60)
        self.pa = [texto(p, estilo("versus_ponto", f), larg) for p in self.pontos_a]
        self.pb = [texto(p, estilo("versus_ponto", f), larg) for p in self.pontos_b]
        self.avanco = f.px(t("tipo.estilos.versus_ponto.tamanho")) * t("tipo.estilos.versus_ponto.avanco")
        self.vao = f.px(192) - self.ta.altura  # título → primeiro ponto (medido)
        n = max(len(self.pa), len(self.pb), 1)
        self.altura = self.ta.altura + self.vao + self.avanco * (n - 1) + (self.pa or self.pb)[0].altura
        self.sons = [(0, "entrada", True)]

    def _pontos(self, c, x, y, pontos, cor_marcador):
        mark = estilo("versus_ponto", self.fmt, cor=cor_marcador) if cor_marcador else estilo("versus_ponto", self.fmt)
        bolinha = texto("·", mark)
        for i, p in enumerate(pontos):
            yi = y + i * self.avanco
            bolinha.pintar(c, x, yi)
            p.pintar(c, x + bolinha.largura + self.fmt.px(14), yi)

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        y = self.topo_centrado(self.altura)
        with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0])):
            self.ta.pintar(c, self.x0, y)
            self.tb.pintar(c, self.x0 + self.dx_b, y)
            self.vs.pintar(c, self.x0 + self.dx_vs, y + self.ta.base - self.vs.base)
            yp = y + self.ta.altura + self.vao
            self._pontos(c, self.x0, yp, self.pa, cor("positivo") if self.marcadores else None)
            self._pontos(c, self.x0 + self.dx_b, yp, self.pb, cor("negativo") if self.marcadores else None)


# ---------------------------------------------------------------------------
# Código: snippet curto (≤ 6 linhas). Se o código importa mais que o rosto, use tela.
# ---------------------------------------------------------------------------
@dataclass
class Codigo(Componente):
    arquivo: str = ""
    linhas: list = field(default_factory=list)

    def __post_init__(self):
        f = self.fmt
        if not 1 <= len(self.linhas) <= t("tipo.estilos.codigo.linhas_max"):
            falhar("código precisa de 1 a 6 linhas.")
        p = t("efeitos.painel_codigo")
        self.folga = f.px(p["folga"])
        self.arq = texto(self.arquivo, estilo("codigo_arquivo", f)) if self.arquivo else None
        com = estilo("codigo", f, cor="apagado")
        nor = estilo("codigo", f)
        self.lin = []
        for l in self.linhas:
            comentario = l.lstrip().startswith(("//", "#", "--"))
            self.lin.append(texto(l if l else " ", com if comentario else nor))
        self.avanco = f.px(t("tipo.estilos.codigo.tamanho")) * t("tipo.estilos.codigo.avanco")
        self.w = self.largura
        if max(x.largura for x in self.lin) > self.w - 2 * self.folga:
            falhar("linha de código larga demais para o painel: quebre ou encurte.")
        self.vao_arq = f.px(34)
        self.h = 2 * self.folga + (self.arq.altura + self.vao_arq if self.arq else 0) + self.avanco * (len(self.lin) - 1) + self.lin[0].altura
        self.altura = self.h
        self.sons = [(0, "entrada", True), (0, "codigo", False)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        p = t("efeitos.painel_codigo")
        y = self.topo_centrado(self.altura)
        with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0]), sombra=False):
            caixa(c, self.x0, y, self.w, self.h, f.px(p["raio"]), cor(p["cor"]), p["alfa"])
            yy = y + self.folga
            if self.arq:
                self.arq.pintar(c, self.x0 + self.folga, yy)
                yy += self.arq.altura + self.vao_arq
            for i, l in enumerate(self.lin):
                l.pintar(c, self.x0 + self.folga, yy + i * self.avanco)


# ---------------------------------------------------------------------------
# Capítulo: número grande no destaque, PARTE, filete que cresce e o título.
# ---------------------------------------------------------------------------
@dataclass
class Capitulo(Componente):
    numero: int = 1
    titulo: str = ""

    def __post_init__(self):
        f = self.fmt
        self.lb = texto("PARTE", estilo("label", f))
        self.nu = texto(f"{int(self.numero):02d}", estilo("capitulo_numero", f))
        self.tt = encolher(self.titulo, "titulo", f, self.largura, linhas_max=2)
        fl = t("efeitos.filete_capitulo")
        self.fw, self.fh = f.px(fl["w"]), f.px(fl["h"])
        self.vao = f.px(40)
        self.altura = self.lb.altura + self.nu.altura * 0.86 + self.vao + self.fh + self.vao + self.tt.altura
        self.sons = []  # a virada de capítulo tem o whoosh da trilha, sem som de texto

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        y = self.topo_centrado(self.altura)
        with camada(c, f, self.alfa(e[0], o), dy=self.subida(e[0])):
            self.lb.pintar(c, self.x0, y)
            y += self.lb.altura
            self.nu.pintar(c, self.x0 - f.px(8), y - self.nu.altura * 0.1)
            y += self.nu.altura * 0.86 + self.vao
            caixa(c, self.x0, y, max(self.fh, self.fw * ease(e[0])), self.fh, self.fh / 2, cor(t("efeitos.filete_capitulo.cor")))
            y += self.fh + self.vao
            self.tt.pintar(c, self.x0, y)


# ---------------------------------------------------------------------------
# Tela cheia: a frase que fecha o vídeo. Fundo Tinta, corte seco.
# ---------------------------------------------------------------------------
@dataclass
class TelaCheia(Componente):
    label: str = ""
    linhas: list = field(default_factory=list)
    destaque: int = -1

    def __post_init__(self):
        f = self.fmt
        self.lado = False
        self.entrada_seca = True
        self.saida_seca = True
        if not 1 <= len(self.linhas) <= 2:
            falhar("tela cheia tem 1 ou 2 linhas.")
        larg = f.w - 2 * self.x0
        self.lb = texto(self.label, estilo("label", f)) if self.label else None
        self.ln = []
        for i, l in enumerate(self.linhas):
            c = "destaque" if i == (self.destaque % len(self.linhas)) else "branco"
            tx = texto(l, estilo("tela_cheia_linha", f, cor=c), larg)
            if tx.altura > f.px(t("tipo.estilos.tela_cheia_linha.tamanho")) * 1.6:
                falhar(f"linha “{l}” quebra: encurte.")
            self.ln.append(tx)
        self.vao = f.px(30)
        self.altura = (self.lb.altura + self.vao if self.lb else 0) + sum(x.altura for x in self.ln)
        self.sons = [(0, "tela_cheia", False)]

    def desenhar(self, q, e, o):
        c, f = q.canvas, self.fmt
        if o >= 1:
            return
        caixa(c, 0, 0, f.w, f.h, 0, cor("tinta"))
        y = (f.h - self.altura) / 2
        with camada(c, f, ease(e[0]), dy=self.subida(e[0]), sombra=False):
            if self.lb:
                self.lb.pintar(c, self.x0, y)
                y += self.lb.altura + self.vao
            for l in self.ln:
                l.pintar(c, self.x0, y)
                y += l.altura


# ---------------------------------------------------------------------------
# Linha do tempo (eras): anteriores apagadas, atual em destaque, futuras ocultas.
# ---------------------------------------------------------------------------
@dataclass
class Eras(Componente):
    eras: list = field(default_factory=list)  # [{rotulo, titulo}]

    def __post_init__(self):
        f = self.fmt
        if not 2 <= len(self.eras) <= 5:
            falhar("linha do tempo precisa de 2 a 5 eras.")
        self.passos = len(self.eras)
        self.rx = f.px(70)
        self.rot = [texto(x["rotulo"], estilo("label", f)) for x in self.eras]
        self.rot_apag = [texto(x["rotulo"], estilo("label", f, cor="branco")) for x in self.eras]
        self.tit = [texto(x["titulo"], estilo("item_lista", f), self.largura - self.rx) for x in self.eras]
        self.avanco = f.px(250)
        self.altura = self.avanco * (len(self.eras) - 1) + self.rot[0].altura + self.tit[0].altura
        self.sons = [(0, "entrada", True)] + [(k, "item", False) for k in range(1, self.passos)]

    def desenhar(self, q, e, o):
        self.com_scrim(q, e, o)
        c, f = q.canvas, self.fmt
        y0 = self.topo_centrado(self.altura)
        apagado = t("movimento.lista_alfa_anteriores") / 255
        atual = max((k for k in range(self.passos) if e[k] > 0), default=0)
        cx = self.x0 + f.px(14)
        dot = f.px(14)
        if atual > 0:
            topo = y0 + self.rot[0].altura / 2
            fim = y0 + self.rot[0].altura / 2 + self.avanco * (atual - 1 + ease(e[atual]))
            with camada(c, f, (1 - ease(o)) * apagado, sombra=False):
                caixa(c, cx - f.px(2), topo, f.px(4), fim - topo, f.px(2), cor("branco"))
        for k in range(self.passos):
            if e[k] <= 0:
                continue
            y = y0 + k * self.avanco
            passado = k < atual
            dim = 1 - (1 - apagado) * (ease(e[atual]) if passado else 0)
            with camada(c, f, self.alfa(e[k], o) * dim, dy=self.subida(e[k])):
                caixa(c, cx - dot, y + self.rot[k].altura / 2 - dot, 2 * dot, 2 * dot, dot, cor("branco") if passado else cor("destaque"))
                (self.rot_apag if passado else self.rot)[k].pintar(c, self.x0 + self.rx, y)
                self.tit[k].pintar(c, self.x0 + self.rx, y + self.rot[k].altura)


# ---------------------------------------------------------------------------
# Legenda queimada (16:9 em trecho de áudio ruim; vertical sempre).
# ---------------------------------------------------------------------------
def centro_da_legenda(fmt: Formato) -> float:
    return fmt.h * 0.64  # Reels de câmera: altura do peito


def largura_da_legenda(fmt: Formato, centro: float | None = None) -> float:
    """No vertical, a largura livre naquela altura: ao lado dos botões do app ela é menor."""
    if not fmt.vertical:
        return fmt.w - 2 * fmt.px(400)
    meia_faixa = fmt.h * t("reels_avatar.legenda_altura_faixa") / 2
    return largura_centrada(fmt, (centro_da_legenda(fmt) if centro is None else centro) + meia_faixa)


def legenda(fmt: Formato, palavras: list[str], ativa: int | None, espaco: float = 0.0,
            largura: float | None = None) -> Texto:
    """`espaco`: folga extra entre palavras, em fração do corpo (a Clash em caixa alta cola)."""
    nome = "legenda_vertical" if fmt.vertical else "legenda"
    e = estilo(nome, fmt)
    trechos = []
    for i, p in enumerate(palavras):
        c = cor("destaque") if i == ativa else None
        trechos.append((p + (" " if i < len(palavras) - 1 and not espaco else ""), e, c))
        if espaco and i < len(palavras) - 1:
            trechos.append((" ", replace(e, tracking=e.tracking + espaco * e.tamanho), c))
    larg = largura_da_legenda(fmt) if largura is None else largura
    if fmt.vertical:  # palavra mais larga que a área livre encolhe; nunca parte no meio
        maior = max(Texto([(p, e, None)]).largura for p in palavras)
        if maior > larg:
            k = larg / maior * 0.99
            trechos = [(p, replace(s, tamanho=s.tamanho * k, tracking=s.tracking * k), c) for p, s, c in trechos]
    return Texto(trechos, larg, centro=True)


def pintar_legenda(q: Quadro, tx: Texto, *, centro_vertical: float | None = None) -> None:
    f = q.fmt
    if centro_vertical is not None:
        y = centro_vertical - tx.altura / 2
    elif f.vertical:
        y = centro_da_legenda(f) - tx.altura / 2
    else:
        y = f.h - f.px(t("canvas.area_segura.horizontal.base")) - tx.altura
    with camada(q.canvas, f, 1.0):
        tx.pintar(q.canvas, (f.w - tx.p.Width) / 2, y)


TIPOS = {
    "tag": Tag,
    "palavra_chave": PalavraChave,
    "lista": Lista,
    "barras": Barras,
    "citacao": Citacao,
    "versus": Versus,
    "codigo": Codigo,
    "capitulo": Capitulo,
    "tela_cheia": TelaCheia,
    "eras": Eras,
}


def criar(tipo: str, fmt: Formato, props: dict) -> Componente:
    if tipo not in TIPOS:
        falhar(f"tipo de gráfico desconhecido: {tipo}. Tipos: {', '.join(TIPOS)}")
    return TIPOS[tipo](fmt=fmt, **props)
