"""Onde está o rosto, 2 vezes por segundo, para a câmera virtual enquadrar.

O Primo usa o Vision da Apple (Swift), que só existe no Mac. Aqui é o YuNet do
OpenCV (modelo ONNX de 230 KB baixado pelo `nolan instalar`): mesmo resultado
nas duas máquinas, roda na CPU, ~10 ms por quadro.

Saída: trabalho/rosto.json  {"passo": 0.5, "inicio": s, "amostras": [[cx, cy, h] | null]}
com cx, cy (centro entre os olhos e a boca) e h (altura do rosto) em fração do quadro.
"""

from __future__ import annotations

import subprocess

import numpy as np

from .episodio import Episodio
from .tokens import t
from .util import RAIZ, falhar, ok, programa

MODELO = RAIZ / "assets" / "modelos" / "face_detection_yunet_2023mar.onnx"
LARGURA = 640


def detectar(ep: Episodio) -> None:
    import cv2

    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    except AttributeError:
        pass
    if not MODELO.exists():
        falhar("falta o modelo de rosto. Rode `uv run nolan instalar`.")
    taxa = t("camera.virtual.suavizacao.deteccoes_por_s")
    w, h = ep.info["w"], ep.info["h"]
    lw = LARGURA if not ep.vertical or w > h else int(LARGURA * w / h)
    lh = int(round(h * lw / w / 2) * 2)
    ini, fim = ep.trecho or (0.0, ep.info["duracao"])
    proc = subprocess.Popen(
        [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin",
         "-ss", f"{ini:.3f}", "-to", f"{fim:.3f}", "-i", str(ep.fonte("camera")),
         "-vf", f"fps={taxa},scale={lw}:{lh}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        stdout=subprocess.PIPE,
    )
    det = cv2.FaceDetectorYN.create(str(MODELO), "", (lw, lh), 0.6, 0.3, 50)
    amostras = []
    tam = lw * lh * 3
    while True:
        buf = proc.stdout.read(tam)
        if len(buf) < tam:
            break
        img = np.frombuffer(buf, np.uint8).reshape(lh, lw, 3)
        _, faces = det.detect(img)
        if faces is None or not len(faces):
            amostras.append(None)
            continue
        f = max(faces, key=lambda r: r[2] * r[3])
        x, y, fw, fh = f[:4]
        olhos = (f[4:6] + f[6:8]) / 2
        boca = (f[10:12] + f[12:14]) / 2
        c = (olhos + boca) / 2
        amostras.append([round(float(c[0] / lw), 4), round(float(c[1] / lh), 4), round(float(fh / lh), 4)])
    proc.wait()
    achados = sum(a is not None for a in amostras)
    if not achados:
        falhar("não achei rosto nenhum na filmagem. A câmera virtual precisa do rosto.")
    ep.gravar("rosto.json", {"passo": 1 / taxa, "inicio": ini, "amostras": amostras})
    ok(f"rosto em {achados}/{len(amostras)} amostras ({100 * achados / len(amostras):.0f}%)")


def trajetoria(ep: Episodio):
    """Função tempo_da_fonte → (cx, cy, h), já suavizada (média móvel de ~2 s)."""
    d = ep.ler("rosto.json")
    am = d["amostras"]
    passo, ini = d["passo"], d["inicio"]
    arr = np.full((len(am), 3), np.nan)
    for k, a in enumerate(am):
        if a is not None:
            arr[k] = a
    # buracos: repete a última posição conhecida (e a primeira para trás)
    ultimo = next(a for a in arr if not np.isnan(a[0]))
    for k in range(len(arr)):
        if np.isnan(arr[k, 0]):
            arr[k] = ultimo
        else:
            ultimo = arr[k]
    n = max(1, int(round(t("camera.virtual.suavizacao.media_movel_s") / passo)))
    nucleo = np.ones(n) / n
    pad = np.pad(arr, ((n // 2, n - 1 - n // 2), (0, 0)), mode="edge")
    suave = np.stack([np.convolve(pad[:, c], nucleo, mode="valid") for c in range(3)], axis=1)
    tempos = ini + passo * np.arange(len(suave))

    def em(s: float) -> tuple[float, float, float]:
        return tuple(float(np.interp(s, tempos, suave[:, c])) for c in range(3))

    return em
