"""Um episódio é uma pasta em episodios/<slug>/ com tudo o que o vídeo precisa.

    episodio.yaml   fontes, formato, trecho, resolução (o que o vídeo É)
    brief.md        do que o vídeo trata, para quem, a promessa, os capítulos
    spec.yaml       gráficos ancorados na fala, capítulos, ênfases, música
    bruto/          filmagem, tela, voz limpa, músicas (opcional: pode apontar para fora)
    trabalho/       tudo o que o Nolan gera no caminho (pode apagar e refazer)
    saida/          o que vai para o YouTube/Instagram

O tempo tem dois relógios:
    fonte    segundos da filmagem bruta (transcrição, decupagem, rosto)
    linha    quadros do vídeo editado, depois dos cortes (gráficos, câmera, áudio)
O corte (trabalho/corte.json) é a ponte: segmentos [a, b) em quadros da fonte.
"""

from __future__ import annotations

import math
import shutil
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .tokens import Formato, t
from .util import RAIZ, falhar, gravar_json, ler_json, ler_yaml, ok, sondar, video_info

FORMATOS = ("longo", "avatar", "reels", "reels-avatar")


def normalizar(txt: str) -> str:
    """Minúsculas, sem acento e sem pontuação: para comparar fala com texto."""
    txt = unicodedata.normalize("NFKD", txt.lower())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    return "".join(c if c.isalnum() else " " for c in txt).strip()


@dataclass
class Corte:
    fps: float
    segmentos: list[tuple[int, int]]  # quadros da fonte, [a, b)

    @cached_property
    def inicios(self) -> list[int]:
        """Quadro da linha em que cada segmento começa."""
        acc, r = 0, []
        for a, b in self.segmentos:
            r.append(acc)
            acc += b - a
        return r

    @property
    def total(self) -> int:
        return sum(b - a for a, b in self.segmentos)

    def fonte_para_linha(self, s: float) -> float | None:
        """Segundo da fonte → segundo da linha (None se caiu num corte)."""
        q = s * self.fps
        for (a, b), ini in zip(self.segmentos, self.inicios):
            if a <= q < b:
                return (ini + (q - a)) / self.fps
        return None

    def linha_para_fonte(self, quadro: int) -> int:
        k = bisect_right(self.inicios, quadro) - 1
        a, _ = self.segmentos[k]
        return a + (quadro - self.inicios[k])

    def cortes(self) -> list[int]:
        """Quadros da linha onde há um corte seco (emenda entre segmentos)."""
        return self.inicios[1:]


class Episodio:
    def __init__(self, pasta: Path):
        self.pasta = Path(pasta).resolve()
        if not (self.pasta / "episodio.yaml").exists():
            falhar(f"{self.pasta} não é um episódio (falta episodio.yaml). Crie com `uv run nolan novo`.")
        self.cfg = ler_yaml(self.pasta / "episodio.yaml") or {}
        if self.formato not in FORMATOS:
            falhar(f"formato `{self.formato}` não existe. Use: {', '.join(FORMATOS)}")

    # --- identidade ---------------------------------------------------------
    @property
    def slug(self) -> str:
        return self.pasta.name

    @property
    def formato(self) -> str:
        return self.cfg.get("formato", "longo")

    @property
    def vertical(self) -> bool:
        return self.formato in {"reels", "reels-avatar"}

    @property
    def avatar_vertical(self) -> bool:
        return self.formato == "reels-avatar"

    @property
    def voz_de_avatar(self) -> bool:
        return self.formato == "avatar" or self.avatar_vertical

    def fonte_da_transcricao(self) -> Path:
        # Nos episódios comuns a referência continua sendo a câmera.
        return self.fonte("voz_limpa" if self.avatar_vertical else "camera")

    # --- caminhos -----------------------------------------------------------
    def caminho(self, rel: str | None) -> Path | None:
        if not rel:
            return None
        p = Path(rel).expanduser()
        return p if p.is_absolute() else (self.pasta / p)

    def fonte(self, nome: str = "camera") -> Path:
        p = self.caminho((self.cfg.get("fontes") or {}).get(nome))
        if p is None or not p.exists():
            falhar(f"fonte `{nome}` não encontrada: {p}. Confira fontes.{nome} no episodio.yaml.")
        return p

    @property
    def trabalho(self) -> Path:
        p = self.pasta / "trabalho"
        p.mkdir(exist_ok=True)
        return p

    @property
    def saida(self) -> Path:
        p = self.pasta / "saida"
        p.mkdir(exist_ok=True)
        return p

    # --- fonte e formato de saída ---------------------------------------------
    @cached_property
    def info(self) -> dict:
        if not self.avatar_vertical:
            return video_info(self.fonte("camera"))
        d = sondar(self.fonte("voz_limpa"))
        a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
        if a is None:
            falhar("fontes.voz_limpa precisa de uma faixa de áudio para servir de relógio.")
        try:
            duracao = float(a.get("duration") or d["format"].get("duration") or 0)
        except (ValueError, TypeError):
            falhar("Não consegui medir a duração da narração mestre.")
        if not math.isfinite(duracao) or duracao <= 0:
            falhar("A narração mestre precisa ter duração positiva.")
        fps = t("reels_avatar.fps")
        return {"fps": fps, "fps_racional": f"{fps}/1", "duracao": duracao,
                "quadros": math.ceil(duracao * fps - 1e-6), "audio": True,
                "w": t("reels_avatar.largura"), "h": t("reels_avatar.altura")}

    @property
    def trecho(self) -> tuple[float, float] | None:
        tr = self.cfg.get("trecho")
        if not tr:
            return None
        return float(tr[0]), float(tr[1])

    @cached_property
    def fmt(self) -> Formato:
        """Formato de saída: 1440p para filmagem até 1080p, 4K para 4K, 1080x1920 no reels."""
        fps = self.info["fps"]
        res = (self.cfg.get("saida") or {}).get("resolucao", "auto")
        if self.avatar_vertical:
            return Formato(self.info['w'], self.info['h'], fps, vertical=True)
        if self.vertical:
            return Formato(1080, 1920, fps, vertical=True)
        if res == "auto":
            res = "2160p" if self.info["h"] >= 2160 else "1440p"
        alturas = {"1080p": 1080, "1440p": 1440, "2160p": 2160}
        if res not in alturas:
            falhar(f"saida.resolucao `{res}` inválida. Use auto, 1080p, 1440p ou 2160p.")
        h = alturas[res]
        return Formato(h * 16 // 9, h, fps)

    def mbps(self) -> float:
        if self.vertical:
            return t("entrega.reels_shorts.bitrate_mbps")
        tab = t("entrega.youtube_longo.bitrate_mbps")
        return tab["2160p"] if self.fmt.h >= 2160 else tab["1440p"]

    # --- dados do caminho -----------------------------------------------------
    def ler(self, nome: str):
        p = self.trabalho / nome
        if not p.exists():
            falhar(f"falta trabalho/{nome}. Rode a etapa anterior do pipeline (ver `uv run nolan --help`).")
        return ler_json(p)

    def gravar(self, nome: str, dados) -> Path:
        p = self.trabalho / nome
        gravar_json(p, dados)
        return p

    def corte(self) -> Corte:
        d = self.ler("corte.json")
        return Corte(fps=d["fps"], segmentos=[tuple(s) for s in d["segmentos"]])

    def spec(self) -> dict:
        p = self.pasta / "spec.yaml"
        return (ler_yaml(p) or {}) if p.exists() else {}

    def assinatura(self) -> str:
        """Resumo do que a imagem e o mix usam: corte, eventos, spec, episodio.yaml e marca.

        A imagem e o mix gravam a assinatura com que foram feitos; a montagem compara
        com a atual e recusa juntar peças de versões diferentes. (Por conteúdo, não
        por data: gravar os pedaços ProRes não invalida nada.)
        """
        import hashlib
        import json

        h = hashlib.sha256()
        ev = ler_json(self.trabalho / "eventos.json") if (self.trabalho / "eventos.json").exists() else {}
        ev.pop("trilhas", None)
        h.update(json.dumps(ev, sort_keys=True).encode())
        for arq in (self.trabalho / "corte.json", self.pasta / "spec.yaml", self.pasta / "episodio.yaml",
                    RAIZ / "marca" / "tokens.json", RAIZ / "marca" / "correcoes.yaml"):
            h.update(arq.read_bytes() if arq.exists() else b"-")
        if self.avatar_vertical:
            fontes = [self.fonte("voz_limpa")]
            for cena in self.spec().get("cenas_avatar") or []:
                if isinstance(cena, dict):
                    for campo in ("painel", "avatar", "broll"):
                        caminho = cena.get(campo)
                        if isinstance(caminho, str) and caminho:
                            fontes.append(self.caminho(caminho))
            for fonte in fontes:
                if fonte.is_file():
                    st = fonte.stat()
                    h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
                else:
                    h.update(b"ausente")
        return h.hexdigest()[:16]


def novo(pasta: Path, camera: str | None, formato: str, tela: str | None = None,
         trecho: tuple[float, float] | None = None, titulo: str | None = None,
         voz_limpa: str | None = None) -> Path:
    if formato not in FORMATOS:
        falhar(f"formato `{formato}` não existe. Use: {', '.join(FORMATOS)}")
    pasta = Path(pasta)
    if (pasta / "episodio.yaml").exists():
        falhar(f"{pasta} já é um episódio.")
    avatar_vertical = formato == "reels-avatar"
    if avatar_vertical and (not voz_limpa or camera or tela):
        falhar("Use --voz no reels-avatar. Declare avatar e painel de cada cena no spec.yaml, não --camera ou --tela.")
    modelo = RAIZ / "modelos" / "episodio"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "bruto").mkdir(exist_ok=True)
    shutil.copyfile(modelo / "brief.md", pasta / "brief.md")
    modelo_spec = "spec-reels-avatar.yaml" if avatar_vertical else "spec.yaml"
    shutil.copyfile(modelo / modelo_spec, pasta / "spec.yaml")
    cfg = (modelo / "episodio.yaml").read_text("utf-8")
    cfg = cfg.replace("{{titulo}}", titulo or pasta.name).replace("{{formato}}", formato)
    cfg = cfg.replace("{{camera}}", "null" if avatar_vertical else _yaml_str(camera or "bruto/camera.mp4"))
    cfg = cfg.replace("{{voz}}", _yaml_str(voz_limpa) if voz_limpa else "null")
    cfg = cfg.replace("{{tela}}", _yaml_str(tela) if tela else "null")
    cfg = cfg.replace("{{trecho}}", f"[{trecho[0]:g}, {trecho[1]:g}]" if trecho else "null")
    cfg = cfg.replace("{{cor}}", "nenhuma" if formato in {"avatar", "reels-avatar"} else "rec709")
    (pasta / "episodio.yaml").write_text(cfg, "utf-8")
    ok(f"episódio criado em {pasta}")
    return pasta


def _yaml_str(s: str) -> str:
    return '"' + str(s).replace("\\", "/").replace('"', '\\"') + '"'


def gravar_corte(ep: Episodio, fps: float, segmentos: list[tuple[int, int]]) -> None:
    gravar_json(ep.trabalho / "corte.json", {"fps": fps, "segmentos": [list(s) for s in segmentos]})
