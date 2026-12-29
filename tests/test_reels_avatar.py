"""Provas isoladas: arquivos de cor/tom, nenhuma mídia, conta ou serviço real."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from nolan import graficos as gr
from nolan import reels_avatar as av
from nolan import zona_morta
from nolan.episodio import Corte, Episodio
from nolan.tokens import Formato
from nolan.util import ErroNolan


class Fixture:
    avatar_vertical = True
    cfg = {"cor": "nenhuma"}
    fmt = Formato(108, 192, 25, vertical=True)

    def __init__(self, pasta, lista):
        self.pasta = pasta
        self.lista = lista

    def caminho(self, caminho):
        return self.pasta / caminho

    def corte(self):
        return Corte(25, [(0, 15), (20, 55)])

    def spec(self):
        return {"tag": False, "cenas_avatar": self.lista}


FALA = [{"p": "ilustração", "i": 0.5}, {"p": "final", "i": 1.2}]
CENAS = [
    {"inicio": True, "tipo": "dividida_avatar", "painel": "painel.mp4", "avatar": "avatar.mp4", "origem": "captura_real"},
    {"em": "ilustração", "tipo": "ilustracao", "painel": "ilustracao.mp4", "origem": "hyperframes"},
    {"em": "final", "tipo": "dividida_avatar", "painel": "painel.mp4", "avatar": "avatar.mp4", "origem": "kit_nolan"},
]


class Plano(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.p = Path(self.d.name)
        for nome in ("painel.mp4", "avatar.mp4", "ilustracao.mp4", "overlay.mov"):
            (self.p / nome).touch()

    def resolver(self, lista, **extra):
        ep = Fixture(self.p, [dict(c) for c in lista])
        if extra:
            spec = ep.spec()
            spec.update(extra)
            ep.spec = lambda: spec
        with patch.object(av, "editada", return_value=FALA):
            return av.planejar(ep)

    def test_perfil_antigo_nao_recebe_a_excecao(self):
        ep = Fixture(self.p, CENAS)
        ep.avatar_vertical = False
        with self.assertRaises(ErroNolan):
            av.planejar(ep)

    def test_ancoras_cravam_a_chegada_e_cobrem_o_corte(self):
        cenas = self.resolver(CENAS)
        self.assertEqual([(c.ini, c.fim) for c in cenas], [(0, 12), (12, 30), (30, 50)])
        self.assertTrue(cenas[0].tem_avatar)
        self.assertFalse(cenas[1].tem_avatar)

    def test_antecipa_usa_o_silencio_e_nao_corta_palavra(self):
        fala = [{"p": "antes", "i": 0.1, "f": 0.3}, {"p": "ilustração", "i": 0.5, "f": 0.9},
                {"p": "final", "i": 1.2, "f": 1.5}]
        ep = Fixture(self.p, [CENAS[0], dict(CENAS[1], antecipa_s=0.12), CENAS[2]])
        with patch.object(av, "editada", return_value=fala):
            self.assertEqual([c.ini for c in av.planejar(ep)], [0, 10, 30])
            ep.lista = [CENAS[0], dict(CENAS[1], antecipa_s=0.28), CENAS[2]]
            with self.assertRaisesRegex(ErroNolan, "dentro de"):
                av.planejar(ep)

    def test_sons_de_acao_ficam_na_cena_e_vem_da_tabela(self):
        com = lambda *s: [CENAS[0], dict(CENAS[1], sons=list(s)), CENAS[2]]
        cenas = self.resolver(com({"som": "clique", "aos_s": 0.2}))
        self.assertEqual(cenas[1].sons, ((17, "clique"),))
        for ruim in ({"som": "buzina", "aos_s": 0.2}, {"som": "clique", "aos_s": 5}, {"som": "clique"}):
            with self.assertRaises(ErroNolan):
                self.resolver(com(ruim))

    def test_rosto_sozinho_e_fechamento_sem_avatar_sao_erros(self):
        ruim = dict(CENAS[0], tipo="avatar")
        with self.assertRaisesRegex(ErroNolan, "sozinho"):
            self.resolver([ruim, *CENAS[1:]])
        with self.assertRaisesRegex(ErroNolan, "gancho e o fechamento"):
            self.resolver(CENAS[:2])

    def test_gancho_e_fechamento_aceitam_rosto_com_elementos(self):
        rosto = dict(CENAS[0], tipo="avatar_com_elementos", painel="overlay.mov", area_rosto=[0.3, 0.35, 0.4, 0.3])
        fim = {k: v for k, v in rosto.items() if k != "inicio"}
        cenas = self.resolver([rosto, CENAS[1], dict(fim, em="final")])
        self.assertTrue(cenas[0].tem_avatar and cenas[-1].tem_avatar)
        self.assertEqual(cenas[0].rosto, (0.3, 0.35, 0.4, 0.3))
        for ruim in ([0.3, 0.35, 0.1, 0.3], [0.8, 0.35, 0.4, 0.3], [0.3, 0.35]):
            with self.assertRaisesRegex(ErroNolan, "area_rosto"):
                self.resolver([dict(rosto, area_rosto=ruim), CENAS[1], CENAS[2]])
        with self.assertRaisesRegex(ErroNolan, "area_rosto"):
            self.resolver([dict(CENAS[0], area_rosto=[0.3, 0.35, 0.4, 0.3]), *CENAS[1:]])

    def test_legenda_y_sai_do_rosto(self):
        rosto = dict(CENAS[0], tipo="avatar_com_elementos", painel="overlay.mov", area_rosto=[0.36, 0.40, 0.55, 0.43])
        self.assertEqual(self.resolver([dict(rosto, legenda_y=0.36), *CENAS[1:]])[0].legenda_y, 0.36)
        for ruim in (0.5, 0.75, 0.05):
            with self.assertRaisesRegex(ErroNolan, "legenda_y"):
                self.resolver([dict(rosto, legenda_y=ruim), *CENAS[1:]])
        with self.assertRaisesRegex(ErroNolan, "legenda_y"):
            self.resolver([dict(CENAS[0], legenda_y=0.36), *CENAS[1:]])

    def test_area_de_rosto_da_cena_troca_a_padrao(self):
        base = np.zeros((60, 40, 3), np.uint8)
        overlay = np.zeros((60, 40, 4), np.uint8)
        overlay[12, 20] = (255, 0, 0, 255)  # dentro da área padrão, fora da área desta cena
        with self.assertRaisesRegex(ErroNolan, "reservada"):
            av._fundir_overlay(base, overlay)
        av._fundir_overlay(base, overlay, (0.3, 0.35, 0.4, 0.3))
        self.assertEqual(base[12, 20].tolist(), [255, 0, 0])

    def test_camera_quadrada_recorta_desliza_e_preserva_o_painel(self):
        j = {"x": 300, "y": 760, "lado": 600, "recorte": [180, 600, 720], "de_x": 90, "desliza_s": 0.4}
        fmt = Formato(1080, 1920, 25, vertical=True)
        plano = av._janela(j, "cena", fmt)
        for ruim in (dict(j, x=700), dict(j, x=360), dict(j, de_x=60), dict(j, y=200), dict(j, y=900), dict(j, lado=200), dict(j, recorte=[500, 600, 720]), {"x": 60}):
            with self.assertRaises(ErroNolan):
                av._janela(ruim, "cena", fmt)
        cam = av._CameraQuadrada(plano, 1080, 1920, 25)
        self.assertEqual(cam.posicao(0), (90, 760))
        self.assertEqual(cam.posicao(10), (300, 760))
        painel = np.full((1920, 1080, 3), (10, 20, 30), np.uint8)
        take = np.zeros((1920, 1080, 3), np.uint8)
        take[600:1320, 180:900] = (0, 200, 0)
        im = cam.aplicar(painel, take, 20)
        self.assertEqual(im[1060, 600].tolist(), [0, 200, 0])  # meio do quadrado: o rosto
        self.assertEqual(im[1060, 301].tolist(), list(av.cor("branco")))  # borda
        self.assertEqual(im[200, 200].tolist(), [10, 20, 30])  # painel longe da sombra intacto
        self.assertLess(im[762, 302].max(), 60)  # canto arredondado mostra o painel

    def test_sangra_so_em_filmagem_real(self):
        self.assertTrue(self.resolver([dict(CENAS[0], sangra=True), *CENAS[1:]])[0].sangra)
        with self.assertRaisesRegex(ErroNolan, "sangra"):
            self.resolver([CENAS[0], dict(CENAS[1], sangra=True), CENAS[2]])
        cena_3d = dict(CENAS[1], origem="blender", motivo_3d="a cena é o assunto", sangra=True)
        self.assertTrue(self.resolver([CENAS[0], cena_3d, CENAS[2]])[1].sangra)

    def test_janela_so_na_camera_quadrada(self):
        with self.assertRaisesRegex(ErroNolan, "janela"):
            self.resolver([dict(CENAS[0], tipo="camera_quadrada"), *CENAS[1:]])
        with self.assertRaisesRegex(ErroNolan, "janela"):
            self.resolver([dict(CENAS[0], janela={}), *CENAS[1:]])

    def test_sem_grafico_antigo_nem_3d_fora_da_ilustracao(self):
        with self.assertRaisesRegex(ErroNolan, "gráficos/tag"):
            self.resolver(CENAS, graficos=[{"tipo": "lista"}])
        with self.assertRaisesRegex(ErroNolan, "motive o 3D"):
            self.resolver([dict(CENAS[0], motivo_3d="efeito"), *CENAS[1:]])
        self.resolver([CENAS[0], dict(CENAS[1], motivo_3d="mostrar rotação do globo"), CENAS[2]])

    def test_overlay_protege_o_rosto_e_nao_pode_sumir(self):
        base = np.zeros((60, 40, 3), np.uint8)
        overlay = np.zeros((60, 40, 4), np.uint8)
        with self.assertRaisesRegex(ErroNolan, "vazio"):
            av._fundir_overlay(base, overlay)
        overlay[30, 20] = (255, 0, 0, 255)
        with self.assertRaisesRegex(ErroNolan, "reservada"):
            av._fundir_overlay(base, overlay)
        overlay[30, 20] = 0
        overlay[5, 4] = (255, 0, 0, 128)
        av._fundir_overlay(base, overlay)
        self.assertEqual(base[5, 4].tolist(), [128, 0, 0])

    def test_avatar_avanca_pelo_relogio_da_voz_depois_do_corte(self):
        pedidos = []

        class Fake:
            def __init__(self, p, w, h, _fps, **kwargs):
                self.p, self.im = p, np.zeros((h, w, 3), np.uint8)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def quadro(self, q):
                if self.p.name == "avatar.mp4":
                    pedidos.append(q)
                return self.im

        ep = Fixture(self.p, [CENAS[0]])
        with patch.object(av, "editada", return_value=FALA), patch.object(av, "_Quadros", Fake), \
                patch.object(av, "video_info", return_value={"w": 160, "h": 90, "fps": 25}):
            res = list(av.quadros(ep, av.planejar(ep)))
        self.assertEqual(len(res), 50)
        self.assertEqual(pedidos[14:17], [14, 20, 21])
        self.assertEqual(res[0][2], 96)  # legenda centrada na divisa

    def test_css_le_paleta_e_fontes_do_kit(self):
        css = av.css_da_marca()
        self.assertIn(av.t("cor.tinta.hex"), css)
        self.assertIn(av.t("tipo.familias.display.nome"), css)


class SfxCenasAvatar(unittest.TestCase):
    def _eventos(self, cenas, avatar=True):
        ep = SimpleNamespace(avatar_vertical=avatar, fmt=Formato(1080, 1920, 25, vertical=True),
                             ler=lambda _nome: {"cenas": cenas})
        ev = {"capitulos": [], "enfases": [], "revelacao": None}
        return gr._eventos(ep, [], ev, 50, {})

    def test_um_whoosh_por_troca_a_partir_da_segunda_cena(self):
        cenas = [{"ini": 0, "fim": 12, "tipo": "dividida_avatar"},
                 {"ini": 12, "fim": 30, "tipo": "ilustracao"},
                 {"ini": 30, "fim": 50, "tipo": "dividida_avatar"}]
        cfg = gr.t("audio.sfx.cena_avatar")
        sfx = self._eventos(cenas)["sfx"]
        self.assertEqual([s["quadro"] for s in sfx], [12, 30])
        for s in sfx:
            self.assertEqual(s["arquivo"], cfg["arquivo"])
            self.assertEqual(s["ganho_db"], cfg["ganho_db"])
            self.assertTrue(s["pico_no_quadro"])
            self.assertIn("cena_avatar", s["motivo"])

    def test_som_de_acao_vai_para_os_eventos(self):
        sfx = self._eventos([{"ini": 0, "fim": 50, "tipo": "dividida_avatar", "sons": [[7, "digitar"]]}])["sfx"]
        self.assertEqual([(s["quadro"], s["arquivo"], s["pico_no_quadro"]) for s in sfx],
                         [(7, gr.t("audio.sfx.acoes.digitar.arquivo"), False)])

    def test_fora_do_reels_avatar_nao_le_cenas(self):
        ep = SimpleNamespace(avatar_vertical=False, fmt=Formato(1080, 1920, 25, vertical=True),
                             ler=lambda _nome: (_ for _ in ()).throw(AssertionError("não devia ler cenas")))
        ev = {"capitulos": [], "enfases": [], "revelacao": None}
        self.assertEqual(gr._eventos(ep, [], ev, 50, {})["sfx"], [])

    def test_cena_depois_do_corte_falha(self):
        with self.assertRaises(ErroNolan):
            self._eventos([{"ini": 0, "fim": 20, "tipo": "dividida_avatar"},
                           {"ini": 50, "fim": 60, "tipo": "ilustracao"}])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requer ffmpeg instalado")
class MidiaSintetica(unittest.TestCase):
    def test_fiscal_le_o_painel_pronto_no_tempo(self):
        with tempfile.TemporaryDirectory() as d:
            p, fmt = Path(d), Formato(1080, 1920, 25, vertical=True)
            for nome, alt, extra in (("limpo.mp4", 1920, ""), ("topo.mp4", 960, ""),
                                     ("invade.mp4", 1920, ",drawbox=x=200:y=150:w=300:h=60:color=white:t=fill:enable='gte(t,1)'")):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"color=c=0x07122D:s=1080x{alt}:r=25,drawbox=x=90:y=250:w=800:h=600:color=white:t=fill{extra}",
                                "-t", "2", "-c:v", "libx264", "-preset", "ultrafast", str(p / nome)], check=True)
            cena = lambda nome, tipo="ilustracao", sangra=False: SimpleNamespace(
                painel=p / nome, tipo=tipo, sangra=sangra, ini=0, fim=50)
            ruins = av.invasoes(SimpleNamespace(fmt=fmt), [cena("limpo.mp4"), cena("topo.mp4", "dividida_avatar"),
                                                           cena("invade.mp4"), cena("invade.mp4", sangra=True)])
            self.assertEqual([n for n, _ in ruins], [3])
            self.assertIn("aos 1.0 s, topo", ruins[0][1])

    def test_narracao_mestre_e_50_quadros_com_fontes_mudas(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with wave.open(str(p / "voz.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(48000)
                w.writeframes(b"\x00\x00" * 48000 * 2)
            (p / "episodio.yaml").write_text("formato: reels-avatar\nfontes: {voz_limpa: voz.wav}\n", "utf-8")
            ep_real = Episodio(p)
            self.assertEqual((ep_real.fmt.w, ep_real.fmt.h, ep_real.fmt.fps), (1080, 1920, 25))
            self.assertEqual(ep_real.info["quadros"], 50)
            for nome, cor in (("painel.mp4", "red"), ("avatar.mp4", "lime"), ("ilustracao.mp4", "blue")):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"color=c={cor}:s=160x90:r=25", "-an", "-t", "3", "-threads", "1",
                                "-c:v", "libx264", str(p / nome)], check=True)
            ep = Fixture(p, CENAS)
            with patch.object(av, "editada", return_value=FALA):
                quadros = list(av.quadros(ep, av.planejar(ep)))
            self.assertEqual(len(quadros), 50)
            # legenda na divisa, sem faixa: o rosto começa logo abaixo do meio
            self.assertEqual(quadros[0][2], 96)
            self.assertGreater(quadros[0][1][97, 54][1], 180)
            self.assertTrue((quadros[0][1][50, 54][0] > 180))
            self.assertTrue((quadros[0][1][150, 54][1] > 180))
            self.assertTrue((quadros[15][1][96, 54][2] > 180))
            self.assertTrue((quadros[-1][1][150, 54][1] > 180))



class ZonaMorta(unittest.TestCase):
    """Área que a interface do Instagram cobre ou corta."""

    fmt = Formato(1080, 1920, 25, vertical=True)

    def _painel(self, x, y, w=60, h=40):
        im = np.full((1920, 1080, 3), av.cor("tinta"), np.uint8)
        im[y:y + h, x:x + w] = 255
        return im

    def test_medidas_dos_prints_ficam_dentro_da_zona(self):
        m = zona_morta.mascara(self.fmt)
        # caixas da interface medidas nos prints, em px do vídeo: x0, y0, x1, y1
        for x0, y0, x1, y1 in ((161, 32, 312, 66), (82, 83, 167, 103), (126, 166, 151, 213), (351, 166, 722, 219),
                               (927, 1230, 987, 1282), (932, 1391, 982, 1441), (934, 1829, 980, 1852),
                               (90, 1716, 382, 1807), (91, 1838, 840, 1869)):
            self.assertTrue(m[y0:y1, x0:x1].all(), (x0, y0, x1, y1))
        self.assertFalse(m[250:1680, 90:900].any())
        self.assertFalse(m[250:1200, 90:990].any())

    def test_fiscal_acha_conteudo_em_cada_faixa(self):
        fiscal = zona_morta.Fiscal(self.fmt)
        for (x, y), nome in (((400, 180), "topo"), ((400, 1750), "base"), ((930, 1400), "botões"),
                             ((10, 800), "lateral"), ((1010, 800), "lateral")):
            self.assertIn(nome, fiscal.invasao(self._painel(x, y)))
        for x, y in ((90, 250), (930, 1150), (840, 1640)):  # encostado por dentro é permitido
            self.assertIsNone(fiscal.invasao(self._painel(x, y)))

    def test_fundo_grade_e_degrade_podem_sangrar(self):
        im = self._painel(500, 800).astype(np.float32)
        im[::72] = im[:, ::72] = np.add(av.cor("tinta"), 14)  # grade dos reels publicados
        im += np.linspace(0, 60, 1920)[:, None, None]
        self.assertIsNone(zona_morta.Fiscal(self.fmt).invasao(np.clip(im, 0, 255).astype(np.uint8)))

    def test_overlay_com_alfa_na_zona_e_achado(self):
        im = np.zeros((1920, 1080, 4), np.uint8)
        im[400:500, 200:400] = 255
        fiscal = zona_morta.Fiscal(self.fmt)
        self.assertIsNone(fiscal.invasao(im))
        im[150:200, 200:400] = (*av.cor("tinta"), 255)
        self.assertIn("topo", fiscal.invasao(im))

    def test_legenda_estreita_ao_lado_dos_botoes_e_nao_parte_palavra(self):
        from nolan.compositor import centro_legenda
        from nolan.gfx.componentes import largura_da_legenda, legenda

        divisa, cheia = (centro_legenda(self.fmt, x) for x in ("dividida_avatar", "ilustracao"))
        self.assertEqual((largura_da_legenda(self.fmt, divisa), largura_da_legenda(self.fmt, cheia)), (900, 720))
        uma = legenda(self.fmt, ["A"], 0).altura
        tx = legenda(self.fmt, ["EXTRAORDINARIAMENTE"], 0, 0.12, 720)
        self.assertLessEqual(tx.largura, 720)
        self.assertLessEqual(tx.altura, uma * 1.05)

    def test_graficos_do_reels_de_camera(self):
        casos = (("palavra_chave", {"label": "GRÁTIS", "titulo": "2 skills", "sub": "código aberto"}),
                 ("lista", {"titulo": "PASSOS", "itens": ["Uma foto", "Um clipe"]}),
                 ("citacao", {"texto": "Funciona de verdade", "autor": "Fulano"}),
                 ("tela_cheia", {"linhas": ["Testa hoje."]}), ("tag", {"texto": "@ohilario3"}),
                 ("codigo", {"linhas": ["npm i"]}), ("capitulo", {"numero": 1, "titulo": "Começo"}))
        for tipo, props in casos:
            with self.subTest(tipo):
                comp = gr.criar(tipo, self.fmt, props)
                gr._conferir_zona_morta([SimpleNamespace(id=tipo, comp=comp)], self.fmt)
        with self.assertRaisesRegex(ErroNolan, "zona morta"):
            comp = gr.criar("palavra_chave", self.fmt, {"titulo": "x"})
            comp.topo_centrado = lambda _h: 100
            gr._conferir_zona_morta([SimpleNamespace(id="g", comp=comp)], self.fmt)


class LegendaPorSentido(unittest.TestCase):
    def _blocos(self, frase, cabe=lambda ts: len(" ".join(ts)) <= 17):
        from nolan.legenda import blocos_por_sentido

        ws = [{"p": p, "i": k * 0.3, "f": k * 0.3 + 0.28} for k, p in enumerate(frase.split())]
        return [" ".join(w["p"] for w in b["palavras"]) for b in blocos_por_sentido(ws, lambda b: cabe([w["p"] for w in b]), 3)]

    def test_nao_perde_palavra_nem_passa_da_linha(self):
        frase = "Achei uma skill que fazia exatamente o que eu queria. Antes de instalar, conferi."
        bl = self._blocos(frase)
        self.assertEqual(" ".join(bl), frase)
        self.assertTrue(all(len(b) <= 17 and len(b.split()) <= 3 for b in bl))

    def test_fecha_na_pontuacao_e_nao_deixa_palavra_pendurada(self):
        bl = self._blocos("Achei uma skill que fazia tudo. Sem licença clara, pare.",
                          lambda ts: len(" ".join(ts)) <= 18)
        self.assertEqual(bl, ["Achei uma skill", "que fazia tudo.", "Sem licença clara,", "pare."])

    def test_palavra_larga_demais_fica_sozinha(self):
        self.assertIn("extraordinariamente", self._blocos("isso é extraordinariamente bom"))


if __name__ == "__main__":
    unittest.main()
