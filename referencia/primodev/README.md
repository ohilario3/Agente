# Referência: o sistema de vídeo do PrimoDev

O Nolan nasceu do material que o PrimoDev publicou para quem quisesse copiar.
O dono do canal confirmou a permissão. Este arquivo é um **resumo nosso**, com
os links. O texto, as imagens e o JSON de tokens dele não ficam no repositório.

## Links

- Brand book (geral): <https://media.oprimo.dev/brand-book>
- Brand book de vídeo: <https://media.oprimo.dev/brand-book/video>
- Formato de edição VEDD: <https://media.oprimo.dev/brand-book/video/vedd>

Lidos de ponta a ponta em 2026-12-17 (tokens v1.1.0 de 2026-10-05).

## O que tem lá, em resumo

**Brand book de vídeo.** O sistema visual para vídeo: paleta em quatro papéis
(fundo, texto, superfície, destaque) na proporção 60/30/7/3; Clash Display em
dois pesos para todo texto e JetBrains Mono para código; medidas num quadro 4K
a 59,94 fps; coluna de texto à esquerda com um scrim preto em gradiente; uma
única entrada (fade + subida curta) e uma única saída; a lista de componentes
(palavra-chave, lista, barras, citação, comparação, código, linha do tempo,
tela cheia, cartela de capítulo, tag); valores de Dynamic Zoom do Resolve;
alvo de áudio e tabela de efeitos com ganhos; receita de cor para S-Log3;
especificação de entrega (H.265) e dos gráficos (ProRes 4444 com alfa em
pedaços de entrada, espera e saída).

**VEDD.** O fluxo de edição com Claude, em 12 etapas: transcrição literal com
tempo por palavra; decupagem em duas passadas (takes e bordas) com auditoria
de nenhuma palavra cortada; câmera; gráficos ancorados na fala; trilha;
mixagem; linha do tempo em OTIO para o Resolve; legenda SRT; e uma lista de
QA. As ferramentas que ele usa para isso (`primogfx`, `primodev-assets-std`)
**não são públicas**: a página descreve o que elas fazem, não o código.

**Brand book geral.** A identidade da marca dele, de onde o brand book de vídeo deriva.

## O que procuramos e não achamos

- Código-fonte das ferramentas: privado.
- Os "ídolos" e referências do Primo: as três páginas não falam disso.
- Regras para vertical: não há. As nossas estão marcadas como `proposto` nos
  tokens e na decisão 0012.

## Onde cada coisa foi parar no Nolan

| No sistema do Primo | No Nolan |
|---|---|
| Paleta | trocada pelas cores do canal: `cor` nos tokens, decisões 0001 e 0003 |
| Tipografia, coluna, scrim, movimento | `tipo`, `canvas`, `efeitos`, `movimento` nos tokens; `marca/brand-book.md` |
| Componentes | `nolan/gfx/componentes.py`, `docs/componentes.md` |
| Dynamic Zoom no Resolve | câmera virtual automática (`camera.virtual`), decisão 0004; os valores do Resolve ficam em `camera.resolve` |
| Áudio e efeitos | `audio` nos tokens, `nolan/audio.py` |
| Cor S-Log3 | `cor_da_imagem.slog3` (receita para o Resolve) |
| Decupagem v1/v2 e auditoria | `nolan/decupagem.py`, decisão 0006 |
| Gráficos em ProRes por pedaços | `nolan graficos --prores`; no render normal são desenhados direto (decisão 0005) |
| OTIO e Resolve | `saida/<slug>.otio`, opcional |
| QA | `nolan qa` + `docs/qa.md` |
