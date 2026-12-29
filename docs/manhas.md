# Manhas de edição de vídeo para agentes

Números são pontos de partida já usados na prática; "proposto" quer dizer ainda pouco testado. Ajuste à sua marca.

## Gancho

- O quadro 0 já conta a história: rosto nítido e texto grande legível com 270 px de largura, sem preto nem fade (a animação do texto começa antes do zero). É o que se vê antes de decidir ficar.
- Voz na primeira sílaba, três estados visuais até 3 s, cada um preso a uma palavra, e tudo compreensível sem som.
- Nunca congele a filmagem para esperar uma palavra: a câmera segue e a fala alcança. Um quadro parado de 0,23 s já reprovou um corte.
- Sem silêncio com rosto parado na tela: o clipe de apoio se ajusta à fala (acelere ou corte), nunca o contrário. Não gere avatar para trecho sem fala. Uma versão com cerca de 4 s mudos no gancho foi reprovada.
- A primeira frase prende sem o contexto do vídeo original. Trecho recortado de um longo precisa de começo, meio e fim, sem final vago.
- Mostre o assunto em movimento já no gancho; se há um clipe forte, ele pode tocar em cima com o rosto embaixo desde o quadro 0.
- O gancho pode exagerar a conclusão, nunca inventar recurso, número ou resultado. Até 8 s e sem repetir a mesma ideia.
- Peça "me segue" (se houver) logo depois do gancho, antes da explicação.
- Em loop: o último quadro e a última frase emendam no quadro 0, sem salto de imagem nem estalo. Confira ouvindo a volta.

## Corte e ritmo

- Nenhuma palavra cortada: toda palavra mantida fica dentro de um segmento e toda tirada fica fora. Audite por código, não de cabeça.
- Sozinho, o agente só tira três coisas: frase recomeçada (fica o último take), recomeço interno e frase só de hesitação. Corte de conteúdo é decisão da pessoa.
- Recomeço interno só sai com pausa e silêncio de verdade nas duas pontas; sem isso o corte estala.
- Ponha a borda no ponto de menor energia. Partida: silêncio -45 dB por 0,12 s; folga 0,12 s antes e 0,20 s depois; pausa entre frases até 0,6 s; segmento mínimo 0,2 s.
- Se há voz dentro de uma pausa que a transcrição não pegou, não corte. A transcrição costuma errar o fim das palavras.
- Estalo de boca isolado no silêncio, junto a uma emenda, soa como engasgo: limpe.
- Nunca J/L cut na voz (a boca dessincroniza); J/L só em música e efeitos.
- Em vertical com avatar ou cenas: corte seco a cada 3–7 s; passa disso só se o desenho continuar evoluindo com a fala.
- Corte entre duas cenas de rosto do mesmo take parece pulo: feche o recorte de uma delas em cerca de 12%.
- Ensaie a gravação assim: errou, pause meio segundo e repita a frase inteira. O corte fica limpo.
- Longo explicativo: decupe antes de ilustrar, feche cada bloco numa frase completa (não no minuto redondo) e preserve a apresentação do conceito e a ponte até o exemplo.
- Revisão só visual não mexe em fala nem montagem aprovadas: congele o trecho aprovado e prove que áudio e quadros ficaram idênticos.

## Câmera e enquadramento

- Alterne aberto (1,00) e médio (1,15) a cada corte seco, para não parecer pulo; recomece por capítulo; clipe com mais de 6 s ganha push-in leve (4%).
- Ênfase = punch-in seco (~1,4) na palavra que carrega a frase, por 3–4 s; cerca de uma a cada 30–40 s, nunca duas seguidas. Ignore se cair sobre gráfico, tela cheia ou gravação de tela.
- Não amplie além do que a fonte aguenta: recorte mínimo de 864 linhas (1080p limita o zoom a 1,25; 4K libera ~1,6). No 9:16 a partir de 16:9, 1080p vira ampliação: grave em 4K.
- Com gráfico lateral, feche e leve o rosto para 65–70% da largura, abrindo a parede para o texto.
- Meça o rosto para recortar, suavize a trajetória (~2 detecções/s, média de 2 s) e siga o alto do cabelo, não só a caixa do rosto (ela começa na testa).
- Rosto cheio vertical: zoom até 1,12, teto 1,25. Se há gesto que explica a fala, abra o quadro ou troque de layout para a mão caber.
- Gravação: rosto perto do centro, parede lisa e escura do lado do texto, sem janela ou objeto claro ali; mão na coluna de texto derruba o contraste.
- Tela gravada e câmera em arquivos separados; acerte o atraso entre eles antes de editar.

## Texto, legenda e gráficos

- O gráfico existe para entender ou lembrar, nunca para enfeitar. Se não serve à promessa do vídeo, não entra.
- Ancore cada gráfico numa frase literal da fala já editada, não num segundo: mudou o corte, ele acompanha. Todo gatilho de animação é uma palavra.
- Arte entra na palavra (tolerância de 2–3 quadros); movimento grande sai um pouco antes e pousa nela.
- Na tela vai palavra-chave, não a frase (título com até ~4 palavras). Texto enfatiza, não narra de novo.
- Densidade no longo: um gráfico a cada 20–40 s, 3 a 7 capítulos. Reels simples: um ou dois gráficos.
- Um só tipo de entrada (fade com subida curta, ~0,4 s, easeOutCubic) e saída ~0,3 s. Sem bounce, elástico, glitch, flicker ou tremor.
- Um gráfico por vez; o anterior sai antes do próximo (~6 quadros a 60 fps). O gráfico sai no fim da frase, nunca no meio.
- Lista cumulativa: o novo entra, os anteriores esmaecem. Parada há mais de 20 s: divida.
- Se a ideia continua, transforme ou compacte o mesmo grupo em vez de apagar e reapresentar. Uma ideia visual atravessa o vídeo, em vez de gráficos soltos.
- Um destaque de cor por quadro. Tenha uma cor reserva para quando o fundo come a principal.
- Contraste mínimo 4,5:1 medido no pixel real do quadro final (percentil 95 do fundo), não na paleta. Gesto ou luz atrás do texto já derrubou para 3,3:1.
- Falhou o contraste: mude o início ou o fim do gráfico para fugir do que passa atrás, ou a cor. Aceitar assim mesmo só a pessoa decide.
- Texto nunca sobre rosto, olhos, boca ou gesto que explica a fala. Meça isso, inclusive quando a pessoa abaixa a cabeça.
- Se o texto não cabe nem no tamanho mínimo, encurte; não esprema.
- Número na tela tem fonte; número falado aparece em algarismos, com unidade, no padrão do idioma.
- Legenda vertical: queimada, até 3 palavras por bloco, palavra dita em destaque. Com 205/255 de alfa na caixa o destaque deu 3,5:1; deixe a caixa quase opaca.
- Quebre a legenda por sentido: feche na pontuação e na pausa, não termine em artigo, preposição ou conjunção, não atravesse a troca de cena. Emende vãos de até 0,25 s para não piscar.
- Onde a arte já escreve a palavra dita, a legenda sai. Legenda e gráfico nunca na mesma faixa (mediu 1,0:1).
- Caixa alta condensada cola as palavras: aumente o espaço entre elas (+0,12).
- Legenda em SRT: blocos de até 54 caracteres e 5 s, quebra acima de 32, mínimo 0,8 s.
- Capítulos do YouTube: saem do export final, começam em 0:00, 3 ou mais, cada um com 10 s ou mais.

## Som

- Mix final: -14 LUFS integrado, true peak até -1,5 dBTP. O AAC devolve um pouco de pico: mire o teto 0,5 dB abaixo.
- Voz humana: passa-alta 80 Hz e compressor leve. Voz de IA já vem tratada: sem cadeia.
- Leve a voz sempre ao mesmo nível antes de um compressor de limiar fixo.
- Música cerca de 20 dB abaixo da voz, com ducking; sem vocal; respira na virada de capítulo.
- Efeito apoia, não compete: entrada de gráfico bem baixa e um pouco antes (~6 quadros a 60 fps); no máximo um riser por vídeo.
- Alinhe o ponto de sincronia do arquivo (ataque ou pico) ao quadro da ação, não o começo do arquivo.
- Troca de cena: um whoosh suave com o pico no corte; nada no quadro 0. Som extra só em ação visível (clique, digitação, envio), até 4 por cena, nunca por legenda ou elemento que entra.
- Não repita efeito "surgir" ou "brilho" em série.
- O que sobrar de um som no fim do vídeo estala no loop: aplique fade curto (~10 ms).
- Compare boca e voz trecho a trecho no arquivo final (desvios de até ~16 ms passaram).
- Ouça com fone. Medir e transcrever não substitui ouvido; diga o que ninguém escutou ainda.

## Cor

- Pele primeiro: frio só nas sombras, pele nunca lavada. Não dessature nem esfrie a imagem inteira.
- Lábio não é pele: deixe a boca fora do ajuste da pele. Lábio com pelo menos 90% do croma do bruto e até 5 graus de desvio de matiz; sem isso fica bege, "de defunto".
- Medir só a pele não basta: meça o lábio e olhe bruto e corrigido lado a lado.
- Corrija só a filmagem; arte, legenda, tela gravada e avatar entram depois, sem grade.
- Ajuste de luz quadro a quadro precisa ser suavizado por trecho contínuo de filmagem; salto na emenda vira piscada no rosto (5 quadros já foram percebidos). Teste isso automaticamente.
- Receita de cor é medida por gravação (luz do dia, sala, câmera): não copie de outra.
- Mudou a cor da filmagem, refaça o casamento de imagem gerada que divide a tela com ela.
- Aplique LUT em 16 bits antes de descer para 8. Partida leve para Rec.709: nitidez leve, saturação +12%, contraste +2%, etiqueta BT.709.
- Ao mudar só a cor, prove que arte e áudio não mudaram.

## Vertical/Instagram

- Área livre no 1080x1920: x 90–990, y 250–1680; de y 1200 para baixo, x só até 900. Fora disso o app cobre ou corta (medido num iPhone; refaça com prints se o app mudar).
- Vale para texto, legenda, gráfico, ícone e janela de câmera; só fundo e filmagem sangram. Confira os pixels renderizados, inclusive no meio das animações, não só a âncora declarada.
- Corrigir só a margem lateral não basta: topo e base também cobrem.
- Tela dividida: painel 1080x960 em cima, rosto embaixo, legenda centrada na divisa (y 960); conteúdo do painel entre y 250 e 898; desça o rosto para a legenda não tapar o cabelo.
- Rosto cheio: legenda perto de y 1480; se o enquadramento põe o rosto baixo, mova a legenda e reserve a faixa na arte.
- Painel sem rosto: no máximo 4,5 s seguidos.
- Entrega: 1080x1920 H.264 High, ~20 Mbps, até 90 s (ajustável).

## Avatar/IA

- Avatar nunca sozinho em tela cheia: divida a tela ou cerque de elementos (reduz a cara de IA). Rosto em 40–60% do tempo; abre e fecha com ele em cena.
- Proporção do take: 16:9 para meia tela (em 9:16 o queixo é cortado); 9:16 para rosto cheio (recortar vertical de 16:9 1080p amplia 1,8x). O vídeo sai no fps do avatar (ex.: 25).
- A narração inteira é o relógio mestre, gerada de uma vez; os vídeos do avatar entram mudos.
- Gere só os trechos com rosto, um vídeo por bloco (mínimo ~3 s), cortando no silêncio, com ~0,3 s de folga: o crédito é por segundo, arredondado por vídeo, e refaz-se só o bloco ruim.
- O vídeo gerado pode voltar ~0,12 s mais curto que o áudio: alinhe pelo início do corte do áudio. Para a boca não abrir no meio do corte, antecipe-o no silêncio antes da frase (até 0,3 s), sem invadir a palavra anterior.
- Take mais curto que a cena é erro: não congele nem repita.
- Aprove roteiro, depois voz, depois avatar: cada geração paga de novo.
- Informe sempre o motor do avatar na chamada; o padrão da plataforma pode ser um mais caro.
- Envie o áudio pronto da sua voz para o avatar. Use só voz e rosto que você tem direito de usar.
- Fundo do take sem texto, logo, legenda ou música da plataforma.
- Pronúncia errada se corrige na geração, não na edição: escreva a fonética no texto da narração (a legenda mantém a grafia normal). Ouça cada ocorrência de sigla: a transcrição escreve igual mesmo quando a voz soletrou.
- Números por extenso no texto da narração, como devem ser ditos. Frases curtas demais soam truncadas: ouça antes de aprovar.
- Compare um trecho curto (pausas, sotaque, siglas, estrangeirismos, ritmo) antes de gerar o roteiro todo. Voz lenta demais se ajusta no ritmo (~3,4–3,6 palavras/s para fala rápida em pt-BR).
- Confira no movimento se a mão do avatar não passa atrás do texto e se o contorno recortado não fica serrilhado ou com sobra do fundo.
- Vídeo com clone ou cena realista gerada por IA: ligue o rótulo de IA da plataforma.

## Cenas 3D e ilustração

- Mostre a coisa real de que se fala, não um ícone genérico. Para site ou software real, prefira captura real.
- 3D e rotação só no objeto ilustrativo que a fala cita; nunca em texto, legenda, rosto, captura, fundo ou layout. Um objeto 3D por ideia. Cena 3D no quadro todo só quando ela é o assunto e com o ok da pessoa.
- Cena externa (HyperFrames, Blender etc.) entra como arquivo pronto (MP4, ou ProRes 4444 com alfa real), na resolução e fps da entrega; texto fiscalizável em camada separada.
- Fonte, paleta, contraste e movimento da cena importada são os da marca. Cena boa vira modelo com parâmetros.
- Mascote ou logo de terceiro: forma e cor oficiais, sem deformar; nada que pareça anúncio ou parceria. Não cubra o rosto do personagem.
- Animação como função pura do tempo, com uma única fonte de instantes e textos: dá para refazer qualquer plano.
- Antes do render longo: rascunho rápido, folha de quadros soltos e checagem de peça que some, pula ou atravessa a tela. Renderize em quadros que permitam retomar.
- Contorno ou casca em volta da peça pode sombrear a própria peça e apagar a luz principal: compare a luz na prévia.
- Luz principal que se reflete em superfície clara lava o conteúdo dela: dê uma luz própria.

## Verdade e publicação

- Não invente painel, conversa, depoimento, resultado ou tela. Desenho ilustrativo é declarado como desenho e não imita captura.
- Número só como relato de quem fala ou com fonte; "sei lá, uns dez por cento" vira "≈ 10%".
- Se a tela não bate com a fala (período, valor), avise antes de aprovar; não "corrija" a fala em silêncio. Confira preços, prazos e recursos no dia de publicar.
- Ferramenta citada na arte mas não na fala: avise na entrega.
- Print ou post de terceiro é relato: não conclua o que ele não mostra. Credite e use só o que tem autorização.
- Gravação de tela: tire nomes de terceiros, contatos, chaves, abas e dados de cliente; recorte, não redesenhe.
- Um arroba e uma foto de perfil vigentes; trave os antigos por código e confira também o texto dentro de cenas prontas.
- Não ponha nos guias do projeto nada de bastidor (relação comercial, avisos, links): o agente acaba enfiando no vídeo.
- Antes de publicar um repositório: confira licença de fontes (algumas proíbem redistribuir) e de sons (só CC0 pode ir junto com segurança), e não versione mídia pessoal, logos ou capturas de terceiros.
- Publicar, apagar, enviar mensagem ou gastar crédito: só com ok, informando o custo. Se o vídeo promete material, ele tem de existir e a automação estar ativa antes de postar.

## Como o agente trabalha

- Brief antes de editar: público, promessa, gancho, números com fonte.
- Ordem: transcrever, decupar e ler o que saiu, planejar gráficos pela fala, prévias em PNG, render, QA, olhar.
- Olhe os PNGs antes do render: custa segundos e evita render perdido.
- Rode o QA no arquivo entregue, não na composição pretendida: quadros, áudio, sincronia, decodificação, pretos, congelados, legenda, contraste.
- Para ver o vídeo gastando pouco: folha com um quadro a cada 3–4 (ou a cada 0,5 s), folha dos 3 primeiros segundos em tamanho de celular, e quadro a quadro só nas trocas. Refeito um trecho, olhe de novo só ele no arquivo novo.
- Quadro parado não aprova movimento: assista (ou peça que assistam) a 1x.
- QA sem erro não é aprovação. Ele não vê o que não mede (a boca lavada passou). Cada reclamação da pessoa vira uma checagem automática.
- Relate o que mediu, o que viu e o que não verificou, com os segundos exatos das emendas para a pessoa ouvir.
- Se algo não dá para saber (rede, período de um print), diga; não preencha.
- Não invente linguagem visual: componha com um kit pequeno e valores num arquivo único; nenhum literal no código.
- Não altere os originais; saídas em pasta própria; congele a versão aprovada antes de revisar.
- Reaproveite transcrição, takes gerados e peças: não pague duas vezes. Geração incerta não se reenvia sem conferir se já cobrou.
- Pergunta não é ordem: "vamos melhorar X?" pede resposta curta e espera (pode vir referência). Com ordem clara, vá até o fim.
- Pergunte antes: qual look/avatar (sugestão no roteiro ou uso anterior não vale como escolha), custo de geração, cortes de conteúdo, palavrão, aprovação de contraste. Copy aprovada não é reescrita pela edição.
- Preset aprovado para um vídeo não vira padrão sem a pessoa dizer.

## Armadilhas técnicas

- Confira a contagem de quadros de cada etapa contra a lista de corte e falhe se não bater.
- Assine imagem e mix (corte, spec, marca) e recuse juntar peças de versões diferentes.
- Sobrepor camadas ProRes pelo ffmpeg pode custar 3x o render: desenhe gráficos e legenda dentro do render da imagem.
- No Windows, caminho com dois-pontos e espaço quebra filtros do ffmpeg: passe arquivo como `-i`, ou rode o ffmpeg de dentro da pasta (LUTs).
- O ffmpeg lista codificadores sem a placa: teste cada um com um quadro em tamanho real (há encoder que recusa 256x256) e tenha reserva em CPU. Main10 pede p010le.
- Ao recortar sem recodificar com `-copyts`, o `-t` vai na entrada; o corte começa num quadro-chave, então prove que o quadro N da cópia é o N do original.
- Estender último quadro (`tpad=clone`) é quadro congelado: use só em clipe de apoio, nunca no rosto, e de propósito.
- Windows não substitui arquivo em uso: proteja caches escritos por processos paralelos.
- OpenCV não abre caminho com acento; o console do Windows pode vir em cp1252: force UTF-8.
- Scripts em Python (não shell) e sem caminho absoluto, para rodar em Mac e Windows.
- Uma GPU, um render pesado por vez: dois juntos podem triplicar o tempo. Veja a carga antes.
- Transcrição literal (mantendo hesitações e recomeços), com tempo por palavra, é o que a decupagem precisa; passe nomes próprios como termos-chave e tenha um arquivo de grafias corrigidas.
- Modelo local de reserva costuma limpar hesitações: avise quando foi usado. Chave recusada deve parar a etapa, não cair no reserva em silêncio.
- Não alinhe duas vezes uma transcrição já alinhada. Áudio de microfone separado: alinhe à câmera por correlação e confira o resíduo.
- Áudio limpo por ferramenta externa precisa ter exatamente o tempo da fonte.
- Renderizador externo pode diferir entre sistemas: fixe a versão (inclusive do Blender) e confira nos dois.
- Chaves só em variável de ambiente local; nunca no código, git, log ou mensagem.
