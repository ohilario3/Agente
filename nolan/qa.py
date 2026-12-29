"""Controle de qualidade da entrega: o que dá para conferir por máquina, confere.

Também tira um quadro de cada gráfico do vídeo final (saida/quadros/) e mede o
contraste do texto contra o pixel que está de fato atrás dele, na imagem final:
cor do texto contra o 95º percentil de luminância do fundo dentro da caixa do
texto (o pior caso realista). Abaixo de 4,5:1 é erro.

O que a máquina não confere (ritmo, piada, se o gráfico diz a coisa certa) está
em docs/qa.md e é o olho de quem edita.
"""

from __future__ import annotations

import numpy as np

from .episodio import Episodio
from .perfis import aposentado
from .tokens import t
from .util import ler_json, ffmpeg, info, ok, aviso, sondar, video_info


def _lum(rgb: np.ndarray) -> np.ndarray:
    c = rgb.astype(np.float32) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def _quadro_final(ep: Episodio, video, q: int) -> np.ndarray:
    f = ep.fmt
    r = ffmpeg("-ss", f"{(q + 0.25) / f.fps:.6f}", "-i", video, "-frames:v", "1",
               "-vf", "scale=in_color_matrix=bt709:in_range=limited,format=rgb24",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    return np.frombuffer(r.stdout, np.uint8)[: f.w * f.h * 3].reshape(f.h, f.w, 3)


def contraste(ep: Episodio, video) -> list[dict]:
    from .gfx.render import estado_inteiro, quadro
    from .graficos import montar_graficos

    pasta = ep.saida / "quadros"
    pasta.mkdir(exist_ok=True)
    res = montar_graficos(ep, so_resolver=True)
    out = []
    for ins in res["instancias"]:
        meio = (ins.passos_q[-1] + ins.fim_q) // 2
        final = _quadro_final(ep, video, meio)
        import cv2

        cv2.imwrite(str(pasta / f"{ins.id}.png"), final[..., ::-1])
        if ins.tipo == "tag":
            continue
        if ins.comp.vivo:
            ins.comp.quadro = meio - ins.passos_q[0]
        inteiro = estado_inteiro(ins.comp, ins.comp.passos - 1)
        alfa = quadro(ins.comp, inteiro, 0.0).rgba()[..., 3] / 255  # tudo o que o gráfico cobre
        ins.comp.so_texto = True
        g = quadro(ins.comp, inteiro, 0.0).rgba()
        escrita = g[..., 3] / 255 > 0.92
        texto = escrita & (_lum(g[..., :3]) > 0.25)
        if texto.sum() < 50:
            continue
        ys, xs = np.nonzero(texto)
        caixa = np.zeros_like(texto)
        caixa[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = True
        fundo = caixa & (alfa < 0.7)
        if fundo.sum() < 50:
            continue
        lt = float(np.median(_lum(final[texto])))
        lf = float(np.percentile(_lum(final[fundo]), 95))
        c = (max(lt, lf) + 0.05) / (min(lt, lf) + 0.05)
        out.append({"id": ins.id, "contraste": round(c, 2), "aceito": ins.aceitar_contraste, "minimo": 4.5})
        # texto em destaque (rótulo, número): pode ficar abaixo do branco mesmo com o branco passando
        from .tokens import cor, usando_destaque

        with usando_destaque(ins.destaque):
            alvo = np.array(cor("destaque"), np.float32)
        perto = escrita & (np.abs(g[..., :3].astype(np.float32) - alvo).max(axis=-1) < 30)
        if perto.sum() < 30:
            continue
        ys, xs = np.nonzero(perto)
        caixa = np.zeros_like(perto)
        caixa[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = True
        fundo = caixa & (alfa < 0.7)
        if fundo.sum() < 50:
            continue
        lt = float(np.median(_lum(final[perto])))
        lf = float(np.percentile(_lum(final[fundo]), 95))
        c = (max(lt, lf) + 0.05) / (min(lt, lf) + 0.05)
        out.append({"id": f"{ins.id} (destaque {'alternativo' if ins.destaque == 'alternativo' else 'principal'})",
                    "contraste": round(c, 2), "aceito": ins.aceitar_contraste,
                    "minimo": 3.0 if ins.tipo == "capitulo" else 4.5,
                    "trocar": ins.destaque != "alternativo"})
    return out


def qa(ep: Episodio) -> bool:
    video = ep.saida / f"{ep.slug}.mp4"
    linhas, erros = [f"# QA: {ep.slug}", ""], 0

    def item(cond: bool, txt: str, erro: bool = True):
        nonlocal erros
        if not cond and erro:
            erros += 1
        linhas.append(f"- {'✓' if cond else ('✗' if erro else '!')} {txt}")

    inf = video_info(video)
    total = ep.corte().total
    item(inf["quadros"] == total, f"quadros: {inf['quadros']} (linha {total})")
    item((inf["w"], inf["h"]) == (ep.fmt.w, ep.fmt.h), f"resolução {inf['w']}x{inf['h']}")
    item(abs(inf["fps"] - ep.fmt.fps) < 0.01, f"fps {inf['fps']:.3f}")
    v = next(s for s in sondar(video)["streams"] if s["codec_type"] == "video")
    esperado = "h264" if ep.vertical else "hevc"
    item(v["codec_name"] == esperado, f"codec {v['codec_name']} {v.get('pix_fmt')}")
    if ep.vertical:
        item(inf["duracao"] <= t("entrega.reels_shorts.max_s"), f"duração {inf['duracao']:.1f}s (máx. 90 s)")

    from .audio import medir

    a = t("audio.alvo")
    m = medir(video)
    lufs, tp = float(m["input_i"]), float(m["input_tp"])
    item(abs(lufs - a["lufs_integrado"]) <= 1.0, f"loudness {lufs:.1f} LUFS (alvo {a['lufs_integrado']})")
    item(tp <= a["true_peak_dbtp"] + 0.5, f"true peak {tp:.1f} dBTP (máx. {a['true_peak_dbtp']})")

    dec = (ep.trabalho / "decupagem.md").read_text("utf-8") if (ep.trabalho / "decupagem.md").exists() else ""
    item("Nenhuma palavra cortada" in dec, "decupagem: Nenhuma palavra cortada")
    tr = ep.trabalho / "transcricao.json"
    origem = ler_json(tr).get("origem", "?") if tr.exists() else "?"
    item(not origem.startswith("parakeet"), f"transcrição: {origem}", erro=False)

    srt = ep.saida / f"{ep.slug}.srt"
    if srt.exists():
        blocos = [b.split("\n") for b in srt.read_text("utf-8").strip().split("\n\n") if b.strip()]
        longos = [b for b in blocos if len(" ".join(b[2:])) > t("legenda.bloco_max_caracteres")]
        item(not longos, f"legenda: {len(blocos)} blocos, {len(longos)} acima de 54 caracteres")
        velho = aposentado(" ".join(" ".join(b[2:]) for b in blocos))
        if velho:
            item(False, f"legenda cita “{velho}”, perfil aposentado; o certo é {t('marca.perfis.instagram')}",
                 erro=velho.startswith("@"))
    else:
        item(False, "legenda: falta o SRT (`nolan legenda`)", erro=not ep.vertical)

    if ep.avatar_vertical:
        from .reels_avatar import invasoes, planejar

        cenas = planejar(ep)
        arq = ep.trabalho / "cenas_avatar.json"
        plano = ler_json(arq) if arq.is_file() else {}
        item(plano.get("assinatura") == ep.assinatura(), "plano das cenas corresponde à mídia, ao corte e à marca")
        item(cenas[0].tem_avatar and cenas[-1].tem_avatar,
             "avatar abre e fecha o reel; não há modo de rosto sozinho")
        ruins = invasoes(ep, cenas)
        item(not ruins, "zona morta do Instagram livre nos painéis" if not ruins else
             "zona morta do Instagram invadida: " + "; ".join(f"cena {n}, {onde}" for n, onde in ruins))
        item(srt.exists(), "SRT completo obrigatório no avatar vertical")
        alvo = t("reels_avatar.fracao_rosto")
        fracao = sum(c.fim - c.ini for c in cenas if c.tem_avatar) / total
        item(alvo[0] <= fracao <= alvo[1], f"avatar visível em {fracao:.0%} do corte", erro=False)
        pasta = ep.saida / "quadros"
        pasta.mkdir(exist_ok=True)
        for k, cena in enumerate(cenas, 1):
            for nome, q in (("inicio", cena.ini), ("meio", (cena.ini + cena.fim - 1) // 2),
                            ("fim", cena.fim - 1)):
                ffmpeg("-ss", f"{(q + 0.25) / ep.fmt.fps:.6f}", "-i", video, "-frames:v", "1",
                       pasta / f"cena-{k:02}-{nome}.png")
        linhas += ["", "Revisão visual obrigatória em movimento: boca, queixo, olhos, área segura,",
                   "contraste dos textos achatados nas cenas externas, continuidade e sincronia.",
                   "O QA automático não certifica esses critérios visuais."]

    cap = ep.saida / "capitulos.txt"
    if cap.exists():
        n = len(cap.read_text("utf-8").strip().splitlines())
        item(n >= 3, f"capítulos: {n} (YouTube pede 3 ou mais)", erro=False)

    info("medindo o contraste dos gráficos no vídeo final")
    for c in contraste(ep, video):
        m = c["minimo"]
        mm = f"{m:.1f}".replace(".", ",")
        if c["contraste"] < m and c["aceito"]:
            item(False, f"contraste {c['id']}: {c['contraste']:.2f}:1, abaixo de {mm} mas aceito no spec "
                        f"(aceitar_contraste)", erro=False)
        elif c.get("trocar") and c["contraste"] < m:
            item(False, f"contraste {c['id']}: {c['contraste']:.2f}:1 (mín. {mm}): o fundo come o vermelho; "
                        "experimente `destaque: alternativo` (Elétrico Claro) nesse gráfico")
        else:
            item(c["contraste"] >= m, f"contraste {c['id']}: {c['contraste']:.2f}:1 (mín. {mm})"
                 + ("" if c["contraste"] >= m else ": algo claro passa atrás do texto; mude `em`/`ate` "
                    "ou, depois de olhar o quadro, marque `aceitar_contraste: true`"))
    linhas += ["", "Quadros de cada gráfico em saida/quadros/: olhe todos antes de publicar.",
               "Checklist humano: docs/qa.md."]
    p = ep.saida / "qa.md"
    p.write_text("\n".join(linhas) + "\n", "utf-8")
    (ok if not erros else aviso)(f"QA: {erros} erro(s) → {p.relative_to(ep.pasta)}")
    return erros == 0
