"""Trava do perfil antigo e os guias. Nada aqui fixa a sua marca: tudo vem dos tokens."""

from __future__ import annotations

import re
import unittest
from unittest import mock

from nolan import perfis
from nolan.gfx.componentes import TIPOS
from nolan.tokens import t
from nolan.util import RAIZ, ErroNolan


class Perfil(unittest.TestCase):
    def test_arroba_e_foto_existem(self):
        self.assertTrue(t("marca.tag_do_video").startswith("@"))
        self.assertTrue((RAIZ / t("marca.foto_de_perfil")).exists())

    def test_perfil_aposentado_e_recusado(self):
        def valor(caminho):
            return ["velho"] if caminho == "marca.perfis_aposentados" else t(caminho)

        with mock.patch.object(perfis, "t", valor):
            for spec in ({"tag": {"texto": "Siga @velho"}}, {"tag": {"texto": "Velho"}}):
                with self.assertRaises(ErroNolan):
                    perfis.conferir_spec(spec)
            self.assertIsNone(perfis.aposentado("../velho/docs"))


class Guias(unittest.TestCase):
    def test_links_das_docs_existem(self):
        docs = [d for d in RAIZ.rglob("*.md") if not {".venv", "episodios"} & set(d.relative_to(RAIZ).parts)]
        quebrados = [f"{d.relative_to(RAIZ)} -> {alvo}" for d in docs
                     for alvo in re.findall(r"\]\((?!https?:|#|mailto:)([^)#\s]+)", d.read_text("utf-8"))
                     if not (d.parent / alvo).exists()]
        self.assertEqual(quebrados, [])

    def test_componentes_documentados(self):
        doc = (RAIZ / "docs" / "componentes.md").read_text("utf-8")
        for tipo in TIPOS:
            self.assertIn(f"| `{tipo}` |", doc)
        self.assertIn(f"Os {len(TIPOS)} componentes", doc)

    def test_claude_e_agents_iguais(self):
        self.assertEqual((RAIZ / "CLAUDE.md").read_bytes(), (RAIZ / "AGENTS.md").read_bytes())


if __name__ == "__main__":
    unittest.main()
