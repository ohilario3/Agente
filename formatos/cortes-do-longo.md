# Cortes do vídeo longo para o vertical

Rosto real, arte sob medida e legenda queimada. É o mais editado dos verticais. Um corte simples
usa [reels.md](reels.md); com avatar, [reels-avatar.md](reels-avatar.md).

## Onde está cada regra do vertical

| Regra | Definida em | Quem cobra |
|---|---|---|
| Zona morta do Instagram | `canvas.zona_morta_vertical` | `graficos`, `cenas-avatar`, `imagem` e `qa` recusam |
| Legenda na divisa, 3 palavras, destaque na dita | `tipo.estilos.legenda_vertical` | `legenda` e a conferência ao desenhar |
| Arroba e foto certos | `marca.perfis`, `marca.foto_de_perfil` | `graficos` e `qa`; cena pronta: no olho |
| Lábio não é pele (boca lavada) | `cor_da_imagem.pele_e_boca` | no olho |
| Volume: −14 LUFS, pico até −1,5 dBTP | `audio.alvo` | `qa` |
| Duração, resolução e codec | `entrega.reels_shorts` | `qa` |

Valor novo entra no `tokens.json`, não aqui nem no código do episódio.

## Os 3 primeiros segundos

- **Quadro 0 já conta a história:** rosto nítido e texto grande legível com 270 px de largura. A
  animação do texto começa antes do zero. Nada de preto, vazio ou fade.
- **Voz na primeira sílaba** e **três estados visuais até 3 s**, cada um preso a uma palavra.
- Funciona sem som.
- **Nunca congele a filmagem** para esperar uma palavra: a câmera segue e a fala alcança. Um quadro
  parado de 0,23 s já é visto como defeito.

## Quadros

| Quadro | Medida |
|---|---|
| Rosto cheio | recorte 9:16 no rosto; zoom até 1,12 sem ampliar o pixel do 4K, teto de 1,25 |
| Tela dividida | painel 1080 × 960 em cima, rosto embaixo; conteúdo do painel entre y 250 e 898; o rosto desce o bastante para a legenda da divisa não cobrir o cabelo |
| Painel cheio | no máximo 4,5 s seguidos sem rosto |

- Legenda na divisa (y 960) na dividida e perto de y 1480 no rosto cheio. Sai quando a palavra dita já
  é o texto gigante da arte.
- Arte, legenda e texto nunca cobrem boca, olhos nem um gesto que explica a fala.
- Uma ideia visual atravessa o corte (o mesmo crachá, o mesmo número, a mesma ficha). Não junte
  gráficos soltos.
- Animação em Skia, com as regras de movimento do [brand book](../marca/brand-book.md). Objeto 3D entra
  pronto, em sequência de PNG com alfa.

## Verdade e fala

- O trecho tem começo, meio e fim sem o vídeo longo, e o final não fica vago.
- Palavrão: asterisco só no texto, voz inteira.
- Número só como relato de quem fala ou com fonte. Nada de painel, conversa ou tela inventada.
- Ferramenta citada na arte mas não na fala: avise na entrega.
- Clone ou avatar no corte: lembre de ligar o rótulo de IA do Instagram.

## Fluxo

1. Recorte 4K só dos trechos usados e voz do microfone, já alinhada à câmera. Reaproveite a
   transcrição do longo (`--de-arquivo`): não pague outra.
2. Storyboard sobre a filmagem real, animação, prévia com som e folha de quadros.
3. Render, `qa`, conferência de cor e revisão em movimento, em laço: o fim emenda no começo.
