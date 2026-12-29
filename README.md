# Agente

Editor de vídeo para usar com o Claude Code (ou outro agente). Recebe a filmagem bruta e entrega o
vídeo pronto: decupagem sem cortar palavra, câmera virtual, gráficos ancorados na fala, efeitos
sonoros, trilha com ducking, mix a −14 LUFS, legenda, capítulos e controle de qualidade.

**Comece por aqui:** abra [PROMPT.md](PROMPT.md), copie o texto e cole no Claude Code. Ele faz a
instalação e troca a marca de exemplo pela sua.

Para agentes e para quem for mexer no código: [CLAUDE.md](CLAUDE.md). Regras de edição:
[docs/manhas.md](docs/manhas.md) e a skill [edicao-com-gosto](.claude/skills/edicao-com-gosto/SKILL.md).

## Instalação no Mac (Apple Silicon)

1. Homebrew (se não tiver): veja <https://brew.sh>.
2. ffmpeg e uv:

   ```bash
   brew install ffmpeg uv
   ```

3. Na pasta do projeto:

   ```bash
   uv sync
   ```

   ```bash
   uv run nolan instalar
   ```

   ```bash
   uv run nolan doutor
   ```

O `instalar` baixa o detector de rosto e a fonte Clash Display (a licença dela
não deixa redistribuir, por isso não vem no repositório).

### Transcrição: chave do ElevenLabs

A regra é transcrever com o **Scribe do ElevenLabs**, pela API.
Copie `.env.exemplo` para `.env` (o `.env` nunca vai para o git) e cole a
chave depois de `ELEVENLABS_API_KEY=`. A chave precisa da permissão
Speech to Text. Faça isso nas duas máquinas.

Sem chave ou sem internet, o Nolan transcreve com o **Parakeet v3** na
própria máquina, usando o modelo que já estiver baixado por outro programa:
o Handy, o HyperFrames ou o OpenWhispr. O `nolan doutor` diz qual achou. Se
o modelo estiver em outra pasta, aponte `NOLAN_PARAKEET` no `.env`.

O do VoiceInk não serve: ele guarda o Parakeet em CoreML, que o Python não
carrega. O Handy atual também não: ele passou o Parakeet para GGUF; só a
pasta da versão antiga, em ONNX, serve. Se não houver nenhum, baixe uma vez:

```bash
uv run nolan instalar --parakeet
```

No Mac são ~670 MB (versão int8, roda no processador). No Windows com placa
de vídeo são ~2,6 GB (versão fp32, roda na placa pelo DirectML).

## Instalação no Windows 10/11

1. ffmpeg e uv, no PowerShell:

   ```bash
   winget install Gyan.FFmpeg
   ```

   ```bash
   winget install astral-sh.uv
   ```

   Feche e abra o terminal para o `PATH` valer.
2. **Placa de vídeo:** só o driver, atualizado. Nada de CUDA, ROCm ou SDK.
   - **AMD:** driver AMD Software Adrenalin. O Nolan
     codifica no `hevc_amf` (H.265 10-bit) e roda o Parakeet na placa pelo
     DirectML. O ffmpeg do `winget` (build do Gyan) já vem com o AMF.
   - NVIDIA: `hevc_nvenc` e DirectML. Intel: `hevc_qsv` e DirectML.
   - Sem placa, tudo funciona na CPU (libx265), mais devagar.
3. Clone o repositório. **Não copie** `.venv/`:
   o ambiente é de cada máquina.
4. Na pasta do projeto:

   ```bash
   uv sync
   ```

   ```bash
   uv run nolan instalar
   ```

   ```bash
   uv run nolan doutor
   ```

O `doutor` diz o que falta e como resolver. Pode rodar quantas vezes quiser.

## Dá para fazer tudo no Windows?

Sim. Tudo que o Nolan faz roda no Windows, com duas trocas automáticas:

| No Mac | No Windows (AMD) | Diferença |
|---|---|---|
| hevc_videotoolbox | hevc_amf | o mesmo H.265 10-bit, na placa de vídeo |
| Parakeet int8 na CPU | Parakeet fp32 na placa (DirectML) | só o reserva; o Scribe é o mesmo nas duas |
| — | — | gráficos, decupagem, câmera, áudio e QA são idênticos |

O `nolan doutor` mostra qual codificador e onde o Parakeet vai rodar.

Os gráficos são desenhados pelo skia com o HarfBuzz, que dá o mesmo pixel nas
duas máquinas. O DaVinci Resolve é opcional nas duas: o Nolan entrega o vídeo
pronto e, se quiser terminar à mão, exporta a linha do tempo em OTIO
(`saida/<slug>.otio`). Use `nolan graficos --prores` para levar os gráficos em
ProRes com alfa.

## Uso

```bash
uv run nolan novo meu-video --camera "/caminho/CAMERA.mp4" --tela "/caminho/TELA.mp4"
```

Depois preencha `episodios/meu-video/brief.md`, rode a transcrição e a
decupagem, escreva o `spec.yaml` e rode o resto (ou `uv run nolan tudo
meu-video`). O passo a passo de cada formato:

- [Vídeo longo de câmera](formatos/longo-camera.md)
- [Vídeo 100% IA: HeyGen + ElevenLabs](formatos/avatar-ia.md)
- [Reels vertical](formatos/reels.md)
- [Reels vertical com avatar](formatos/reels-avatar.md)
- [Cortes do vídeo longo para o Instagram](formatos/cortes-do-longo.md)

## Efeitos sonoros

Para trocar os principais pelos do Pixabay: `uv run python scripts/baixar_sons_pixabay.py`. Mais sons:
[Cofre SFX](https://netdata.hilario.work/).

Os sons em `assets/sfx/` são CC0, do [SFX Kit](https://github.com/wyzowl/sfx-kit). Créditos:
[assets/sfx/CREDITOS.md](assets/sfx/CREDITOS.md).

## O que precisa ter na máquina

| | Mac | Windows |
|---|---|---|
| Python 3.12 | o `uv` instala | o `uv` instala |
| ffmpeg 7 ou mais novo | `brew install ffmpeg` | `winget install Gyan.FFmpeg` |
| uv | `brew install uv` | `winget install astral-sh.uv` |
| GPU | a do Apple Silicon | AMD, NVIDIA ou Intel: só o driver |
| Chave do ElevenLabs | no `.env` | no `.env` |
| Disco | 60 GB livres por vídeo longo em edição | o mesmo |
| DaVinci Resolve | opcional | opcional |
| Adobe Podcast | opcional, no navegador (limpeza de voz) | o mesmo |
