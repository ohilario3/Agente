# Brand book de vídeo

O sistema visual e sonoro dos vídeos do canal. Os **valores** estão em
[tokens.json](tokens.json) (cada item aqui cita o caminho do token); este
arquivo diz **quando e por quê** usar cada coisa. A base é o sistema público de vídeo do
PrimoDev (media.oprimo.dev/brand-book/video).

## Personalidade

Direto, prático, opinativo e com humor; nada fantasioso (`marca.tom`). O vídeo
ensina fazendo: tela gravada, código real, números com fonte. O gráfico
existe para a pessoa entender ou lembrar, nunca para enfeitar.

- **Exemplo de quem montou o kit, troque pelo seu:** canal **Hilário Imports** (`marca.nome`), arroba **@ohilario3** (`marca.perfis`, `marca.tag_do_video`) e a foto [perfil-ohilario3.png](perfil-ohilario3.png) (`marca.foto_de_perfil`), em recorte redondo.
- Perfil que saiu de uso vai em `marca.perfis_aposentados`: o Nolan recusa escrevê-lo no vídeo.

## Cor

| Papel | Cor | Token |
|---|---|---|
| Base (60%): fundos, tela cheia, caixa da tag | Azul Noite `#07122D` | `cor.tinta` |
| Texto no vídeo | Branco `#FFFFFF` | `cor.branco` |
| Texto fora do vídeo (thumbnail, web) | Névoa `#F5F7FA` | `cor.nevoa` |
| Superfície secundária, trilho de barra (7%) | Ardósia `#2D374E` | `cor.ardosia` |
| Painel de código | `#111B35` | `cor.painel` |
| **O destaque** (3%): label, número da lista, barra, aspas, palavra ativa | Vermelho Turbo `#FF2552` | `cor.destaque` |
| Destaque reserva, quando o fundo come o vermelho | Elétrico Claro `#7F96FD` | `cor.destaque_alternativo` (`destaque: alternativo`) |

Regras:

- **Um destaque por quadro.** O padrão é o Vermelho Turbo. Onde o fundo come o
  vermelho (parede roxa ou vermelha, luz quente, objeto vermelho atrás do
  texto), o gráfico usa o Elétrico Claro: `destaque: alternativo` no gráfico do
  spec, ou no `episodio.yaml` para o vídeo inteiro (a legenda queimada do reels
  segue o episódio). O QA mede o texto em destaque e sugere a troca. Os dois
  nunca aparecem juntos no mesmo quadro.
- Positivo/negativo (Elétrico Claro / Turbo) só em comparação: prós e contras,
  antes e depois (`versus` com `marcadores: true`).
- Nenhum gradiente colorido. O único gradiente é o scrim preto.
- O azul elétrico puro `#3156FF` não entra como cor de texto sobre o Azul
  Noite: dá 3,4:1, abaixo do mínimo de 4,5:1. O Turbo dá 5,0:1 e o Elétrico
  Claro (o azul clareado com 40% de Névoa) dá 6,8:1.

## Tipografia

- **Clash Display** em todo texto do vídeo, Medium (500) e Semibold (600).
- **JetBrains Mono** só em código.
- Inter só em página web e documento, nunca no vídeo.
- Tamanhos em `tipo.estilos`, em pixels de um quadro 4K (o código escala:
  1440p = 0,667). Título encolhe até caber numa linha (`titulo.minimo`); se nem
  no mínimo couber, o componente recusa e pede para encurtar.
- Label em caixa alta, com espaçamento, na cor de destaque. Número em tabela
  (`numeros.py`): "US$ 14", "12%", "1,2 mi". Nunca em fonte monoespaçada fora
  do código.

## Composição

- **Coluna de texto à esquerda** (`canvas.coluna_de_texto`): começa em x=190,
  até 1350 de largura, centrada a 37% da altura. O texto fica na parede ao lado
  do apresentador, nunca sobre rosto ou ombro.
- **Scrim** (`efeitos.scrim`): gradiente preto nos 2500 px da esquerda, alfa
  0,6·(1−x)^1,6. Entra e sai junto com o gráfico. É ele que garante o contraste
  sobre a filmagem; não existe caixa opaca atrás de texto (exceção: painel de
  código e caixa da tag).
- Sombra curta em todo texto sobre filmagem (`efeitos.sombra_do_texto`).
- Quando entra um gráfico lateral, a câmera fecha e leva o rosto para a direita
  (65–70% da largura), abrindo a parede para o texto. Ver "Câmera".
- No vertical, o texto vai para a base, fora da zona morta do
  Instagram (`canvas.zona_morta_vertical`). Nada além de fundo,
  grade e filmagem entra nela.

## Movimento

- **Um só tipo de entrada:** fade com subida curta (46 px), 24 quadros,
  easeOutCubic. Saída: fade de 18 quadros. Nada de bounce, rotação, glitch, 3D
  ou contorno (`movimento.regras`).
- Lista cumulativa: o item novo entra, os anteriores ficam esmaecidos.
- **Um gráfico por vez** (a tag do início é a exceção). O anterior sai 6
  quadros antes do próximo entrar.
- O gráfico sai quando acaba a frase que o justifica, nunca no meio dela.
- Lista parada mais de 20 s entre itens: divida ou repense.

### Exceção: objeto 3D pronto

O Blender vale em todo formato, só para objeto ilustrativo que a fala cita. Um objeto 3D por
ideia: ele é destaque, não enfeite. Cena 3D no quadro todo só com o ok de quem publica.

### Exceção: ilustração do avatar vertical

Vale só em [reels-avatar](../formatos/reels-avatar.md). 3D/rotação só de
objeto ilustrado que explica algo. Texto, título, legenda, avatar, layout,
fundo e capturas reais continuam sob as regras acima. Nada de bounce,
elasticidade, tilt, glitch ou flicker. Importar cena pronta não libera um
estilo novo: fonte, paleta, contraste, texto e hierarquia são do Nolan.

## Câmera

A câmera virtual (`camera.virtual`) faz o que o editor faria com o Dynamic Zoom:

- **Base:** a cada corte seco alterna aberto (1,00) e médio (1,15), para o
  corte não parecer pulo. Recomeça a cada capítulo. Clipe longo ganha um
  push-in lento.
- **Lado:** com gráfico na coluna, fecha e desloca o rosto para a direita.
- **Ênfase:** punch-in seco na palavra marcada, por 3–4 s. Cerca de uma a cada
  30–40 s, nunca duas seguidas.
- **Chicote:** na virada de capítulo, 6+6 quadros de zoom com desfoque.
- **Tela:** nas janelas de gravação de tela, a tela ocupa o quadro e a câmera
  vira miniatura com cantos arredondados num canto (`efeitos.moldura_webcam`).
- **Teto:** o recorte nunca tem menos de 864 linhas da filmagem. Filmagem
  1080p limita o zoom a 1,25; grave em 4K para a câmera ter todo o alcance.

## Som

| Momento | Efeito | Ganho | Token |
|---|---|---|---|
| Entrada de gráfico | swoosh1/2/3 em rodízio, 6 quadros antes | −17 dB | `audio.sfx.entrada_de_grafico` |
| Item de lista (do 2º em diante) | click | −9 dB | `audio.sfx.item_de_lista` |
| Valor em dinheiro | money (no lugar do swoosh) | −13 dB | `audio.sfx.dinheiro` |
| Painel de código | typing | −20 dB | `audio.sfx.codigo` |
| Tela cheia | hit | −12 dB | `audio.sfx.tela_cheia` |
| Virada de capítulo | swoosh2 com o pico no corte | −13 dB | `audio.sfx.capitulo` |
| Revelação (no máximo 1) | riser com o pico na palavra | −18 dB | `audio.sfx.revelacao` |
| Troca de cena do `reels-avatar` | whoosh-medium-soft com o pico no corte | −6 dB | `audio.sfx.cena_avatar` |
| Ação visível na cena do `reels-avatar` (máx. 4) | clique, interruptor, cadeado, digitar, enviar e outros; lista completa nos tokens | −3 a −12 dB (proposto) | `audio.sfx.acoes` |

Todos os sons são CC0 1.0, do SFX Kit (Wyzowl). Créditos: [assets/sfx/CREDITOS.md](../assets/sfx/CREDITOS.md). O Nolan guarda em `assets/sfx/` só o que usa para renderizar sem rede.

- Voz: passa-alta em 80 Hz e compressor leve. Voz de IA não passa pela cadeia.
- Música: uma faixa por capítulo, 20 dB abaixo da voz, com ducking quando há
  fala e um respiro na virada de capítulo.
- Mix final: −14 LUFS integrado, true peak até −1,5 dBTP (`audio.alvo`).

## Cor da imagem

Pele primeiro: o frio fica só nas sombras e a pele nunca sai lavada.
Filmagem comum (Rec.709) recebe o preset do canal (`cor_da_imagem.rec709`):
nitidez leve, saturação +12%, contraste +2%. Câmera em S-Log3: a receita do
Resolve em `cor_da_imagem.slog3`. Tela gravada e avatar de IA não recebem grade.
Receita própria para um episódio: lábio não é pele e mantém a cor do bruto
(`cor_da_imagem.pele_e_boca`).

## Legenda

- Vídeo longo: SRT no YouTube. Queimar só se o áudio de um trecho for ruim.
- Reels: sempre queimada, com a palavra dita na cor de destaque.
- Blocos de até 54 caracteres e 5 s, quebra acima de 32 (`legenda`).
- Grafia certa dos nomes (Claude, não Cloud): `marca/correcoes.yaml`.

## Estrutura do vídeo longo

- Gancho nos primeiros 30 s; tag do canal nos primeiros segundos.
- 3 a 7 capítulos, cada um com cartela ("PARTE 01") e título curto. A lista de
  capítulos do YouTube sai do export final, começando em 0:00.
- **Publi:** entra depois do contexto e antes do primeiro bloco de fatos (15–30%
  do vídeo), com corte seco nas duas pontas. Nunca adianta informação, nunca é
  a última coisa do vídeo e tem capítulo próprio.

## Entrega

- YouTube: H.265 Main10, 1440p para filmagem 1080p (32 Mbps) e 2160p para 4K
  (56 Mbps), AAC 320 kbps (`entrega.youtube_longo`).
- Reels/Shorts: H.264 High 1080x1920, 20 Mbps, até 90 s (`entrega.reels_shorts`).
- Gráficos para o Resolve, quando pedidos: ProRes 4444 com alfa, em pedaços
  `_in`, `_hold` e `_out` (`entrega.graficos`).
