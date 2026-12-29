"""A fala no relógio da linha: palavras depois do corte, com as correções.

Correções (marca/correcoes.yaml + `correcoes` do episodio.yaml) consertam o que
a transcrição erra sempre: num canal de IA, "Cloud Code" é "Claude Code". Valem
para a legenda e para achar as âncoras do spec.
"""

from __future__ import annotations

import re
from functools import lru_cache

from .episodio import Episodio, normalizar
from .util import RAIZ, falhar, ler_yaml


@lru_cache(maxsize=1)
def _correcoes_da_marca() -> list[tuple[str, str]]:
    d = ler_yaml(RAIZ / "marca" / "correcoes.yaml") or {}
    return [(c["de"], c["para"]) for c in (d.get("correcoes") or [])]


def correcoes(ep: Episodio) -> list[tuple[re.Pattern, str]]:
    pares = list(_correcoes_da_marca()) + [(c["de"], c["para"]) for c in ep.cfg.get("correcoes") or []]
    return [(re.compile(de, re.IGNORECASE), para) for de, para in pares]


def corrigir(texto: str, regras) -> str:
    for rx, para in regras:
        texto = rx.sub(para, texto)
    return texto


def editada(ep: Episodio) -> list[dict]:
    """Palavras mantidas, em segundos da linha, com as correções aplicadas.

    Correção de várias palavras ("cloud code" → "Claude Code") é aplicada no
    texto inteiro e redistribuída palavra a palavra quando o número de palavras
    não muda; senão a primeira palavra do trecho leva o texto corrigido.
    """
    corte = ep.corte()
    dec = ep.ler("decupagem.json")
    palavras = ep.ler("transcricao.json")["palavras"]
    out = []
    for w, m in zip(palavras, dec["manter"]):
        if not m:
            continue
        i = corte.fonte_para_linha(w["i"] + 1e-4)
        f = corte.fonte_para_linha(w["f"] - 1e-4)
        if i is None or f is None:
            continue
        out.append({"p": w["p"], "i": round(i, 3), "f": round(max(f, i + 0.02), 3)})
    regras = correcoes(ep)
    if regras:
        # aplica em janelas de até 4 palavras para pegar termos compostos
        k = 0
        while k < len(out):
            for n in (4, 3, 2, 1):
                if k + n > len(out):
                    continue
                trecho = " ".join(w["p"] for w in out[k:k + n])
                novo = corrigir(trecho, regras)
                if novo != trecho:
                    partes = novo.split(" ")
                    if len(partes) == n:
                        for w, p in zip(out[k:k + n], partes):
                            w["p"] = p
                    else:
                        out[k]["p"] = novo
                        out[k]["f"] = out[k + n - 1]["f"]
                        del out[k + 1:k + n]
                    break
            k += 1
    return out


class Busca:
    """Acha trechos da fala, em ordem: cada busca começa depois da anterior."""

    def __init__(self, palavras: list[dict]):
        self.palavras = palavras
        self.norm = [normalizar(w["p"]).split() for w in palavras]
        self.planas, self.dono = [], []
        for k, ns in enumerate(self.norm):
            for n in ns:
                self.planas.append(n)
                self.dono.append(k)

    def achar(self, frase: str, depois_de: float = 0.0, contexto: str = "") -> tuple[int, int]:
        """Índices (primeira, última) das palavras de `frase`, a partir de `depois_de` segundos."""
        alvo = normalizar(frase).split()
        if not alvo:
            falhar(f"âncora vazia {contexto}")
        for j in range(len(self.planas) - len(alvo) + 1):
            k0 = self.dono[j]
            if self.palavras[k0]["i"] + 1e-6 < depois_de:
                continue
            if self.planas[j:j + len(alvo)] == alvo:
                return k0, self.dono[j + len(alvo) - 1]
        # ajuda a consertar: mostra a fala perto do ponto de busca
        perto = [w["p"] for w in self.palavras if w["i"] >= depois_de][:25]
        falhar(f"não achei “{frase}” na fala depois de {depois_de:.1f}s {contexto}.\n"
               f"  A fala a partir dali: {' '.join(perto)} …\n"
               f"  (a âncora é comparada sem acento e sem pontuação; confira trabalho/fala.txt)")
