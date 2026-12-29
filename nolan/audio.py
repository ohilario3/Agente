"""Áudio: voz cortada e tratada, efeitos nos gráficos, música por capítulo, mix a −14 LUFS.

    voz      o áudio da fonte (ou a voz limpa do Adobe Podcast, `fontes.voz_limpa`),
             cortado igual à imagem, com 4 ms de fade em cada emenda (sem clique e
             sem mudar a duração). Depois: passa-altas 80 Hz e compressor −18 dB 3:1.
             Voz de IA (formato avatar) não passa pela cadeia: já vem tratada.
    sfx      cada evento do eventos.json no seu quadro, com o ganho da tabela
             (gráficos, capítulos, revelação e as trocas de cena do reels-avatar).
    música   uma faixa por capítulo (spec.musica), 20 dB abaixo da voz, com EQ,
             ducking de −4 dB extra na fala, subida de 5 dB na virada de capítulo,
             fade de 1 s no início e 3 s no fim.
    mix      soma, loudnorm em duas passadas (−14 LUFS, −1,5 dBTP, LRA 11) e
             limitador a −1,2 dB.

Nunca J/L cut na voz. Saída: trabalho/audio/mix.wav (48 kHz, 24 bits, estéreo).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from .episodio import Episodio
from .tokens import t
from .util import RAIZ, aviso, falhar, ffmpeg, info, ok

TAXA = 48000


def _ler(caminho: Path) -> np.ndarray:
    import soundfile as sf

    x, sr = sf.read(str(caminho), dtype="float32", always_2d=True)
    if sr != TAXA:
        falhar(f"{caminho.name} está em {sr} Hz; esperado {TAXA}.")
    return x


def _gravar(caminho: Path, x: np.ndarray, bits: str = "FLOAT") -> None:
    import soundfile as sf

    caminho.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(caminho), x, TAXA, subtype=bits)


def _db(x):
    return 10 ** (x / 20)


def medir(caminho: Path) -> dict:
    """Loudness integrada, true peak e LRA (loudnorm, primeira passada)."""
    a = t("audio.alvo")
    r = ffmpeg("-i", caminho, "-af",
               f"loudnorm=I={a['lufs_integrado']}:TP={a['true_peak_dbtp']}:LRA={a['lra']}:print_format=json",
               "-f", "null", "-")
    txt = r.stderr.decode("utf-8", "replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", txt, re.S)
    if not m:
        falhar(f"não consegui medir a loudness de {caminho.name}")
    return json.loads(m.group(0))


# --- voz -------------------------------------------------------------------------
def voz(ep: Episodio) -> Path:
    corte = ep.corte()
    fps = corte.fps
    pasta = ep.trabalho / "audio"
    fonte = ep.caminho((ep.cfg.get("fontes") or {}).get("voz_limpa")) or ep.fonte("camera")
    if not fonte.exists():
        falhar(f"fontes.voz_limpa não existe: {fonte}")
    a0, b1 = corte.segmentos[0][0] / fps, corte.segmentos[-1][1] / fps
    bruto = pasta / "fonte48k.wav"
    ffmpeg("-ss", f"{a0:.6f}", "-to", f"{b1 + 0.1:.6f}", "-i", fonte, "-map", "0:a:0", "-ac", "1",
           "-ar", str(TAXA), "-af", "aresample=async=1:first_pts=0", "-c:a", "pcm_f32le", bruto)
    x = _ler(bruto)[:, 0]
    fade = int(TAXA * 0.004)
    rampa = np.linspace(0, 1, fade, dtype=np.float32)
    partes = []
    for a, b in corte.segmentos:
        ia, ib = int(round((a / fps - a0) * TAXA)), int(round((b / fps - a0) * TAXA))
        n = int(round((b - a) / fps * TAXA))
        seg = x[ia:ia + n].copy()
        if len(seg) < n:
            seg = np.pad(seg, (0, n - len(seg)))
        seg[:fade] *= rampa
        seg[-fade:] *= rampa[::-1]
        partes.append(seg)
    cortada = np.concatenate(partes)
    esperado = int(round(corte.total / fps * TAXA))
    cortada = np.pad(cortada, (0, max(0, esperado - len(cortada))))[:esperado]
    _gravar(pasta / "voz_cortada.wav", cortada)
    destino = pasta / "voz.wav"
    if ep.voz_de_avatar or (ep.cfg.get("voz") or {}).get("cadeia") is False:
        _gravar(destino, cortada)
    else:
        v = t("audio.voz")
        c = v["compressor"]
        ffmpeg("-i", pasta / "voz_cortada.wav", "-af",
               f"highpass=f={v['passa_alta_hz']},"
               f"acompressor=threshold={_db(c['limiar_db']):.5f}:ratio={c['razao']}:"
               f"attack={c['ataque_ms']}:release={c['release_ms']}",
               "-c:a", "pcm_f32le", destino)
    ok(f"voz: {len(corte.segmentos)} emendas, {esperado / TAXA / 60:.1f} min")
    return destino


# --- sfx -------------------------------------------------------------------------
def sfx(ep: Episodio, n: int) -> np.ndarray:
    ev = ep.ler("eventos.json")
    fps = ev["fps"]
    pista = np.zeros((n, 2), np.float32)
    cache: dict[str, np.ndarray] = {}
    faltando = set()
    for s in ev["sfx"]:
        arq = s["arquivo"]
        caminho = RAIZ / "assets" / "sfx" / f"{arq}.wav"
        if not caminho.exists():
            faltando.add(arq)
            caminho = RAIZ / "assets" / "sfx" / "swoosh1.wav"
        if arq not in cache:
            som = _ler(caminho)
            cache[arq] = som if som.shape[1] == 2 else np.repeat(som, 2, axis=1)
        som = cache[arq] * _db(s["ganho_db"])
        pos = int(round(s["quadro"] / fps * TAXA))
        if s.get("pico_no_quadro"):
            pos -= int(np.argmax(np.abs(som).sum(axis=1)))
        if s.get("fim_no_quadro"):
            pos -= len(som)
        ini = max(0, pos)
        corte_ini = ini - pos
        fim = min(n, pos + len(som))
        if fim > ini:
            pista[ini:fim] += som[corte_ini:corte_ini + fim - ini]
    if faltando:
        aviso(f"sem arquivo de efeito para: {', '.join(sorted(faltando))}; usei swoosh1 no lugar (assets/sfx/)")
    return pista


# --- música ----------------------------------------------------------------------
def _envelope_fala(voz_x: np.ndarray) -> np.ndarray:
    """1 onde há fala (janelas de 50 ms acima de −45 dB), com ataque e release; a 100 Hz."""
    d = t("audio.musica.ducking")
    passo = TAXA // 100
    jan = int(TAXA * d["janela_ms"] / 1000)
    n = len(voz_x) // passo
    rms = np.array([np.sqrt(np.mean(voz_x[k * passo:k * passo + jan] ** 2) + 1e-12) for k in range(n)])
    fala = (20 * np.log10(rms) > d["limiar_db"]).astype(np.float32)
    out = np.zeros_like(fala)
    ka, kr = 1 - np.exp(-1 / (d["ataque_ms"] / 10)), 1 - np.exp(-1 / (d["release_ms"] / 10))
    v = 0.0
    for k, f in enumerate(fala):
        v += (f - v) * (ka if f > v else kr)
        out[k] = v
    return out


def musica(ep: Episodio, n: int, voz_x: np.ndarray) -> np.ndarray | None:
    faixas = ep.spec().get("musica") or []
    if not faixas:
        info("sem música no spec (spec.musica): mix só com voz e efeitos")
        return None
    m = t("audio.musica")
    ev = ep.ler("eventos.json")
    fps = ev["fps"]
    pasta = ep.trabalho / "audio"
    bordas = [0] + [int(round(c["quadro"] / fps * TAXA)) for c in ev["capitulos"]] + [n]
    bordas = sorted(set(min(max(b, 0), n) for b in bordas))
    pista = np.zeros((n, 2), np.float32)
    eq = (f"highpass=f={m['eq']['passa_alta_hz']},"
          f"equalizer=f={m['eq']['corte_hz']}:t=o:w={m['eq']['largura_oitavas']}:g={m['eq']['corte_db']}")
    xf = int(TAXA * m["emenda_crossfade_s"])
    for k, (a, b) in enumerate(zip(bordas, bordas[1:])):
        item = faixas[min(k, len(faixas) - 1)] if m["uma_faixa_por_capitulo"] else faixas[0]
        arq = ep.caminho(item["arquivo"] if isinstance(item, dict) else item)
        if not arq or not arq.exists():
            falhar(f"música não encontrada: {arq}")
        dec = pasta / f"musica_{k:02d}.wav"
        ffmpeg("-i", arq, "-ac", "2", "-ar", str(TAXA), "-af", eq, "-c:a", "pcm_f32le", dec)
        fx = _ler(dec)
        tam = b - a
        seg = fx[:tam].copy()
        while len(seg) < tam:  # repete com crossfade na emenda
            resto = fx[:tam - len(seg) + xf]
            c = min(xf, len(seg), len(resto))
            r = np.linspace(0, 1, c, dtype=np.float32)[:, None]
            seg[-c:] = seg[-c:] * (1 - r) + resto[:c] * r
            seg = np.concatenate([seg, resto[c:]])
        seg = seg[:tam]
        vc = m["virada_de_capitulo"]
        fi, fo = int(TAXA * vc["fade_entrada_s"]), int(TAXA * vc["fade_saida_s"])
        if k > 0:
            seg[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
        if b < n:
            seg[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
        pista[a:b] = seg

    # nível: 20 dB abaixo da voz (loudness integrada de cada uma)
    _gravar(pasta / "_voz_tmp.wav", voz_x[:, None])
    _gravar(pasta / "_mus_tmp.wav", pista)
    lv, lm = float(medir(pasta / "_voz_tmp.wav")["input_i"]), float(medir(pasta / "_mus_tmp.wav")["input_i"])
    ganho_db = (lv - m["abaixo_da_voz_db"]) - lm
    # envelope a 100 Hz: ducking, viradas, tela cheia, fades do vídeo
    env_n = n // (TAXA // 100) + 1
    tt = np.arange(env_n) / 100
    fala = _envelope_fala(voz_x)
    fala = np.pad(fala, (0, max(0, env_n - len(fala))))[:env_n]
    g = ganho_db + m["ducking"]["extra_db"] * fala
    vc = m["virada_de_capitulo"]
    for c in ev["capitulos"]:
        s = c["quadro"] / fps
        x = (tt - (s + vc["sobe_de_s"])) / (vc["sobe_ate_s"] - vc["sobe_de_s"])
        dentro = (x >= 0) & (x <= 1)
        g[dentro] += vc["sobe_db"] * np.sin(np.pi * x[dentro]) ** 1.5
    lin = _db(g)
    for a, _ in ev.get("tela_cheia", []):
        s = a / fps
        tc = m["tela_cheia"]
        lin[(tt >= s - tc["sai_antes_s"]) & (tt < s + tc["volta_em_s"])] = 0.0
    dur = n / TAXA
    lin *= np.clip(tt / m["fade_inicio_s"], 0, 1) * np.clip((dur - tt) / m["fade_fim_s"], 0, 1)
    passo = 10 * TAXA
    for i in range(0, n, passo):
        idx = np.arange(i, min(n, i + passo)) / TAXA
        pista[i:i + len(idx)] *= np.interp(idx, tt, lin).astype(np.float32)[:, None]
    for f in (pasta / "_voz_tmp.wav", pasta / "_mus_tmp.wav"):
        f.unlink(missing_ok=True)
    info(f"música {ganho_db:+.1f} dB → voz {lv:.1f} LUFS, música {lm + ganho_db:.1f} LUFS "
         f"(diferença {lv - lm - ganho_db:.1f} dB, −4 dB a mais na fala)")
    return pista


# --- mix -------------------------------------------------------------------------
def mixar(ep: Episodio) -> Path:
    assinatura = ep.assinatura()
    pasta = ep.trabalho / "audio"
    v = _ler(voz(ep))[:, 0]
    n = len(v)
    pista = np.repeat(v[:, None], 2, axis=1) + sfx(ep, n)
    mus = musica(ep, n, v)
    if mus is not None:
        pista += mus
    bruto = pasta / "mix_bruto.wav"
    _gravar(bruto, pista)
    a = t("audio.alvo")
    med = medir(bruto)
    dest = pasta / "mix.wav"
    ffmpeg("-i", bruto, "-af",
           f"loudnorm=I={a['lufs_integrado']}:TP={a['true_peak_dbtp']}:LRA={a['lra']}:"
           f"measured_I={med['input_i']}:measured_TP={med['input_tp']}:measured_LRA={med['input_lra']}:"
           f"measured_thresh={med['input_thresh']}:offset={med['target_offset']}:linear=true,"
           f"alimiter=limit={_db(a['limitador_db']):.4f}:level=false",
           "-ar", str(a["taxa"]), "-c:a", "pcm_s24le", dest)
    fim = medir(dest)
    ep.gravar("audio/mix.json", {"assinatura": assinatura})
    ok(f"mix: {float(fim['input_i']):.1f} LUFS, pico {float(fim['input_tp']):.1f} dBTP, "
       f"LRA {float(fim['input_lra']):.1f} → {dest.relative_to(ep.pasta)}")
    return dest
