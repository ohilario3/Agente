# Componentes

Os 10 componentes de gráfico do Nolan (`nolan/gfx/componentes.py`). Todo
gráfico de um episódio é um deles, configurado no `spec.yaml`. Não existe
gráfico fora desta lista: se um vídeo pedir algo recorrente que nenhum
resolve, ele entra como componente novo (código, esta página, brand book e
um teste, no mesmo commit).

## Como um gráfico entra no spec

```yaml
graficos:
  - id: custo              # opcional; nome da pasta e do quadro no QA
    tipo: palavra_chave
    em: "dois milhões"     # entra quando isso é dito (ou em_s: 12.5)
    ate: "por ano"         # sai depois disso (ou ate_s, ou dura_s); padrão: fim da frase
    passos_em: [...]       # só nos componentes de vários passos
    apos_s: 300            # opcional: procura a âncora só depois deste tempo da linha
    aceitar_contraste: false
    destaque: alternativo  # opcional: Elétrico Claro em vez do Vermelho Turbo, quando o fundo come o vermelho
    props: {...}           # o que o componente mostra (tabela abaixo)
```

- Âncora é um trecho literal da **fala editada** (`trabalho/fala.txt`),
  comparado sem acento e sem pontuação. Cada busca começa depois da âncora
  anterior da mesma lista, então trechos repetidos se resolvem pela ordem.
  Se não achar, o erro mostra a fala em volta.
- Sem `ate`, o gráfico sai 0,5 s depois do fim da frase da última âncora,
  ficando entre 2,5 s e 8 s depois dela.
- Dois gráficos não se sobrepõem: o anterior é encurtado para sair 6 quadros
  antes do próximo. Se não der tempo nem de entrar, o Nolan recusa.
- Componente de vários passos: `em` é o primeiro passo e cada item de
  `passos_em` é o seguinte, na sua própria fala. Sem `passos_em`, os passos
  são espaçados 1,2 s, com aviso.

## Tabela

| Tipo | Para quê | Passos | Lado¹ | Som |
|---|---|---|---|---|
| `palavra_chave` | um número, termo ou nome que a pessoa precisa guardar | 1 | sim | swoosh (money se `dinheiro`) |
| `lista` | 1 a 5 itens que se acumulam | 1 + itens | sim | swoosh; click do 2º item |
| `barras` | comparar até 3 valores | linhas | sim | swoosh |
| `citacao` | frase de alguém, com autor | 1 | sim | swoosh |
| `versus` | duas opções lado a lado | 1 | sim | swoosh |
| `codigo` | trecho de código (até 6 linhas) | 1 | sim | swoosh + typing |
| `eras` | linha do tempo de 2 a 5 marcos | eras | sim | swoosh; click da 2ª era em diante |
| `tela_cheia` | a frase do vídeo, no quadro inteiro | 1 | não | hit |
| `capitulo` | cartela de capítulo (vem de `capitulos`) | 1 | sim | swoosh2 no corte |
| `tag` | tag do canal nos primeiros segundos (vem de `tag`) | 1 | não | swoosh |

¹ Lado: com o gráfico na tela, a câmera fecha e leva o rosto para a direita.

## Props

### `palavra_chave`

| Prop | | |
|---|---|---|
| `label` | texto | linha pequena acima, em caixa alta, na cor de destaque |
| `titulo` | texto, **obrigatório** | o número ou termo; encolhe até caber numa linha |
| `sub` | texto | uma linha de apoio abaixo |
| `dinheiro` | `true`/`false` | troca o swoosh pelo som de dinheiro |

```yaml
- tipo: palavra_chave
  em: "catorze dólares"
  props: {label: Preço na loja, titulo: "US$ 14", sub: no Brasil sai por R$ 180, dinheiro: true}
```

### `lista`

| Prop | | |
|---|---|---|
| `titulo` | texto | o label da lista (entra no primeiro passo) |
| `itens` | 1 a 5 textos | cada um numa linha (~4 palavras); o item novo entra e os anteriores esmaecem |

```yaml
- tipo: lista
  em: "três sinais"
  passos_em: ["tarefa longa", "vários arquivos", "rodar os testes"]
  props: {titulo: Quando ir de agente, itens: [Tarefa longa, Vários arquivos, Rodar testes]}
```

### `barras`

| Prop | | |
|---|---|---|
| `label` | texto | o que está sendo comparado |
| `leitura` | texto | a conclusão do dado, em uma linha |
| `linhas` | 1 a 3 `{rotulo, valor, fracao}` | `fracao` de 0 a 1 é o comprimento da barra; `valor` é o texto |
| `fonte` | texto | de onde vem o número (obrigatório na prática: número sem fonte não entra) |

```yaml
- tipo: barras
  em: "sem agente eu levava"
  passos_em: ["com o agente"]
  props:
    label: Horas por semana em tarefas repetitivas
    leitura: um quarto do tempo
    linhas: [{rotulo: Sem agente, valor: "12 h", fracao: 1}, {rotulo: Com agente, valor: "3 h", fracao: 0.25}]
    fonte: medição do canal, 4 semanas
```

### `citacao`

| Prop | | |
|---|---|---|
| `texto` | texto | até 4 linhas; aspas na cor de destaque |
| `autor` | texto | quem disse |

### `versus`

| Prop | | |
|---|---|---|
| `a`, `b` | texto | o título de cada lado |
| `pontos_a`, `pontos_b` | listas de texto | os pontos de cada lado |
| `marcadores` | `true`/`false` | marca os lados como positivo e negativo (só em prós x contras) |

### `codigo`

| Prop | | |
|---|---|---|
| `arquivo` | texto | nome do arquivo no topo do painel |
| `linhas` | 1 a 6 textos | o código, em JetBrains Mono; linha larga demais é recusada |

### `eras`

| Prop | | |
|---|---|---|
| `eras` | 2 a 5 `{rotulo, titulo}` | `rotulo` é o marco (ano, versão); `titulo` o que mudou |

### `tela_cheia`

| Prop | | |
|---|---|---|
| `label` | texto | linha pequena acima |
| `linhas` | 1 ou 2 textos | a frase, grande, no fundo Azul Noite |
| `destaque` | índice | qual linha vai na cor de destaque (−1 = nenhuma) |

Entra e sai seco (corte), com o hit. A música abaixa enquanto ele está na tela.
No máximo um ou dois por vídeo: é a frase que a pessoa vai lembrar.

## Capítulos, tag, ênfase, telas e revelação

Não ficam em `graficos`, têm chave própria no `spec.yaml`:

```yaml
tag: {em_s: 1.0, dura_s: 5}   # {} = padrão (o arroba de marca.tag_do_video); false = sem tag
capitulos:
  - titulo: Agentes na prática          # título curto; quebra em até 2 linhas
    em: "vamos para a prática"           # a cartela entra aqui; cartela: false = só o capítulo do YouTube
enfases:
  - em: "nunca"                          # punch-in seco de 3–4 s
telas:
  - em: "abre o terminal"                # a gravação de tela ocupa o quadro
    ate: "voltando aqui"
    webcam: inferior_direito             # ou inferior_esquerdo, superior_*, nenhuma
revelacao: {em: "e o resultado foi"}     # riser com o pico na palavra; no máximo 1
musica: [bruto/musica/intro.mp3, bruto/musica/cap1.mp3]   # uma por capítulo, a 1ª é da introdução
```

A ênfase é ignorada (com aviso) se cair num gráfico lateral, numa tela cheia
ou numa janela de tela gravada.

## Cenas externas do avatar vertical

Não são mais um componente Skia. São mídias prontas só no perfil
[reels-avatar](../formatos/reels-avatar.md).
O render externo nunca vira backend geral e o Nolan mantém a composição.
