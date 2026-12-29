# QA: o que a máquina confere e o que você confere

`uv run nolan qa <slug>` grava `saida/qa.md` e um quadro de cada gráfico em
`saida/quadros/`. Erro (✗) segura a publicação; aviso (!) pede um olhar.

## O que o `nolan qa` confere

| Item | Regra |
|---|---|
| Quadros | o vídeo tem exatamente os quadros do `corte.json` |
| Resolução, fps, codec | 1440p ou 2160p H.265 no longo; 1080x1920 H.264 no reels; fps da filmagem |
| Duração do reels | até 90 s |
| Loudness | −14 LUFS ± 1 |
| True peak | até −1,5 dBTP |
| Decupagem | a auditoria disse "Nenhuma palavra cortada" |
| Legenda | nenhum bloco do SRT acima de 54 caracteres |
| Capítulos | 3 ou mais, cada um com 10 s ou mais (senão o YouTube ignora) |
| Contraste | texto de cada gráfico contra o pixel real atrás dele: 4,5:1 ou mais |

## O que você confere (assistindo)

Assista ao vídeo inteiro uma vez, com fone, antes de publicar.

**Primeiros 30 s**
- [ ] O gancho funciona sem contexto. A tag do canal aparece e sai.

**Fala e cortes**
- [ ] Nenhum corte engole sílaba ou respiração no meio da palavra. Ouça com
      atenção os cortes que o `decupagem.md` marcou como "borda com energia".
- [ ] Nenhum take ruim ficou (o Nolan fica com o último; se o bom era outro,
      use `decupagem.manter`/`tirar`).
- [ ] Nada de conteúdo que você queria cortar ficou.

**Gráficos**
- [ ] Todo texto está certo: ortografia, acento, nomes (Claude, Anthropic,
      MCP…), números e unidades.
- [ ] Todo número na tela tem fonte (no próprio gráfico ou na fala).
- [ ] Cada gráfico entra quando a fala chega nele e sai quando ela acaba.
- [ ] Nenhum texto sobre o rosto. Olhe os quadros de `saida/quadros/`.

**Câmera**
- [ ] As ênfases caem na palavra certa e não estão seguidas demais.
- [ ] Nas telas gravadas, a tela está sincronizada com a fala e a webcam não
      cobre nada importante. Se precisar, troque o canto (`webcam`).

**Cor**
- [ ] Rosto vivo ao lado do bruto: lábio rosado, não bege; pele nem cinza nem laranja.

**Som**
- [ ] Efeitos não competem com a voz. Música não abafa a fala e respira nas
      viradas de capítulo.
- [ ] Nada estoura, nada some.

**Estrutura**
- [ ] Títulos de capítulo curtos e iguais nas cartelas e na lista do YouTube.
- [ ] Publi (se houver) entre 15% e 30% do vídeo, com capítulo próprio, sem
      adiantar informação, e não é a última coisa do vídeo.
- [ ] O final não termina seco: há uma última frase e respiro.

**Reels**
- [ ] A primeira frase prende sem o contexto do vídeo longo.
- [ ] Nenhum quadro congelado, principalmente nos 3 primeiros segundos ([cortes-do-longo](../formatos/cortes-do-longo.md)).
- [ ] A legenda queimada acompanha a fala e não fica atrás da interface do
      Instagram (confira na prévia do app antes de publicar).

**Avatar vertical (piloto)**
- [ ] Avatar em cena no gancho e no final; o rosto nunca está sozinho no quadro.
- [ ] Em movimento, rosto inteiro, boca/olhos/queixo livres e sem colisão com a interface.
- [ ] Zona morta do Instagram livre (o QA mede os painéis; `sangra: true` só em filmagem cheia sem texto ou em cena 3D autorizada, com o texto fiscalizado à parte).
- [ ] Sincronismo, cortes e movimento vistos; frame estático não aprova.
- [ ] Contraste de 4,5:1 no texto achatado e só um destaque por quadro.
- [ ] 3D/rotação só no objeto ilustrativo que realmente ajuda (vale para todo formato; exceção na 0034).
- [ ] Troca de cena com whoosh suave no corte (do 2º quadro em diante), sem
      competir com a voz; ouvir no mix, não só medir.
- [ ] Som de ação (`sons`) só em ação visível, no quadro em que ela acontece.

**Perfil**
- [ ] Todo arroba na tela é o de `marca.tag_do_video`, com a foto de `marca.foto_de_perfil`. O `nolan qa`
      lê a legenda e o spec, mas não lê texto dentro de cena pronta (HyperFrames): olhe o cartão de
      "seguir" e a conversa do direct.

**Publicação**
- [ ] `saida/<slug>.srt` sobe como legenda em português.
- [ ] `saida/capitulos.txt` vai na descrição.
