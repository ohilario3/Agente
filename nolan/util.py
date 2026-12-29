"""Utilidades comuns: caminhos, comandos externos, JSON e ffprobe.

Regras de portabilidade (Mac e Windows):
- comando externo sempre como lista de argumentos, nunca shell=True;
- caminho sempre com pathlib, nunca concatenado com "/";
- caminho de arquivo nunca entra numa cadeia de filtros do ffmpeg (use -i e rótulos).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent

# No Windows o stdout pode herdar cp1252 (sem ✓, →, ·): força UTF-8 para os
# sinais e acentos saírem iguais aos do Mac, mesmo com a saída redirecionada.
for _fluxo in (sys.stdout, sys.stderr):
    if _fluxo is not None and hasattr(_fluxo, "reconfigure"):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


class ErroNolan(RuntimeError):
    """Erro esperado, com mensagem para quem está editando (sem traceback)."""


def falhar(msg: str) -> None:
    raise ErroNolan(msg)


def info(msg: str) -> None:
    print(f"→ {msg}", flush=True)


def ok(msg: str) -> None:
    print(f"✓ {msg}", flush=True)


def aviso(msg: str) -> None:
    print(f"! {msg}", flush=True)


def programa(nome: str) -> str:
    caminho = shutil.which(nome)
    if not caminho:
        falhar(f"não achei o programa `{nome}` no PATH. Rode `uv run nolan doutor`.")
    return caminho


def rodar(args: list[Any], *, capturar: bool = False, entrada: bytes | None = None) -> subprocess.CompletedProcess:
    args = [str(a) for a in args]
    r = subprocess.run(
        args,
        input=entrada,
        stdout=subprocess.PIPE if capturar else None,
        stderr=subprocess.PIPE if capturar else None,
    )
    if r.returncode != 0:
        detalhe = ""
        if capturar and r.stderr:
            detalhe = "\n" + r.stderr.decode("utf-8", "replace")[-2000:]
        falhar(f"o comando falhou ({r.returncode}): {' '.join(args[:6])} …{detalhe}")
    return r


def ffmpeg(*args: Any, capturar: bool = True) -> subprocess.CompletedProcess:
    return rodar([programa("ffmpeg"), "-hide_banner", "-nostdin", "-y", *args], capturar=capturar)


def sondar(caminho: Path) -> dict:
    r = rodar(
        [programa("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", caminho],
        capturar=True,
    )
    return json.loads(r.stdout)


def video_info(caminho: Path) -> dict:
    d = sondar(caminho)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    if v is None:
        falhar(f"{caminho} não tem faixa de vídeo.")
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    return {
        "w": int(v["width"]),
        "h": int(v["height"]),
        "fps": num / den,
        "fps_racional": f"{num}/{den}",
        "duracao": float(d["format"].get("duration") or v.get("duration") or 0),
        "pix_fmt": v.get("pix_fmt"),
        "color_range": v.get("color_range"),
        "codec": v.get("codec_name"),
        "audio": a is not None,
        "quadros": int(v["nb_frames"]) if v.get("nb_frames", "").isdigit() else None,
    }


def ler_json(caminho: Path) -> Any:
    return json.loads(Path(caminho).read_text("utf-8"))


def gravar_json(caminho: Path, dados: Any) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", "utf-8")


def ler_yaml(caminho: Path) -> Any:
    import yaml

    return yaml.safe_load(Path(caminho).read_text("utf-8"))


def eh_mac() -> bool:
    return sys.platform == "darwin"


def eh_windows() -> bool:
    return sys.platform.startswith("win")
