"""O que muda entre Mac e Windows: codificador de vídeo e onde roda o Parakeet.

Tudo o mais é igual nas duas máquinas (mesmas bibliotecas, mesmas fontes,
mesmo ffmpeg).

Codificador, na ordem: VideoToolbox (Mac) → AMF (AMD) → NVENC (NVIDIA) →
QSV (Intel) → x265/x264 na CPU. Cada um é testado de verdade (um quadro, no
formato de pixel da entrega), porque o ffmpeg lista codificadores que a placa
da máquina não tem.
"""

from __future__ import annotations

import platform
import subprocess
from functools import lru_cache

from .util import eh_mac, eh_windows, programa


@lru_cache(maxsize=1)
def codificadores() -> set[str]:
    r = subprocess.run([programa("ffmpeg"), "-hide_banner", "-encoders"], capture_output=True, text=True)
    nomes = set()
    for linha in r.stdout.splitlines():
        partes = linha.split()
        if len(partes) >= 2 and len(partes[0]) == 6:
            nomes.add(partes[1])
    return nomes


@lru_cache(maxsize=16)
def codificador_funciona(nome: str, pix_fmt: str | None = None) -> bool:
    """Testa de verdade (um quadro), porque o ffmpeg lista AMF e NVENC mesmo sem a placa."""
    if nome not in codificadores():
        return False
    fmt = ["-pix_fmt", pix_fmt] if pix_fmt else []
    r = subprocess.run(
        # 1280x720, não um quadro minúsculo: o hevc_amf (AMD) recusa 256x256
        # com erro 5, embora funcione normalmente no tamanho real do vídeo.
        [programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
         "color=black:s=1280x720:d=0.1", "-frames:v", "1", *fmt, "-c:v", nome, "-f", "null", "-"],
        capture_output=True,
    )
    return r.returncode == 0


def h265(mbps: float) -> list[str]:
    """H.265 10-bit (Main10) na taxa pedida, com o melhor codificador da máquina."""
    taxa = ["-b:v", f"{mbps:g}M", "-maxrate", f"{mbps * 1.5:g}M", "-bufsize", f"{mbps * 2:g}M"]
    if eh_mac() and codificador_funciona("hevc_videotoolbox"):
        return ["-c:v", "hevc_videotoolbox", "-profile:v", "main10", "-pix_fmt", "p010le", *taxa, "-tag:v", "hvc1"]
    if codificador_funciona("hevc_amf", "p010le"):
        # AMD (RX 9060 XT no Windows do canal). p010le liga o Main10 sozinho; driver 23.30 ou mais novo.
        return ["-c:v", "hevc_amf", "-usage", "transcoding", "-quality", "quality", "-rc", "vbr_peak",
                "-vbaq", "1", "-profile:v", "main10", "-pix_fmt", "p010le", *taxa, "-tag:v", "hvc1"]
    if codificador_funciona("hevc_nvenc", "p010le"):
        return ["-c:v", "hevc_nvenc", "-profile:v", "main10", "-pix_fmt", "p010le", "-preset", "p5", *taxa,
                "-tag:v", "hvc1"]
    if codificador_funciona("hevc_qsv", "p010le"):
        return ["-c:v", "hevc_qsv", "-profile:v", "main10", "-pix_fmt", "p010le", "-preset", "slow", *taxa,
                "-tag:v", "hvc1"]
    return ["-c:v", "libx265", "-preset", "medium", "-pix_fmt", "yuv420p10le", *taxa, "-tag:v", "hvc1"]


def h264(mbps: float) -> list[str]:
    """H.264 High 8-bit (reels), mesma ordem de codificadores do H.265."""
    taxa = ["-b:v", f"{mbps:g}M", "-maxrate", f"{mbps * 1.5:g}M", "-bufsize", f"{mbps * 2:g}M"]
    if eh_mac() and codificador_funciona("h264_videotoolbox"):
        return ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-pix_fmt", "yuv420p", *taxa]
    if codificador_funciona("h264_amf", "yuv420p"):
        return ["-c:v", "h264_amf", "-usage", "transcoding", "-quality", "quality", "-rc", "vbr_peak",
                "-vbaq", "1", "-profile:v", "high", "-pix_fmt", "yuv420p", *taxa]
    if codificador_funciona("h264_nvenc", "yuv420p"):
        return ["-c:v", "h264_nvenc", "-profile:v", "high", "-preset", "p5", "-pix_fmt", "yuv420p", *taxa]
    if codificador_funciona("h264_qsv", "yuv420p"):
        return ["-c:v", "h264_qsv", "-profile:v", "high", "-preset", "slow", "-pix_fmt", "yuv420p", *taxa]
    return ["-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", *taxa]


def prores_alfa() -> list[str]:
    from .tokens import t

    return ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", t("entrega.graficos.pix_fmt"),
            "-qscale:v", str(t("entrega.graficos.qscale")), "-alpha_bits", "16", "-vendor", "apl0"]


def apple_silicon() -> bool:
    return eh_mac() and platform.machine() == "arm64"


def parakeet_execucao() -> tuple[str | None, list[str]]:
    """(quantização, provedores do ONNX Runtime) para o Parakeet local.

    Windows: DirectML (roda em AMD, NVIDIA ou Intel) com o modelo fp32; sem
    DirectML, CPU int8. Mac: CPU int8 (o CoreML não acelera o modelo int8).
    """
    try:
        import onnxruntime as ort

        disponiveis = ort.get_available_providers()
    except ImportError:
        disponiveis = []
    if "DmlExecutionProvider" in disponiveis:
        return None, ["DmlExecutionProvider", "CPUExecutionProvider"]
    return "int8", ["CPUExecutionProvider"]


def resumo() -> dict:
    return {
        "sistema": "mac" if eh_mac() else "windows" if eh_windows() else platform.system().lower(),
        "arquitetura": platform.machine(),
        "parakeet": parakeet_execucao(),
        "h265": h265(32)[1],
        "h264": h264(20)[1],
    }
