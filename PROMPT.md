# Prompt para colar no Claude Code

Antes: crie uma pasta para edição de vídeo, coloque nela o que tiver da sua marca (logos, cores,
fontes, alguns posts, uma foto de perfil), abra o Claude Code nessa pasta e cole tudo abaixo,
trocando os colchetes. O que não souber, deixe como está.

```text
Quero que você monte aqui o meu editor de vídeo com IA.

O que eu edito: [exemplo: Reels de 30 segundos da minha empresa]
Onde eu publico: [Instagram, YouTube, os dois]
Meu arroba: [@...]
Onde eu edito hoje: [CapCut, Premiere, "ainda não edito"]

1. Clone https://github.com/ohilario3/Agente.git para uma subpasta "Agente" daqui. Leia o
   CLAUDE.md dela e a skill em .claude/skills/edicao-com-gosto/SKILL.md, e trabalhe dentro dela.
   A skill já traz o estudo das aulas de edição: não baixe nem estude vídeos de aula.
2. Confira o que a máquina tem (git, uv, ffmpeg). Diga o que vai instalar e espere meu ok.
   Depois rode: uv sync, uv run nolan instalar, uv run nolan doutor.
   Em seguida rode: uv run python scripts/baixar_sons_pixabay.py (troca os efeitos principais
   pelos do Pixabay). Se falhar, siga com os que já vêm e me avise.
   Quando precisar de outro efeito sonoro, use o Cofre SFX antes de procurar em outro lugar:
   https://netdata.hilario.work/ (sons de uso livre; leia o SKILL.md de lá). Baixe só o que usar.
3. Para transcrever, o ideal é uma chave da ElevenLabs no arquivo .env (me ensine a criar; não
   peça a chave no chat). Sem chave, use a transcrição local e me avise.
4. O kit vem com a identidade de outra pessoa como exemplo. Troque pela minha: olhe os arquivos
   desta pasta (logos, cores, posts, foto), mova cópias para Agente/material-da-marca/, e adapte
   marca/tokens.json (nome, arroba, foto, cores, fontes) e marca/brand-book.md. Apague o nome, o
   arroba e a foto do exemplo. Se faltar algo essencial, pergunte tudo numa mensagem só.
   Antes de gravar, me mostre a paleta e a fonte numa imagem e espere meu ok.
5. Ajuste a skill ao que eu edito (só o que muda).
6. Me mostre uma prévia: um gráfico de cada tipo que eu for usar, com a minha marca. Se eu já
   tiver um vídeo na pasta, use um trecho de até 30 segundos dele.
7. Pare e me diga em poucas linhas como te pedir o próximo vídeo.

Responda em português do Brasil, sem termo técnico sem explicação. Seja econômico: não releia o
que já leu, não abra o repositório inteiro e não use vários agentes.
```
