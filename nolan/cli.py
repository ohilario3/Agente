"""Linha de comando: `uv run nolan <etapa> <episódio>`.

Ordem do pipeline (cada etapa lê o que a anterior gravou em trabalho/):

    novo → transcrever → decupar → graficos → (previas) → rosto → legenda → imagem → audio → montar → qa
    (ou `tudo`, que roda da transcrição ao QA)
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

from .util import RAIZ, ErroNolan, aviso, falhar, info


def _ep(caminho: str):
    from .episodio import Episodio

    p = Path(caminho)
    if not p.exists() and (RAIZ / "episodios" / caminho).exists():
        p = RAIZ / "episodios" / caminho
    return Episodio(p)


def doutor(_args) -> None:
    """Confere a instalação inteira e diz o que falta."""
    import platform

    from . import plataforma
    from .instalar import YUNET, clash_instalada

    problemas = 0

    def item(cond, txt, dica=""):
        nonlocal problemas
        print(f"  {'✓' if cond else '✗'} {txt}" + (f"  → {dica}" if not cond and dica else ""))
        problemas += 0 if cond else 1

    print(f"Nolan · {platform.system()} {platform.machine()} · Python {platform.python_version()}")
    item(sys.version_info[:2] == (3, 12), "Python 3.12", "rode pelo uv: `uv run nolan doutor`")
    ff = shutil.which("ffmpeg")
    item(bool(ff and shutil.which("ffprobe")), f"ffmpeg e ffprobe ({ff or 'não achei'})",
         "Mac: brew install ffmpeg · Windows: winget install Gyan.FFmpeg")
    if ff:
        import subprocess

        filtros = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        for nome in ("loudnorm", "alimiter", "acompressor", "unsharp", "overlay", "equalizer", "highpass"):
            item(f" {nome} " in filtros, f"filtro {nome}")
        item(plataforma.codificador_funciona("prores_ks"), "ProRes 4444 (gráficos com alfa)")
        r = plataforma.resumo()
        item(True, f"H.265 da entrega: {r['h265']} · H.264 do reels: {r['h264']}")
        if r["h265"] == "libx265":
            aviso("sem codificador de hardware: a entrega em libx265 é lenta (funciona, só demora)")
    item(clash_instalada(), "fonte Clash Display", "uv run nolan instalar")
    item((RAIZ / "assets" / "fontes" / "jetbrains-mono" / "JetBrainsMono-Regular.ttf").exists(), "fonte JetBrains Mono")
    item(YUNET.exists(), "modelo de rosto YuNet", "uv run nolan instalar")
    sfx = [p.stem for p in (RAIZ / "assets" / "sfx").glob("*.wav")]
    item(len(sfx) >= 7, f"efeitos sonoros ({', '.join(sorted(sfx))})")
    from .transcrever import chave_elevenlabs

    if chave_elevenlabs():
        item(True, "transcrição: Scribe do ElevenLabs (chave encontrada)")
    else:
        aviso("sem ELEVENLABS_API_KEY: a transcrição cai no Parakeet local. Copie .env.exemplo para .env e cole a chave")
    from .transcrever import achar_parakeet

    achado = achar_parakeet()
    if achado:
        item(True, f"reserva local: Parakeet v3 ({achado[1]}) em {achado[0]}")
    elif chave_elevenlabs():
        aviso("reserva local (Parakeet v3) não achada: NOLAN_PARAKEET no .env ou uv run nolan instalar --parakeet")
    else:
        item(False, "transcrição: sem chave do Scribe e sem Parakeet",
             "ponha a chave no .env, aponte NOLAN_PARAKEET para um Parakeet v3 ou rode `uv run nolan instalar --parakeet`")
    try:
        import cv2
        import opentimelineio  # noqa: F401
        import skia  # noqa: F401
        import soundfile  # noqa: F401

        item(True, f"bibliotecas (skia, OpenCV {cv2.__version__}, soundfile, OTIO)")
    except ImportError as e:
        item(False, f"bibliotecas ({e.name})", "uv sync")
    livre = shutil.disk_usage(RAIZ).free / 1e9
    item(livre > 20, f"espaço livre: {livre:.0f} GB", "libere espaço: um vídeo de 24 min usa ~12 GB entre trabalho/ e saida/")
    if 20 < livre < 60:
        aviso("um vídeo longo de 24 min usa ~12 GB (imagem + entrega; mais com --prores); apague a trabalho/ dos episódios já publicados")
    print("Tudo certo." if not problemas else f"{problemas} problema(s).")
    if problemas:
        sys.exit(1)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="nolan", description="Motor de edição do canal (ver CLAUDE.md).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doutor", help="confere a instalação")
    p = sub.add_parser("instalar", help="baixa fontes e modelos que não vão para o git")
    p.add_argument("--forcar", action="store_true")
    p.add_argument("--parakeet", action="store_true", help="também baixa o Parakeet v3 (transcrição local de reserva)")

    p = sub.add_parser("novo", help="cria um episódio")
    p.add_argument("pasta", help="episodios/<slug> (ou um caminho)")
    p.add_argument("--camera", help="filmagem principal (câmera ou avatar)")
    p.add_argument("--tela", help="gravação de tela separada (OBS)")
    from .episodio import FORMATOS

    p.add_argument("--formato", default="longo", choices=FORMATOS)
    p.add_argument("--voz", help="narração mestre; obrigatória no reels-avatar")
    p.add_argument("--trecho", nargs=2, type=float, metavar=("INI", "FIM"), help="só este trecho da fonte (s)")
    p.add_argument("--titulo")

    p = sub.add_parser("tokens-avatar", help="imprime CSS de marca para cenas externas do reels-avatar")
    for nome, ajuda in [("cenas-avatar", "valida as âncoras/cenas e monta o plano do reels-avatar"),
                        ("transcrever", "transcrição literal com tempo por palavra"),
                        ("decupar", "takes, bordas e auditoria → corte.json"),
                        ("graficos", "spec.yaml → gráficos ancorados na fala e eventos"),
                        ("previas", "PNG de cada gráfico sobre a filmagem (rápido, antes da imagem)"),
                        ("rosto", "detecção do rosto (2 por segundo)"),
                        ("legenda", "SRT do YouTube"),
                        ("imagem", "câmera virtual + gráficos + legenda queimada → trabalho/imagem.mp4"),
                        ("audio", "voz, efeitos, música e mix → trabalho/audio/mix.wav"),
                        ("montar", "imagem + mix → entrega, capítulos e OTIO"),
                        ("qa", "controle de qualidade da entrega"),
                        ("tudo", "da transcrição ao QA")]:
        p = sub.add_parser(nome, help=ajuda)
        p.add_argument("episodio")
        if nome in ("transcrever", "tudo"):
            p.add_argument("--motor", choices=["auto", "scribe", "parakeet"],
                           help="auto (padrão): Scribe se houver chave, senão Parakeet local")
            p.add_argument("--de-arquivo", type=Path, help="importa transcrição pronta (JSON do Scribe)")
        if nome == "decupar":
            p.add_argument("--bordas", action="store_true", help="refaz só as bordas com as decisões já gravadas")
        if nome == "graficos":
            p.add_argument("--prores", action="store_true",
                           help="também grava os pedaços ProRes 4444 com alfa (para o DaVinci Resolve)")

    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        _rodar(a)
    except ErroNolan as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\ninterrompido", file=sys.stderr)
        sys.exit(130)
    if a.cmd not in ("doutor", "tokens-avatar"):
        info(f"{a.cmd}: {time.time() - t0:.0f} s")


def _rodar(a) -> None:
    if a.cmd == "doutor":
        return doutor(a)
    if a.cmd == "tokens-avatar":
        m = _modulo("reels_avatar")
        return print(m.css_da_marca(), end="")
    if a.cmd == "instalar":
        from .instalar import instalar

        return instalar(a.forcar, a.parakeet)
    if a.cmd == "novo":
        from .episodio import novo

        pasta = Path(a.pasta)
        if not pasta.is_absolute() and len(pasta.parts) == 1:
            pasta = RAIZ / "episodios" / pasta
        novo(pasta, a.camera, a.formato, a.tela, tuple(a.trecho) if a.trecho else None, a.titulo, a.voz)
        return
    ep = _ep(a.episodio)
    etapas = {
        "cenas-avatar": lambda: _modulo("reels_avatar").validar(ep),
        "transcrever": lambda: _transcrever(ep, a),
        "decupar": lambda: _modulo("decupagem").decupar(ep, getattr(a, "bordas", False)),
        "graficos": lambda: _modulo("graficos").montar_graficos(ep, prores=getattr(a, "prores", None) or None),
        "previas": lambda: (_modulo("reels_avatar").validar(ep) if ep.avatar_vertical
                            else _modulo("graficos").previas(ep)),
        "rosto": lambda: (info("reels-avatar: o enquadramento é da cena; confira rosto no QA visual.")
                         if ep.avatar_vertical else _modulo("rosto").detectar(ep)),
        "imagem": lambda: (_modulo("reels_avatar") if ep.avatar_vertical
                           else _modulo("camera")).renderizar(ep),
        "audio": lambda: _modulo("audio").mixar(ep),
        "legenda": lambda: _modulo("legenda").srt(ep),
        "montar": lambda: _modulo("montar").montar(ep),
        "qa": lambda: _qa(ep),
    }
    if a.cmd == "tudo":
        if not (ep.trabalho / "transcricao.json").exists() or a.de_arquivo:
            _transcrever(ep, a)
        preparo = ("cenas-avatar", "graficos") if ep.avatar_vertical else ("graficos", "rosto")
        for nome in ("decupar", *preparo, "legenda", "imagem", "audio", "montar", "qa"):
            info(f"== {nome}")
            etapas[nome]()
        return
    etapas[a.cmd]()


def _transcrever(ep, a):
    from .transcrever import transcrever

    transcrever(ep, getattr(a, "motor", None), getattr(a, "de_arquivo", None))


def _qa(ep):
    from .qa import qa

    if not qa(ep):
        falhar("o QA achou erro: veja saida/qa.md")


def _modulo(nome):
    import importlib

    return importlib.import_module(f"nolan.{nome}")


if __name__ == "__main__":
    main()
