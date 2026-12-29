"""Transcrição literal com tempo por palavra.

Regra do canal: **ElevenLabs Scribe pela API**, sempre que houver
chave. Sem chave, ou se a API falhar, o **Parakeet TDT 0.6B v3** roda na máquina.
Whisper não entra.

Literal quer dizer: hesitação, recomeço e palavra repetida ficam no texto
(`no_verbatim` desligado no Scribe). É com eles que a decupagem acha o take bom.

- Scribe: POST /v1/speech-to-text, modelo `transcricao.scribe.modelo`, tempo
  por palavra. A chave vem de ELEVENLABS_API_KEY (ambiente ou `.env` na raiz).
  A resposta bruta fica em trabalho/transcricao/scribe.json.
- Parakeet: usa o modelo que já estiver na máquina. Aceita os
  dois formatos ONNX em que ele circula: o do sherpa-onnx (encoder/decoder/
  joiner + tokens.txt; HyperFrames, OpenWhispr) e o do istupakov/onnx-asr
  (encoder-model + decoder_joint-model + vocab.txt; Handy da era ONNX e o
  `nolan instalar --parakeet`). O áudio é cortado em trechos de ~20 s no ponto
  mais silencioso, sem VAD. NOLAN_PARAKEET no `.env` aponta outra pasta.

Também importa uma transcrição pronta (`--de-arquivo`): JSON do Scribe ou o nosso.

Saída: trabalho/transcricao.json  {"origem", "palavras": [{"p", "i", "f"}]}  (tempo da fonte)
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from .episodio import Episodio
from .tokens import t
from .util import RAIZ, ErroNolan, aviso, falhar, ffmpeg, info, ler_json, ok

MOTORES = ("auto", "scribe", "parakeet")


class ScribeFora(ErroNolan):
    """Sem rede ou servidor do ElevenLabs fora: só este erro deixa o `auto` cair no Parakeet.
    Chave recusada ou pedido inválido param a etapa, para o erro não passar despercebido."""


# ---------------------------------------------------------------- áudio


def audio_16k(ep: Episodio) -> tuple[Path, float]:
    """WAV mono 16 kHz do trecho (ou da fonte inteira). Devolve (arquivo, início em s).

    É o mesmo áudio que a decupagem usa para medir a energia das bordas.
    """
    destino = ep.trabalho / "audio" / "fonte16k.wav"
    destino.parent.mkdir(exist_ok=True)
    ini = ep.trecho[0] if ep.trecho else 0.0
    args = []
    if ep.trecho:
        args = ["-ss", f"{ep.trecho[0]:.3f}", "-to", f"{ep.trecho[1]:.3f}"]
    ffmpeg(*args, "-i", ep.fonte_da_transcricao(), "-map", "0:a:0", "-ac", "1", "-ar", "16000",
           "-af", "aresample=async=1:first_pts=0", "-c:a", "pcm_s16le", destino)
    return destino, ini


# ---------------------------------------------------------------- Scribe


def chave_elevenlabs() -> str | None:
    """ELEVENLABS_API_KEY do ambiente ou do `.env` da raiz. Nunca é impressa."""
    if os.environ.get("ELEVENLABS_API_KEY", "").strip():
        return os.environ["ELEVENLABS_API_KEY"].strip()
    env = RAIZ / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            nome, _, valor = linha.strip().partition("=")
            if nome.strip() == "ELEVENLABS_API_KEY" and valor.strip().strip("'\""):
                return valor.strip().strip("'\"")
    return None


def _multipart(campos: list[tuple[str, str]], arquivo: Path, tipo: str) -> tuple[bytes, str]:
    limite = f"nolan{uuid.uuid4().hex}"
    partes = [
        f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, v in campos
    ]
    partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="{arquivo.name}"\r\n'
                  f"Content-Type: {tipo}\r\n\r\n".encode())
    partes.append(arquivo.read_bytes())
    partes.append(f"\r\n--{limite}--\r\n".encode())
    return b"".join(partes), f"multipart/form-data; boundary={limite}"


def campos_scribe(termos: list[str]) -> list[tuple[str, str]]:
    S = t("transcricao.scribe")
    campos = [("model_id", S["modelo"]), ("language_code", S["idioma"]),
              ("timestamps_granularity", "word"), ("tag_audio_events", "false"),
              ("diarize", "false"), ("temperature", "0"), ("seed", str(S["semente"]))]
    if S["modelo"] != "scribe_v1":  # literal: hesitação e recomeço ficam
        campos.append(("no_verbatim", "false"))
    if S["modelo"].startswith("scribe_v3"):
        campos.append(("numbers_format", S["numeros"]))
    for termo in termos:
        termo = str(termo).strip()
        if len(termo) > 50 or len(termo.split()) > 5 or any(c in termo for c in "<>{}[]\\"):
            falhar(f"termo inválido para o Scribe: {termo!r} (até 50 caracteres e 5 palavras, sem <>{{}}[]\\).")
        campos.append(("keyterms", termo))
    return campos


def _scribe(ep: Episodio, wav: Path, chave: str, termos: list[str]) -> list[dict]:
    S = t("transcricao.scribe")
    flac = wav.with_suffix(".flac")  # um quarto do tamanho do WAV, sem perda
    ffmpeg("-i", wav, "-c:a", "flac", flac)
    corpo, tipo = _multipart(campos_scribe(termos), flac, "audio/flac")
    url = os.environ.get("NOLAN_SCRIBE_URL", S["url"])  # só para teste local
    pedido = urllib.request.Request(url, data=corpo, method="POST", headers={
        "xi-api-key": chave, "Content-Type": tipo, "Accept": "application/json"})
    info(f"transcrevendo com o Scribe ({S['modelo']}, {flac.stat().st_size / 1e6:.1f} MB"
         + (f", {len(termos)} termos" if termos else "") + ")")
    espera = 5
    for tentativa in range(1, S["tentativas"] + 1):
        try:
            with urllib.request.urlopen(pedido, timeout=S["tempo_limite_s"]) as r:
                d = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            detalhe = e.read().decode("utf-8", "replace")[:400]
            if e.code in (401, 403):
                raise ErroNolan(f"o ElevenLabs recusou a chave ({e.code}). Confira ELEVENLABS_API_KEY no .env "
                                "e se ela tem permissão de Speech to Text.") from None
            if e.code in (429, 500, 502, 503, 504):
                if tentativa < S["tentativas"]:
                    aviso(f"Scribe respondeu {e.code}; tento de novo em {espera} s")
                    time.sleep(espera)
                    espera *= 3
                    continue
                raise ScribeFora(f"o Scribe seguiu respondendo {e.code}.") from None
            raise ErroNolan(f"o Scribe respondeu {e.code}: {detalhe}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if tentativa < S["tentativas"]:
                aviso(f"sem resposta do Scribe ({e}); tento de novo em {espera} s")
                time.sleep(espera)
                espera *= 3
                continue
            raise ScribeFora(f"não consegui falar com o Scribe ({e}). Confira a internet.") from None
    bruto = ep.trabalho / "transcricao" / "scribe.json"
    bruto.parent.mkdir(exist_ok=True)
    bruto.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    if d.get("language_probability", 1) < 0.8:
        aviso(f"o Scribe não teve certeza do idioma ({d.get('language_code')}, "
              f"{d.get('language_probability', 0):.0%}). Confira a transcrição.")
    return _de_scribe(d)


def _de_scribe(d: dict) -> list[dict]:
    return [{"p": w["text"].strip(), "i": float(w["start"]), "f": float(w["end"])}
            for w in d["words"]
            if w.get("type", "word") == "word" and w["text"].strip()
            and w.get("start") is not None and w.get("end") is not None]


# ---------------------------------------------------------------- Parakeet


def _ler_env(nome: str) -> str | None:
    if os.environ.get(nome, "").strip():
        return os.environ[nome].strip()
    env = RAIZ / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            k, _, v = linha.strip().partition("=")
            if k.strip() == nome and v.strip().strip("'\""):
                return v.strip().strip("'\"")
    return None


def _formato(pasta: Path) -> str | None:
    """'sherpa', 'onnx-asr' ou None (pasta sem um Parakeet que o Nolan carregue)."""
    if not pasta.is_dir():
        return None
    if all(any(pasta.glob(f"{n}*.onnx")) for n in ("encoder", "decoder", "joiner")) and (pasta / "tokens.txt").exists():
        return "sherpa"
    if any(pasta.glob("encoder-model*.onnx")) and any(pasta.glob("decoder_joint-model*.onnx")) \
            and (pasta / "vocab.txt").exists():
        return "onnx-asr"
    return None


def candidatos_parakeet() -> list[Path]:
    """Onde o Parakeet v3 costuma já estar, na ordem de preferência."""
    casa = Path.home()
    apps = [Path(os.environ["APPDATA"])] if os.environ.get("APPDATA") else []
    apps.append(casa / "Library" / "Application Support")
    lista = [RAIZ / "assets" / "modelos" / "parakeet-tdt-0.6b-v3-int8",
             RAIZ / "assets" / "modelos" / "parakeet-tdt-0.6b-v3-fp32"]
    lista += [a / "com.pais.handy" / "models" / "parakeet-tdt-0.6b-v3-int8" for a in apps]  # Handy
    lista += [casa / ".cache" / "hyperframes" / "parakeet" / "parakeet-tdt-0.6b-v3-int8",
              casa / ".cache" / "openwhispr" / "parakeet-models" / "parakeet-tdt-0.6b-v3"]
    return lista


def achar_parakeet() -> tuple[Path, str] | None:
    escolhida = _ler_env("NOLAN_PARAKEET")
    for pasta in ([Path(escolhida).expanduser()] if escolhida else candidatos_parakeet()):
        if f := _formato(pasta):
            return pasta, f
    return None


def pasta_parakeet() -> Path:
    """Para onde `nolan instalar --parakeet` baixa (quando não há um na máquina)."""
    from .plataforma import parakeet_execucao

    quant, _ = parakeet_execucao()
    return RAIZ / "assets" / "modelos" / f"parakeet-tdt-0.6b-v3-{quant or 'fp32'}"


def parakeet_instalado() -> bool:
    return achar_parakeet() is not None


def _arquivo(pasta: Path, base: str) -> str:
    """Prefere a versão int8 quando a pasta tem mais de uma."""
    achados = sorted(pasta.glob(f"{base}*.onnx"), key=lambda f: ("int8" not in f.name, f.name))
    return str(achados[0])


def carregar_parakeet():
    """Devolve (reconhecer(onda16k) → (tokens, inícios, fins), descrição)."""
    achado = achar_parakeet()
    if not achado:
        raise ErroNolan("não achei um Parakeet v3 nesta máquina. Aponte NOLAN_PARAKEET no .env para a pasta "
                        "do modelo, ou rode `uv run nolan instalar --parakeet` (baixa ~670 MB).")
    pasta, formato = achado
    if formato == "sherpa":
        import sherpa_onnx

        rec = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=_arquivo(pasta, "encoder"), decoder=_arquivo(pasta, "decoder"),
            joiner=_arquivo(pasta, "joiner"), tokens=str(pasta / "tokens.txt"),
            num_threads=max(1, min(8, (os.cpu_count() or 4) - 1)), feature_dim=128, model_type="nemo_transducer")

        def reconhecer(onda):
            st = rec.create_stream()
            st.accept_waveform(16000, onda)
            rec.decode_stream(st)
            r = st.result
            fins = [a + d for a, d in zip(r.timestamps, r.durations)] if len(r.durations) == len(r.tokens) else None
            return list(r.tokens), list(r.timestamps), fins

        return reconhecer, f"sherpa-onnx, CPU, {pasta}"

    import onnx_asr

    from .plataforma import parakeet_execucao

    int8 = "int8" in Path(_arquivo(pasta, "encoder-model")).name
    _, prov = parakeet_execucao()
    prov = ["CPUExecutionProvider"] if int8 else prov  # int8 roda melhor na CPU
    modelo = onnx_asr.load_model(t("transcricao.parakeet.modelo"), path=pasta,
                                 quantization="int8" if int8 else None, providers=prov).with_timestamps()

    def reconhecer(onda):
        r = modelo.recognize(onda, sample_rate=16000)
        return list(r.tokens or []), list(r.timestamps or []), r.end_timestamps

    return reconhecer, f"onnx-asr, {prov[0].replace('ExecutionProvider', '')}, {pasta}"


def trechos(onda, taxa: int = 16000, alvo_s: float = 20.0, folga_s: float = 6.0) -> list[tuple[int, int]]:
    """Corta em trechos de ~20 s, cada corte no ponto mais silencioso da janela."""
    import numpy as np

    passo = int(0.05 * taxa)
    n = len(onda) // passo
    if n == 0:
        return [(0, len(onda))]
    rms = np.sqrt(np.mean(onda[: n * passo].reshape(n, passo) ** 2, axis=1))
    cortes, ini = [], 0
    while (len(onda) - ini) / taxa > alvo_s + folga_s:
        a = ini // passo + int((alvo_s - folga_s) / 0.05)
        b = ini // passo + int((alvo_s + folga_s) / 0.05)
        k = a + int(np.argmin(rms[a:b]))
        cortes.append((ini, k * passo + passo // 2))
        ini = k * passo + passo // 2
    cortes.append((ini, len(onda)))
    return cortes


def palavras_de_tokens(tokens, inicios, fins, desloc: float = 0.0) -> list[dict]:
    """Tokens SentencePiece → palavras. Token que começa com espaço (ou ▁) abre
    palavra; o resto (pedaço de palavra, pontuação) cola na anterior."""
    out: list[dict] = []
    fins = fins or [None] * len(tokens)
    for tok, ini, fim in zip(tokens, inicios, fins, strict=True):
        fim = ini + 0.08 if fim is None else fim
        novo = tok.startswith((" ", "▁"))
        tok = tok.replace("▁", " ")
        if novo or not out:
            out.append({"p": tok.strip(), "i": desloc + ini, "f": desloc + fim})
        else:
            out[-1]["p"] += tok
            out[-1]["f"] = desloc + fim
    return [w for w in out if w["p"]]


def _parakeet(wav: Path) -> list[dict]:
    import soundfile as sf

    reconhecer, desc = carregar_parakeet()
    info(f"transcrevendo com o Parakeet v3 local ({desc})")
    onda, taxa = sf.read(wav, dtype="float32")
    if taxa != 16000:
        falhar(f"o Parakeet espera 16 kHz; o áudio veio em {taxa} Hz.")
    palavras = []
    P = t("transcricao.parakeet")
    for a, b in trechos(onda, taxa, P["trecho_s"], P["folga_s"]):
        palavras += palavras_de_tokens(*reconhecer(onda[a:b]), desloc=a / taxa)
    return [{"p": w["p"], "i": round(w["i"], 3), "f": round(w["f"], 3)} for w in palavras]


# ---------------------------------------------------------------- entrada


def importar(arquivo: Path) -> list[dict]:
    """Aceita o JSON do ElevenLabs Scribe ou o formato do Nolan."""
    d = ler_json(arquivo)
    if isinstance(d, dict) and "palavras" in d:
        return d["palavras"]
    if isinstance(d, dict) and "words" in d:
        return _de_scribe(d)
    falhar(f"não reconheci o formato de {arquivo} (esperava o JSON do Scribe ou o do Nolan).")


def escolher_motor(ep: Episodio, pedido: str | None) -> str:
    cfg = (ep.cfg.get("transcricao") or {})
    motor = pedido or cfg.get("motor") or t("transcricao.motor")
    if motor not in MOTORES:
        falhar(f"motor de transcrição desconhecido: {motor} (use {', '.join(MOTORES)}).")
    if motor == "auto":
        return "scribe" if chave_elevenlabs() else "parakeet"
    if motor == "scribe" and not chave_elevenlabs():
        falhar("o Scribe precisa de ELEVENLABS_API_KEY: copie .env.exemplo para .env e cole a chave.")
    return motor


def transcrever(ep: Episodio, motor: str | None = None, de_arquivo: Path | None = None) -> Path:
    if de_arquivo:
        palavras = importar(de_arquivo)
        if ep.trecho:
            a, b = ep.trecho
            palavras = [w for w in palavras if w["i"] >= a and w["f"] <= b]
        origem = f"importada de {Path(de_arquivo).name}"
    else:
        escolhido = escolher_motor(ep, motor)
        wav, ini = audio_16k(ep)
        if escolhido == "scribe":
            termos = list((ep.cfg.get("transcricao") or {}).get("termos") or [])
            try:
                palavras = _scribe(ep, wav, chave_elevenlabs(), termos)
                origem = f"scribe {t('transcricao.scribe.modelo')}"
            except ScribeFora as e:
                if (motor or (ep.cfg.get("transcricao") or {}).get("motor") or t("transcricao.motor")) != "auto":
                    raise
                aviso(f"{e} Vou de Parakeet local.")
                palavras, origem = _parakeet(wav), "parakeet v3 (o Scribe falhou)"
        else:
            if not motor and chave_elevenlabs() is None:
                aviso("sem ELEVENLABS_API_KEY: transcrevendo com o Parakeet local. A regra do canal é o Scribe.")
            palavras, origem = _parakeet(wav), "parakeet v3"
        for w in palavras:
            w["i"] = round(w["i"] + ini, 3)
            w["f"] = round(w["f"] + ini, 3)
    palavras = [w for w in palavras if w["f"] > w["i"]]
    if not palavras:
        falhar("a transcrição saiu vazia. Confira se a fonte tem áudio e o trecho.")
    p = ep.gravar("transcricao.json", {"origem": origem, "palavras": palavras})
    ok(f"{len(palavras)} palavras ({origem}) → {p.relative_to(ep.pasta)}")
    return p
