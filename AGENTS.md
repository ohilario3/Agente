# Agente

Editor de vídeo para trabalhar com um agente: vídeo de câmera, vídeo de avatar de IA, reels e
cortes verticais. O motor se chama `nolan` (`uv run nolan ...`). Roda em macOS e Windows.

`AGENTS.md` é cópia idêntica deste arquivo, para outros agentes. No Claude Code o gancho em
`.claude/settings.json` copia sozinho; em outro, `uv run python scripts/sincronizar_agents.py`.

## Primeira vez

1. `uv sync`, `uv run nolan instalar`, `uv run nolan doutor`. Peça ok antes de instalar programas.
2. **A marca que vem no kit é um exemplo** (nome, arroba @ohilario3, foto, cores). Troque pela da
   pessoa antes de editar: `marca/tokens.json` (`marca`, `cor`, `tipo.familias`),
   `marca/brand-book.md`, a foto em `marca/` e `marca/correcoes.yaml`. O material cru dela fica em
   `material-da-marca/` (fora do git). Nunca publique vídeo com a marca do exemplo.

## Antes de editar, leia

- [docs/manhas.md](docs/manhas.md): regras práticas de edição e armadilhas já pagas.
- Skill [edicao-com-gosto](.claude/skills/edicao-com-gosto/SKILL.md): critério de corte, ritmo, som e conferência.
- O guia do formato em `formatos/`.

## A ideia central

**O agente não inventa linguagem visual: compõe com o kit.** Componentes de gráfico, câmera virtual
e tabela de efeitos; todo valor (cor, tamanho, tempo, ganho, curva) mora em
[marca/tokens.json](marca/tokens.json). Três garantias que o código cobra:

1. **Nenhuma palavra cortada.** A decupagem audita cada segmento.
2. **Gráfico ancorado na fala.** O `spec.yaml` diz em que frase cada gráfico entra, não em que segundo.
3. **Contraste medido no pixel real** (mínimo 4,5:1).

## Mapa

```
marca/              tokens.json (única fonte de valores), brand-book.md, correcoes.yaml
nolan/              o pipeline (Python 3.12); cli.py = `uv run nolan <etapa> <episódio>`
modelos/episodio/   episodio.yaml, spec.yaml e brief.md de um episódio novo
formatos/           longo-camera, avatar-ia, reels, reels-avatar, cortes-do-longo
docs/               manhas.md, componentes.md, qa.md
assets/             fontes, efeitos sonoros (CC0), modelo de rosto
episodios/<slug>/   seus vídeos (fora do git): bruto/, trabalho/, saida/
```

## Comandos

```bash
uv run nolan novo <slug> --camera <arquivo> [--tela <arquivo>] [--formato longo|avatar|reels] [--trecho INI FIM]
uv run nolan transcrever <slug>   # Scribe; --motor parakeet força o local
uv run nolan decupar <slug>       # trabalho/corte.json + decupagem.md
uv run nolan graficos <slug>      # spec.yaml → eventos (--prores para o Resolve)
uv run nolan previas <slug>       # PNG de cada gráfico sobre a filmagem
uv run nolan rosto <slug>
uv run nolan legenda <slug>
uv run nolan imagem <slug>
uv run nolan audio <slug>
uv run nolan montar <slug>        # saida/<slug>.mp4, capítulos, OTIO
uv run nolan qa <slug>            # saida/qa.md + saida/quadros/
uv run nolan tudo <slug>
```

## Como editar um episódio

1. **Brief primeiro** (`brief.md`), com a pessoa: promessa, gancho, números com fonte.
2. **Transcrever e decupar.** Nome próprio vai em `transcricao.termos`. Leia `trabalho/decupagem.md`.
3. **Escrever o `spec.yaml`** a partir de `trabalho/fala.txt`. Componentes: [docs/componentes.md](docs/componentes.md).
4. `graficos`, `previas` e **olhe os PNGs** antes do render.
5. `rosto`, `legenda`, `imagem`, `audio`, `montar`, `qa`.
6. **Olhe todos os quadros em `saida/quadros/`** e leia `saida/qa.md`. Checklist humano: [docs/qa.md](docs/qa.md).
7. Nunca altere `bruto/` nem a filmagem original.

## Zona morta do Instagram (todo vídeo vertical)

No 1080×1920, texto, legenda, gráfico e elemento só existem em **x 90–990 e y 250–1680; de y 1200
para baixo, x só até 900**. O Nolan recusa o que invadir: redesenhe, não contorne.

## Avatar vertical

[formatos/reels-avatar.md](formatos/reels-avatar.md) é um perfil à parte: aceita cena ilustrada
pronta (HyperFrames, Blender). 3D/rotação só no objeto ilustrativo. Não estenda aos outros formatos.

## Efeitos sonoros

- Os principais: `uv run python scripts/baixar_sons_pixabay.py` troca os 7 que vêm no kit pelos do
  Pixabay (só na sua máquina; não suba esses arquivos para repositório público).
- Precisou de outro som: **Cofre SFX**, <https://netdata.hilario.work/>, 320 sons CC0 com busca e
  indicação de uso (leia o `SKILL.md` de lá). Baixe só o que o projeto usa.

## Ao mexer no código

1. Valor novo vai para `marca/tokens.json`.
2. Componente novo: `nolan/gfx/componentes.py`, `docs/componentes.md` e `marca/brand-book.md` juntos.
3. Confira olhando: renderize, olhe os quadros, rode o QA e `uv run python -m unittest discover -s tests`.
4. Mac e Windows: script em Python; sem caminho absoluto; ffmpeg por `util.ffmpeg()`; caminho de
   arquivo nunca dentro de cadeia de filtros do ffmpeg (vai como `-i`).
5. Transcrição é Scribe; o reserva é o Parakeet local. Whisper não entra. A chave fica só no `.env`.

## Licenças

Clash Display: ITF Free Font License (uso comercial livre, redistribuição proibida: não vai no git).
JetBrains Mono: OFL 1.1. Efeitos: CC0 ([créditos](assets/sfx/CREDITOS.md)). YuNet: MIT. Base visual:
o sistema de vídeo público do [PrimoDev](https://media.oprimo.dev/brand-book/video).
