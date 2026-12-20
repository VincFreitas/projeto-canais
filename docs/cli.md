# Referência da CLI

Todo o app roda por comandos `python -m darkops <comando>` (com o Python do `.venv`). Atalhos na raiz do projeto: `.\dark.ps1 <comando>` no Windows (PowerShell) e `./dark.sh <comando>` no macOS e no Linux. O Estúdio, o agendador, a nuvem e as skills chamam estes mesmos comandos. Visão das peças em [arquitetura.md](arquitetura.md); como criar um comando novo em [desenvolvimento.md](desenvolvimento.md).

Opções que valem para qualquer comando:

| Opção | O que faz |
|---|---|
| `--perfil <id>` | canal (pasta em `perfis/`); padrão: `DARKOPS_PERFIL` ou o primeiro canal criado |
| `--version` | mostra a versão do app |

`python -m darkops <comando> --help` mostra a mesma ajuda desta página. Comandos com `--json` são para agentes de IA e scripts; os marcados como "usados pelo agendador" ou "no GitHub Actions" rodam sozinhos na automação e raramente à mão.

No Windows, rode `produzir` pelo PowerShell, não pelo Bash: o sandbox do Bash às vezes derruba a conexão com o serviço de voz.

## Estúdio, instalação e app

### `estudio`

Abre o Estúdio (painel local no navegador).

```bash
python -m darkops estudio [opções]
```

| Argumento | O que faz |
|---|---|
| `--porta` `<porta>` | porta local (padrão: 8765) |
| `--sem-navegador` | não abre o navegador |

### `abrir`

Abre o Estúdio (o que o atalho da Área de Trabalho roda).

```bash
python -m darkops abrir
```

### `atalhos`

Cria (ou remove) os atalhos do Projeto Canais no Windows.

```bash
python -m darkops atalhos [opções]
```

| Argumento | O que faz |
|---|---|
| `--area-de-trabalho` | atalho na Área de Trabalho |
| `--menu-iniciar` | atalho no Menu Iniciar |
| `--barra-de-tarefas` | cria no Menu Iniciar e explica como fixar |
| `--remover` | apaga os atalhos criados |

### `desktop`

O app instalável (Tauri): prepara o Rust, compila o instalador e assina a versão. Sem argumento, sincroniza a versão do app com a do projeto e mostra os instaladores já compilados. Detalhes em [app-instalavel.md](app-instalavel.md).

```bash
python -m darkops desktop [opções]
```

| Argumento | O que faz |
|---|---|
| `--preparar` | Rust e MinGW em dados/apps e o CLI do Tauri em desktop/ |
| `--icones` | refaz os ícones do app a partir da logo |
| `--chave` | cria a chave que assina as versões novas (só uma vez) |
| `--enviar-chave` | põe a chave no segredo do GitHub (pelo gh, sem mostrar) |
| `--compilar` | compila o app e o instalador |
| `--pacote` `<formato>` | formato do instalador (nsis, msi, app, dmg, deb, appimage) |
| `--latest` `<PASTA> <VERSAO>` | grava o latest.json do updater (release) |
| `--notas` `<texto>` | texto da versão no latest.json |

### `diagnostico`

O que está pronto e o que falta configurar.

```bash
python -m darkops diagnostico [opções]
```

| Argumento | O que faz |
|---|---|
| `--json` | saída em JSON (para agentes de IA e scripts) |

### `progresso`

Progresso da configuração de cada plataforma (YouTube, Instagram...).

```bash
python -m darkops progresso [opções]
```

| Argumento | O que faz |
|---|---|
| `--json` | saída em JSON (para agentes de IA e scripts) |

### `instalar-apps`

Instala sozinho o Node.js, o Claude Code e o agendador da postagem (na pasta do projeto).

```bash
python -m darkops instalar-apps [opções]
```

| Argumento | O que faz |
|---|---|
| `--sem-claude` | não instala o Claude Code |
| `--sem-agendador` (ou `--sem-logon`) | não instala a tarefa do sistema do agendador (a postagem fica só com o Estúdio aberto) |

### `atualizar`

Busca a versão nova no GitHub e atualiza esta pasta.

```bash
python -m darkops atualizar [opções]
```

| Argumento | O que faz |
|---|---|
| `--verificar` | só mostra se há versão nova |

### `atualizar-dependencias`

Verifica (e atualiza) tudo de terceiros: Python, Node, GSAP e Three.js do `web/`, Claude Code.

```bash
python -m darkops atualizar-dependencias [opções]
```

| Argumento | O que faz |
|---|---|
| `--aplicar` | instala as versões novas (com conferência e volta) |
| `--itens` `<itens> [...]` | só estes ids (py:yt-dlp, node, npm:gsap, claude...) |
| `--json` | saída em JSON |

### `mcp`

Servidor MCP pela entrada padrão (para Claude, Codex, Gemini, Cursor, Copilot...).

```bash
python -m darkops mcp
```

### `mcp-configurar`

Grava a configuração do servidor MCP para cada agente de IA.

```bash
python -m darkops mcp-configurar [opções]
```

| Argumento | O que faz |
|---|---|
| `--usuario` | também no Codex e no Muse Code (pasta do usuário) |
| `--mostrar` | só mostra o bloco para colar em outro cliente |

### `marcar-arquivos`

Põe o cabeçalho de autoria nos arquivos de código e docs que não têm.

```bash
python -m darkops marcar-arquivos
```

### `vitrine`

Números reais do canal de teste do autor no README e no site, no GitHub.

```bash
python -m darkops vitrine
```

## Canais e contas

### `perfis`

Lista os perfis.

```bash
python -m darkops perfis
```

### `perfis-ativos`

Perfis com postagem ligada (saída JSON para a nuvem).

```bash
python -m darkops perfis-ativos [opções]
```

| Argumento | O que faz |
|---|---|
| `--na-hora` | só os que chegaram agora a um horário (fuso do mercado) |

### `mercados`

Línguas e regiões de público disponíveis para os canais.

```bash
python -m darkops mercados
```

### `contas-guia`

Contas do canal em JSON: ordem, nomes sugeridos, links e o que já está pronto.

```bash
python -m darkops contas-guia
```

### `pegar-app-google`

Move o JSON do app do Google (client_secret_...json) de Downloads para credenciais/client_secret.json.

```bash
python -m darkops pegar-app-google
```

### `autorizar-youtube`

Autoriza o canal uma vez pelo navegador e salva o token.

```bash
python -m darkops autorizar-youtube [opções]
```

| Argumento | O que faz |
|---|---|
| `--analytics` | também libera minutos assistidos e retenção |
| `--comentarios` | também libera responder comentários |

### `conta-instagram`

Confere o token do Instagram.

```bash
python -m darkops conta-instagram
```

### `conectar-github`

Login no GitHub; cria os repositórios da nuvem e da passagem do Instagram.

```bash
python -m darkops conectar-github [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | nome do repositório privado da fila (padrão projeto-canais-fila) |
| `--passagem` `<passagem>` | nome do repositório público de passagem (padrão projeto-canais-videos) |

### `conectar-azure`

Login na Microsoft; cria o recurso de voz grátis (F0) e salva a chave.

```bash
python -m darkops conectar-azure
```

### `identidade`

Foto, capa, marca d'água e bio das contas (gerar, aprovar, pacote, aplicada).

```bash
python -m darkops identidade [<acao>] [opções]
```

| Argumento | O que faz |
|---|---|
| `<acao>` | o que fazer (padrão: estado) (`estado`, `gerar`, `aprovar`, `pacote`, `bloco`, `aplicada`) |
| `--plataforma` `<plataforma>` | com 'aplicada': youtube ou instagram |
| `--por` `<por>` | com 'aprovar': quem aprovou |
| `--arquivo` `<arquivo>` | com 'bloco' (`foto`, `marca`, `capa`) |
| `--numero` `<numero>` | com 'bloco': número do pedaço (0, 1, 2...) |

### `ajustar-canal`

A IA transforma a descrição do canal em mudanças do perfil (pede aprovação).

```bash
python -m darkops ajustar-canal <pedido>
```

| Argumento | O que faz |
|---|---|
| `<pedido>` | o pedido em texto livre (ex.: "vídeos mais rápidos") |

## Pesquisa

### `nichos`

Lista os nichos de config/nichos.json.

```bash
python -m darkops nichos
```

### `demanda`

Mapa de demanda pelo autocomplete do YouTube.

```bash
python -m darkops demanda [<termo> [...]] [opções]
```

| Argumento | O que faz |
|---|---|
| `<termo>` | termo de busca (ou use --nicho) |
| `--nicho` `<nicho>` | preset de config/nichos.json |
| `--idioma` `<idioma>` | idioma das sugestões (padrão: pt) |
| `--top` `<top>` | quantos termos mostrar (padrão: 25) |
| `--rapido` | sem expansões a-z |

### `outliers`

Vídeos muito acima da mediana do próprio canal.

```bash
python -m darkops outliers [opções]
```

| Argumento | O que faz |
|---|---|
| `--nicho` `<nicho>` | preset de config/nichos.json |
| `--busca` `<busca>` | pode repetir; substitui as buscas do nicho |
| `--idioma` `<idioma>` | idioma da busca (padrão: pt) |
| `--por-busca` `<por_busca>` | vídeos lidos por busca (padrão: 30) |
| `--min-views` `<min_views>` | mínimo de visualizações (padrão: 10000) |
| `--top` `<top>` | quantos outliers guardar (padrão: 30) |
| `--detalhar` `<detalhar>` | quantos buscam data e views/dia (lento) |
| `--nome` `<nome>` | pasta em pesquisa/ para uma busca avulsa (padrão: avulso) |

### `transcrever`

Transcrição de um vídeo ou dos top de um outliers.json.

```bash
python -m darkops transcrever <alvo> [opções]
```

| Argumento | O que faz |
|---|---|
| `<alvo>` | URL do vídeo ou caminho de outliers.json |
| `--top` `<top>` | quantos vídeos do outliers.json (padrão: 5) |
| `--idioma` `<idioma>` | idioma da legenda (padrão: pt) |

### `tendencias`

Assuntos em alta agora no país do público (pauta dos canais de notícias).

```bash
python -m darkops tendencias [opções]
```

| Argumento | O que faz |
|---|---|
| `--mercado` `<mercado>` | público (pt-BR, en-US...; padrão: pt-BR) |
| `--quantidade` `<quantidade>` | quantos assuntos (padrão: 10) |

### `referencia`

Mede o estilo de vídeos de referência e propõe o padrão do perfil.

```bash
python -m darkops referencia <url> [...]
```

| Argumento | O que faz |
|---|---|
| `<url>` | links dos vídeos de referência (até 5) |

### `ouvir`

Transcreve um áudio ou vídeo no PC (faster-whisper).

```bash
python -m darkops ouvir <arquivo> [opções]
```

| Argumento | O que faz |
|---|---|
| `<arquivo>` | áudio ou vídeo do PC |
| `--idioma` `<idioma>` | idioma da fala (padrão: pt) |

## Roteiros e levas

### `leva`

Cria vários vídeos de uma vez (roteiro pelo Claude Code + prévia).

```bash
python -m darkops leva [opções]
```

| Argumento | O que faz |
|---|---|
| `--quantidade` `<quantidade>` | quantos vídeos (padrão: leva_quantidade do canal, ou 4) |
| `--se-faltar` | só cria se a fila estiver no mínimo do perfil |
| `--fundo` | roda num processo separado e volta na hora |
| `--tema` `<tema>` | assunto do vídeo (sem ele, o Claude escolhe um tema forte) |
| `--formato` `<formato>` | curto (vertical) ou longo; sem ele, o do perfil (`vertical`, `longo`) |
| `--serie` `<serie>` | série em partes sobre o tema (2 ou 4 vídeos ligados) (`2`, `4`) |
| `--serie-id` `<serie_id>` | continua uma série já começada (o id fica em "serie" no roteiro) |

### `roteiro-auditar`

Confere gancho, estrutura e CTA de roteiros (sai com erro se faltar algo).

```bash
python -m darkops roteiro-auditar <roteiros> [...]
```

| Argumento | O que faz |
|---|---|
| `<roteiros>` | um ou mais roteiros JSON |

### `palco-testar`

Desenha alguns quadros de cada cena do palco de um roteiro (sem gravar).

```bash
python -m darkops palco-testar <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON com palco 3D |

### `prancha-testar`

Monta e confere a Prancha de Campo de um roteiro e grava a folha de contato.

```bash
python -m darkops prancha-testar <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON com cenas/<slug>.prancha.json |

### `prancha-escrever`

Pede ao Claude a Prancha de Campo de roteiros já escritos.

```bash
python -m darkops prancha-escrever <roteiros> [...] [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiros>` | um ou mais roteiros JSON |
| `--refazer` | reescreve mesmo se já existir |
### `bonecos-testar`

Monta e confere os bonecos de um roteiro (canal com `"motor_cena": "bonecos"`) sem gravar vídeo e grava a folha de contato. Imprime `PROBLEMA:` e `AVISO:`; sai com erro se houver problema.

```bash
python -m darkops bonecos-testar <roteiro> [--coreografia <arquivo>]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON de canal com motor_cena bonecos |
| `--coreografia` | coreografia JSON a testar no lugar de `cenas/<slug>.bonecos.json` |

Exemplo (a demonstração refeita por JSON): `python -m darkops bonecos-testar roteiros/exemplo-bonecos.json --coreografia tests/dados/bonecos/exemplo-bonecos.bonecos.json`.

### `bonecos-escrever`

Pede ao Claude a coreografia dos bonecos (`cenas/<slug>.bonecos.json`) de roteiros já escritos.

```bash
python -m darkops bonecos-escrever <roteiros> [...] [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiros>` | um ou mais roteiros JSON |
| `--refazer` | reescreve mesmo se já existir |

### `elenco`

Mostra, cria ou refaz o elenco fixo do canal de bonecos (`perfis/<id>/elenco.json`, de 4 a 6 personagens com voz própria). O elenco novo espera a aprovação do dono na aba Elenco do Estúdio. Ao criar ou refazer, desenha o retrato de cada personagem em `perfis/<id>/elenco/`.

```bash
python -m darkops --perfil <id> elenco [--criar | --refazer | --retratos | --mostrar]
```

| Argumento | O que faz |
|---|---|
| `--criar` | pede ao Claude o elenco se o canal não tiver |
| `--refazer` | pede ao Claude um elenco novo no lugar do atual |
| `--retratos` | desenha de novo o retrato de cada personagem |
| `--mostrar` | só mostra o elenco (o padrão) |

### `ilustrar`

Desenha as cenas de um roteiro pelo motor de ilustração próprio (para conferir). Grava as imagens e a folha de contato em `saida/<slug>-ilustracoes/`.

```bash
python -m darkops ilustrar <roteiro> [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON com 'ilustracao' nas cenas |
| `--cenas` | só estas cenas, ex.: 1,5,9 |
| `--refazer` | pede ao Claude a composição de novo |
| `--simples` | sem o Claude: composição pelas palavras da descrição |
| `--horizontal` | 16:9 em vez de vertical |

### `narracao-gravada`

Usa a sua gravação lendo o roteiro como narração do vídeo, no lugar da voz do canal. O faster-whisper do PC acha cada palavra, o áudio é limpo (passa-alta, redução de chiado, compressão leve, -16 LUFS) e cortado por cena, e os trechos de 3 ou mais palavras que não estão no roteiro (erro, frase repetida) saem. Recusa a gravação que não bate com o roteiro (menos de 60% das palavras). O mesmo pelo cartão "Narrar com a sua voz" na tela do vídeo.

```bash
python -m darkops narracao-gravada <roteiro> [gravação] [--remover]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON da fila |
| `[gravação]` | o roteiro inteiro lido na ordem (mp3, wav, m4a, ogg, webm, mp4...) |
| `--remover` | volta o roteiro para a voz do canal (os arquivos ficam em `fila/midia/`) |

### `ilustracao`

Uma imagem a partir de uma descrição, no traço do canal.

```bash
python -m darkops ilustracao <descricao> [opções]
```

| Argumento | O que faz |
|---|---|
| `<descricao>` | a cena, de preferência em inglês, como o campo 'ilustracao' do roteiro |
| `--estilo` | pixel, desenho2d, anime, 3d, pintura, foto_antiga, sombrio ou realista |
| `--saida` | arquivo PNG de saída |
| `--simples` | sem o Claude |
| `--horizontal` | 16:9 em vez de vertical |

### `descricao`

Cria pela IA a descrição e as tags do vídeo que estiverem no modo automático.

```bash
python -m darkops descricao <roteiro> [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON da fila |
| `--refazer` | escreve de novo mesmo se já houver descrição |

### `carrossel`

Carrossel do Instagram (7 a 10 slides) a partir do roteiro, para aprovar.

```bash
python -m darkops carrossel <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON (perfis/<id>/fila/...) |

### `cortes`

Cortes verticais de uma live que já acabou (YouTube, Twitch ou Kick), na fila para aprovar; --vigiar corta as lives novas dos streamers autorizados.

```bash
python -m darkops cortes [<live>] [opções]
```

| Argumento | O que faz |
|---|---|
| `<live>` | link da live gravada |
| `--quantidade` `<quantidade>` | quantos cortes tirar da live (padrão: o do canal, ou 3) |
| `--autorizado` | registra que você tem autorização do streamer (por escrito ou no programa de cortes dele) |
| `--como` `<como>` | como foi a autorização (fica anotado no canal) |
| `--vigiar` | procura lives novas dos streamers autorizados e corta |
| `--fonte` `<fonte>` | só registra o canal do streamer como autorizado (link do canal) e sai |

## Produção, voz e conferência

### `produzir`

Gera vídeo, thumbnail e metadados a partir de roteiro(s) JSON.

```bash
python -m darkops produzir <roteiro> [...] [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | um ou mais roteiros JSON |
| `--sem-legenda` | vídeo sem legenda queimada |

### `conferir`

Confere o vídeo pronto: tela preta, silêncio, volume, duração e resolução.

```bash
python -m darkops conferir <video>
```

| Argumento | O que faz |
|---|---|
| `<video>` | arquivo MP4 pronto (saida/...) |

### `revisar-visual`

A IA olha 12 quadros do vídeo pronto e aponta problemas visuais.

```bash
python -m darkops revisar-visual <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON (perfis/<id>/fila/...) |

### `vozes`

Lista vozes do edge-tts.

```bash
python -m darkops vozes [<prefixo>]
```

| Argumento | O que faz |
|---|---|
| `<prefixo>` | começo do código da voz (padrão: pt-BR) |

### `vozes-amostras`

Amostras das vozes para escolher a voz do canal (grátis ou, com a chave, pagas).

```bash
python -m darkops vozes-amostras [opções]
```

| Argumento | O que faz |
|---|---|
| `--mercado` `<mercado>` | só um público, ex.: pt-BR |
| `--motor` `<motor>` | opção paga (precisa da chave) (`gemini`, `chirp`, `elevenlabs`) |
| `--minha-voz` | amostra da sua própria voz (gravação em dados/minha-voz) |
| `--refazer` | gera de novo as amostras que já existem |

### `comparar-vozes`

Gera o mesmo trecho em cada motor de voz para ouvir lado a lado.

```bash
python -m darkops comparar-vozes [opções]
```

| Argumento | O que faz |
|---|---|
| `--texto` `<texto>` | trecho a narrar (padrão: um texto de exemplo) |

### `instalar-voz-local`

Voz Kokoro e transcrição faster-whisper no PC (grátis, sem chave).

```bash
python -m darkops instalar-voz-local
```

## Postagem (usados pelo agendador)

### `agendador`

O agendador próprio do app (no lugar do n8n desde 2026-11-18): postagem às 12h e 19h no fuso de cada canal (a cada 30 min confere quem tem horário pendente e posta um canal por vez), comentários a cada 3 horas, aprendizado às 20h, rotinas às 3h e o resumo do WhatsApp às 21h (só com ele ligado). Roda pelo Estúdio aberto e por uma tarefa do sistema a cada 5 minutos (Agendador de Tarefas no Windows, cron no Linux, launchd no macOS), sem janela. Sem opção, mostra a situação em JSON.

```bash
python -m darkops agendador [opções]
```

| Argumento | O que faz |
|---|---|
| `--rodar` | uma passada: roda o que venceu (tarefa do sistema e Estúdio) |
| `--rodada` `<rodada>` | roda uma rodada agora (teste da postagem: com DARKOPS_SIMULAR=1) (`postagem`, `comentarios`, `aprender`, `rotinas`, `whatsapp`) |
| `--instalar` | instala a tarefa do sistema (roda com o Estúdio fechado) |
| `--remover` | tira a tarefa do sistema |
| `--trocar-n8n` | instala a tarefa, desliga o n8n antigo e tira o início automático dele (longe das 12h e 19h) |

```bash
DARKOPS_SIMULAR=1 python -m darkops agendador --rodada postagem   # teste sem publicar nada
```

### `fila-proximo`

Próximo roteiro aprovado da fila do perfil (saída JSON para o agendador).

```bash
python -m darkops fila-proximo
```

### `fila-produzir`

Produz um roteiro e devolve o vídeo em JSON.

```bash
python -m darkops fila-produzir <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON da fila |

### `publicar-youtube`

Envia o vídeo produzido de um roteiro ao YouTube.

```bash
python -m darkops publicar-youtube <roteiro> [opções]
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON com o vídeo produzido |
| `--privacidade` `<privacidade>` | padrão: o configurado no perfil (`private`, `unlisted`, `public`) |

### `publicar-instagram`

Publica o vídeo vertical de um roteiro como Reel.

```bash
python -m darkops publicar-instagram <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON com o vídeo vertical produzido |

### `fila-concluir`

Move o roteiro publicado e anota no testes.csv do perfil.

```bash
python -m darkops fila-concluir <roteiro>
```

| Argumento | O que faz |
|---|---|
| `<roteiro>` | roteiro JSON publicado |

### `registrar-falha`

Anota um erro do workflow em controle/falhas.log.

```bash
python -m darkops registrar-falha [opções]
```

| Argumento | O que faz |
|---|---|
| `--etapa` `<etapa>` | etapa da postagem que falhou (Produzir vídeo, Publicar no YouTube...) |
| `--mensagem` `<mensagem>` | mensagem de erro (passa por ocultar) |

## Nuvem (GitHub Actions)

### `nuvem-configurar`

Prepara o repositório privado de fila (workflow, segredos e vídeos).

```bash
python -m darkops nuvem-configurar [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-sincronizar`

Troca o estado com a nuvem e envia os vídeos aprovados.

```bash
python -m darkops nuvem-sincronizar [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-segredos`

Reenvia os tokens do YouTube e do Instagram para a nuvem.

```bash
python -m darkops nuvem-segredos [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-status`

Quantos vídeos a nuvem tem e quem postou por último.

```bash
python -m darkops nuvem-status [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-agenda`

Acerta os horários da nuvem com o fuso do mercado de cada canal.

```bash
python -m darkops nuvem-agenda [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-testar`

Roda o workflow da nuvem agora, em simulação (não publica).

```bash
python -m darkops nuvem-testar [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-instagram`

Testa o link de passagem do Instagram sem publicar nada.

```bash
python -m darkops nuvem-instagram [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-preparar`

(usado no GitHub Actions) monta a fila, os vídeos e as credenciais.

```bash
python -m darkops nuvem-preparar [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

### `nuvem-devolver`

(usado no GitHub Actions) devolve o estado para o repositório de fila.

```bash
python -m darkops nuvem-devolver [opções]
```

| Argumento | O que faz |
|---|---|
| `--fila` `<fila>` | pasta do repositório de fila (só no Actions) |

## Resultados e comentários

### `estatisticas`

Busca nas plataformas os números do canal e de cada vídeo.

```bash
python -m darkops estatisticas
```

### `analisar`

A IA analisa as estatísticas e sugere mudanças (cada uma pede aprovação).

```bash
python -m darkops analisar
```

### `aprender`

Analisa o que funcionou a cada 14 vídeos no ar e ajusta o canal sozinho.

```bash
python -m darkops aprender [opções]
```

| Argumento | O que faz |
|---|---|
| `--forcar` | analisa agora, mesmo sem completar o ciclo |
| `--perfil-unico` | só o perfil de --perfil (sem isso: todos os ativos) |

### `aprender-desfazer`

Volta as mudanças da última análise automática.

```bash
python -m darkops aprender-desfazer
```

### `comentarios`

Busca os comentários novos, classifica pela IA e rascunha respostas.

```bash
python -m darkops comentarios [opções]
```

| Argumento | O que faz |
|---|---|
| `--todos` | todos os perfis ativos (o que o agendador roda) |
| `--sem-ia` | só busca, sem classificar nem responder |

### `comentario-responder`

Publica a resposta de um comentário (o rascunho aprovado).

```bash
python -m darkops comentario-responder <id> [opções]
```

| Argumento | O que faz |
|---|---|
| `<id>` | id do comentário (tela Comentários) |
| `--texto` `<texto>` | outra resposta no lugar do rascunho |

## Manutenção e segurança

### `integridade`

Confere arquivos, segredos, programas, pacotes e falhas conhecidas.

```bash
python -m darkops integridade [opções]
```

| Argumento | O que faz |
|---|---|
| `--json` | saída em JSON |

### `rotinas`

Rotinas automáticas (integridade, atualizações, ferramentas novas).

```bash
python -m darkops rotinas [opções]
```

| Argumento | O que faz |
|---|---|
| `--rodar` `<rodar>` | roda uma rotina agora (`integridade`, `atualizacoes`, `ferramentas`, `vitrine`) |
| `--vencidas` | roda só as que passaram do prazo (o agendador usa) |

### `ferramentas-buscar`

Pesquisa ferramentas abertas novas que melhorariam o app (só sugere).

```bash
python -m darkops ferramentas-buscar
```

### `cofre-proteger`

Cifra os segredos que ainda estão em claro no disco.

```bash
python -m darkops cofre-proteger
```

## WhatsApp (desligado por padrão)

### `whatsapp`

WhatsApp do dono: testar, status, resumo ou versao (avisa a versão nova).

```bash
python -m darkops whatsapp [<acao>]
```

| Argumento | O que faz |
|---|---|
| `<acao>` | o que fazer (padrão: status) (`testar`, `status`, `resumo`, `versao`) |

### `whatsapp-receber`

Processa uma mensagem recebida do WhatsApp (chamado pelo porteiro).

```bash
python -m darkops whatsapp-receber [opções]
```

| Argumento | O que faz |
|---|---|
| `--arquivo` `<arquivo>` | nome do arquivo em dados/whatsapp/entrada/ |

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
