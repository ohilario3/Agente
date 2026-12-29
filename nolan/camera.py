"""Câmera virtual: o enquadramento do formato VEDD, calculado quadro a quadro.

Plano (o que a câmera faz em cada quadro da linha):
    base     a cada corte seco alterna aberto (1,00) e médio (1,15), para o corte
             não parecer pulo; recomeça em cada capítulo. Clipe longo (> 6 s)
             ganha um push-in lento de +4%.
    lado     com gráfico na coluna esquerda, fecha (1,35–1,6) e leva o rosto para
             0,675 da largura, abrindo a parede para o texto. Entra 8 quadros antes
             do gráfico, em 14 quadros; perto de um corte, troca seco no corte.
    ênfase   punch-in seco de 1,40 na palavra marcada, por 3–4 s.
    chicote  na virada de capítulo: 6 + 6 quadros de zoom extra com desfoque.
    tela     janela de gravação de tela (OBS): a tela ocupa o quadro e a câmera
             vira miniatura num canto (moldura_webcam).

Teto: o recorte nunca tem menos de 864 linhas da filmagem (1080p → 1,25).

Render (`nolan imagem`): o ffmpeg decodifica a fonte (com a cor do canal), o
Python recorta e escala cada quadro (OpenCV), desenha por cima os gráficos e a
legenda queimada (compositor.py) e outro ffmpeg grava trabalho/imagem.mp4 já no
codec de entrega. A montagem só junta o áudio, sem regravar o vídeo.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from dataclasses import dataclass

import numpy as np

from .episodio import Episodio
from .plataforma import h264, h265
from .tokens import cor, t
from .util import aviso, falhar, info, ok, programa, video_info


def _ease(x):
    x = np.clip(x, 0, 1)
    return np.where(x < 0.5, 4 * x ** 3, 1 - (-2 * x + 2) ** 3 / 2)


@dataclass
class Plano:
    z: np.ndarray
    fx: np.ndarray
    fy: np.ndarray
    desfoque: np.ndarray
    tela: list  # [[ini, fim, canto]]

    def gravar(self, ep: Episodio) -> None:
        ep.gravar("camera_plano.json", {
            "z": np.round(self.z, 4).tolist(), "fx": np.round(self.fx, 4).tolist(),
            "fy": np.round(self.fy, 4).tolist(), "desfoque": np.round(self.desfoque, 2).tolist(),
            "tela": self.tela})


def teto(ep: Episodio) -> float:
    manual = (ep.cfg.get("camera") or {}).get("teto", "auto")
    if manual != "auto":
        return float(manual)
    return max(1.0, ep.info["h"] / t("camera.virtual.linhas_min_do_recorte")) if ep.info["h"] < ep.info["w"] \
        else max(1.0, ep.info["w"] / t("camera.virtual.linhas_min_do_recorte"))


def _janelas_tela(ep: Episodio) -> list:
    from .fala import Busca, editada

    itens = ep.spec().get("telas") or []
    if not itens:
        return []
    if not (ep.cfg.get("fontes") or {}).get("tela"):
        falhar("o spec tem `telas`, mas o episodio.yaml não tem fontes.tela.")
    palavras = editada(ep)
    busca, fps, out, cursor = Busca(palavras), ep.fmt.fps, [], 0.0
    for k, it in enumerate(itens, start=1):
        a = float(it["em_s"]) if "em_s" in it else palavras[busca.achar(it["em"], cursor, f"(tela {k})")[0]]["i"]
        if "ate_s" in it:
            b = float(it["ate_s"])
        else:
            b = palavras[busca.achar(it["ate"], a, f"(tela {k} ate)")[1]]["f"] + 0.3
        cursor = b
        out.append([int(round(a * fps)), int(round(b * fps)), it.get("webcam", "inferior_direito")])
    return out


def planejar(ep: Episodio) -> Plano:
    corte, fps = ep.corte(), ep.fmt.fps
    ev = ep.ler("eventos.json") if (ep.trabalho / "eventos.json").exists() else {}
    n = corte.total
    v = t("camera.virtual")
    tt = teto(ep)
    cortes = np.array(corte.cortes(), dtype=int)
    z, fx, fy = np.ones(n), np.full(n, 0.5), np.full(n, v["base"]["rosto_y_medio"])
    if ep.vertical:
        fy[:] = 0.36

    # base: alterna a cada corte, recomeça no capítulo, push-in em clipe longo
    alterna = v["base"]["alterna_a_cada_corte"] and ep.formato != "avatar"
    caps = sorted(c["quadro"] for c in ev.get("capitulos", []))
    k_ref = 0
    for k, (ini, (a, b)) in enumerate(zip(corte.inicios, corte.segmentos)):
        tam = b - a
        if v["base"]["recomeca_no_capitulo"] and any(corte.inicios[k - 1] < c <= ini for c in caps if k):
            k_ref = k
        zb = v["base"]["medio"] if alterna and (k - k_ref) % 2 else v["base"]["aberto"]
        rampa = np.zeros(tam)
        if tam / fps > v["base"]["clipe_longo_s"]:
            rampa = v["base"]["push_in_clipe_longo"] * np.linspace(0, 1, tam)
        z[ini:ini + tam] = zb + rampa

    # lado: janelas dos gráficos da coluna esquerda
    if not ep.vertical:
        lado = v["lado"]
        zl = min(lado["escala_min"], tt)
        if zl < lado["escala_min"]:
            info(f"câmera lateral limitada a {zl:.2f} pela resolução da filmagem (teto {tt:.2f})")
        janelas = []
        for a, b in sorted(ev.get("lado", [])):
            if janelas and a - janelas[-1][1] < lado["funde_janelas_s"] * fps:
                janelas[-1][1] = max(janelas[-1][1], b)
            else:
                janelas.append([a, b])
        w = np.zeros(n)
        e_q, e_antes = ep.fmt.q(lado["ease_quadros"]), ep.fmt.q(lado["ease_antes"])
        seco = lado["troca_seca_perto_do_corte_s"] * fps
        q = np.arange(n)
        for a, b in janelas:
            perto_a = cortes[np.abs(cortes - a) <= seco] if len(cortes) else []
            perto_b = cortes[np.abs(cortes - b) <= seco] if len(cortes) else []
            if len(perto_a):
                sobe = (q >= perto_a[0]).astype(float)
            else:
                sobe = _ease((q - (a - e_antes)) / e_q)
            if len(perto_b):
                desce = (q < perto_b[-1]).astype(float)
            else:
                desce = 1 - _ease((q - b) / e_q)
            w = np.maximum(w, np.minimum(sobe, desce))
        z = (1 - w) * z + w * zl
        fx = (1 - w) * fx + w * lado["rosto_x"]
        fy = (1 - w) * fy + w * lado["rosto_y"]
    else:
        w = np.zeros(n)

    # ênfase: punch-in seco
    en = v["enfase"]
    ze = min(en["escala"], tt)
    ultimo = -10 ** 9
    telas = _janelas_tela(ep)
    cheias = ev.get("tela_cheia", []) + [[a, b] for a, b, _ in telas]
    for e in ev.get("enfases", []):
        ini = max(0, e - ep.fmt.q(en["antes_quadros"]))
        fim = ini + int(round(sum(en["duracao_s"]) / 2 * fps))
        dentro = cortes[(cortes >= ini + en["duracao_s"][0] * fps) & (cortes <= ini + en["duracao_s"][1] * fps)]
        if len(dentro):
            fim = int(dentro[0])
        fim = min(fim, n)
        if w[ini:fim].max(initial=0) > 0 or any(a < fim and ini < b for a, b in cheias):
            aviso(f"ênfase no quadro {e} cai num gráfico lateral, tela cheia ou tela gravada: ignorada")
            continue
        if (ini - ultimo) / fps < 20:
            aviso(f"duas ênfases a menos de 20 s (quadro {e}): o padrão é uma a cada 30–40 s")
        ultimo = ini
        z[ini:fim] = np.maximum(z[ini:fim], ze)
        fx[ini:fim], fy[ini:fim] = 0.5, en["rosto_y"]

    z = np.minimum(z, tt)

    # chicote na virada de capítulo
    desf = np.zeros(n)
    ch = v["chicote"]
    qs, qe = ep.fmt.q(ch["quadros_saida"]), ep.fmt.q(ch["quadros_entrada"])
    for c in caps:
        if c <= 0 or c >= n:
            continue
        for j in range(qs):
            x = (j + 1) / qs
            k = c - qs + j
            if 0 <= k < n:
                z[k] *= 1 + ch["zoom_extra"] * x * x
                desf[k] = ch["desfoque"] * x * x
        for j in range(qe):
            x = (qe - j) / qe
            k = c + j
            if k < n:
                z[k] *= 1 + ch["zoom_extra"] * x * x
                desf[k] = ch["desfoque"] * x * x
    return Plano(z=z, fx=fx, fy=fy, desfoque=desf, tela=telas)


# --- render -------------------------------------------------------------------------
def _filtros_fonte(ep: Episodio, info_fonte: dict, com_cor: bool) -> str:
    f = []
    if com_cor and ep.cfg.get("cor", "rec709") == "rec709":
        f += t("cor_da_imagem.rec709.filtros")
    faixa = "full" if info_fonte.get("color_range") == "pc" else "limited"
    f.append(f"scale=in_color_matrix=bt709:in_range={faixa}")
    f.append("format=rgb24")
    return ",".join(f)


class Leitor:
    """Lê quadros RGB de um vídeo a partir de um quadro, em sequência."""

    def __init__(self, caminho, inf: dict, inicio_q: int, filtros: str, fim_q: int | None = None):
        self.w, self.h, self.fps = inf["w"], inf["h"], inf["fps"]
        self.q = inicio_q
        args = [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin"]
        if inicio_q > 0:
            args += ["-ss", f"{(inicio_q - 0.5) / self.fps:.6f}"]
        args += ["-i", str(caminho)]
        if fim_q is not None:
            args += ["-frames:v", str(max(1, fim_q - inicio_q))]
        args += ["-an", "-vf", filtros, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=self.w * self.h * 3 * 2)
        self.tam = self.w * self.h * 3

    def ler(self) -> np.ndarray | None:
        buf = self.proc.stdout.read(self.tam)
        if len(buf) < self.tam:
            return None
        self.q += 1
        return np.frombuffer(buf, np.uint8).reshape(self.h, self.w, 3)

    def ate(self, quadro: int) -> np.ndarray | None:
        """Pula até o quadro `quadro` (inclusive) e devolve ele."""
        img = None
        while self.q <= quadro:
            img = self.ler()
            if img is None:
                return None
        return img

    def fechar(self):
        self.proc.stdout.close()
        self.proc.kill()
        self.proc.wait()


def _recortar(cv2, img, x0, y0, wc, hc, W, H, desfoque=0.0, s=1.0):
    esc = W / wc
    if esc < 1:
        xi, yi = int(round(x0)), int(round(y0))
        roi = img[yi:yi + int(round(hc)), xi:xi + int(round(wc))]
        out = cv2.resize(roi, (W, H), interpolation=cv2.INTER_AREA)
    else:
        M = np.array([[esc, 0, -x0 * esc], [0, esc, -y0 * esc]], dtype=np.float64)
        out = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if desfoque > 0.5:
        out = cv2.GaussianBlur(out, (0, 0), desfoque * s)
    return out


def _caixa_aspecto(sw, sh, ow, oh):
    if sw / sh > ow / oh:
        return sh * ow / oh, sh
    return sw, sw * oh / ow


def renderizar(ep: Episodio) -> None:
    import cv2

    from .compositor import Compositor
    from .rosto import trajetoria

    if not (ep.trabalho / "eventos.json").exists():
        falhar("falta trabalho/eventos.json. Rode `nolan graficos` antes da imagem.")
    queimar = (ep.cfg.get("legenda") or {}).get("queimar")
    queimar = ep.vertical if queimar is None else bool(queimar)
    comp = Compositor(ep, legenda=queimar)
    assinatura = ep.assinatura()
    plano = planejar(ep)
    plano.gravar(ep)
    corte, fmt = ep.corte(), ep.fmt
    W, H = fmt.w, fmt.h
    inf = ep.info
    fps_src = inf["fps"]
    rosto = trajetoria(ep)
    bw, bh = _caixa_aspecto(inf["w"], inf["h"], W, H)
    total = corte.total

    # tela gravada (opcional)
    tela_inf = video_info(ep.fonte("tela")) if plano.tela else None
    atraso = float((ep.cfg.get("fontes") or {}).get("tela_atraso_s", 0.0))
    modo_tela = np.zeros(total, dtype=np.int8)
    canto = {}
    for a, b, c in plano.tela:
        modo_tela[a:b] = 1
        for q in range(a, min(b, total)):
            canto[q] = c

    dest = ep.trabalho / "imagem.mp4"
    codec = h264(ep.mbps()) if ep.vertical else h265(ep.mbps())
    enc = subprocess.Popen(
        [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", inf["fps_racional"], "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=limited", *codec,
         "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
         "-movflags", "+faststart", str(dest)],
        stdin=subprocess.PIPE,
    )
    fila: queue.Queue = queue.Queue(maxsize=12)

    def escrever():
        while True:
            item = fila.get()
            if item is None:
                break
            enc.stdin.write(item)

    th = threading.Thread(target=escrever, daemon=True)
    th.start()

    a0 = corte.segmentos[0][0]
    fim_fonte = corte.segmentos[-1][1]
    cam = Leitor(ep.fonte("camera"), inf, a0, _filtros_fonte(ep, inf, True), fim_fonte)
    tela_leitor = None
    tela_seg = None
    info(f"imagem: {total} quadros {W}x{H} (teto da câmera {teto(ep):.2f}, "
         f"{len(comp.inst)} gráficos{', legenda queimada' if queimar else ''})")
    feitos = 0
    try:
        for k, ((a, b), ini) in enumerate(zip(corte.segmentos, corte.inicios)):
            img = cam.ate(a)
            for j in range(b - a):
                if j:
                    img = cam.ler()
                if img is None:
                    falhar(f"a fonte acabou antes do quadro {a + j} (segmento {k}).")
                q = ini + j
                s_src = (a + j) / fps_src
                cx, cy, _ = rosto(s_src)
                zq = plano.z[q]
                wc, hc = bw / zq, bh / zq
                x0 = np.clip(cx * inf["w"] - plano.fx[q] * wc, 0, inf["w"] - wc)
                y0 = np.clip(cy * inf["h"] - plano.fy[q] * hc, 0, inf["h"] - hc)
                if modo_tela[q]:
                    if tela_seg != k or tela_leitor is None:
                        if tela_leitor:
                            tela_leitor.fechar()
                        qt = int(round((s_src + atraso) * tela_inf["fps"]))
                        tela_leitor = Leitor(ep.fonte("tela"), tela_inf, qt, _filtros_fonte(ep, tela_inf, False))
                        tela_seg = k
                    tq = int(round((s_src + atraso) * tela_inf["fps"]))
                    timg = tela_leitor.ate(tq)
                    if timg is None:
                        falhar("a gravação de tela acabou antes da câmera. Confira fontes.tela_atraso_s.")
                    out = _quadro_tela(cv2, timg, img, cx, cy, inf, W, H, fmt, canto[q])
                else:
                    out = _recortar(cv2, img, x0, y0, wc, hc, W, H, plano.desfoque[q], fmt.s)
                out = comp.aplicar(q, np.ascontiguousarray(out))
                fila.put(out.tobytes())
                feitos += 1
                if feitos % 1800 == 0:
                    info(f"  {feitos}/{total} quadros ({100 * feitos / total:.0f}%)")
    finally:
        fila.put(None)
        th.join()
        enc.stdin.close()
        enc.wait()
        cam.fechar()
        if tela_leitor:
            tela_leitor.fechar()
    if enc.returncode != 0:
        falhar("o ffmpeg falhou ao gravar a imagem.")
    gravados = video_info(dest)["quadros"]
    if gravados != total:
        falhar(f"imagem.mp4 tem {gravados} quadros, a linha tem {total}.")
    ep.gravar("imagem.json", {"assinatura": assinatura})
    ok(f"imagem pronta: {dest.relative_to(ep.pasta)} ({total} quadros)")


_MOLDURAS: dict = {}


def _moldura(cv2, W, H, fmt, canto):
    """Máscara de cantos arredondados e sombra da miniatura, calculadas uma vez por canto."""
    chave = (W, H, canto)
    if chave in _MOLDURAS:
        return _MOLDURAS[chave]
    m = t("efeitos.moldura_webcam")
    pw = int(round(W * m["largura"]))
    ph = int(round(pw / m["proporcao"]))
    mg = int(round(fmt.px(m["margem"])))
    x = W - pw - mg if "direito" in canto else mg
    y = H - ph - mg if "inferior" in canto else mg
    if fmt.vertical:  # a miniatura também fica fora da zona morta
        from .zona_morta import limites

        z = limites(fmt)
        x = int(z["coluna_x"]) - pw if "direito" in canto else int(np.ceil(z["esquerda"]))
        y = int(z["base"]) - ph if "inferior" in canto else int(np.ceil(z["topo"]))
    raio = int(round(fmt.px(m["raio"])))
    mascara = np.zeros((ph, pw), np.uint8)
    cv2.rectangle(mascara, (raio, 0), (pw - raio, ph), 255, -1)
    cv2.rectangle(mascara, (0, raio), (pw, ph - raio), 255, -1)
    for px, py in ((raio, raio), (pw - raio - 1, raio), (raio, ph - raio - 1), (pw - raio - 1, ph - raio - 1)):
        cv2.circle(mascara, (px, py), raio, 255, -1, lineType=cv2.LINE_AA)
    sombra = np.zeros((H, W), np.float32)
    sombra[y:y + ph, x:x + pw] = mascara / 255.0
    sombra = cv2.GaussianBlur(sombra, (0, 0), max(1.0, fmt.px(m["sombra_desfoque"])))
    sombra = np.roll(sombra, int(fmt.px(12)), axis=0) * (m["sombra_alfa"] / 255.0)
    _MOLDURAS[chave] = (x, y, pw, ph, (mascara / 255.0)[..., None].astype(np.float32),
                        (1 - sombra[..., None]).astype(np.float32), m["proporcao"])
    return _MOLDURAS[chave]


def _quadro_tela(cv2, tela, cam, cx, cy, inf, W, H, fmt, canto):
    """Tela ocupando o quadro + câmera em miniatura (moldura_webcam)."""
    th, tw = tela.shape[:2]
    esc = min(W / tw, H / th)
    nw, nh = int(round(tw * esc)), int(round(th * esc))
    fundo = np.empty((H, W, 3), np.uint8)
    fundo[:] = cor("tinta")
    fundo[(H - nh) // 2:(H - nh) // 2 + nh, (W - nw) // 2:(W - nw) // 2 + nw] = cv2.resize(
        tela, (nw, nh), interpolation=cv2.INTER_AREA if esc < 1 else cv2.INTER_CUBIC)
    if canto == "nenhuma":
        return fundo
    x, y, pw, ph, alfa, sombra, prop = _moldura(cv2, W, H, fmt, canto)
    # recorte da câmera centrado no rosto, na proporção da janela
    sw, sh = inf["w"], inf["h"]
    ch = min(sh, sw / prop) * 0.62
    cw = ch * prop
    x0 = np.clip(cx * sw - cw / 2, 0, sw - cw)
    y0 = np.clip(cy * sh - ch * 0.45, 0, sh - ch)
    mini = _recortar(cv2, cam, x0, y0, cw, ch, pw, ph)
    fundo = (fundo * sombra).astype(np.uint8)
    reg = fundo[y:y + ph, x:x + pw]
    fundo[y:y + ph, x:x + pw] = (mini * alfa + reg * (1 - alfa)).astype(np.uint8)
    return fundo
