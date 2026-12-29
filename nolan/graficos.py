"""Do spec.yaml às trilhas de gráfico (V2) e aos eventos que câmera e áudio seguem.

Cada gráfico do spec é ancorado num trecho da fala (`em: "dois milhões"`): ele
entra quando a palavra é dita, e os passos seguintes (itens de lista, linhas
de barras) entram nas âncoras de `passos_em`. A saída é no fim da frase que o
justifica (ou em `ate`/`dura_s`), e nunca encosta no próximo: 6 quadros de vão.

Render em pedaços (_in, _hold, _out) e trilha montada por lista do concat do
ffmpeg, sem regravar nada: o bloco de espera e o bloco vazio se repetem.

Saída:
    trabalho/gfx/<id>/...mov          pedaços ProRes 4444 com alfa
    trabalho/gfx/trilha_<nome>.txt    lista do concat (uma por trilha)
    trabalho/eventos.json             janelas, capítulos, ênfases e SFX em quadros da linha
    trabalho/fala.txt                 a fala editada com tempos (para escrever âncoras)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .episodio import Episodio
from .fala import Busca, editada
from .gfx.componentes import Componente, criar
from .gfx.render import duracoes, render_pedacos, render_vazio
from .perfis import conferir_spec
from .tokens import usando_destaque, t
from .util import RAIZ, aviso, falhar, info, ok

FIM = (".", "?", "!", "…")
TRILHA_DO_TIPO = {"tag": "tag"}


@dataclass
class Instancia:
    id: str
    tipo: str
    props: dict
    passos_q: list[int]
    fim_q: int | None
    ancora_fim: int | None  # índice da última palavra da última âncora
    trilha: str = "principal"
    comp: Componente | None = None
    aceitar_contraste: bool = False  # decisão humana no spec: olhou o quadro e aprovou
    destaque: str | None = None  # principal (Vermelho Turbo) ou alternativo (Elétrico Claro)
    pedacos: dict = field(default_factory=dict)


# --- a lista do concat -----------------------------------------------------------
class Trilha:
    """Sequência de pedaços com contagem exata de quadros."""

    def __init__(self, nome: str, pasta: Path, fps: float, vazio: tuple[str, int]):
        self.nome, self.pasta, self.fps = nome, pasta, fps
        self.vazio = vazio
        self.itens: list[tuple[str, int, int]] = []  # (arquivo, quadros do arquivo, quadros usados)
        self.cursor = 0

    def pedaco(self, arquivo: str, n_arquivo: int, usar: int | None = None) -> None:
        usar = n_arquivo if usar is None else usar
        if usar <= 0:
            return
        if usar > n_arquivo:
            falhar(f"pedaço {arquivo} tem {n_arquivo} quadros, pediram {usar}")
        self.itens.append((arquivo, n_arquivo, usar))
        self.cursor += usar

    def repetir(self, arquivo: str, n_arquivo: int, total: int) -> None:
        while total > 0:
            k = min(total, n_arquivo)
            self.pedaco(arquivo, n_arquivo, k)
            total -= k

    def vazio_ate(self, quadro: int) -> None:
        if quadro < self.cursor:
            falhar(f"trilha {self.nome}: sobreposição no quadro {quadro} (cursor {self.cursor})")
        self.repetir(*self.vazio, quadro - self.cursor)

    def gravar(self) -> Path:
        linhas = ["ffconcat version 1.0"]
        acc = 0
        for arq, n_arq, usar in self.itens:
            ini, fim = round(acc / self.fps, 6), round((acc + usar) / self.fps, 6)
            linhas.append(f"file '{arq}'")
            linhas.append(f"duration {fim - ini:.6f}")
            if usar < n_arq:
                linhas.append(f"outpoint {(usar - 0.5) / self.fps:.6f}")
            acc += usar
        p = self.pasta / f"trilha_{self.nome}.txt"
        p.write_text("\n".join(linhas) + "\n", "utf-8")
        return p


# --- spec → instâncias -------------------------------------------------------------
def _quadro(s: float, fps: float) -> int:
    return int(round(s * fps))


def _resolver(ep: Episodio, spec: dict, palavras: list[dict]) -> tuple[list[Instancia], dict]:
    conferir_spec(spec)
    fps, busca = ep.fmt.fps, Busca(palavras)
    total_s = palavras[-1]["f"] if palavras else 0
    inst: list[Instancia] = []
    eventos = {"capitulos": [], "enfases": [], "revelacao": None}

    def ancora(item: dict, chave: str, cursor: float, ctx: str) -> tuple[float, int, int | None]:
        if f"{chave}_s" in item:
            return float(item[f"{chave}_s"]), None, None
        a, b = busca.achar(str(item[chave]), max(cursor, float(item.get("apos_s", 0))), ctx)
        return palavras[a]["i"], a, b

    # tag do canal: nos primeiros segundos (longo e avatar)
    tag = spec.get("tag", False if ep.vertical else {})
    if tag is not False:
        tag = tag or {}
        ini = float(tag.get("em_s", 1.0))
        inst.append(Instancia("tag", "tag", {"texto": tag.get("texto", t("marca.tag_do_video"))},
                              [_quadro(ini, fps)], _quadro(ini + float(tag.get("dura_s", 5.0)), fps), None, "tag"))

    # capítulos: cartela + chicote + item da lista de capítulos
    cursor = 0.0
    for n, cap in enumerate(spec.get("capitulos") or [], start=1):
        ctx = f"(capítulo {n}: {cap.get('titulo', '')})"
        s, a, b = ancora(cap, "em", cursor, ctx)
        cursor = s + 0.01
        num = int(cap.get("numero", n))
        eventos["capitulos"].append({"quadro": _quadro(s, fps), "titulo": cap["titulo"], "numero": num})
        if cap.get("cartela", True):
            dura = float(cap.get("dura_s", 3.0))
            inst.append(Instancia(f"capitulo{num:02d}", "capitulo", {"numero": num, "titulo": cap["titulo"]},
                                  [_quadro(s, fps)], _quadro(s + dura, fps), None))

    # gráficos
    cursor = 0.0
    for k, g in enumerate(spec.get("graficos") or [], start=1):
        tipo = g.get("tipo")
        gid = str(g.get("id") or f"g{k:02d}_{tipo}")
        ctx = f"(gráfico {gid})"
        s0, a0, b0 = ancora(g, "em", cursor, ctx)
        passos = [s0]
        ultimo = b0
        c = s0 + 0.01
        for j, p in enumerate(g.get("passos_em") or []):
            sj, aj, bj = ancora({"em": p} if not isinstance(p, dict) else p, "em", c, f"{ctx} passo {j + 1}")
            passos.append(sj)
            ultimo = bj if bj is not None else ultimo
            c = sj + 0.01
        cursor = s0 + 0.01
        fim = None
        if "ate" in g or "ate_s" in g:
            if "ate_s" in g:
                fim = float(g["ate_s"])
            else:
                _, fb = busca.achar(str(g["ate"]), passos[-1], f"{ctx} ate")
                fim = palavras[fb]["f"] + t("legenda.segura_s")
        elif "dura_s" in g:
            fim = passos[-1] + float(g["dura_s"])
        inst.append(Instancia(gid, tipo, dict(g.get("props") or {}), [_quadro(x, fps) for x in passos],
                              _quadro(fim, fps) if fim is not None else None, ultimo,
                              TRILHA_DO_TIPO.get(tipo, "principal"),
                              aceitar_contraste=bool(g.get("aceitar_contraste", False)),
                              destaque=g.get("destaque") or ep.cfg.get("destaque")))

    cursor = 0.0
    for e in spec.get("enfases") or []:
        s, _, _ = ancora(e, "em", cursor, "(ênfase)")
        cursor = s + 0.01
        eventos["enfases"].append(_quadro(s, fps))
    if spec.get("revelacao"):
        s, _, _ = ancora(spec["revelacao"], "em", 0.0, "(revelação)")
        eventos["revelacao"] = _quadro(s, fps)
    eventos["total_s"] = total_s
    return inst, eventos


def _fim_padrao(ins: Instancia, palavras: list[dict], fps: float) -> int:
    """Fim da frase da última âncora + meio segundo, entre 2,5 s e 8 s depois do último passo."""
    ult = ins.passos_q[-1] / fps
    fim = ult + 4.0
    if ins.ancora_fim is not None:
        for w in palavras[ins.ancora_fim:]:
            if w["p"].endswith(FIM) or w["f"] - ult > 8.0:
                fim = w["f"] + t("legenda.segura_s")
                break
    fim = min(max(fim, ult + 2.5), ult + 8.0)
    return _quadro(fim, fps)


def _assinatura(ins: Instancia, ep: Episodio) -> str:
    h = hashlib.sha256()
    h.update(json.dumps([ins.tipo, ins.props, ep.fmt.w, ep.fmt.h, ep.fmt.fps], sort_keys=True,
                        ensure_ascii=False).encode())
    for p in (RAIZ / "marca" / "tokens.json", RAIZ / "nolan" / "gfx" / "componentes.py",
              RAIZ / "nolan" / "gfx" / "desenho.py", RAIZ / "nolan" / "gfx" / "render.py"):
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def _conferir_zona_morta(inst: list[Instancia], fmt) -> None:
    from .gfx.desenho import Quadro, desenhando
    from .gfx.render import estado_inteiro
    from .zona_morta import Fiscal

    fiscal = Fiscal(fmt) if inst else None
    for ins in inst:
        q = Quadro(fmt)
        q.limpar()
        with desenhando(None, sem_scrim=True):  # o scrim é fundo: pode sangrar
            ins.comp.desenhar(q, estado_inteiro(ins.comp, ins.comp.passos - 1), 0.0)
        onde = fiscal.invasao(q.rgba())
        if onde:
            falhar(f"{ins.id}: entra na zona morta do Instagram ({onde}). Encurte o texto ou troque o componente.")


def montar_graficos(ep: Episodio, so_resolver: bool = False, prores: bool | None = None) -> dict:
    """Resolve o spec na fala e grava trabalho/eventos.json.

    Os gráficos são desenhados no render da imagem (compositor.py). Os pedaços
    ProRes 4444 com alfa (_in/_hold/_out) e as listas de trilha só são gravados
    com prores=True (`nolan graficos --prores` ou `saida.prores: true` no
    episodio.yaml), para quem vai terminar no DaVinci Resolve.
    """
    fmt, fps = ep.fmt, ep.fmt.fps
    palavras = editada(ep)
    corte = ep.corte()
    total = corte.total
    (ep.trabalho / "fala.txt").write_text(
        "\n".join(f"{w['i']:8.2f}  {w['p']}" for w in palavras) + "\n", "utf-8")
    inst, ev = _resolver(ep, ep.spec(), palavras)

    d = duracoes(fmt)
    vao = fmt.q(t("movimento.vao_entre_graficos"))
    for ins in inst:
        with usando_destaque(ins.destaque):
            ins.comp = criar(ins.tipo, fmt, ins.props)
        ins.comp._destaque = ins.destaque
        if len(ins.passos_q) != ins.comp.passos:
            if len(ins.passos_q) == 1 and ins.comp.passos > 1:
                aviso(f"{ins.id}: {ins.comp.passos} passos sem `passos_em`; espaçando 1,2 s. "
                      f"Ancore cada item na fala.")
                ins.passos_q = [ins.passos_q[0] + _quadro(1.2 * k, fps) for k in range(ins.comp.passos)]
            else:
                falhar(f"{ins.id}: o componente tem {ins.comp.passos} passos e o spec ancorou "
                       f"{len(ins.passos_q)} (em + passos_em).")
        for k in range(1, len(ins.passos_q)):  # um passo não entra antes do anterior terminar de entrar
            if ins.passos_q[k] < ins.passos_q[k - 1] + d["in"]:
                ins.passos_q[k] = ins.passos_q[k - 1] + d["in"]
            if (ins.passos_q[k] - ins.passos_q[k - 1]) / fps > 20:
                aviso(f"{ins.id}: mais de 20 s parado entre os passos {k} e {k + 1}. Dividir ou repensar.")
        if ins.fim_q is None:
            ins.fim_q = _fim_padrao(ins, palavras, fps)
        ins.fim_q = max(ins.fim_q, ins.passos_q[-1] + d["in"])

    # sem sobreposição dentro da trilha: o anterior sai 6 quadros antes do próximo entrar
    for nome in {i.trilha for i in inst}:
        da_trilha = sorted([i for i in inst if i.trilha == nome], key=lambda i: i.passos_q[0])
        for a, b in zip(da_trilha, da_trilha[1:]):
            saida = 0 if a.comp.saida_seca else d["out"]
            limite = b.passos_q[0] - vao - saida
            if a.fim_q > limite:
                if limite < a.passos_q[-1] + d["in"]:
                    falhar(f"{a.id} e {b.id} se atropelam: {b.id} entra antes de {a.id} terminar de entrar. "
                           f"Mude uma das âncoras.")
                a.fim_q = limite
    for ins in inst:
        saida = 0 if ins.comp.saida_seca else d["out"]
        if ins.fim_q + saida > total:
            ins.fim_q = total - saida

    if fmt.vertical:
        _conferir_zona_morta(inst, fmt)
    if so_resolver:
        return {"instancias": inst, "eventos": ev}
    if prores is None:
        prores = bool((ep.cfg.get("saida") or {}).get("prores", False))
    if not prores:
        eventos = _eventos(ep, inst, ev, total, d)
        eventos["trilhas"] = {}
        ep.gravar("eventos.json", eventos)
        ok(f"{len(inst)} gráficos ancorados, {len(eventos['sfx'])} efeitos sonoros "
           f"(pedaços ProRes: `nolan graficos --prores`)")
        return eventos

    vivos = [i.id for i in inst if i.comp.vivo]
    if vivos:
        falhar(f"{', '.join(vivos)}: clipe 3D não vira pedaço ProRes. No Resolve, use o próprio .mov.")
    # render (com cache por assinatura)
    pasta = ep.trabalho / "gfx"
    pasta.mkdir(exist_ok=True)
    vazio = pasta / "vazio.mov"
    marca_vazio = pasta / "vazio.txt"
    assinatura_vazio = f"{fmt.w}x{fmt.h}@{fps}"
    if not vazio.exists() or not marca_vazio.exists() or marca_vazio.read_text() != assinatura_vazio:
        n_vazio = render_vazio(fmt, vazio)
        marca_vazio.write_text(assinatura_vazio)
    n_vazio = d["hold"]
    for ins in inst:
        sub = pasta / ins.id
        assin = _assinatura(ins, ep)
        marca = sub / "assinatura.json"
        if marca.exists() and json.loads(marca.read_text())["assinatura"] == assin:
            ins.pedacos = json.loads(marca.read_text())["pedacos"]
            continue
        info(f"render {ins.id} ({ins.tipo})")
        sub.mkdir(exist_ok=True)
        for velho in sub.glob("*.mov"):
            velho.unlink()
        ins.pedacos = {k: [f"{ins.id}/{arq}", n] for k, (arq, n) in render_pedacos(ins.comp, sub, ins.id).items()}
        marca.write_text(json.dumps({"assinatura": assin, "pedacos": ins.pedacos}))

    trilhas = {}
    for nome in sorted({i.trilha for i in inst} | {"principal"}):
        tr = Trilha(nome, pasta, fps, ("vazio.mov", n_vazio))
        for ins in sorted([i for i in inst if i.trilha == nome], key=lambda i: i.passos_q[0]):
            tr.vazio_ate(ins.passos_q[0])
            for k, sk in enumerate(ins.passos_q):
                arq, n = ins.pedacos[f"in{k}"]
                tr.pedaco(arq, n)
                prox = ins.passos_q[k + 1] if k + 1 < len(ins.passos_q) else ins.fim_q
                arq, n = ins.pedacos[f"hold{k}"]
                tr.repetir(arq, n, prox - tr.cursor)
            if "out" in ins.pedacos:
                arq, n = ins.pedacos["out"]
                tr.pedaco(arq, n)
        tr.vazio_ate(total)
        if tr.cursor != total:
            falhar(f"trilha {nome} com {tr.cursor} quadros, a linha tem {total}")
        trilhas[nome] = str(tr.gravar().relative_to(ep.trabalho))

    eventos = _eventos(ep, inst, ev, total, d)
    eventos["trilhas"] = trilhas
    ep.gravar("eventos.json", eventos)
    ok(f"{len(inst)} gráficos em {len(trilhas)} trilha(s), {len(eventos['sfx'])} efeitos sonoros")
    return eventos


def _sfx_cenas_avatar(ep: Episodio, total: int) -> list[dict]:
    """Reels-avatar: um whoosh por troca seca (do 2º quadro em diante) e os sons de ação da cena."""
    if not ep.avatar_vertical:
        return []
    cfg = t("audio.sfx.cena_avatar")
    cenas = ep.ler("cenas_avatar.json").get("cenas") or []
    out = []
    for k, cena in enumerate(cenas, 1):
        for qs, chave in cena.get("sons") or []:
            a = t(f"audio.sfx.acoes.{chave}")
            out.append({"quadro": int(qs), "arquivo": a["arquivo"], "ganho_db": a["ganho_db"],
                        "pico_no_quadro": a["pico"], "motivo": f"cena_avatar{k:02d}:acao:{chave}"})
        q = int(cena["ini"])
        if q <= 0:
            continue
        if q >= total:
            falhar(f"cena_avatar{k:02d}: quadro inicial {q} fora do corte (total {total}).")
        out.append({"quadro": q, "arquivo": cfg["arquivo"], "ganho_db": cfg["ganho_db"],
                    "pico_no_quadro": True, "motivo": f"cena_avatar{k:02d}:{cena.get('tipo', '?')}"})
    return out


def _eventos(ep: Episodio, inst: list[Instancia], ev: dict, total: int, d: dict) -> dict:
    fmt, fps = ep.fmt, ep.fmt.fps
    sfx_t = t("audio.sfx")
    antes = fmt.q(sfx_t["entrada_de_grafico"]["antes_quadros"])
    rodizio = sfx_t["entrada_de_grafico"]["arquivos"]
    r = 0
    sfx, lado, cheia, graf = [], [], [], []
    for ins in sorted(inst, key=lambda i: i.passos_q[0]):
        saida = 0 if ins.comp.saida_seca else d["out"]
        fim = ins.fim_q + saida
        graf.append({"id": ins.id, "tipo": ins.tipo, "trilha": ins.trilha, "passos": ins.passos_q,
                     "fim": ins.fim_q, "sai": fim, "lado": ins.comp.lado})
        if ins.comp.lado and ins.trilha == "principal":
            lado.append([ins.passos_q[0], fim])
        if ins.tipo == "tela_cheia":
            cheia.append([ins.passos_q[0], fim])
        for passo, nome, antecipa in ins.comp.sons:
            q = ins.passos_q[passo] - (antes if antecipa else 0)
            if nome == "entrada":
                arq, ganho = rodizio[r % len(rodizio)], sfx_t["entrada_de_grafico"]["ganho_db"]
                r += 1
            else:
                chave = {"item": "item_de_lista"}.get(nome, nome)
                arq, ganho = sfx_t[chave]["arquivo"], sfx_t[chave]["ganho_db"]
            sfx.append({"quadro": max(0, q), "arquivo": arq, "ganho_db": ganho, "motivo": f"{ins.id}:{nome}"})
    for cap in ev["capitulos"]:
        c = sfx_t["capitulo"]
        sfx.append({"quadro": cap["quadro"], "arquivo": c["arquivo"], "ganho_db": c["ganho_db"],
                    "pico_no_quadro": True, "motivo": f"capitulo{cap['numero']:02d}"})
    if ev["revelacao"] is not None:
        c = sfx_t["revelacao"]
        sfx.append({"quadro": ev["revelacao"], "arquivo": c["arquivo"], "ganho_db": c["ganho_db"],
                    "fim_no_quadro": True, "motivo": "revelação"})
    sfx.extend(_sfx_cenas_avatar(ep, total))
    return {"total": total, "fps": fps, "graficos": graf, "lado": lado, "tela_cheia": cheia,
            "capitulos": ev["capitulos"], "enfases": ev["enfases"], "sfx": sorted(sfx, key=lambda s: s["quadro"])}


def previas(ep: Episodio) -> list:
    """PNG de cada gráfico (estado final) sobre a filmagem do momento, sem esperar a câmera.

    Serve para conferir texto, quebra e contraste antes do render longo. A
    imagem de fundo é a fonte com a cor do canal, sem a câmera virtual: o
    enquadramento final (rosto para a direita) só aparece no vídeo montado.
    """
    import numpy as np

    from .gfx.render import previa
    from .util import ffmpeg as _ff

    fmt = ep.fmt
    res = montar_graficos(ep, so_resolver=True)
    corte = ep.corte()
    pasta = ep.trabalho / "gfx" / "previas"
    pasta.mkdir(parents=True, exist_ok=True)
    filtros = list(t("cor_da_imagem.rec709.filtros")) if ep.cfg.get("cor", "rec709") == "rec709" else []
    feitos = []
    for ins in res["instancias"]:
        meio = min((ins.passos_q[-1] + ins.fim_q) // 2, corte.total - 1)
        s = corte.linha_para_fonte(meio) / corte.fps
        r = _ff("-ss", f"{s:.6f}", "-i", ep.fonte("camera"), "-frames:v", "1", "-vf",
                ",".join(filtros + [f"scale={fmt.w}:{fmt.h}:force_original_aspect_ratio=increase",
                                    f"crop={fmt.w}:{fmt.h}", "format=rgba"]),
                "-f", "rawvideo", "-pix_fmt", "rgba", "-")
        fundo = np.frombuffer(r.stdout, np.uint8)[: fmt.w * fmt.h * 4].reshape(fmt.h, fmt.w, 4)
        destino = pasta / f"{ins.id}.png"
        previa(ins.comp, fundo, destino)
        feitos.append(destino)
    ok(f"{len(feitos)} prévias em {pasta.relative_to(ep.pasta)}")
    return feitos
