# Vídeo longo de câmera

O formato principal do canal: você falando para a câmera, com gravação de tela
nos trechos práticos. Saída: H.265 para o YouTube, SRT, capítulos.

## Gravação

- **OBS com dois arquivos:** CAMERA e TELA gravados ao mesmo tempo, em arquivos
  separados. O Nolan decide quando a tela ocupa o
  quadro e põe a câmera em miniatura (`telas` no spec). Se a tela começar
  adiantada em relação à câmera, acerte `fontes.tela_atraso_s`.
- **Resolução:** 4K se a câmera permitir. A câmera virtual nunca recorta menos
  de 864 linhas, então com 1080p o zoom para em 1,25 (o lado pede 1,35) e a
  entrega sai em 1440p. Com 4K o zoom vai até 1,6 e a entrega sai em 2160p.
- **60 fps** (ou 59,94). O Nolan mantém o fps da filmagem.
- **Enquadramento:** rosto perto do centro, com folga dos dois lados. A parede à
  esquerda é onde entra o texto: quanto mais escura e lisa, melhor o contraste.
  Evite luz forte, janela ou objeto claro no terço esquerdo. Gesto que entra na
  coluna de texto o QA pega (foi o que aconteceu no teste: a mão atrás da linha
  de apoio deu 3,3:1).
- **Áudio:** microfone de lapela ou dinâmico perto da boca. Se quiser limpar a
  voz, passe o áudio inteiro no Adobe Podcast Enhance (Speech 50%) e aponte
  `fontes.voz_limpa` para o resultado: precisa ter o mesmo tempo da fonte.
- **Erre à vontade:** repita a frase inteira quando errar. A decupagem fica com
  o último take e tira o recomeço. Pause meio segundo antes de repetir: o
  corte fica limpo.

## Edição

```bash
uv run nolan novo meu-video --camera "CAMERA.mp4" --tela "TELA.mp4"
uv run nolan transcrever meu-video
uv run nolan decupar meu-video
```

1. Leia `trabalho/decupagem.md`. Ele lista cada frase tirada (com o motivo) e
   cada recomeço interno. Discorda? Ponha o id em `decupagem.manter` no
   `episodio.yaml`. Quer cortar conteúdo (uma tangente, um trecho que não
   funcionou)? Use `decupagem.tirar` com um trecho literal ou um intervalo
   `{de, ate}`. Rode `decupar` de novo: a auditoria confere tudo outra vez.
2. Escreva o `spec.yaml` a partir de `trabalho/fala.txt`:
   - 3 a 7 capítulos; o primeiro começa depois da introdução.
   - Um gráfico a cada 20–40 s, sempre num momento que a fala pede (número,
     lista, comparação, termo novo). Componentes: [docs/componentes.md](../docs/componentes.md).
   - Uma ênfase a cada 30–40 s, na palavra que carrega a frase.
   - `telas` nos trechos práticos.
   - Música: uma faixa por capítulo (`musica`), a primeira para a introdução.
3. Confira antes de renderizar:

   ```bash
   uv run nolan graficos meu-video
   uv run nolan previas meu-video
   ```

   Olhe cada PNG de `trabalho/gfx/previas/`.
4. Renderize e confira:

   ```bash
   uv run nolan rosto meu-video
   uv run nolan legenda meu-video
   uv run nolan imagem meu-video
   uv run nolan audio meu-video
   uv run nolan montar meu-video
   uv run nolan qa meu-video
   ```

5. Olhe `saida/quadros/` e `saida/qa.md`, e assista ao vídeo inteiro uma vez
   ([docs/qa.md](../docs/qa.md)).

## Continuidade em blocos

- **Decupe antes de ilustrar.** Compare bruto, fala alinhada e montagem atual:
  inventarie cortes, gráficos, marcas e capturas; marque manter, corrigir,
  trocar ou retirar e por quê. Preserve apresentação do conceito e ponte até
  o exemplo. Feche o bloco numa frase completa, não no minuto redondo.
- **Marque a palavra, não só o relógio.** Anote a frase literal, sua ocorrência
  no áudio alinhado à câmera e o quadro na montagem. Não desloque duas vezes
  uma transcrição já alinhada. Âncoras do `spec.yaml` usam a fala editada.
- **Mostre sem reexplicar.** Letreiro curto identifica ou complementa. Uma
  palavra enfatizada ou um comando literal entre aspas pode repetir a fala;
  não faça uma segunda narração em texto. Mostre números em algarismos, com
  fonte e unidade quando couber. Separe fatos, exemplos e ilustrações.
- **Preserve o fio visual.** O rosto é a base; use degradê lateral suave,
  sem escurecê-lo, com zoom sutil. Se a ideia continua, compacte, mova ou
  transforme o mesmo grupo em vez de apagar e reapresentar. Preserve cores
  e papéis; se uma ficha toma o quadro, deixe um motivo lateral no retorno ao
  rosto. Revele cada etapa na fala e dê tempo de ler a composição completa.
- **Versione e prove.** Congele o trecho aprovado. Para cada frente, entregue
  as âncoras, arquivos e provas do início/meio/fim da animação. Confira o
  encaixe com a frente vizinha e a leitura no quadro exportado. Antes de
  mostrar a prévia, verifique resolução, FPS, contagem/decodificação, áudio
  e cortes; a inspeção de quadros não substitui assistir em movimento.


## Publicar

- `saida/<slug>.mp4` no YouTube.
- `saida/<slug>.srt` como legenda (português).
- `saida/capitulos.txt` na descrição (precisa de 3 ou mais itens e cada um com
  10 s ou mais, senão o YouTube ignora).
- Reels a partir do longo: [reels.md](reels.md).
