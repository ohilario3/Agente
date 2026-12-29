"""`nolan instalar`: baixa o que não vai para o git e a fonte, se ela faltar.

- Clash Display, do Fontshare. A licença (ITF FFL) permite uso comercial em
  vídeo, mas proíbe redistribuir: por isso não vai no git e é baixada aqui.
- Modelo YuNet de detecção de rosto (OpenCV Zoo, MIT), usado pela câmera virtual.
- Com `--parakeet`: o Parakeet TDT 0.6B v3 (NVIDIA, CC-BY-4.0, exportado para
  ONNX), a transcrição local de reserva, só se a máquina ainda não tiver um
  (o Handy, o HyperFrames e o OpenWhispr guardam o mesmo modelo).
  Mac: int8 (~670 MB). Windows com DirectML: fp32 (~2,6 GB).

JetBrains Mono (OFL) já vem no repositório.
"""

from __future__ import annotations

import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

from .util import RAIZ, info, ok

FONTES = RAIZ / "assets" / "fontes"
MODELOS = RAIZ / "assets" / "modelos"

CLASH_URL = "https://api.fontshare.com/v2/fonts/download/clash-display"
CLASH_PESOS = ("Medium", "Semibold")
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
YUNET = MODELOS / "face_detection_yunet_2023mar.onnx"


def _baixar(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "nolan-instalador/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def clash_instalada() -> bool:
    pasta = FONTES / "clash-display"
    return all((pasta / f"ClashDisplay-{p}.otf").exists() for p in CLASH_PESOS)


def instalar_clash(forcar: bool = False) -> None:
    pasta = FONTES / "clash-display"
    if clash_instalada() and not forcar:
        ok("Clash Display já instalada")
        return
    info("baixando Clash Display do Fontshare")
    z = zipfile.ZipFile(io.BytesIO(_baixar(CLASH_URL)))
    pasta.mkdir(parents=True, exist_ok=True)
    for nome in z.namelist():
        base = Path(nome).name
        if base in {f"ClashDisplay-{p}.otf" for p in CLASH_PESOS} and "/OTF/" in nome:
            (pasta / base).write_bytes(z.read(nome))
        elif base == "FFL.txt":
            (pasta / "LICENCA-FFL.txt").write_bytes(z.read(nome))
    if not clash_instalada():
        raise RuntimeError("o zip do Fontshare mudou de formato: não achei os OTF Medium e Semibold")
    ok(f"Clash Display em {pasta}")


def instalar_yunet(forcar: bool = False) -> None:
    if YUNET.exists() and not forcar:
        ok("modelo de rosto já instalado")
        return
    info("baixando o detector de rosto YuNet (OpenCV Zoo)")
    dados = _baixar(YUNET_URL)
    if len(dados) < 100_000:
        raise RuntimeError("o download do YuNet veio incompleto")
    MODELOS.mkdir(parents=True, exist_ok=True)
    YUNET.write_bytes(dados)
    ok(f"YuNet em {YUNET}")


def instalar_parakeet(forcar: bool = False) -> None:
    """Só baixa se a máquina ainda não tiver um Parakeet v3 (Handy, HyperFrames, OpenWhispr...)."""
    from .plataforma import parakeet_execucao
    from .tokens import t
    from .transcrever import achar_parakeet, pasta_parakeet

    achado = achar_parakeet()
    if achado and not forcar:
        ok(f"Parakeet v3 já está na máquina: {achado[0]} ({achado[1]}); nada a baixar")
        return
    import onnx_asr

    quant, prov = parakeet_execucao()
    pasta = pasta_parakeet()
    if pasta.exists():
        shutil.rmtree(pasta)  # pasta incompleta deixaria o onnx-asr em modo offline
    info(f"baixando o Parakeet v3 ({quant or 'fp32'}) do Hugging Face para {pasta}")
    onnx_asr.load_model(t("transcricao.parakeet.modelo"), path=pasta, quantization=quant, providers=prov)
    tam = sum(f.stat().st_size for f in pasta.rglob("*") if f.is_file()) / 1e6
    ok(f"Parakeet v3 em {pasta} ({tam:.0f} MB)")


def instalar(forcar: bool = False, parakeet: bool = False) -> None:
    instalar_clash(forcar)
    instalar_yunet(forcar)
    if parakeet:
        instalar_parakeet(forcar)
    if not shutil.which("ffmpeg"):
        info("falta o ffmpeg: veja o README (Mac: brew install ffmpeg · Windows: winget install Gyan.FFmpeg)")
