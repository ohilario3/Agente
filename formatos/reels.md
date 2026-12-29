# Reels vertical

Vertical 1080x1920, até 90 s, com legenda queimada palavra por palavra. Sai
de um trecho de um vídeo longo, de um vídeo de avatar ou de uma gravação feita
para o reels.

Corte com arte sob medida, o padrão atual do Instagram, segue
[cortes-do-longo.md](cortes-do-longo.md), que também diz onde está cada regra do vertical.

## Do vídeo longo

Cada reel é um episódio próprio, apontando para a mesma filmagem, com o
`--trecho` em segundos da fonte:

```bash
uv run nolan novo reel-agentes-01 --camera "../meu-video/CAMERA.mp4" --formato reels --trecho 612 668
uv run nolan transcrever reel-agentes-01
uv run nolan decupar reel-agentes-01
```

(O caminho de `--camera` é relativo à pasta do novo episódio, ou absoluto.)

Escolha trechos com começo, meio e fim: a primeira frase tem de prender sem o
contexto do vídeo longo. O brief do longo já lista os candidatos.

## Com o avatar

Para essas cenas, use o formato separado [reels-avatar](reels-avatar.md).
O Reels de câmera abaixo não ganha as exceções. Em resumo:

- O avatar nunca aparece sozinho na tela cheia. O gancho e o
  fechamento têm o avatar em cena; o padrão é a tela dividida.
- Para tela dividida, o avatar é gerado em 16:9 e cortado na
  edição; em 9:16 o queixo é cortado. Rosto cheio com elementos usa 9:16.
- Voz clonada e avatar chegam prontos: narração inteira e um vídeo por bloco de
  rosto, a 25 quadros por segundo.

## O que muda no vertical

- **Câmera:** recorte 9:16 centrado no rosto, a partir da filmagem 16:9. Com
  1080p o recorte tem 608x1080, então a imagem é ampliada: grave em 4K se o
  reel importa.
- **Legenda queimada** sempre, em caixa alta, com a palavra dita na cor de
  destaque (`tipo.estilos.legenda_vertical`). O SRT também sai.
- **Sem tag** do canal no início, por padrão (`tag: false`).
- **Texto na base,** fora da zona morta do Instagram: área livre x 90–990,
  y 250–1680 e, de y 1200 para baixo, x só até 900. O Nolan recusa o
  gráfico ou a legenda que invadir.
- **Entrega:** H.264 High, 20 Mbps, `saida/<slug>.mp4`. O QA confere os 90 s.

## Spec

O mesmo do longo, mais curto: um ou dois gráficos (de preferência
`palavra_chave`) e uma ênfase. Capítulos não se aplicam.
