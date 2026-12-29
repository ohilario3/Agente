"""Montagem final: a imagem pronta (trabalho/imagem.mp4) + o mix → o arquivo de entrega.

O vídeo já sai do render da imagem no codec de entrega, com gráficos e legenda;
aqui ele é copiado sem regravar e ganha o áudio. Antes, confere que a imagem e o
mix foram feitos com o corte, os eventos, o spec e a marca atuais (assinatura).

Também grava: capítulos do YouTube, a linha do tempo em OTIO (para revisar ou
terminar no DaVinci Resolve) e o controle de qualidade roda depois.
"""

from __future__ import annotations

from pathlib import Path

from .episodio import Episodio
from .util import aviso, falhar, ffmpeg, info, ok, video_info


def _em_dia(ep: Episodio, arq: Path, marca: Path, etapa: str) -> None:
    from .util import ler_json

    if not arq.exists() or not marca.exists():
        falhar(f"falta {arq.relative_to(ep.pasta)}. Rode `nolan {etapa}`.")
    if ler_json(marca).get("assinatura") != ep.assinatura():
        falhar(f"{arq.relative_to(ep.pasta)} foi feito com outra versão do corte, dos eventos, do spec ou "
               f"da marca. Rode `nolan {etapa}` de novo.")


def montar(ep: Episodio) -> Path:
    img = ep.trabalho / "imagem.mp4"
    mix = ep.trabalho / "audio" / "mix.wav"
    _em_dia(ep, img, ep.trabalho / "imagem.json", "imagem")
    _em_dia(ep, mix, ep.trabalho / "audio" / "mix.json", "audio")
    total = ep.corte().total
    dest = ep.saida / f"{ep.slug}.mp4"
    info(f"montando {dest.name} ({total} quadros)")
    ffmpeg("-i", img, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", dest)
    n = video_info(dest)["quadros"]
    if n != total:
        falhar(f"{dest.name} saiu com {n} quadros; a linha tem {total}.")
    ok(f"entrega: {dest.relative_to(ep.pasta)}")
    capitulos(ep)
    if ep.avatar_vertical:
        # A composição é de múltiplas fontes: a OTIO de câmera única mentiria.
        # O plano com âncoras e clipes fica em trabalho/cenas_avatar.json.
        return dest
    try:
        otio(ep)
    except Exception as e:  # a OTIO é uma conveniência: não derruba a entrega
        aviso(f"não gravei a OTIO: {e}")
    return dest


def _mss(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def capitulos(ep: Episodio) -> Path | None:
    ev = ep.ler("eventos.json")
    caps = ev["capitulos"]
    if not caps:
        return None
    fps = ev["fps"]
    intro = ep.spec().get("intro", "Introdução")
    itens = []
    if caps[0]["quadro"] / fps >= 10:
        itens.append((0.0, intro))
    for c in caps:
        itens.append((0.0 if not itens else c["quadro"] / fps, c["titulo"]))
    linhas = [f"{_mss(s)} {nome}" for s, nome in itens]
    if len(itens) < 3:
        aviso("o YouTube só mostra capítulos com 3 ou mais itens.")
    for (a, _), (b, nome) in zip(itens, itens[1:]):
        if b - a < 10:
            aviso(f"capítulo “{nome}” com menos de 10 s: o YouTube ignora a lista inteira.")
    p = ep.saida / "capitulos.txt"
    p.write_text("\n".join(linhas) + "\n", "utf-8")
    ok(f"capítulos → {p.relative_to(ep.pasta)}")
    return p


def _itens_concat(lista: Path, fps: float) -> list[tuple[str, int]]:
    itens, atual = [], None
    for linha in lista.read_text("utf-8").splitlines():
        if linha.startswith("file "):
            atual = [linha[6:-1], 0]
            itens.append(atual)
        elif linha.startswith("duration ") and atual:
            atual[1] = int(round(float(linha.split()[1]) * fps))
    return [(a, n) for a, n in itens]


def otio(ep: Episodio) -> Path:
    import opentimelineio as otio_

    fps = ep.fmt.fps
    corte = ep.corte()
    ev = ep.ler("eventos.json")
    rt = otio_.opentime.RationalTime
    tr_ = otio_.opentime.TimeRange
    linha = otio_.schema.Timeline(name=ep.slug)
    v1 = otio_.schema.Track(name="V1 câmera (fonte, sem a câmera virtual)", kind=otio_.schema.TrackKind.Video)
    fonte = ep.fonte("camera")
    ref = otio_.schema.ExternalReference(target_url=fonte.resolve().as_uri())
    for k, (a, b) in enumerate(corte.segmentos):
        v1.append(otio_.schema.Clip(name=f"seg{k:04d}", media_reference=ref.clone(),
                                    source_range=tr_(rt(a, fps), rt(b - a, fps))))
    linha.tracks.append(v1)
    for nome, rel in (ev.get("trilhas") or {}).items():  # só com `nolan graficos --prores`
        lista = ep.trabalho / rel
        tr = otio_.schema.Track(name=f"V {nome}", kind=otio_.schema.TrackKind.Video)
        for arq, n in _itens_concat(lista, fps):
            if arq == "vazio.mov":
                tr.append(otio_.schema.Gap(source_range=tr_(rt(0, fps), rt(n, fps))))
            else:
                url = (lista.parent / arq).resolve().as_uri()
                tr.append(otio_.schema.Clip(name=Path(arq).stem,
                                            media_reference=otio_.schema.ExternalReference(target_url=url),
                                            source_range=tr_(rt(0, fps), rt(n, fps))))
        linha.tracks.append(tr)
    a1 = otio_.schema.Track(name="A1 mix", kind=otio_.schema.TrackKind.Audio)
    mix = (ep.trabalho / "audio" / "mix.wav").resolve().as_uri()
    a1.append(otio_.schema.Clip(name="mix", media_reference=otio_.schema.ExternalReference(target_url=mix),
                                source_range=tr_(rt(0, fps), rt(corte.total, fps))))
    linha.tracks.append(a1)
    p = ep.saida / f"{ep.slug}.otio"
    otio_.adapters.write_to_file(linha, str(p))
    ok(f"linha do tempo → {p.relative_to(ep.pasta)}")
    return p

