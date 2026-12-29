"""Decupagem: decide o que fica e onde cortar, sem cortar nenhuma palavra.

Três passos, como no VEDD:

1. Takes (v1). A fala vira frases (pausa longa ou ponto final). Recomeço sai e
   o último take fica: se uma frase começa igual a uma das próximas, ou é o
   começo dela, a anterior é recomeço. Frase só de hesitação ("é", "hum") sai.
   Gaguejo no começo da frase ("eu vou, eu vou fazer") perde a primeira volta.
   Nenhum corte de julgamento: o que é mecânico sai, o resto fica para quem edita.

2. Bordas (v2). Entre duas palavras mantidas, a pausa só é cortada se for maior
   que o respiro do lugar (fim de frase, vírgula, meio) mais uma folga. A borda
   procura o ponto de menor energia perto do alvo e nunca encosta na palavra
   (borda mínima antes e depois). Pausa com voz que a transcrição não pegou
   (riso, palavra engolida) não é cortada.

3. Auditoria. Toda palavra mantida está inteira dentro de um segmento; toda
   palavra tirada está fora; a energia em cada borda de corte é de silêncio.
   Se falhar, a etapa falha: "Nenhuma palavra cortada" é a regra.

Saída: trabalho/decupagem.json (frases com `manter` e `motivo`), trabalho/corte.json
e trabalho/decupagem.md (o relatório). Para mudar uma decisão, edite `manter`
no decupagem.json e rode `nolan decupar --bordas` (refaz só os passos 2 e 3).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .episodio import Episodio, gravar_corte, normalizar
from .tokens import t
from .transcrever import audio_16k
from .util import falhar, info, ok, aviso

HESITACOES = {"e", "eh", "ee", "eee", "hum", "hm", "hmm", "ham", "ha", "han", "hã", "ahn", "ah", "uh", "um",
              "tipo", "ne", "entao", "assim"}
FIM = (".", "?", "!", "…")


@dataclass
class Energia:
    db: np.ndarray  # dB por janela
    passo: float  # s
    inicio: float  # s da fonte da janela 0

    def em(self, s: float) -> float:
        k = int(round((s - self.inicio) / self.passo))
        return float(self.db[min(max(k, 0), len(self.db) - 1)])

    def janela(self, a: float, b: float) -> np.ndarray:
        ka = max(0, int((a - self.inicio) / self.passo))
        kb = min(len(self.db), int((b - self.inicio) / self.passo) + 1)
        return self.db[ka:kb]

    def menor_perto(self, alvo: float, raio: float, lo: float, hi: float) -> float:
        """Instante de menor energia em [alvo − raio, alvo + raio] ∩ [lo, hi]."""
        a, b = max(alvo - raio, lo), min(alvo + raio, hi)
        if b <= a:
            return min(max(alvo, lo), hi)
        trecho = self.janela(a, b)
        if not len(trecho):
            return alvo
        k = int(np.argmin(trecho))
        return min(max(a + k * self.passo, lo), hi)


def energia(wav: Path, inicio: float) -> Energia:
    import soundfile as sf

    x, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != t("decupagem.v2.energia_taxa"):
        aviso(f"áudio de análise em {sr} Hz (esperado {t('decupagem.v2.energia_taxa')}).")
    jan = int(sr * t("decupagem.v2.energia_janela_ms") / 1000)
    passo = int(sr * t("decupagem.v2.energia_passo_ms") / 1000)
    n = max(1, (len(x) - jan) // passo + 1)
    idx = np.arange(jan)[None, :] + passo * np.arange(n)[:, None]
    rms = np.sqrt(np.mean(x[np.minimum(idx, len(x) - 1)] ** 2, axis=1) + 1e-12)
    # o centro da janela representa o instante
    return Energia(db=20 * np.log10(rms), passo=passo / sr, inicio=inicio + jan / sr / 2)


# --- passo 1: frases e takes -------------------------------------------------
def frases(palavras: list[dict]) -> list[dict]:
    lim = t("decupagem.v1.pausa_entre_frases_max_s")
    grupos, atual = [], []
    for i, w in enumerate(palavras):
        if atual and (w["i"] - palavras[i - 1]["f"] > lim or palavras[i - 1]["p"].endswith(FIM)):
            grupos.append(atual)
            atual = []
        atual.append(i)
    if atual:
        grupos.append(atual)
    return [{"id": k, "palavras": g, "i": palavras[g[0]]["i"], "f": palavras[g[-1]]["f"],
             "texto": " ".join(palavras[j]["p"] for j in g), "manter": True, "motivo": ""}
            for k, g in enumerate(grupos)]


def _norm(palavras, idx) -> list[str]:
    return [n for j in idx for n in normalizar(palavras[j]["p"]).split()]


def takes(palavras: list[dict], fr: list[dict]) -> None:
    norms = [_norm(palavras, f["palavras"]) for f in fr]
    for k, f in enumerate(fr):
        n = norms[k]
        if not n or all(x in HESITACOES for x in n):
            f["manter"], f["motivo"] = False, "só hesitação"
            continue
        # recomeço: uma das 3 próximas frases (até 8 s depois) começa igual (3+ palavras, 60%)
        # ou tem esta inteira como começo
        for j in range(k + 1, min(k + 4, len(fr))):
            if fr[j]["i"] - f["f"] > 8.0:
                break
            m = norms[j]
            pref = 0
            while pref < min(len(n), len(m)) and n[pref] == m[pref]:
                pref += 1
            if (pref >= 3 and pref >= 0.6 * len(n)) or (len(n) >= 2 and m[: len(n)] == n):
                f["manter"], f["motivo"] = False, f"recomeço (o take bom é a frase {fr[j]['id']})"
                break
            # a última oração desta frase é refeita no começo da próxima
            idx = f["palavras"]
            virg = max((c for c, w in enumerate(idx[:-1]) if palavras[w]["p"].endswith(",")), default=None)
            if j == k + 1 and virg is not None:
                oracao = _norm(palavras, idx[virg + 1:])
                po = 0
                while po < min(len(oracao), len(m)) and oracao[po] == m[po]:
                    po += 1
                if po >= 3 and po >= 0.6 * len(oracao):
                    f["corta_de"] = idx[virg + 1]
                    f["motivo"] = f"recomeço da última oração (refeita na frase {fr[j]['id']})"


CORTADA = ("--", "—", "-")
CURTAS = {"a", "o", "e", "de", "do", "da", "que", "eu", "um", "na", "no", "em", "se", "pra", "com", "os", "as"}


def _respira(palavras, idx, tirar, c, en: "Energia", minimo=0.06) -> bool:
    """O trecho tirado que contém c tem pausa (e silêncio) nas duas pontas? Sem isso o corte estala."""
    a = c
    while a - 1 in tirar:
        a -= 1
    b = c
    while b + 1 in tirar:
        b += 1
    quieto = t("decupagem.auditoria.silencio_db") + 10

    def vao_ok(x, y):
        if y - x < minimo:
            return False
        j = en.janela(x, y)
        return len(j) > 0 and float(j.min()) < quieto

    antes = vao_ok(palavras[idx[a - 1]]["f"], palavras[idx[a]]["i"]) if a > 0 else True
    depois = vao_ok(palavras[idx[b]]["f"], palavras[idx[b + 1]]["i"]) if b + 1 < len(idx) else True
    return antes and depois


def recomecos_internos(palavras: list[dict], fr: list[dict], en: "Energia") -> list[int]:
    """Palavras de recomeço dentro das frases mantidas. Só o que é mecânico:

    - palavra interrompida ("do--", como a transcrição marca): sai o trecho desde
      o começo da tentativa que se repete logo depois, ou só a palavra;
    - repetição imediata de 2 a 4 palavras ("eu vou eu vou fazer"): sai a primeira;
    - repetição imediata de palavra curta ("de, de frete"): sai a primeira.
    Repetição de propósito ("muito, muito bom", "não é X, não é Y") fica.
    """
    fora: list[int] = []
    for f in fr:
        if not f["manter"]:
            continue
        idx = f["palavras"]
        n = [normalizar(palavras[j]["p"]) for j in idx]
        tirar = set()
        for c, j in enumerate(idx):
            if palavras[j]["p"].rstrip(".,").endswith(CORTADA) and c + 1 < len(idx):
                depois = n[c + 1:c + 3]
                comeco = next((k for k in range(c, max(-1, c - 8), -1)
                               if len(depois) == 2 and n[k:k + 2] == depois), None)
                tirar.update(range(comeco, c + 1) if comeco is not None else [c])
        k = 0
        while k < len(n):
            for tam in (4, 3, 2, 1):
                a, b = n[k:k + tam], n[k + tam:k + 2 * tam]
                if len(b) == tam and a == b and all(a) and (tam > 1 or a[0] in CURTAS):
                    tirar.update(range(k, k + tam))
                    k += tam - 1
                    break
            k += 1
        tirar = {c for c in tirar if _respira(palavras, idx, tirar, c, en)}
        if tirar:
            fora.extend(idx[c] for c in sorted(tirar))
            f["motivo"] = "recomeço interno: tirou " + ", ".join(
                f"“{palavras[idx[c]]['p']}”" for c in sorted(tirar))
    return fora


# --- passo 2: bordas -----------------------------------------------------------
def _respiro(palavra: str) -> float:
    if palavra.endswith(FIM):
        return t("decupagem.v2.respiro_fim_de_frase_s")
    if palavra.endswith((",", ";", ":")):
        return t("decupagem.v2.respiro_virgula_s")
    return t("decupagem.v2.respiro_meio_s")


def bordas(palavras: list[dict], manter: list[bool], en: Energia,
           limite: tuple[float, float]) -> list[tuple[float, float]]:
    v2 = t("decupagem.v2")
    antes, depois = v2["borda_antes_s"], v2["borda_depois_s"]
    raio = v2["busca_menor_energia_ms"] / 1000
    folga = v2["folga_para_cortar_s"]
    idx = [i for i, m in enumerate(manter) if m]
    if not idx:
        falhar("a decupagem não manteve nenhuma palavra.")
    segs = []
    ini = max(limite[0], palavras[idx[0]]["i"] - antes)
    for a, b in zip(idx, idx[1:]):
        w1, w2 = palavras[a], palavras[b]
        vizinhas = b == a + 1
        pausa = w2["i"] - w1["f"]
        resp = _respiro(w1["p"])
        if vizinhas and pausa <= resp + folga:
            continue
        if vizinhas:
            voz = en.janela(w1["f"] + depois, w2["i"] - antes)
            if np.sum(voz > v2["voz_db"]) >= v2["voz_dentro_da_pausa_janelas"]:
                continue  # tem voz que a transcrição não pegou: não corta essa pausa
            lo_fim = w1["f"] + depois
            hi_fim = max(lo_fim, w1["f"] + resp)
            hi_ini = w2["i"] - antes
            lo_ini = min(hi_ini, w2["i"] - resp)
        else:
            # palavras tiradas no meio: o corte passa longe delas
            prox, ult = palavras[a + 1]["i"], palavras[b - 1]["f"]
            lo_fim = min(w1["f"] + depois, (w1["f"] + prox) / 2)
            hi_fim = max(lo_fim, min(w1["f"] + resp, prox - 0.03))
            hi_ini = max(w2["i"] - antes, (ult + w2["i"]) / 2)
            lo_ini = min(hi_ini, max(w2["i"] - resp, ult + 0.03))
        if vizinhas:
            fim = en.menor_perto(w1["f"] + resp * v2["saida_fracao"], raio, lo_fim, hi_fim)
            novo = en.menor_perto(w2["i"] - resp * v2["entrada_fracao"], raio, lo_ini, hi_ini)
        else:
            # a transcrição costuma errar o fim da palavra tirada: o corte vai para o
            # ponto mais quieto do vão inteiro, sem encostar nas palavras mantidas
            fim = en.menor_perto((w1["f"] + prox) / 2, (prox - w1["f"]) / 2, w1["f"] + 0.03,
                                 max(w1["f"] + 0.03, min(hi_fim, prox - 0.02)))
            fim = max(fim, min(lo_fim, prox - 0.02))
            novo = en.menor_perto((ult + w2["i"]) / 2, (w2["i"] - ult) / 2, ult + 0.02, w2["i"] - 0.03)
        if novo <= fim:
            if vizinhas:
                continue  # pausa curta demais para dois pontos: não corta
            novo = fim  # emenda direta: as palavras tiradas eram coladas
        segs.append((ini, fim))
        ini = novo
    segs.append((ini, min(limite[1], palavras[idx[-1]]["f"] + depois)))
    return segs


def em_quadros(segs: list[tuple[float, float]], fps: float, total: int) -> list[tuple[int, int]]:
    out = []
    for a, b in segs:
        qa, qb = int(np.floor(a * fps)), int(np.ceil(b * fps))
        qa, qb = max(0, qa), min(total, qb)
        if out and qa <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], qb))
        elif qb > qa:
            out.append((qa, qb))
    minq = int(round(t("decupagem.v2.segmento_min_s") * fps))
    return [s for s in out if s[1] - s[0] >= minq]


# --- passo 3: auditoria ----------------------------------------------------------
def auditar(palavras, manter, segs_q, fps, en: Energia) -> list[str]:
    tol = t("decupagem.auditoria.tolerancia_voz")
    erros = []
    segs = [(a / fps, b / fps) for a, b in segs_q]

    def dentro(i, f):
        return any(a - tol <= i and f <= b + tol for a, b in segs)

    def toca(i, f):
        return any(min(f, b) - max(i, a) > tol for a, b in segs)

    for w, m in zip(palavras, manter):
        if m and not dentro(w["i"], w["f"]):
            erros.append(f"palavra mantida cortada: “{w['p']}” em {w['i']:.2f}s")
        if not m and toca(w["i"], w["f"]):
            erros.append(f"palavra tirada vazou no corte: “{w['p']}” em {w['i']:.2f}s")
    altas = 0
    for k, (a, b) in enumerate(segs):
        for borda in ((a,) if k else ()) + ((b,) if k + 1 < len(segs) else ()):
            if en.em(borda) > t("decupagem.auditoria.silencio_db") + 10:
                altas += 1
    if altas:
        aviso(f"{altas} borda(s) de corte com energia acima do silêncio: ouça os cortes no relatório.")
    return erros


def manuais(ep: Episodio, palavras: list[dict], fr: list[dict], manter: list[bool]) -> list[str]:
    """Decisões editoriais do episodio.yaml, por cima das automáticas.

    decupagem.manter: [ids]   frases que a decupagem tirou e devem ficar (ids do decupagem.md)
    decupagem.tirar:  [...]   conteúdo a cortar, em ordem de fala: um trecho literal
                              ("tipo assim, sabe") ou um intervalo {de: "...", ate: "..."},
                              do começo de `de` ao fim de `ate`
    """
    cfg = ep.cfg.get("decupagem") or {}
    notas = []
    por_id = {f["id"]: f for f in fr}
    for fid in cfg.get("manter") or []:
        f = por_id.get(int(fid))
        if f is None:
            falhar(f"decupagem.manter: não existe a frase [{fid}]. Os ids estão em trabalho/decupagem.md.")
        f["manter"], f["motivo"] = True, "mantida à mão (decupagem.manter)"
        f.pop("corta_de", None)
        for j in f["palavras"]:
            manter[j] = True
    toks = [(n, j) for j, w in enumerate(palavras) for n in normalizar(w["p"]).split()]

    def achar(txt: str, de: int) -> tuple[int, int]:
        alvo = normalizar(str(txt)).split()
        for i in range(de, len(toks) - len(alvo) + 1):
            if alvo and [x for x, _ in toks[i:i + len(alvo)]] == alvo:
                return i, i + len(alvo) - 1
        falhar(f"decupagem.tirar: não achei “{txt}” na transcrição (depois do item anterior). "
               f"Copie o trecho de trabalho/transcricao.json ou do decupagem.md.")

    cursor = 0
    for item in cfg.get("tirar") or []:
        if isinstance(item, dict):
            a, _ = achar(item["de"], cursor)
            _, b = achar(item["ate"], a)
        else:
            a, b = achar(item, cursor)
        cursor = b + 1
        ja, jb = toks[a][1], toks[b][1]
        for j in range(ja, jb + 1):
            manter[j] = False
        trecho = " ".join(palavras[j]["p"] for j in range(ja, jb + 1))
        notas.append(f"{_mmss(palavras[ja]['i'])} · tirado à mão (decupagem.tirar): “{trecho[:160]}”"
                     + ("…" if len(trecho) > 160 else ""))
    return notas


def relatorio(ep: Episodio, palavras, fr, segs_q, fps, erros, notas: list[str] | None = None) -> Path:
    total_fonte = (fr[-1]["f"] - fr[0]["i"]) if fr else 0
    total = sum(b - a for a, b in segs_q) / fps
    linhas = [f"# Decupagem: {ep.slug}", "",
              f"- Fonte analisada: {total_fonte / 60:.1f} min · editado: {total / 60:.1f} min "
              f"({100 * (1 - total / max(total_fonte, 1e-6)):.0f}% cortado)",
              f"- Segmentos: {len(segs_q)} · frases: {len(fr)} · tiradas: {sum(not f['manter'] for f in fr)}",
              f"- Auditoria: {'Nenhuma palavra cortada ✓' if not erros else f'{len(erros)} ERRO(S)'}", ""]
    if erros:
        linhas += ["## Erros", ""] + [f"- {e}" for e in erros] + [""]
    linhas += ["## Frases tiradas", "", "Para manter uma delas: o id em `decupagem.manter` no episodio.yaml "
               "e `uv run nolan decupar <episódio>`. Para cortar conteúdo: `decupagem.tirar`.", ""]
    for f in fr:
        if not f["manter"]:
            linhas.append(f"- [{f['id']}] {_mmss(f['i'])} · {f['motivo']} · “{f['texto']}”")
    if notas:
        linhas += ["", "## Cortes à mão", ""] + [f"- {n}" for n in notas]
    linhas += ["", "## Gaguejos e ajustes", ""]
    for f in fr:
        if f["manter"] and f["motivo"]:
            linhas.append(f"- [{f['id']}] {_mmss(f['i'])} · {f['motivo']}")
    p = ep.trabalho / "decupagem.md"
    p.write_text("\n".join(linhas) + "\n", "utf-8")
    return p


def _mmss(s: float) -> str:
    return f"{int(s // 60)}:{s % 60:05.2f}"


def decupar(ep: Episodio, so_bordas: bool = False) -> None:
    palavras = ep.ler("transcricao.json")["palavras"]
    wav = ep.trabalho / "audio" / "fonte16k.wav"
    ini = ep.trecho[0] if ep.trecho else 0.0
    if not wav.exists():
        wav, ini = audio_16k(ep)
    en = energia(wav, ini)
    fps = ep.info["fps"]
    total = ep.info["quadros"] or int(ep.info["duracao"] * fps)
    limite = ep.trecho or (0.0, total / fps)

    modo = (ep.cfg.get("decupagem") or {}).get("modo") or ("respiros" if ep.voz_de_avatar else "takes")
    if so_bordas:
        d = ep.ler("decupagem.json")
        fr, manter = d["frases"], d["manter"]
        info("refazendo só as bordas, com as decisões do decupagem.json")
    else:
        fr = frases(palavras)
        manter = [True] * len(palavras)
        if modo == "takes":
            takes(palavras, fr)
            for f in fr:
                if not f["manter"]:
                    for j in f["palavras"]:
                        manter[j] = False
                elif "corta_de" in f:
                    for j in f["palavras"][f["palavras"].index(f["corta_de"]):]:
                        manter[j] = False
            for j in recomecos_internos(palavras, fr, en):
                manter[j] = False
        elif modo != "respiros":
            falhar(f"decupagem.modo `{modo}` inválido. Use takes ou respiros.")
    notas = manuais(ep, palavras, fr, manter)
    # frase marcada à mão vale mais que a palavra
    for f in fr:
        if not f["manter"]:
            for j in f["palavras"]:
                manter[j] = False

    segs = bordas(palavras, manter, en, limite)
    segs_q = em_quadros(segs, fps, total)
    erros = auditar(palavras, manter, segs_q, fps, en)
    ep.gravar("decupagem.json", {"modo": modo, "frases": fr, "manter": manter})
    gravar_corte(ep, fps, segs_q)
    rel = relatorio(ep, palavras, fr, segs_q, fps, erros, notas)
    if erros:
        falhar(f"auditoria da decupagem falhou ({len(erros)}). Veja {rel.relative_to(ep.pasta)}.")
    total_s = sum(b - a for a, b in segs_q) / fps
    ok(f"{len(segs_q)} segmentos, {total_s / 60:.1f} min · Nenhuma palavra cortada · {rel.relative_to(ep.pasta)}")
