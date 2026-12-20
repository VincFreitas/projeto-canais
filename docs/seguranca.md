# Segurança do Projeto Canais (revisões de 2026-10-24 e 2026-11-15)

O projeto roda no seu PC, guarda tokens das suas contas e dispara comandos (produção, publicação, Claude Code).
Estas são as proteções em vigor e o motivo de cada uma.

## Estúdio (painel em http://127.0.0.1:8765)

| Proteção | Contra o quê | Onde |
|---|---|---|
| Só escuta em 127.0.0.1 e recusa conexões de outros endereços | outra máquina da rede abrir o painel | `estudio/__init__.py` (`rodar`, `_so_local`) |
| Confere o cabeçalho Host (só `127.0.0.1`, `localhost`, `[::1]`) | **DNS rebinding**: um site aponta o próprio domínio para 127.0.0.1 e lê o painel pelo seu navegador ([NCC Group](https://github.com/nccgroup/singularity/wiki/Preventing-DNS-Rebinding-Attacks)) | `_so_local` |
| Toda ação (POST) exige Origin ou Referer do próprio Estúdio | **CSRF**: um site manda seu navegador apertar um botão do painel | `_so_local` |
| Endereço de volta (`?voltar=`, Referer) só dentro do Estúdio, e todo link que vem de dado (fonte do roteiro, resposta de API, sugestão da IA) só http(s) | **XSS por link** (`javascript:` num botão Voltar ou numa fonte escrita por uma página maliciosa) e **redirecionamento aberto** | `volta_segura`, filtro `\|link` nos templates |
| `Cross-Origin-Resource-Policy` e `Cross-Origin-Opener-Policy: same-origin`; `Permissions-Policy` só com o microfone | outro site embutir imagem, vídeo ou áudio do Estúdio (até para descobrir se ele está aberto ou que canais existem) e ficar com a referência da janela | `_cabecalhos` |
| `X-Frame-Options: DENY` e CSP `frame-ancestors 'none'` | **clickjacking**: o painel escondido dentro de outro site ([OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html)) | `_cabecalhos` |
| CSP com nonce: só rodam os `<script>` da própria página, com a senha de uso único dela (`script-src 'self' 'nonce-...'`, sem `'unsafe-inline'`, `script-src-attr 'none'`). `onclick=`, `javascript:` e qualquer script que um texto malicioso consiga pôr na tela não rodam; os comportamentos das telas ficam em `static/estudio.js`, por `data-*` | **XSS**: mesmo que um dado escape do filtro, o navegador recusa o script | `csp_nonce`, `_cabecalhos`, `static/estudio.js` |
| CSP `default-src 'self'` (sem scripts de outros sites), `nosniff`, `Referrer-Policy: same-origin` | script de fora, arquivo interpretado com outro tipo, endereço vazando em links ([OWASP](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet)) | `_cabecalhos` |
| Cookie de sessão `SameSite=Strict` e `HttpOnly`; chave de sessão nova a cada início | sessão reaproveitada por outro site ou por script | `app.config` |
| Envio de arquivo limitado a 512 MB, só extensões permitidas, nomes gerados pelo Estúdio | disco cheio e arquivo gravado fora da pasta | `MAX_CONTENT_LENGTH`, rotas de envio |
| Nomes de arquivo conferidos por expressão regular e caminhos presos à pasta do perfil | **path traversal** (`../`) | `_arquivo_fila`, `midia`, `visual_cena` |
| Modo de depuração desligado | página de erro mostrando código e variáveis | `app.run(debug=False)` |

### Cookies, ambiente e aplicativo instalável
- O Estúdio tem um único cookie, o de sessão (avisos entre telas), necessário: `HttpOnly`, `SameSite=Strict` e sem validade; a chave muda a cada abertura. A configuração sai de `darkops/ambiente.py`.
- `DARKOPS_AMBIENTE=servidor` deixa pronta a configuração de um futuro modo hospedado (chave fixa em `DARKOPS_CHAVE_SECRETA`, cookie `__Host-` só por HTTPS, origens em `DARKOPS_ORIGENS`), mas o Estúdio **se recusa a abrir** nesse modo. A lista do que falta antes de liberar está em [app-e-site.md](app-e-site.md).
- O service worker do aplicativo instalável (`/sw.js`) só guarda CSS e ícones; páginas e ações sempre vão ao Estúdio, e nada de POST passa por ele.
- O app instalável (Tauri, `desktop/`) abre o Estúdio na mesma origem do navegador (`http://127.0.0.1:8765`), por isso nenhuma trava mudou e nenhuma origem foi acrescentada. As capabilities são vazias, não há o plugin `shell` e a página do Estúdio é endereço remoto, sem acesso ao IPC. A janela só navega no Estúdio daquela porta; link de fora vai para o navegador do sistema, e só `http` ou `https`. A rota `/desktop.json` é só leitura e passa pelas mesmas travas, sem CORS. A chave que assina as atualizações fica em `credenciais/` (cofre) e no segredo do GitHub, nunca no pacote. Detalhes em [app-instalavel.md](app-instalavel.md).
- O site (`site/`) não usa cookies opcionais; `site/consentimento.js` só libera um script opcional depois do consentimento.

### Programas baixados pelo instalador (`instalar.ps1`, `darkops/apps.py`)
- Tudo vai para `dados/apps/` (fora do Git), sem administrador e sem mexer no PATH do Windows.
- **Python** (só se faltar): instalador oficial do python.org, aceito só com assinatura digital válida da Python Software Foundation.
- **Node.js**: zip oficial do nodejs.org, conferido pelo SHA-256 do `SHASUMS256.txt` publicado e pela assinatura da OpenJS Foundation no `node.exe`.
- **Claude Code**: instalador oficial da Anthropic (`claude.ai/install.ps1`); o `claude.exe` só é aceito com a assinatura da Anthropic.
- O n8n não é mais instalado nem ligado no PC (decisão do dono em 2026-11-18): quem posta é o agendador próprio, uma tarefa do sistema só do usuário (sem administrador), que roda `pythonw -m darkops agendador --rodar` na pasta do projeto, sem janela e sem shell entre os passos.

### Contas por login (`darkops/contas.py`)
- **GitHub**: o GitHub CLI portátil (release oficial, conferido pelo SHA-256 da API do GitHub) faz o login por código de dispositivo, com os escopos `repo` e `workflow`. O acesso fica no Gerenciador de Credenciais do Windows e no `.env` (`NUVEM_TOKEN`). Ele vale para todos os seus repositórios, mais do que o token fine-grained manual. Quem quiser o mínimo usa "Ou faça à mão".
- **Azure**: o Azure CLI portátil (zip oficial da Microsoft, conferido pelo Content-MD5 do servidor e pela assinatura da PSF no Python de dentro), com a configuração em `dados/apps/azure-config`. Só cria e só guarda chave de recurso de voz no nível **F0 (grátis)**: há uma trava antes de salvar.
- **Instagram**: OAuth do Instagram Login. A Meta só aceita retorno https, então a página `site/instagram.html` (GitHub Pages) repassa o `code` para `http://127.0.0.1:<porta>/instagram/retorno`, sem guardar nada e sem Referer. O `state` é aleatório, de uso único, vale 15 minutos e fica no servidor do Estúdio (o cookie Strict não volta de outro site). O `code` sozinho não serve: a troca pelo token exige a chave secreta do app, que só existe no `.env` deste PC.

## Tokens e chaves

- `.env` e `credenciais/` ficam fora do Git (`.gitignore`); o histórico foi conferido em 2026-10-24 e não tem chave nem token.
- Mensagens de erro, avisos das estatísticas e `falhas.log` passam por `seguranca.ocultar()`, que troca por `***` qualquer parâmetro de endereço com nome de segredo (`access_token`, `fb_exchange_token`, `client_secret`, `password`, `key`...), os mesmos campos em JSON e em dicionário do Python, cabeçalhos de chave (`xi-api-key`, `x-goog-api-key`...), tokens da Meta, do Google e do GitHub e chaves de API (`AIza...`, `sk-...`, `sk_...`, `LLM_...` da Meta Model API).
- Links que o app abre sozinho a partir do que você colou (vídeos de referência, lives dos cortes) só podem ser http(s) de um site da internet (`seguranca.link_publico`): endereços do próprio PC e da rede de casa são recusados (**SSRF**), e um "link" começando com `-` não vira opção do yt-dlp.
- A tela de chaves só mostra o valor das variáveis que não são segredo.
- **Cofre** (`darkops/cofre.py`, 2026-11-12): os tokens dos canais, tudo em `credenciais/` e os valores secretos do `.env` ficam cifrados no disco (XSalsa20-Poly1305, SecretBox do PyNaCl).
  - Windows: a chave é protegida pelo DPAPI e só abre no mesmo usuário do mesmo PC.
  - macOS e Linux: a chave fica no chaveiro do sistema; sem chaveiro, num arquivo só do dono fora da pasta do projeto.
  - Copiar a pasta para outro computador não leva os segredos legíveis.
  - Duas partidas criando a chave ao mesmo tempo usam a mesma (a segunda lê a da primeira): nenhum segredo fica cifrado com uma chave perdida.
  - O Estúdio cifra o que estiver em claro ao abrir; `cofre-proteger` faz isso à mão.
- **Rotina de integridade e segurança** (todo dia, tela Saúde do app):
  - arquivos do app contra o Git;
  - segredos fora do Git e nenhuma chave no código;
  - SHA-256 dos programas baixados e de cada arquivo dos pacotes Python (RECORD do pip);
  - falhas conhecidas (OSV.dev e `npm audit`);
  - teste real das travas do Estúdio (Host de fora e POST sem Origin precisam dar 403).
  - No GitHub, `pip-audit` e o Dependabot fazem o mesmo para o repositório público.
- **Atualizações autônomas** (todo dia): tudo de terceiros com versão nova é instalado sozinho, grupo por grupo, e o app é conferido de verdade em seguida (importa todo o código, desenha imagem, abre o Chromium do palco, roda os testes, faz uma cena da camada animada pelo renderizador próprio). O que quebrar volta para a versão anterior e a versão fica recusada até sair outra. Downloads conferidos: Node pelo SHA-256 do nodejs.org e a assinatura da OpenJS Foundation, sd.cpp pelo SHA-256 publicado no GitHub, Python pela assinatura da Python Software Foundation. Nada roda com vídeo sendo feito nem perto de um horário de postagem. Desliga em Saúde do app.
- **Repositório público:** a `main` tem regra que bloqueia force push e exclusão. Pull request do Dependabot só entra com os testes verdes nos três sistemas e nos três navegadores.
- Criar conta, senha, códigos por SMS ou e-mail, CAPTCHA e chaves secretas são sempre com você. Com a skill `/conectar-contas`, o agente pode fazer no seu Chrome as telas de configuração e clicar em Permitir nas autorizações do seu próprio app, só depois do seu ok no chat.

## Claude Code chamado pelo projeto (leva, descrição, análise, ajuste do canal)

- O pedido vai pela **entrada padrão**, nunca como argumento: no Windows, um `.cmd` passa os argumentos pelo cmd.exe, que interpreta `&`, `|` e `^` (falha **BatBadBut**, [SecurityWeek](https://www.securityweek.com/batbadbut-command-injection-vulnerability-affects-multiple-programming-languages/)). O `claude.exe` é preferido ao `claude.cmd`.
- A lista negada também cobre segredos fora do projeto (login do Claude Code em `~/.claude`, chaves SSH, banco do n8n em `~/.n8n`, a chave do cofre no macOS e no Linux): o modo `-p` já recusa ler fora da pasta, e a lista garante o mesmo se isso mudar.
- Na leva, o Claude lê páginas da internet, então:
  - só pode **gravar os roteiros da fila e o palco 3D** (`cenas/*.3d.js`, que roda isolado no Chromium). Um `.py` em `cenas/` viraria código rodando no PC, por isso fica proibido desde a auditoria de 2026-11-12;
  - só roda `palco-testar` e `roteiro-auditar` com o Python do projeto, não qualquer Python;
  - sem `acceptEdits`: o resto é negado.
- No motor de ilustração próprio (`darkops/ilustrador.py`, 2026-11-18), o Claude roda **sem nenhuma ferramenta** e só responde a composição em JSON. O Python valida cada campo (peças que existem, números limitados, materiais conhecidos, caminho SVG só com comandos de desenho), monta o SVG e grava `cenas/<slug>.ilustra.json`. Antes do Chromium, `limpar_svg` tira `<script>`, `foreignObject`, `<image>`, `<a>`, `animate`, atributos `on*`, `href` que não seja `#id`, `url()` externo e `@import`, e recusa `ENTITY`; o Chromium desenha com a rede bloqueada.
- Toda chamada leva:
  - `--tools` com só as ferramentas da tarefa (sem isso, ler arquivos fica livre no modo `-p`);
  - `--disallowedTools` para `.env`, `credenciais/` e `dados/`;
  - um ambiente sem as chaves do `.env`.

  Um comentário ou página com instrução escondida não consegue ler nem vazar segredo.
- **Reserva do Muse** (`darkops/muse.py`, 2026-12-06): quando o Claude bate no limite, a mesma chamada roda no Claude Code apontado para a API da Meta, com o mesmo pedido, as mesmas ferramentas e a mesma lista negada.
  - Só nessa chamada a chave `META_MODEL_API_KEY` entra no ambiente do Claude Code, como `ANTHROPIC_AUTH_TOKEN`, que é como ele fala com a Meta. Nenhuma ferramenta da tarefa lê o ambiente: o Bash, quando existe, só roda os comandos do app.
  - `seguranca.ocultar()` troca qualquer `LLM_<id>_<segredo>` por `***chave-meta***`, e a integridade acusa esse formato num arquivo versionado.
  - Só o modo Standard é usado: no Contributor, a Meta treinaria os modelos dela com os pedidos, que levam comentários de espectadores.
  - O gasto tem teto mensal (`MUSE_TETO_MES_USD`, padrão US$ 20).
- Descrição, análise, comentários e ajuste do canal ("Como você quer o canal?") rodam com `--tools ""`, sem ferramenta nenhuma: só devolvem texto.
- O nome do arquivo da fila vai dentro do comando do n8n da nuvem, então nada de `$`, crase, aspas, `%`, `!`, `&`, `|`, `;`, `<`, `>`, `^` nem quebra de linha (`fila.seguro_para_comando`); a mensagem de erro do nó Registrar falha passa pelo mesmo filtro e troca `\` por `/` (no sh, uma barra invertida no fim escaparia a aspa). Roteiro com slug, palco ou mídia fora do projeto é recusado antes de produzir. No PC, o agendador passa cada argumento separado, sem shell, e recusa um roteiro fora de `perfis/`.
- O servidor MCP (`python -m darkops mcp`) deixa qualquer IA consultar e preparar, mas não publicar, aprovar, responder comentário, excluir canal nem mexer em contas.
- Sugestões da análise e propostas do ajuste do canal só mudam campos permitidos do perfil, e só com a sua aprovação.
- Nuvem de reserva: a fila fica num repositório **privado** seu; o token do GitHub (`NUVEM_TOKEN`, criado por você com acesso só a esse repositório) fica no `.env`; os tokens do YouTube e do Instagram vão como Secrets criptografados (sealed box do GitHub) e só existem dentro do job do Actions.
- Chaves coladas no Estúdio são testadas no próprio serviço antes de salvar; a recusada não entra no `.env`, e a mensagem passa por `seguranca.ocultar()`.

## Automação (agendador)

- O agendador (`darkops/agendador.py`) não abre porta nenhuma: não há editor nem webhook escutando, ao contrário do n8n antigo, cujo nó Execute Command rodava comandos no PC para quem entrasse nele ([GitHub Advisory GHSA-365g-vjw2-grx8](https://advisories.gitlab.com/npm/n8n/GHSA-365g-vjw2-grx8/)).
- Cada passo da postagem é um comando da própria CLI num processo à parte, com os argumentos em lista (sem cmd.exe nem sh no meio). Cada rodada tem uma trava do sistema, e a reserva do horário confere e grava dentro de outra (`nuvem.trava_do_slot`): duas passadas nunca postam no mesmo horário.
- PC que ainda tem o n8n antigo: troque pelo agendador (Conexões ou `agendador --trocar-n8n`). Até lá, mantenha a senha forte na conta local do n8n; ele continua preso a `127.0.0.1`. A nuvem (GitHub Actions) ainda roda o n8n, só dentro do Actions e sem porta aberta para fora.

## WhatsApp (avisos e comandos)

- Só a API oficial da Meta (WhatsApp Cloud API). O token, o ID do número, o número do dono e a chave secreta do app ficam no `.env`; na nuvem, os quatro necessários para avisar vão como Secrets do repositório de fila.
- Só o número do dono (`WHATSAPP_PARA`) é ouvido; mensagem de outro número é ignorada.
- Para os comandos chegarem, um túnel temporário da Cloudflare (`cloudflared`, baixado da página oficial e aceito só com a assinatura digital da Cloudflare) leva a internet a um porteiro local em `127.0.0.1:5680`, e a mais nada. O porteiro só aceita o caminho `/webhook/whatsapp`, confere a assinatura `X-Hub-Signature-256` de cada entrega com a chave secreta do app (sem ela: 403) e responde a verificação da Meta só com o `WHATSAPP_VERIFICAR`. O Estúdio continua preso a 127.0.0.1.
- A entrega vira um arquivo em `dados/whatsapp/entrada/` e o `whatsapp-receber` recebe só o nome dele, como argumento separado (filtrado para letras, números, ponto e hífen); o texto da mensagem nunca vira parte de um comando. O tema de "criar sobre <tema>" vai como argumento separado, sem shell.
- Aprovar pelo WhatsApp segue a regra do Estúdio: só vídeo com prévia pronta. Recusar move o roteiro para `recusados/` (nada é apagado). Ajustes do canal pela IA só valem depois do botão Aplicar.

## O que fica com você

- Senha forte e verificação em duas etapas nas contas do Google, do YouTube e da Meta (e na conta local do n8n, enquanto ele existir no PC).
- Renovar o token do Instagram a cada 60 dias (o Estúdio avisa) e revogar acessos que não usa mais.
- Não instalar o projeto num PC compartilhado sem conta separada no Windows.

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
