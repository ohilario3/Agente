# Reels vertical com avatar (Avatar 6)

Use explicitamente este perfil. O Reels de câmera, o avatar 16:9 e o longo
não mudam.

A narração limpa inteira é o relógio mestre; avatar e painéis entram mudos.
Abra e feche com o avatar em cena: dividida (rosto embaixo, a coisa de que se
fala em cima), rosto 9:16 cercado de elementos ou câmera quadrada. Mire rosto em 40–60% do tempo e cortes secos entre cenas de 3–7 s
(mais se o desenho continuar evoluindo). Não use gráfico em toda frase.
Para a metade inferior, Avatar 6 em **16:9 a 25 fps**; para o rosto cheio
com elementos e para a câmera quadrada, **9:16 a 25 fps**. Nunca mostre avatar sozinho em tela cheia.

## Fluxo do piloto

```text
uv run nolan novo meu-reel --formato reels-avatar --voz "bruto/voz.wav"
uv run nolan transcrever meu-reel --de-arquivo "transcricao-aprovada.json"
uv run nolan decupar meu-reel
uv run nolan cenas-avatar meu-reel
uv run nolan graficos meu-reel
uv run nolan legenda meu-reel
uv run nolan imagem meu-reel
uv run nolan audio meu-reel
uv run nolan montar meu-reel
uv run nolan qa meu-reel
```

A voz é relativa ao episódio ou absoluta na configuração local. Importar
transcrição evita uma nova chamada. O corte usa respiros, sem cadeia de voz
humana nem grade do avatar. A entrega é 1080×1920 H.264 a 25 fps, legenda
nativa e SRT; a OTIO de câmera única não é gerada para este piloto.

Use `cenas_avatar` no spec (há um modelo): a primeira tem `inicio: true`;
as demais começam em `em: "frase literal"` de `trabalho/fala.txt`. Cada cena
vai até a seguinte. O plano resolvido fica em `trabalho/cenas_avatar.json`.

| Tipo | `painel` | Fonte inferior ou de rosto |
|---|---|---|
| `dividida_avatar` | captura, gráfico ou ilustração | `avatar` 16:9 |
| `dividida_broll` | captura, gráfico ou ilustração | `broll` próprio |
| `ilustracao` | ilustração ou captura cheia | nenhuma |
| `avatar_com_elementos` | PNG ou ProRes MOV com alfa real | `avatar` 9:16 |
| `camera_quadrada` | ilustração cheia | `avatar` 9:16 recortado num quadrado (`janela`) |

Use `origem`: `captura_real`, `imagem_real`, `kit_nolan`,
`hyperframes` ou `blender`. `inicio_corpo_s` aponta o início dentro do
take e `centro_avatar_x` reposiciona o recorte de 0 a 1. Um take curto é
erro, não congela nem repete. `antecipa_s` (até 0,3) leva o corte para o
silêncio antes da frase, para a boca não abrir no meio do corte. Na câmera
quadrada, `janela` é `{x, y, lado, recorte: [x, y, lado]}` e aceita `de_x`,
`de_y` e `desliza_s` para ela deslizar da posição anterior. Em
`avatar_com_elementos`, `area_rosto` declara onde o look enquadra o rosto e
`legenda_y` (fração da altura) tira a legenda de cima dele quando o rosto fica
baixo no quadro. Na dividida, painel (1080×960) e rosto se encontram no
meio do quadro e a legenda fica centrada na divisa, sobre os dois; o painel
deixa livres os 62 px de baixo. Não sobreponha tag, gráfico, ênfase ou tela do formato antigo.

## Zona morta do Instagram

Nenhum texto ou elemento sai da **área livre: x 90–990, y 250–1680; de y 1200
para baixo, x só até 900** (px do 1080×1920). Fora dela o app cobre ou corta o
vídeo. Na dividida, o
conteúdo do painel fica entre y 250 e 898. Desenhe a cena com as variáveis
`--nolan-zona-topo-px`, `-base-px`, `-coluna-x-px`, `-coluna-y-px` e
`--nolan-margem-lateral-px` (`uv run nolan tokens-avatar`), inclusive no meio das
animações. `cenas-avatar` e `imagem` param com a cena, o instante e a posição do
que invadiu. Só filmagem ou imagem real no quadro todo, sem texto por cima, leva
`sangra: true`; cena 3D cheia, só com o ok de quem publica.

## Som

Cada troca seca de cena, da segunda em diante, recebe um único whoosh suave do
Cofre SFX (`whoosh-medium-soft`, CC0, SFX Kit), com o pico no corte
(`audio.sfx.cena_avatar`). A abertura no quadro zero não recebe som; não há
efeito por fala, legenda ou entrada de elemento. Uma **ação visível** (clique,
interruptor, digitação…) pode ter som próprio em `sons`, até quatro por cena
(`audio.sfx.acoes`, aprovada no Reel 02).
O ganho está proposto e precisa ser
ouvido no primeiro reel em movimento: se soar repetitivo ou alto demais,
ajuste `marca/tokens.json` antes de publicar.

## O que a exceção permite

- Prefira **captura real** para site ou software de verdade.
- HyperFrames só em **cenas ilustradas deste perfil**, como janela de chat,
  diagrama, globo ou linha do tempo. Use a versão já fixada no projeto da
  cena. Exporte **um arquivo pronto por cena**: MP4, ou MOV ProRes 4444 com
  alfa quando necessário. O Nolan não executa navegador, Node, HTML ou
  código da cena. Remotion e video-use continuam fora.
- three.js só **dentro** do HyperFrames; Blender só para objeto
  ilustrativo já renderizado. Registre
  `motivo_3d`. 3D/rotação não se estendem a texto, avatar, captura,
  legenda, título, fundo ou layout (cena 3D cheia: só pela 0034). Nada de bounce, elástico, tilt, glitch,
  flicker ou movimento decorativo contínuo.
- Use `uv run nolan tokens-avatar` para obter CSS da marca. Clareza,
  Clash Display, JetBrains Mono só para código, um destaque e o mesmo
  fade/subida curta no texto. Não redistribua fontes privadas. Reaproveite
  cenas boas como templates paramétricos em vez de refazer o estilo.
- O modo de rosto cheio exige camada com alfa visível em volta, nunca
  sobre a área central protegida. Se não couber com respiro, use dividida.
  Título e CTA da cena são tratamento editorial do kit, não licença para
  criar tipografia e movimento novos no renderer externo.

## Liberação

Veja o reel **em movimento**, não só o PNG. Confira queixo, olhos, boca,
margens da interface, continuidade, sincronismo e contraste de 4,5:1 no
pixel real, inclusive texto achatado. O QA mede o que conhece, registra
estrutura e extrai quadros; não certifica pan, boca, rosto em movimento,
contraste de texto achatado nem paridade do renderer no Mac e no Windows.
