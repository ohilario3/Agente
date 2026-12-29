# Vídeo 100% IA: HeyGen Avatar 6 + ElevenLabs V4

O roteiro vira voz no ElevenLabs, a voz vira vídeo no HeyGen, e o Nolan edita
como um vídeo de câmera: gráficos ancorados na fala, câmera virtual,
efeitos, música, legenda e QA. A diferença é que não há take repetido para
tirar, a voz já vem limpa e a imagem não recebe a cor do canal.

## Gerar

1. **Roteiro** com o brief (`brief.md`). Escreva como se fala: frases curtas,
   números por extenso como devem ser ditos, pausas com pontuação.
2. **Voz no ElevenLabs V4.** Gere o áudio do roteiro inteiro (ou por capítulo)
   com a voz do canal. Exporte WAV ou MP3 em 44,1/48 kHz. Use só uma voz que
   você tem direito de usar (a sua clonada ou uma da biblioteca com licença).
3. **Avatar no HeyGen Avatar 6.** Suba o áudio do ElevenLabs (não use a voz
   do HeyGen, para a voz ser a mesma em todos os vídeos). Configure:
   - 16:9, **4K** se o plano permitir (senão 1080p);
   - avatar no **terço direito** do quadro, com a parede da esquerda livre e
     escura: é onde entram os gráficos;
   - fundo sem texto, sem logo, sem legenda queimada e sem música do HeyGen;
   - 60 fps se disponível (senão 30; o Nolan mantém o fps da fonte).
4. **Transcrição:** o Nolan manda o áudio para o Scribe do ElevenLabs (a regra
   do canal) e recebe o tempo de cada palavra. Se já tiver o JSON do Scribe,
   importe com `--de-arquivo`.

## Editar

```bash
uv run nolan novo meu-avatar --camera "heygen.mp4" --formato avatar
uv run nolan transcrever meu-avatar
uv run nolan decupar meu-avatar
```

O formato `avatar` muda três coisas sozinho:

| | Câmera (longo) | Avatar |
|---|---|---|
| Decupagem | `takes`: tira recomeços e hesitações | `respiros`: só ajusta as pausas |
| Voz | passa-alta + compressor | sem cadeia (a voz do ElevenLabs já vem tratada) |
| Cor | preset do canal (`rec709`) | `nenhuma` |
| Câmera base | alterna aberto e médio a cada corte | fica aberta (não há corte de take) |

O resto é igual ao [vídeo longo](longo-camera.md): spec, prévias, render, QA.
Ênfase e câmera lateral funcionam do mesmo jeito; com avatar em 4K a câmera
lateral tem todo o alcance.

## Cuidados

- O avatar pisca e gesticula sozinho: confira no QA se a mão dele não passa
  atrás do texto.
- Erro de pronúncia do ElevenLabs não se corrige na edição: gere a frase de
  novo e substitua o trecho do áudio antes do HeyGen.
- Nome próprio que a transcrição erra vai em `marca/correcoes.yaml` (vale para
  todos os vídeos) ou em `correcoes` do `episodio.yaml` (só este).
