"""Cenas prontas do perfil reels-avatar; nada aqui lança navegador ou renderer externo."""

from __future__ import annotations

import math
import os
import subprocess
import tempfile
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .fala import Busca, editada
from .tokens import cor, t
from .util import aviso, falhar, ffmpeg, ok, programa, video_info
from .zona_morta import Fiscal, cabe, limites

TIPOS = {"dividida_avatar", "dividida_broll", "ilustracao", "avatar_com_elementos", "camera_quadrada"}
COM_AVATAR = {"dividida_avatar", "avatar_com_elementos", "camera_quadrada"}
ORIGENS = {"captura_real", "imagem_real", "hyperframes", "blender", "kit_nolan"}
IMAGENS = {".png", ".jpg", ".jpeg"}
VIDEOS = {".mp4", ".mov"}
_FORMATOS_COM_ALFA = ("yuva", "gbrap", "rgba", "bgra", "argb", "abgr")


@dataclass(frozen=True)
class Cena:
    ini: int
    fim: int
    tipo: str
    painel: Path
    origem: str
    corpo: Path | None
    inicio_corpo: float
    centro_x: float
    motivo_3d: str | None = None
    sons: tuple = ()  # (quadro da linha, chave de audio.sfx.acoes)
    rosto: tuple | None = None  # área protegida do take, em frações [x, y, largura, altura]
    janela: dict | None = None  # câmera quadrada: posição no canvas, deslize e recorte do take
    sangra: bool = False  # filmagem ou cena 3D que ocupa o quadro todo: pode passar pela zona morta
    legenda_y: float | None = None  # centro da legenda no rosto cheio, em fração da altura (None = padrão)

    @property
    def tem_avatar(self) -> bool:
        return self.tipo in COM_AVATAR


def _numero(v, nome, minimo, maximo):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        falhar(f"{nome}: use um número.")
    if not minimo <= v <= maximo:
        falhar(f"{nome}: use {minimo} a {maximo}.")
    return float(v)


def _arquivo(ep, valor, nome, sufixos):
    if not isinstance(valor, str) or not valor.strip():
        falhar(f"{nome}: indique um arquivo local.")
    p = ep.caminho(valor)
    if not p.is_file() or p.suffix.lower() not in sufixos:
        falhar(f"{nome}: arquivo ausente ou formato não aceito ({p.name}).")
    return p


def _area_rosto(v, nome) -> tuple | None:
    """Cada look enquadra o rosto num lugar; a cena pode declarar o seu."""
    if v is None:
        return None
    if not isinstance(v, list) or len(v) != 4:
        falhar(f"{nome}.area_rosto: use [x, y, largura, altura] em frações do quadro.")
    x, y, dx, dy = (_numero(n, f"{nome}.area_rosto", 0, 1) for n in v)
    lmin, amin = t("reels_avatar.area_rosto_minima")
    if dx < lmin or dy < amin or x + dx > 1 or y + dy > 1:
        falhar(f"{nome}.area_rosto: precisa caber no quadro e ter ao menos {lmin}x{amin}.")
    return x, y, dx, dy


def _janela(v, nome, fmt) -> dict:
    """Câmera quadrada: {x, y, lado, recorte: [x, y, lado], de_x?, de_y?, desliza_s?}, em px do canvas."""
    c = t("reels_avatar.camera_quadrada")
    obrig, opc = {"x", "y", "lado", "recorte"}, {"de_x", "de_y", "desliza_s"}
    if not isinstance(v, dict) or not obrig <= set(v) or set(v) - obrig - opc:
        falhar(f"{nome}.janela: use x, y, lado, recorte: [x, y, lado] e, se deslizar, de_x, de_y e desliza_s.")
    lado = _numero(v["lado"], f"{nome}.janela.lado", c["lado_min"], c["lado_max"])
    z, piso = limites(fmt), fmt.h * t("reels_avatar.legenda_centro_rosto_cheio") - c["folga_legenda"]
    pos = {}
    for k, base in (("x", "x"), ("y", "y"), ("de_x", "x"), ("de_y", "y")):
        minimo, maximo = (z["esquerda"], z["direita"] - lado) if base == "x" else (z["topo"], piso - lado)
        pos[k] = _numero(v.get(k, v[base]), f"{nome}.janela.{k}", minimo, maximo)
    for p in np.linspace(0, 1, 21):  # o deslize inteiro, não só as pontas
        x, y = (pos[f"de_{k}"] + (pos[k] - pos[f"de_{k}"]) * p for k in "xy")
        if not cabe(fmt, x, y, x + lado, y + lado):
            falhar(f"{nome}.janela: a câmera entra na coluna de botões do Instagram; abaixo de "
                   f"y {z['coluna_y']:.0f} ela termina até x {z['coluna_x']:.0f}.")
    r = v["recorte"]
    if not isinstance(r, list) or len(r) != 3:
        falhar(f"{nome}.janela.recorte: use [x, y, lado] no take 9:16.")
    rl = _numero(r[2], f"{nome}.janela.recorte", c["lado_min"], fmt.w)
    rx = _numero(r[0], f"{nome}.janela.recorte", 0, fmt.w - rl)
    ry = _numero(r[1], f"{nome}.janela.recorte", 0, fmt.h - rl)
    return {**pos, "lado": lado, "recorte": (rx, ry, rl),
            "desliza_s": _numero(v.get("desliza_s", c["desliza_s"]), f"{nome}.janela.desliza_s", 0.2, 2)}


def planejar(ep) -> list[Cena]:
    if not ep.avatar_vertical:
        falhar("cenas_avatar só existe no formato explícito reels-avatar.")
    spec = ep.spec()
    if spec.get("telas") or spec.get("enfases") or spec.get("capitulos"):
        falhar("No reels-avatar, trocas de tela são em cenas_avatar; não use telas, ênfases ou capítulos.")
    # Os componentes antigos ocupam o quadro todo ou a área do rosto. A faixa
    # de legendas é nativa neste perfil; não permita gráficos antigos por cima.
    if spec.get("graficos") or ("tag" in spec and spec["tag"] is not False):
        falhar("No reels-avatar, use o painel da cena; não sobreponha gráficos/tag do formato antigo.")
    if ep.cfg.get("cor", "nenhuma") != "nenhuma":
        falhar("O avatar e as cenas não recebem grade. Use cor: nenhuma.")
    corte = ep.corte()
    fps = ep.fmt.fps
    if corte.fps != fps or corte.total <= 0:
        falhar("O corte do reels-avatar deve existir no fps da entrega.")
    if corte.total / fps > t("entrega.reels_shorts.max_s"):
        falhar("O reels-avatar passou do máximo de duração dos Reels.")
    itens = spec.get("cenas_avatar")
    if not isinstance(itens, list) or not itens:
        falhar("Falta a lista cenas_avatar em spec.yaml.")
    palavras = editada(ep)
    busca = Busca(palavras)
    entradas = []
    for n, it in enumerate(itens, 1):
        nome = f"cena {n}"
        if not isinstance(it, dict):
            falhar(f"{nome}: use um objeto em cenas_avatar.")
        extras = set(it) - {"em", "inicio", "tipo", "painel", "origem", "avatar", "broll",
                             "inicio_corpo_s", "centro_avatar_x", "motivo_3d", "antecipa_s", "sons", "area_rosto", "janela", "legenda_y", "sangra"}
        if extras:
            falhar(f"{nome}: campos desconhecidos: {', '.join(sorted(map(str, extras)))}.")
        tipo, origem = it.get("tipo"), it.get("origem")
        if not isinstance(tipo, str) or tipo not in TIPOS:
            falhar(f"{nome}: tipo inválido; não existe avatar sozinho em tela cheia.")
        if not isinstance(origem, str) or origem not in ORIGENS:
            falhar(f"{nome}: declare a origem do painel ({', '.join(sorted(ORIGENS))}).")
        motivo = it.get("motivo_3d")
        if motivo is not None and (origem not in {"hyperframes", "blender"} or
                                   not isinstance(motivo, str) or not motivo.strip()):
            falhar(f"{nome}: motive o 3D do objeto ilustrado, somente em HyperFrames/Blender.")
        if origem == "blender" and not motivo:
            falhar(f"{nome}: Blender só para objeto ilustrado reutilizável, com motivo_3d.")
        if n == 1:
            if it.get("inicio") is not True or "em" in it or "antecipa_s" in it:
                falhar("A primeira cena deve começar no quadro zero: inicio: true, sem em nem antecipa_s.")
            q = 0
        else:
            em = it.get("em")
            if "inicio" in it or not isinstance(em, str) or not em.strip():
                falhar(f"{nome}: use uma âncora em: com frase literal da fala.")
            idx, _ = busca.achar(em, (entradas[-1]["ini"] + 1) / fps, nome)
            antecipa = _numero(it.get("antecipa_s", 0), f"{nome}.antecipa_s", 0, t("reels_avatar.antecipa_max_s"))
            q = round((palavras[idx]["i"] - antecipa) * fps)
            # O corte adiantado usa o silêncio antes da frase; nunca entra na palavra anterior.
            if antecipa and idx and q < math.ceil(palavras[idx - 1]["f"] * fps - 1e-6):
                falhar(f"{nome}: antecipa_s leva o corte para dentro de “{palavras[idx - 1]['p']}”; use menos.")
            if not entradas[-1]["ini"] < q < corte.total:
                falhar(f"{nome}: âncora fora de ordem ou do corte.")
        if "area_rosto" in it and tipo != "avatar_com_elementos":
            falhar(f"{nome}: area_rosto só existe em avatar_com_elementos.")
        rosto = _area_rosto(it.get("area_rosto"), nome)
        legenda_y = None
        if "legenda_y" in it:
            if not rosto:
                falhar(f"{nome}: legenda_y só existe em avatar_com_elementos com area_rosto declarada.")
            legenda_y = _numero(it["legenda_y"], f"{nome}.legenda_y", *t("reels_avatar.legenda_y_limites"))
            folga = t("reels_avatar.legenda_altura_faixa") / 2
            if rosto[1] - folga < legenda_y < rosto[1] + rosto[3] + folga:
                falhar(f"{nome}.legenda_y: a legenda cairia sobre o rosto (area_rosto).")
        if ("janela" in it) != (tipo == "camera_quadrada"):
            falhar(f"{nome}: janela é obrigatória em camera_quadrada e só existe nela.")
        if tipo == "camera_quadrada" and "centro_avatar_x" in it:
            falhar(f"{nome}: na câmera quadrada o enquadramento vem de janela.recorte.")
        if tipo in COM_AVATAR:
            if "broll" in it:
                falhar(f"{nome}: cena com avatar não leva broll.")
            corpo = _arquivo(ep, it.get("avatar"), f"{nome}.avatar", VIDEOS)
        elif tipo == "dividida_broll":
            if "avatar" in it or "centro_avatar_x" in it:
                falhar(f"{nome}: use só broll próprio em dividida_broll.")
            corpo = _arquivo(ep, it.get("broll"), f"{nome}.broll", VIDEOS)
        else:
            if {"avatar", "broll", "inicio_corpo_s", "centro_avatar_x"} & set(it):
                falhar(f"{nome}: ilustração cheia não leva avatar nem b-roll embaixo.")
            corpo = None
        sufixos = IMAGENS | VIDEOS
        if tipo == "avatar_com_elementos":
            sufixos = {".png", ".mov"}
        painel = _arquivo(ep, it.get("painel"), f"{nome}.painel", sufixos)
        sangra = it.get("sangra", False)
        if not isinstance(sangra, bool) or (sangra and origem not in {"captura_real", "imagem_real", "blender"}):
            falhar(f"{nome}: sangra: true é só para filmagem, imagem real ou cena 3D que ocupa o quadro todo.")
        entradas.append(dict(sangra=sangra, ini=q, tipo=tipo, painel=painel, origem=origem, corpo=corpo,
                             inicio_corpo=_numero(it.get("inicio_corpo_s", 0), f"{nome}.inicio_corpo_s",
                                                  0, t("entrega.reels_shorts.max_s")),
                             centro_x=_numero(it.get("centro_avatar_x", 0.5), f"{nome}.centro_avatar_x", 0, 1),
                             motivo_3d=motivo, sons=it.get("sons"), rosto=rosto, legenda_y=legenda_y,
                             janela=_janela(it["janela"], nome, ep.fmt) if "janela" in it else None))
    if entradas[0]["tipo"] not in COM_AVATAR or entradas[-1]["tipo"] not in COM_AVATAR:
        falhar("O gancho e o fechamento precisam de uma cena com avatar (dividida, com elementos ou câmera quadrada).")
    cenas = []
    for i, it in enumerate(entradas):
        fim = entradas[i + 1]["ini"] if i + 1 < len(entradas) else corte.total
        it["sons"] = _sons(it["sons"], f"cena {i + 1}", it["ini"], fim, fps)
        cenas.append(Cena(fim=fim, **it))
    return cenas


def _sons(lista, nome, ini, fim, fps) -> tuple:
    """Sons de ação visível no painel, no relógio da própria cena."""
    if lista is None:
        return ()
    acoes, maximo = t("audio.sfx.acoes"), t("reels_avatar.sons_por_cena_max")
    if not isinstance(lista, list) or len(lista) > maximo:
        falhar(f"{nome}.sons: use uma lista de até {maximo} ações.")
    out = []
    for s in lista:
        if not isinstance(s, dict) or set(s) != {"som", "aos_s"} or s["som"] not in acoes:
            falhar(f"{nome}.sons: cada item é {{som, aos_s}}, com som em: {', '.join(sorted(acoes))}.")
        q = ini + round(_numero(s["aos_s"], f"{nome}.sons.aos_s", 0, t("entrega.reels_shorts.max_s")) * fps)
        if q >= fim:
            falhar(f"{nome}.sons: {s['som']} em {s['aos_s']} s passa do fim da cena.")
        out.append((q, s["som"]))
    return tuple(out)


def _rgb_tinta() -> str:
    return "0x" + "".join(f"{c:02x}" for c in cor("tinta"))


class _Quadros:
    """Lê mídia local em ordem no fps de entrega, sem áudio e sem congelar arquivo curto."""

    def __init__(self, caminho: Path, w: int, h: int, fps: int, *, caixa="conter", centro_x=0.5,
                 alfa=False, limite_q=None):
        self.w, self.h, self.canais = w, h, 4 if alfa else 3
        self.p, self.q, self.img, self.proc = caminho, -1, None, None
        pix = "rgba" if alfa else "rgb24"
        self.estatica = caminho.suffix.lower() in IMAGENS
        if alfa:
            inf = video_info(caminho)
            if (not self.estatica and inf["codec"] != "prores") or not (inf["pix_fmt"] or "").startswith(_FORMATOS_COM_ALFA):
                falhar(f"{caminho.name}: overlay precisa de PNG com alfa ou MOV ProRes com alfa real.")
            if (inf["w"], inf["h"]) != (w, h):
                falhar(f"{caminho.name}: overlay precisa do canvas {w}x{h}.")
        if caixa == "cobrir":
            filtros = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                       f"crop={w}:{h}:(iw-ow)*{centro_x:.6f}:(ih-oh)/2")
        else:
            filtros = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                       f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color={_rgb_tinta()}")
        if alfa:
            # A camada foi feita no canvas final: nunca achate o alfa nem crie um fundo.
            filtros = "null"
        else:
            filtros += f",format={pix}"
        if self.estatica:
            r = ffmpeg("-threads", "1", "-i", caminho, "-an", "-filter_threads", "1", "-vf", filtros, "-frames:v", "1",
                       "-f", "rawvideo", "-pix_fmt", pix, "-")
            self.img = self._decodificar(r.stdout)
        else:
            limite = ["-frames:v", str(limite_q)] if limite_q is not None else []
            self.proc = subprocess.Popen(
                [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin",
                 "-threads", "1", "-i", str(caminho), "-an", "-filter_threads", "1",
                 "-vf", f"fps={fps},{filtros}", *limite, "-f", "rawvideo", "-pix_fmt", pix, "-"],
                stdout=subprocess.PIPE,
            )

    def _decodificar(self, bytes_: bytes) -> np.ndarray:
        if len(bytes_) != self.w * self.h * self.canais:
            falhar(f"{self.p.name}: arquivo curto, ilegível ou de canvas incorreto.")
        return np.frombuffer(bytes_, dtype=np.uint8).reshape(self.h, self.w, self.canais)

    def quadro(self, q: int) -> np.ndarray:
        if self.estatica:
            return self.img
        if q < self.q:
            falhar(f"{self.p.name}: tentativa de retroceder a leitura visual.")
        while self.q < q:
            bloco = self.proc.stdout.read(self.w * self.h * self.canais)
            if not bloco:
                falhar(f"{self.p.name}: arquivo termina antes do quadro {q + 1}.")
            self.img = self._decodificar(bloco)
            self.q += 1
        return self.img

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.proc is not None:
            self.proc.stdout.close()
            if self.proc.poll() is None:
                self.proc.terminate()
            self.proc.wait()


def _fundir_overlay(base: np.ndarray, overlay: np.ndarray, rosto=None):
    a = overlay[..., 3]
    if not np.any(a):
        falhar("Um quadro do overlay ficou vazio e deixaria o avatar sozinho.")
    if np.all(a):
        falhar("Overlay totalmente opaco: a cena de rosto precisa de transparência.")
    # Só blocos leves ao redor podem ocupar o canvas. A região de rosto é
    # uma proteção mínima do modelo, não substitui revisão do take em movimento.
    x, y, dx, dy = rosto or t("reels_avatar.area_rosto_protegida")
    h, w = a.shape
    if np.any(a[round(y * h):round((y + dy) * h), round(x * w):round((x + dx) * w)]):
        falhar("O overlay ocupa a área reservada para olhos, nariz e boca. Redesenhe em volta.")
    ids = a > 0
    peso = a[ids, None].astype(np.float32) / 255
    base[ids] = np.rint(overlay[..., :3][ids] * peso + base[ids] * (1 - peso)).astype(np.uint8)


class _CameraQuadrada:
    """Põe o rosto do take 9:16 num quadrado de canto arredondado, com deslize opcional."""

    def __init__(self, janela: dict, w: int, h: int, fps: int):
        self.j, self.w, self.h, self.fps = janela, w, h, fps
        self.c = t("reels_avatar.camera_quadrada")
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.xx, self.yy = xx + 0.5, yy + 0.5
        self.pos, self.mascaras = None, None

    def _distancia(self, x, y, lado, raio):
        """Distância com sinal até a borda do quadrado arredondado (negativa por dentro)."""
        m = lado / 2
        dx, dy = np.abs(self.xx - x - m) - m + raio, np.abs(self.yy - y - m) - m + raio
        return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - raio

    def posicao(self, n: int) -> tuple[float, float]:
        j = self.j
        p = min(1.0, n / (j["desliza_s"] * self.fps))
        e = 4 * p**3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2
        return j["de_x"] + (j["x"] - j["de_x"]) * e, j["de_y"] + (j["y"] - j["de_y"]) * e

    def aplicar(self, painel: np.ndarray, take: np.ndarray, n: int) -> np.ndarray:
        import cv2

        c, lado = self.c, self.j["lado"]
        x, y = self.posicao(n)
        if (x, y) != self.pos:
            d = self._distancia(x, y, lado, c["raio"])
            ds = self._distancia(x, y + c["sombra_desce"], lado, c["raio"])
            s = np.clip(1 - ds / c["sombra_raio"], 0, 1)
            self.mascaras = (np.clip(0.5 - d, 0, 1)[..., None], np.clip(0.5 - d - c["borda"], 0, 1)[..., None],
                             (s * s * (3 - 2 * s) * c["sombra"])[..., None])
            self.pos = (x, y)
        fora, dentro, sombra = self.mascaras
        rx, ry, rl = self.j["recorte"]
        k = lado / rl
        # Reduzir com filtro de área primeiro evita serrilhado; o resto é só translação subpixel.
        ix, iy, il = int(round(rx)), int(round(ry)), int(round(rl))
        menor = cv2.resize(take[iy:iy + il, ix:ix + il], (round(lado), round(lado)),
                           interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        rosto = cv2.warpAffine(menor, np.float32([[1, 0, x], [0, 1, y]]), (self.w, self.h),
                               flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out = painel.astype(np.float32)
        out *= 1 - sombra
        out += (np.float32(cor(c["cor_borda"])) - out) * fora
        out += (rosto - out) * dentro
        return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def invasoes(ep, cenas) -> list[tuple[int, str]]:
    """Painéis que põem conteúdo na zona morta do Instagram: [(nº da cena, onde e quando)]."""
    fmt, fps = ep.fmt, int(ep.fmt.fps)
    passo = max(1, round(t("canvas.zona_morta_vertical.fiscal.a_cada_s") * fps))
    out = []
    for n, cena in enumerate(cenas, 1):
        if cena.sangra:
            continue
        alt = round(fmt.h * t("reels_avatar.legenda_centro_divisao")) if cena.tipo.startswith("dividida_") else fmt.h
        fiscal, dur = Fiscal(fmt, alt), cena.fim - cena.ini
        with _Quadros(cena.painel, fmt.w, alt, fps, alfa=cena.tipo == "avatar_com_elementos", limite_q=dur) as painel:
            for q in sorted({*range(0, dur, passo), dur - 1}) if not painel.estatica else (0,):
                onde = fiscal.invasao(painel.quadro(q))
                if onde:
                    out.append((n, f"{cena.painel.name} aos {q / fps:.1f} s, {onde}"))
                    break
    return out


def _exigir_zona_livre(ep, cenas):
    ruins = invasoes(ep, cenas)
    if ruins:
        falhar("Conteúdo na zona morta do Instagram. Redesenhe o painel dentro da área livre:\n"
               + "\n".join(f"  cena {n}: {onde}" for n, onde in ruins))


def quadros(ep, cenas):
    """Devolve quadro, imagem gravável, centro e altura máxima da legenda."""
    corte, fmt = ep.corte(), ep.fmt
    w, h, fps = fmt.w, fmt.h, int(fmt.fps)
    from .compositor import centro_legenda

    faixa_meio = t("reels_avatar.legenda_centro_divisao")
    altura_faixa = t("reels_avatar.legenda_altura_faixa")
    # Painel e corpo se encontram na divisa; a legenda fica centrada nela, sobre os dois.
    divisa = round(h * faixa_meio)
    for cena in cenas:
        ini_fonte = corte.linha_para_fonte(cena.ini)
        inicio_corpo = round(cena.inicio_corpo * fps)
        dividida = cena.tipo.startswith("dividida_")
        elementos = cena.tipo == "avatar_com_elementos"
        duracao = cena.fim - cena.ini
        with ExitStack() as pilha:
            painel = pilha.enter_context(
                _Quadros(cena.painel, w, divisa if dividida else h, fps,
                         alfa=elementos, limite_q=duracao))
            corpo = None
            camera = _CameraQuadrada(cena.janela, w, h, fps) if cena.janela else None
            if cena.corpo:
                inf = video_info(cena.corpo)
                if cena.tem_avatar:
                    proporcao = 16 / 9 if dividida else 9 / 16
                    if not math.isclose(inf["w"] / inf["h"], proporcao, rel_tol=0.015):
                        falhar(f"{cena.corpo.name}: avatar dividido pede 16:9; rosto cheio com elementos e câmera quadrada pedem 9:16.")
                    if abs(inf["fps"] - fps) > 0.01:
                        falhar(f"{cena.corpo.name}: clipe do avatar deve ter {fps} fps para preservar a sincronia.")
                fim_corpo = corte.linha_para_fonte(cena.fim - 1) - ini_fonte + 1 if cena.tem_avatar else duracao
                corpo = pilha.enter_context(_Quadros(cena.corpo, w, h - divisa if dividida else h,
                                     fps, caixa="cobrir", centro_x=cena.centro_x,
                                     limite_q=inicio_corpo + fim_corpo))
            for q in range(cena.ini, cena.fim):
                acima = painel.quadro(q - cena.ini)
                centro = None
                if dividida:
                    out = np.empty((h, w, 3), dtype=np.uint8)
                    out[:divisa] = acima
                    desloc = (corte.linha_para_fonte(q) - ini_fonte) if cena.tem_avatar else (q - cena.ini)
                    out[divisa:] = corpo.quadro(inicio_corpo + desloc)
                    centro = centro_legenda(fmt, cena.tipo)
                elif elementos:
                    out = corpo.quadro(inicio_corpo + corte.linha_para_fonte(q) - ini_fonte).copy()
                    _fundir_overlay(out, acima, cena.rosto)
                    centro = centro_legenda(fmt, cena.tipo, cena.legenda_y)
                elif camera:
                    out = camera.aplicar(acima, corpo.quadro(inicio_corpo + corte.linha_para_fonte(q) - ini_fonte),
                                         q - cena.ini)
                    centro = centro_legenda(fmt, cena.tipo)
                else:
                    out = acima.copy()
                    centro = centro_legenda(fmt, cena.tipo)
                yield q, out, centro, round(h * altura_faixa) if dividida else None


def gravar_plano(ep, cenas):
    lista = []
    total = ep.corte().total
    for cena in cenas:
        d = asdict(cena)
        d["painel"] = str(cena.painel)
        d["corpo"] = str(cena.corpo) if cena.corpo else None
        lista.append(d)
    aparicao = sum(c.fim - c.ini for c in cenas if c.tem_avatar) / total
    alvo = t("reels_avatar.fracao_rosto")
    if not alvo[0] <= aparicao <= alvo[1]:
        aviso(f"avatar em {aparicao:.0%} do reel; direção aprovada: {alvo[0]:.0%}–{alvo[1]:.0%}.")
    return ep.gravar("cenas_avatar.json", {"assinatura": ep.assinatura(), "quadros": total, "cenas": lista,
                                          "fracao_rosto": aparicao})


def validar(ep):
    cenas = planejar(ep)
    _exigir_zona_livre(ep, cenas)
    p = gravar_plano(ep, cenas)
    ok(f"{len(cenas)} cenas resolvidas → {p.relative_to(ep.pasta)} (mídia e movimento: conferir no render).")


def renderizar(ep):
    from .compositor import Compositor
    from .plataforma import h264

    cenas = planejar(ep)
    fmt = ep.fmt
    total = ep.corte().total
    assinatura = ep.assinatura()
    _exigir_zona_livre(ep, cenas)
    comp = Compositor(ep, legenda=True)
    dest = ep.trabalho / "imagem.mp4"
    codec = h264(ep.mbps())
    fd, nome = tempfile.mkstemp(dir=ep.trabalho, prefix="imagem-reels-avatar-", suffix=".mp4")
    os.close(fd)
    tmp = Path(nome)
    enc = None
    contagem = 0
    try:
        enc = subprocess.Popen(
        [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fmt.w}x{fmt.h}", "-r", str(int(fmt.fps)), "-i", "-",
         "-filter_threads", "1", "-vf", "scale=out_color_matrix=bt709:out_range=limited", *codec, "-an",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
         "-movflags", "+faststart", str(tmp)],
            stdin=subprocess.PIPE,
        )
        for q, im, centro, altura in quadros(ep, cenas):
            enc.stdin.write(comp.aplicar(q, im, centro_legenda=centro, altura_legenda=altura).tobytes())
            contagem += 1
        enc.stdin.close()
        if enc.wait() != 0 or contagem != total or video_info(tmp)["quadros"] != total:
            falhar("O render vertical não gravou todos os quadros da linha.")
        if ep.assinatura() != assinatura:
            falhar("O spec, a marca ou uma mídia mudou durante o render. Rode a imagem de novo.")
        tmp.replace(dest)
        gravar_plano(ep, cenas)
        ep.gravar("imagem.json", {"assinatura": assinatura})
    except BrokenPipeError:
        falhar("O FFmpeg interrompeu o render vertical; confira a mensagem do encoder.")
    finally:
        if enc is not None:
            if not enc.stdin.closed:
                try:
                    enc.stdin.close()
                except BrokenPipeError:
                    pass
            if enc.poll() is None:
                enc.terminate()
            enc.wait()
        tmp.unlink(missing_ok=True)
    ok(f"imagem pronta: {dest.relative_to(ep.pasta)} ({contagem} quadros)")


def css_da_marca() -> str:
    """Tokens de superfície/movimento para uma cena externa; fontes ficam locais."""
    papeis = ("tinta", "branco", "nevoa", "ardosia", "painel", "destaque", "destaque_alternativo")
    entrada, saida = t("movimento.entrada"), t("movimento.saida")
    from .tokens import formato, segundos

    z = limites(formato(t("reels_avatar.largura"), t("reels_avatar.altura"), t("reels_avatar.fps")))
    vars_ = {f"cor-{p.replace('_', '-')}": t(f"cor.{p}.hex") for p in papeis}
    vars_.update({"fonte": f'"{t("tipo.familias.display.nome")}"',
                  "fonte-codigo": f'"{t("tipo.familias.mono.nome")}"',
                  "entrada-ms": f"{segundos(entrada['quadros']) * 1000:.1f}ms",
                  "saida-ms": f"{segundos(saida['quadros']) * 1000:.1f}ms",
                  "subida-px": f"{entrada['subida'] * t('reels_avatar.largura') / t('canvas.vertical.w'):g}px",
                  "entrada-curva": entrada["curva"], "saida-curva": saida["curva"],
                  "margem-lateral-px": f"{z['esquerda']:g}px",
                  "zona-topo-px": f"{z['topo']:g}px", "zona-base-px": f"{z['base']:g}px",
                  "zona-coluna-x-px": f"{z['coluna_x']:g}px", "zona-coluna-y-px": f"{z['coluna_y']:g}px",
                  "largura-base-px": f"{t('canvas.vertical.w')}px",
                  "perfil": f'"{t("marca.perfis.instagram")}"'})
    return ":root {\n" + "\n".join(f"  --nolan-{k}: {v};" for k, v in vars_.items()) + "\n}\n"
