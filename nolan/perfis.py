"""Perfis do canal: o arroba certo e a trava contra o que saiu de uso.

O arroba e a foto moram em `marca.perfis` e `marca.foto_de_perfil`. O que está em
`marca.perfis_aposentados` não pode aparecer escrito no vídeo. Nome de pasta
em caminho não conta.
"""

from __future__ import annotations

import re

from .tokens import t
from .util import falhar

# Chaves do spec que são fala (âncora), arquivo ou comando do Nolan: não aparecem na tela.
_FORA_DA_TELA = {"em", "ate", "passos_em", "tipo", "id", "painel", "avatar", "broll", "origem", "motivo_3d"}


def aposentado(texto: str) -> str | None:
    """O perfil aposentado escrito em `texto`, com ou sem arroba; None se está limpo.

    Nome de pasta (`../perfil-velho/docs`, `perfil-velho-07`) não é perfil e passa.
    """
    for nome in t("marca.perfis_aposentados"):
        achado = re.search(rf"@{re.escape(nome)}\b|(?<![\w/\\.-]){re.escape(nome)}(?![\w/\\-])", texto, re.IGNORECASE)
        if achado:
            return achado.group(0)
    return None


def _textos(v, onde: str):
    if isinstance(v, str):
        yield onde, v
    elif isinstance(v, dict):
        for k, x in v.items():
            if k not in _FORA_DA_TELA:
                yield from _textos(x, f"{onde}.{k}" if onde else str(k))
    elif isinstance(v, list):
        for n, x in enumerate(v, 1):
            yield from _textos(x, f"{onde}[{n}]")


def conferir_spec(spec: dict) -> None:
    """Recusa o spec que escreveria um perfil aposentado no vídeo."""
    for onde, texto in _textos(spec, ""):
        ruim = aposentado(texto)
        if ruim:
            falhar(f"spec.yaml, {onde}: “{ruim}” é um perfil aposentado. Use {t('marca.perfis.instagram')}.")
