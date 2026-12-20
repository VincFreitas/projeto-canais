# Formato do roteiro (JSON)

Um arquivo por vídeo em `roteiros/`. O comando `.\dark.ps1 produzir roteiros\<arquivo>.json` gera:

- `saida/<slug>-<formato>.mp4`
- `saida/<slug>-thumb.jpg` (só no formato longo)
- `saida/<slug>-<formato>-metadados.md` (títulos, descrições, hashtags e capítulos)

```json
{
  "slug": "zona-do-silencio",
  "titulo": "A Zona do Silêncio",
  "idioma": "pt",
  "mercado": "pt-BR",
  "formato": "longo",
  "motor_voz": "auto",
  "voz": "pt-BR-AntonioNeural",
  "velocidade": "+6%",
  "tipo_visual": "foto",
  "musica": "auto",
  "volume_musica": 0.12,
  "legenda": true,
  "thumbnail": { "texto": "O deserto onde o rádio morre", "arquivo": "imagens/thumb.png" },
  "fontes": ["https://..."],
  "cenas": [
    {
      "capitulo": "O lugar",
      "texto": "Narração da cena. De 1 a 3 frases.",
      "visual": "mexico desert night",
      "arquivo": "imagens/cena01.png",
      "tipo_visual": "video",
      "pausa": 0.35
    }
  ],
  "metadados": {
    "youtube": { "titulo": "...", "descricao": "...", "tags": ["..."] },
    "youtube_shorts": { "titulo": "... #shorts" },
    "tiktok": { "legenda": "...", "hashtags": ["#..."] },
    "instagram": { "legenda": "...", "hashtags": ["#..."] },
    "kwai": { "legenda": "...", "hashtags": ["#..."] }
  }
}
```

| Campo | Obrigatório | O que faz |
|---|---|---|
| `idioma` / `mercado` | não | Língua da narração (`pt`, `en`, `es`...) e público (`pt-BR`, `en-US`, `es-MX`...; lista em `python -m darkops mercados`). A leva grava os dois a partir do perfil; o `mercado` define a língua informada ao YouTube |
| `formato` | sim | `longo` (1920x1080) ou `vertical` (1080x1920: Shorts, TikTok, Reels, Kwai) |
| `cenas[].texto` | sim | Narração. Cada cena vira um trecho com um visual; 8 a 15 s por cena mantém o ritmo |
| `loop` | não | `true` termina o vídeo em loop: o último 0,4 s funde no primeiro quadro e o som acaba num fade curto (`render.emendar_loop`), e a última frase deve se completar com a primeira. Sem o campo, vale o fim do vídeo do canal (`gancho_final: loop`). Só no vertical |
| `cenas[].audio` com `narracao_gravada` | não | A sua gravação lendo o roteiro, cortada por cena (`narracao-gravada <roteiro> <gravação>` ou o cartão "Narrar com a sua voz" do vídeo). O faster-whisper do PC acha cada palavra, os trechos de 3 ou mais palavras que não estão no roteiro saem do áudio, e `--remover` volta para a voz do canal |
| `pronuncia` / `cenas[].pronuncia` | não | Como a voz deve falar um trecho, sem mudar a legenda: `{"1839": "mil oitocentos e trinta e nove", "NASA": "Nasa", "km/h": "quilômetros por hora"}`. A do roteiro vale em todas as cenas, e a da cena ganha dela. Troca só o trecho inteiro, com as maiúsculas iguais. A legenda, a camada e a Prancha mostram o texto original no tempo da fala, e a auditoria conta o tamanho pelo que a voz fala e avisa a troca que não acha o trecho |
| `cenas[].visual` | não | Busca no Pexels, **em inglês** (ex.: `abandoned hospital corridor`) |
| `cenas[].arquivo` | não | Imagem ou vídeo próprio (caminho relativo ao roteiro). Tem prioridade sobre o Pexels |
| `cenas[].capitulo` | não | Nome do capítulo do YouTube. Precisa de 3 ou mais, e a 1ª cena deve ter um |
| `motor_voz` | não | `auto` (edge e, se falhar, Piper), `edge`, `piper`, `elevenlabs`, `azure`. Padrão: `MOTOR_VOZ` do `.env` |
| `voz` | não | edge/azure: `pt-BR-AntonioNeural`, `pt-BR-FranciscaNeural`... (`.\dark.ps1 vozes pt-BR`); piper: `pt_BR-faber-medium`; elevenlabs: voice_id |
| `velocidade` | não | `+0%` a `+15%` é o comum em canais dark |
| `tipo_visual` | não | `foto` (padrão, com zoom lento), `video` (clipes do Pexels) ou `misto` (alterna clipe e foto) |
| `proporcao_video` | não | Com `misto`: % de cenas com clipe (0 a 100, padrão 50) |
| `musica` | não | `null` = sem música; `ambiente` = trilha de suspense sintetizada; `animada` = trilha alegre sintetizada (tom e andamento variam pelo vídeo); `tema:<pasta>` = sorteia uma faixa de `assets/musica/<pasta>` listada em `assets/musica/licencas.csv` (senão usa `animada`) e põe o crédito CC BY na descrição e na legenda; `auto` = sorteia de `assets/musica/`; ou um caminho |
| `legenda` | não | `true` (padrão). O vertical usa legenda grande palavra a palavra |
| `legenda_fonte` | não | `Arial Black` (padrão), `Impact`, `Segoe UI Black`, `Bahnschrift`, `Verdana`, `Comic Sans MS` |
| `legenda_tamanho` | não | `pequena`, `media` (padrão) ou `grande` |
| `legenda_cor` | não | Cor da palavra falada, `#RRGGBB` (padrão `#FFE500`) |
| `cenas[].movimento` | não | Movimento da foto: `aproxima`, `afasta`, `panoramica_direita`, `panoramica_esquerda` (sem o campo, alterna sozinho) |
| `cenas[].audio` | não | Trecho de narração gravada (caminho relativo ao roteiro). Com ele, a cena usa esse áudio em vez da voz sintética; vem de **Narração pronta** no Estúdio |
| `cenas[].palavras` | não | Com `audio`: lista `{texto, inicio, fim}` (segundos desde o começo da cena) para a legenda sincronizada |
| `cenas[].visual_idioma` | não | Língua da busca de imagem (`en` padrão; `pt` nas buscas montadas de roteiro ou narração prontos) |
| `estilo` | não | Desenho feito no PC a partir de `ilustracao` e `personagem`: `pixel`, `desenho2d`, `pintura`, `foto_antiga`, `anime`, `3d`, `sombrio`, `realista`. `foto_antiga` e `realista` exigem marcar conteúdo sintético |
| `duracao_alvo_s` | não | Duração escolhida para este vídeo no Novo vídeo; a conferência compara o vídeo pronto com ela |
| `plataformas` | não | Para onde este vídeo vai: `youtube`, `instagram`, `facebook`, `tiktok`, `kwai`. A publicação pula as que não estão na lista (sem a lista, vale o perfil). Vídeo `longo` não vai para o Instagram |
| `edicao` | não | `simples` (sem elementos na tela), `leve` (palavra-herói e até 2 cards) ou `pro` (tudo; padrão). Vem do perfil |
| `acervo_nasa` | não | `true` usa também o acervo de imagens da NASA (fotos, buscas em inglês) e põe o crédito nos metadados |
| `notas_roteiro` | não | Lista curta com o que o roteiro escolheu e por quê (gancho, ângulo, fontes); aparece na revisão antes de gerar |
| `serie` | não | Parte de uma série (`darkops/serie.py`): `{"id", "parte", "total", "tema"}`, gravado pela leva. A parte espera na fila enquanto uma parte anterior da mesma série não saiu |
| `serie_plano` | não | Só na parte 1 da série: uma frase curta por parte, na ordem; as partes seguintes recebem esse plano |
| `tema_cards` | não | Tema de edição dos cards de animação: `padrao` (vidro escuro), `arquivo_frio`, `jornal_antigo`, `moderno_limpo` ou `dossie` (painéis de dados sobre a imagem nítida, ver abaixo). Vem do perfil; `animacao.tema` muda só uma cena |
| `sintetico` | não | `true` quando há imagem realista feita por IA (os metadados avisam para marcar no YouTube e no Instagram) |
| `cenas[].variante` | não | Pula as N primeiras opções da busca (o botão **Outra opção** do editor de cenas soma 1) |
| `fontes` | não | Links usados na pesquisa. Não entram no vídeo; servem para checar os fatos |

Ordem de escolha do visual de cada cena: `arquivo` > o que já foi baixado em `obra/` > Pexels (precisa de `PEXELS_API_KEY`) > Pixabay (precisa de `PIXABAY_API_KEY`) > fundo escuro gerado.

Para trocar o visual de uma cena já produzida, use o **editor de cenas** na prévia do Estúdio (outra opção, nova busca, arquivo do PC ou movimento) e gere a prévia de novo. Só as cenas alteradas são refeitas.

Os campos de voz, visual, velocidade e legenda que o roteiro não traz vêm do **padrão do canal** (`perfis/<id>/perfil.json`, aba Perfil do Estúdio).

## Prancha de Campo (`motor_cena: prancha`)

O vídeo inteiro vira uma prancha técnica animada: fundo grafite, traço verde-água que se desenha, peças que se movem
na palavra em que são ditas. A animação fica em `cenas/<slug>.prancha.json` (fora do Git), escrita pela skill
`/desenhar-prancha`, que tem o formato completo e o catálogo de componentes. Resumo:

```json
{"titulo": "...", "subtitulo": "LUGAR · PR-01", "semente": "<slug>",
 "capitulos": [{"nome": "O problema", "de": 0, "ate": 4}],
 "pecas": {"peca-nova": "<svg viewBox=...>...</svg>"},
 "cenas": [{"intencao_visual": "o que se vê quando a frase termina", "halo": "agua|ambar|osso",
            "estado": [{"em": "palavra", "texto": "termo técnico"}], "ressalva": "segundo a tradição",
            "destaque": "palavra", "itens": [{"c": "Peca", "peca": "...", "x": 480, "base": 820, "altura": 640, "em": "palavra"}]}]}
```

- Uma entrada em `cenas` por cena do roteiro, na mesma ordem. `em` é a palavra da fala em que a coisa acontece.
- O palco tem 960 x 980 px; legenda, cabeçalho, barra de capítulos e ressalva são automáticos.
- Teste com `python -m darkops prancha-testar <roteiro.json>`: avisos, problemas de enquadramento e a folha de contato.
- No roteiro, cada cena pode trazer `intencao_visual`; não escreva `palco` 3D nem `ilustracao` por IA nesse modo.

## Bonecos (`motor_cena: bonecos`)

O vídeo inteiro vira um desenho animado: personagens 2D articulados (o elenco fixo do canal, de 4 a 6, cada um com a
sua voz) dentro de cenários 3D, com câmera de chicote entre os cenários. O roteiro é um diálogo: cada cena traz `quem`
(`narrador` na primeira e na última; no meio, o id de um personagem do elenco). Um roteiro avulso pode trazer o próprio
`"elenco"` (`{"personagens": [...]}`), que só vale quando o canal não tem elenco (o `roteiros/exemplo-bonecos.json`
faz assim).

```json
{"motor_cena": "bonecos",
 "cenas": [{"texto": "Se o espaço fica lá em cima, por que todo foguete faz uma curva?", "quem": "narrador"},
           {"texto": "Porque subir é a parte fácil.", "quem": "eng"},
           {"texto": "Fácil?", "quem": "est"}],
 "convidados": []}
```

A coreografia fica em `cenas/<slug>.bonecos.json` (fora do Git), escrita pela skill `/coreografar-bonecos`, que tem
o formato completo e o catálogo (cenários, câmeras, gestos, expressões, piadas, peças 3D e cartões). Sem ela, ou com
ela inválida, a produção usa a coreografia simples (um plano por quem fala). Um efeito especial opcional fica em
`cenas/<slug>.3d.js`. Teste com `python -m darkops bonecos-testar <roteiro.json> [--coreografia <arquivo>]`.

## Movimento e animações

- `"tipo_visual": "video"` no roteiro: cada cena busca um **clipe de vídeo real** (o Pixabay filtra mídia gerada por IA, desenho e 3D, e exige o assunto nas 3 primeiras tags). Sem clipe bom, usa foto com zoom lento.
- Todas as cenas entram com uma transição curta do preto; no vertical, a legenda "pula" ao aparecer, e o vídeo final ganha a barra de progresso amarela embaixo e o selo com o @ do canal no topo (troque com `"selo"` no roteiro).
- `cenas[].animacao`: a cena vira um infográfico animado (fundo próprio, legenda vai para baixo). Use **só números que estão na narração**.

| Tipo | Campos | Exemplo |
|---|---|---|
| `contador` | `ate`, `de` (0), `casas` (0), `prefixo`, `sufixo`, `rotulo` | `{"tipo": "contador", "ate": 243, "sufixo": " dias", "rotulo": "1 dia em Vênus"}` |
| `comparacao` | `itens` [{`rotulo`, `valor`}] (até 3), `unidade`, `titulo`, `casas` | `{"tipo": "comparacao", "itens": [{"rotulo": "Bebê", "valor": 300}, {"rotulo": "Adulto", "valor": 206}]}` |
| `linha_do_tempo` | `marcos` [{`valor` (ano; a.C. negativo), `texto`, `rotulo`}] (2 a 5) | `{"tipo": "linha_do_tempo", "marcos": [{"valor": -30, "texto": "30 a.C.", "rotulo": "Cleópatra"}, {"valor": 1969, "texto": "1969", "rotulo": "Lua"}]}` |
| `icones` | `simbolo` (`coracao`, `estrela`, `cubo`, `circulo`), `quantidade` (até 12), `cor` [r,g,b], `rotulo` | `{"tipo": "icones", "simbolo": "coracao", "quantidade": 3, "rotulo": "3 corações"}` |
| `barra` | `valor` (0 a 100), `sufixo` (`%`), `titulo`, `rotulo`, `cor` [r,g,b] | `{"tipo": "barra", "valor": 95, "titulo": "Energia da lâmpada", "rotulo": "vira calor"}` |

### Notícia com reconstituição animada (`noticia`)
Nos canais de notícias, o roteiro leva `"noticia": {"data": "AAAA-MM-DD", "assunto": "..."}` e um palco 3D que reconstitui o fato de forma esquemática. Toda cena mostra no topo "reconstituição animada · dd/mm/aaaa" (`producao._cabecalho`; troque o texto com `etiqueta_tela`). Regras completas na seção 3d da skill `/escrever-roteiro`.

### Edição dossiê (`tema_cards: dossie`)

Estilo de reconstituição com dados (combina com `estilo: realista`): a imagem da cena fica
nítida em tela cheia, os dados entram em painéis retos com rótulo em fonte de terminal, a 1ª cena ganha o título
fixo no topo e toda cena leva a etiqueta "reconstituição ilustrativa · IA" (ou "arquivo · caso real" sem IA).
Código: `darkops/dossie.py`. Além de `contador` (vira um painel grande), `barra` (medidor com `limite` riscado) e
dos tipos acima, o dossiê tem:

| Tipo | Campos | Exemplo |
|---|---|---|
| `painel` | `itens` (1 ou 2) [{`rotulo`, `ate` (conta) **ou** `texto` (digita), `de`, `casas`, `unidade`, `detalhe`}] | `{"tipo": "painel", "itens": [{"rotulo": "Profundidade", "ate": 3800, "unidade": "m"}, {"rotulo": "Ano", "texto": "1912"}], "em": ["metros", "doze"]}` |
| `citacao` | `origem`, `texto` (fala ou trecho de documento **real**, com fonte), `detalhe` | `{"tipo": "citacao", "origem": "Diário de bordo · 1872", "texto": "...", "detalhe": "trecho traduzido"}` |
| `checklist` | `titulo`, `subtitulo`, `itens` (até 5 textos curtos), `em` | `{"tipo": "checklist", "titulo": "O que se sabe", "itens": ["o navio estava inteiro", "o bote sumiu"]}` |

**Modo híbrido (rápido):** com `estilo: realista`, só até `max_imagens_ia` cenas (padrão 4) ganham imagem de IA:
as que têm `"imagem": true` e, se faltar, a primeira, a última e as do meio. Elas são desenhadas em paralelo com a
narração. As outras cenas usam uma **cena de código** (campo `codigo`, abaixo, pronta em segundos) ou reaproveitam a
última imagem desenhada com outro enquadramento. Marque `imagem: true` nas cenas de impacto (abertura, virada,
final) e ponha `codigo` em 3 a 6 cenas de dado, lugar ou método. Código: `darkops/cenas_codigo.py`.

| `codigo.tipo` | Campos | Uso |
|---|---|---|
| `mapa` | `centro` [lat, lon], `raio_km`, `titulo`, `pontos` [{`lat`, `lon`, `rotulo`}], `rota` [[lat, lon], ...] | onde aconteceu; coordenadas reais (Natural Earth, domínio público) |
| `diagrama` | `titulo`, `tracos` [[[x, y], ...]] (0 a 1 na área do desenho), `rotulos` [{`texto`, `x`, `y`}], `grade` | como funciona, que se desenha sozinho |
| `escala` | `titulo`, `unidade`, `itens` [{`rotulo`, `valor`}] (até 4) | comparar tamanhos (pessoa x objeto) |
| `ficha` | `titulo`, `campos` [["rótulo", "valor"], ...] (até 6) | resumo do caso; fatos com fonte, nunca imitação de documento oficial |

Imagem de IA mais rápida: o PC desenha em 576x1024 com 6 passos e amplia (umas 2x mais rápido).
`DARKOPS_IA_QUALIDADE=alta` no `.env` volta ao modo antigo (768x1344, 8 passos).

Roteiro no dossiê: `titulo_tela` (`"linha 1 | linha 2"`, até 2 linhas curtas, a 2ª sai na cor de destaque) é o
título fixo da 1ª cena; sem ele, entra o texto da thumbnail. Ponha um painel em quase toda cena que tiver número,
data, nome de lugar ou de pessoa; `citacao` só com frase real e fonte em `fontes` (nunca invente fala). Alterne os
tipos: vídeo com o mesmo painel em toda cena parece feito em série.

## Sincronia, destaques e efeitos

- `cenas[].animacao.em`: palavras faladas que disparam cada elemento, na ordem. Sem `em`, o código procura o número de cada barra, o ano de cada marco ou a última palavra do rótulo dos ícones.
- `cenas[].destaque`: de 1 a 3 palavras que aparecem gigantes, com um pulo, no segundo em que são faladas (só em cenas sem animação). `destaque_em`: a palavra falada, se for diferente do texto mostrado.
- Efeitos sonoros sintetizados: whoosh na troca de cena e na entrada do card, pop em cada elemento, ding quando o contador termina e thud na palavra-herói. `"efeitos": false` desliga.
- `"mascote": false` tira o mascote em pixel art do canto; `"selo"` troca o @ do topo.

## Layout "post" (estilo post de rede social)

- `"layout": "post"`: o vídeo final continua 1080x1920, mas fica num **fundo branco** com o avatar do canal num círculo, o nome, o @ e a `manchete` em texto, e as cenas passam numa **janela** de 1080x780 no meio (`config.JANELA_POST`), com a barra de progresso embaixo dela.
- `"manchete"`: frase completa de 8 a 14 palavras, que resume o vídeo (as linhas se equilibram sozinhas). Sem ela, usa o `titulo`.
- Nas cenas da janela, a legenda e a palavra-herói usam o estilo grande de Shorts e o card das animações ocupa a janela. O mascote do canto e o selo do topo não aparecem: o avatar faz esse papel.

## Formato explicativo (tela cheia, "você monta")
Roteiro em cadeia problema-solução (veja [ganchos.md](ganchos.md#formato-explicativo-você-monta)), com 75 a 110 s, 12 a 16 cenas de 5 a 8 s e `velocidade` `+15%` (cerca de 180 palavras/min).

| Campo | Onde | O que faz |
|---|---|---|
| `"layout": "cheio"` | roteiro | Tela cheia 1080x1920, sem a moldura do layout post. No pixel art, o desenho já sai em pé (768x1344) |
| `"legenda_modo": "grupo"` | roteiro | **Padrão do explicativo desde a v0.34.0.** De 2 a 3 palavras em caixa alta abaixo do centro: a palavra falada na `legenda_cor`, as já faladas em branco e as próximas em cinza (as do `termo` continuam na cor). `"palavra"` (o modo antigo) mostra uma palavra por vez |
| `selo` | cena | Carimbo que bate na tela por 1,6 s: `{"texto": "Vaza água", "tipo": "ruim", "em": "vaza"}`. `ruim` = caixa vermelha (o problema dos "Mas..."), `bom` = caixa verde (a solução no "Pronto"). De 1 a 3 palavras; não use `bom` em cena com `nova_peca` (o aviso NOVA PEÇA! já ocupa o meio da tela) |
| `termo` (`termo_em`) | cena | O nome técnico ("evaporador") aparece no topo, em caixa alta, no segundo em que é falado, e fica até o fim da cena |
| `rotulos` | cena | Etiquetas brancas presas ao objeto: `[{"texto": "gás refrigerante", "x": 0.5, "y": 0.6, "em": "refrigerante"}]`. `x` e `y` vão de 0 a 1 na tela, e `em` é a palavra falada que faz a etiqueta aparecer (sem `em`, vale o texto) |
| `expressao` | cena | Rosto do mascote narrador: `normal`, `feliz`, `surpresa`, `preocupada` ou `duvida` |
| `reacoes` | cena | O mascote já reage sozinho: susto com `!` na palavra-herói (`destaque`), aflição no `selo` `ruim`, estrelinhas no `selo` `bom` e `?` no fim de cada pergunta. Cada reação dura 1,3 s, com um pulinho. Para acrescentar outras: `[{"em": "palavra", "tipo": "surpresa"}]` (tipos de `expressao`) |
| `personagem` | roteiro | No explicativo, descreve o **cenário fixo** (a mesma cozinha, a mesma caixa) para o objeto ir mudando na mesma cena |

- Com `narrador`, o mascote do canto sai sozinho (`"mascote": true` traz de volta) e o mascote desce para o canto de baixo.
- Animação nova, `barra`: `{"tipo": "barra", "valor": 95, "titulo": "Energia da lâmpada", "rotulo": "vira calor"}`. A barra enche até `valor`% no segundo em que o número é falado.

### Palco: animação feita em código (recomendado para o explicativo)
Com `"palco": "cenas/<slug>.py"` no roteiro, nenhuma cena é desenhada por IA. O módulo `cenas/<slug>.py` programa o mundo em pixel art, e `darkops/palco.py` cuida da montagem, da câmera e da interface. Cada vídeo leva cerca de 5 min para renderizar, sem placa de vídeo.
- **Módulo**:
  - `SERIE` (texto da etiqueta amarela fixa no topo, ex.: "MEU CANAL · ZÍPER") e `MUNDO` (tamanho na grade, 216x384).
  - `PECAS`, com `titulo`, `caixa` (para a câmera), `ancora` (ponta da etiqueta) e `conta` (entra na barra "PEÇAS n/N").
  - `desenhar(ctx)`: usa `ctx.peca(nome)` (de 0 a 1 enquanto encaixa), `ctx.acao(nome)` (segundos desde a ação) e `ctx.T` (relógio do vídeo, para movimentos contínuos), com os ajudantes `ret`, `circulo`, `polilinha`, `sprite`, `fluxo`, `ondas_calor`, `vapor` e `brilhos`.
- **Campos da cena**:
  - `nova_peca` + `nova_em`: a peça encaixa na palavra, com aviso "NOVA PEÇA!" e um pop.
  - `acao` + `acao_em`: liga um comportamento do módulo.
  - `foco` (peça ou `tudo`) e `foco_em`: para onde a câmera viaja.
  - `rotulos` com `peca` ou `ponto`: a etiqueta fica presa à peça, com linha.
- No palco, o selo com o @ sai, e o nome do canal vai na barra de peças.
- **Palco 3D**: com `"palco": "cenas/<slug>.3d.js"`, a cena é um módulo JavaScript com Three.js e GSAP (`export SERIE, PECAS, criar(...)`). O Chromium sem janela (`darkops/palco_web.py`, via Playwright) desenha um quadro por vez em 1080x1920, com bordas suavizadas, sombras e luz de cinema, em cerca de 270 ms por quadro (de 12 a 15 min por vídeo). As cenas usam o kit comum `cenas/comum3d.js` (sala, materiais toon, canos que crescem, partículas, câmera e posição das etiquetas na tela) e só descrevem o próprio objeto. Para objetos que não devem fazer nem receber sombra, use `userData.semSombra = true`. O módulo cuida da câmera (enquadramentos por peça, viajando com as curvas do GSAP), das peças e das partículas, e devolve onde cada peça está na tela para as etiquetas. Os campos do roteiro são os mesmos do palco 2D. Um vídeo de 96 s leva cerca de 4 min. Para preparar: `pip install playwright`, `python -m playwright install chromium` e `npm install` em `web/`.
- **3D sombrio** (`"visual_3d": "sombrio"`, padrão do canal de mistérios): a mesma cena `.3d.js`, sem mudar uma linha, sai como cinema noturno. O kit troca o céu por um degradê de noite, põe neblina, lua fria de lado, contraluz âmbar que recorta a silhueta e uma tocha que tremula. Os materiais viram pedra e terra, com aspereza, relevo e manchas de líquen. O `web/palco.html` arredonda e desgasta caixas, cilindros e esferas com ruído de semente fixa, ondula o chão e põe névoa rasteira andando com o tempo. Por cima vêm brilho nas luzes, cor de filme (sombra fria, luz quente), vinheta e granulação. A cena nasce do escuro (sem o clarão branco) e a barra de peças sai, porque o cabeçalho do dossiê já diz o assunto. Para formas orgânicas (rosto, corpo, rocha), molde uma caixa subdividida vértice a vértice e marque `userData.esculpir = true`: ela ganha a superfície de pedra sem perder a forma. Use tons de terra nas pessoas, nunca cores vivas. Cerca de 0,6 s por quadro.
- **3D pixelado** (`"visual_3d": "pixel"` no perfil ou no roteiro; padrão `"liso"`): a mesma cena `.3d.js`, sem mudar uma linha, sai como no estilo "3D pixel art". `web/palco_pixel.html` desenha na grade de pixels (largura dividida pelo `pixel` do perfil, 216x384 com `5`), sem antialias e com sombra dura, e acaba cada quadro num shader: contorno escuro onde a profundidade salta, pontilhado Bayer 4x4, 6 tons por canal e exposição um pouco abaixo de 1 para os brancos não estourarem. A rampa toon passa de 3 para 7 tons. O Python amplia sem suavizar e põe as etiquetas e a barra nítidas por cima. Também roda no processador e fica cerca de 3 a 6 vezes mais rápido que o liso (6 s de vídeo em 10 a 12 s). Trocar o visual não refaz as cenas lisas que já estão no cache.

### Cena viva (câmera, partículas e antes/depois)
No pixel art em tela cheia, toda cena desenhada vira uma **cena viva** (`darkops/cinema.py`). Para desligar, use `"cena_viva": false` no roteiro.
- **Câmera**:
  - Entrada com zoom rápido, chicote lateral ou clarão, alternando entre as cenas.
  - Deriva lenta, para a imagem nunca parar.
  - Cortes entre o quadro aberto e closes de 1,5x a 2x.
  - Soco de câmera com tremor no `termo` e na palavra-herói.
- **`focos`** (cena): `[{"x": 0.5, "y": 0.6, "zoom": 2, "em": "palavra"}]` diz onde e quando a câmera faz o close. Sem `focos`, ela escolhe sozinha (etiquetas, depois efeitos, depois o centro).
- **`efeitos`** (cena): partículas em pixel art desenhadas por cima da imagem, sempre em movimento. A `poeira` entra em toda cena.

| Tipo | Campos | Uso |
|---|---|---|
| `fluxo` | `caminho` [[x,y], ...], `cor` | pontos de luz correndo num caminho (corrente, água, gás, tinta) |
| `eletricidade` | `caminho` | faísca em zigue-zague que pisca |
| `vapor`, `bolhas`, `calor`, `faiscas`, `ondas` | `x`, `y`, `raio`, `cor` | sobem, borbulham, tremem, espirram ou se espalham a partir do ponto |
| `frio`, `poeira` | `cor` | cristais caindo ou partículas flutuando na tela toda |
| `brilhos` | `x`, `y`, `raio` | estrelinhas que piscam em volta do objeto |

- **Antes/depois** (cena): `"ilustracao_depois"` (o mesmo objeto depois da mudança, em inglês) e `"depois_em"` (a palavra falada que faz a troca, com clarão e whoosh). A segunda imagem usa a mesma semente, então a composição fica parecida. Cada uma custa mais um desenho, de 2 a 5 min.
- **Etiquetas**: as `rotulos` passam a andar com a câmera, presas ao objeto. Com `"alvo": [x, y]`, a etiqueta ganha uma linha até a peça, com um ponto que pulsa.

## Estilo cartoon

- `"estilo": "cartoon"`: a legenda vai para baixo da imagem, para não cobrir o personagem.
- `"narrador": true`: o mascote narrador (vetorial, `darkops/narrador.py`) aparece no canto de baixo e mexe a boca conforme o volume da narração, pisca, balança as antenas e reage ao que é dito (veja `reacoes`).
- Ilustração de cada cena em `cenas[].arquivo` (ex.: `../midia/<slug>/cena1.png`, relativo à pasta da fila). Para manter o mesmo estilo e personagem, gere a 1ª imagem e use-a como **referência** nas outras, com o mesmo trecho de estilo no prompt: *"Flat 2D cartoon illustration in a clean vector explainer style (Kurzgesagt-inspired): bold simple shapes, soft gradients, vibrant saturated colors, rounded forms, NO text, NO letters, NO watermark"*. Proporção 4:3 para a janela do layout post.
- Cartoon gerado por IA não é "realista", então não precisa da marcação de conteúdo sintético; mesmo assim, cite no roteiro (`"ilustracoes": "IA"`) para controle.

## Estilo pixel art
- `"estilo": "pixel"` liga o visual de videogame 16 bits; `"pixel": 5` é o tamanho de cada pixel na tela. O perfil já traz esses valores, então o roteiro não precisa repetir.
- `"personagem"` (no roteiro) e `"ilustracao"` (em cada cena), em inglês: o **motor de ilustração próprio** ([docs/ilustrador.md](ilustrador.md)) desenha a cena no traço do canal. Antes das cenas, o Claude escreve de uma vez a composição de todas as imagens (dados em `cenas/<slug>.ilustra.json`: peças da biblioteca, formas e efeitos) e o Chromium do projeto desenha cada uma em menos de 1 s, já na grade de pixels, em `obra/`. O mesmo `personagem` mantém o cenário igual entre as cenas.
- Sem `ilustracao`, a cena usa a busca normal e o clipe também é pixelado. Com `arquivo`, vale a imagem indicada. Para conferir as imagens antes de produzir: `ilustrar <roteiro>` (folha de contato em `saida/<slug>-ilustracoes/`).
- O render amplia sem suavizar e faz a panorâmica em degraus de pixel, sem zoom. O mascote narrador, o card dos infográficos (com poucas cores) e o avatar da moldura também saem pixelados. A legenda fica embaixo.
- `"musica": "chiptune"` usa a trilha sintetizada com onda quadrada (som de 8 bits); a música licenciada por tema também funciona.
- O motor próprio não baixa nada: usa o Chromium do projeto. O antigo desenho pelo Z-Image Turbo (stable-diffusion.cpp, 6,7 GB de pesos em `modelos/`, de 1 a 4 min por cena) ficou como opção desligada: `"imagem_motor": "zimage"` no perfil ou `DARKOPS_IMAGEM_MOTOR=zimage` no `.env` (veja [docs/ilustrador.md](ilustrador.md)).

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
