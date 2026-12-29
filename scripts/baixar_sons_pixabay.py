"""Troca os 7 sons CC0 do kit pelos do Pixabay, na máquina de quem roda.

Vêm do pacote público do HyperFrames (Pixabay Content License: uso liberado em vídeo, sem crédito
obrigatório; o arquivo solto não se redistribui, por isso não está neste repositório).

    uv run python scripts/baixar_sons_pixabay.py
    git checkout -- assets/sfx      # volta aos CC0
"""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from nolan.util import RAIZ, ffmpeg

BASE = "https://raw.githubusercontent.com/heygen-com/hyperframes/6d65e6ad9738efc9e28a5a1816e24b06fd5ec989/skills/media-use/audio/assets/sfx/"
# nome no kit: (arquivo na origem, assinatura git do arquivo)
SONS = {
    "swoosh1": ("whoosh-short", "e23e513d273009fbf48e8bcd44f65953e38bc3b0"),
    "swoosh2": ("whoosh", "e23e513d273009fbf48e8bcd44f65953e38bc3b0"),
    "swoosh3": ("whoosh-cinematic", "93b721800780ac4fe5e1847bb58dc60248db2402"),
    "click": ("click", "2706b1d2ea64721d1888d15fee2fcc98f0609570"),
    "typing": ("typing", "ff69cc04200bb1af6e0785a801ca4d77281b4fce"),
    "riser": ("riser", "0cea32c08dc8524cd592d6779165157115cb6dc2"),
    "hit": ("impact-bass-1", "ecfe0c48a672e77c98afac6810fd4c446dde94b0"),
}


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        prontos = []
        for nome, (origem, assinatura) in SONS.items():
            with urllib.request.urlopen(BASE + origem + ".mp3", timeout=60) as r:
                dados = r.read()
            if hashlib.sha1(b"blob %d\0" % len(dados) + dados).hexdigest() != assinatura:
                raise SystemExit(f"{origem}.mp3 não é o arquivo esperado; nada foi trocado.")
            mp3, wav = Path(tmp) / f"{nome}.mp3", Path(tmp) / f"{nome}.wav"
            mp3.write_bytes(dados)
            subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(mp3), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(wav)], check=True)
            prontos.append(wav)
        for wav in prontos:
            (RAIZ / "assets" / "sfx" / wav.name).write_bytes(wav.read_bytes())
    print(f"{len(prontos)} sons do Pixabay em assets/sfx/")


if __name__ == "__main__":
    main()
