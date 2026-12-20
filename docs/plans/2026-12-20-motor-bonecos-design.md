# Motor de bonecos: desenho

Data: 2026-12-20. Estado: aprovado pelo dono em 2026-12-20 (as cinco partes e o documento inteiro).

## Intenção

Um motor de cena novo (`"motor_cena": "bonecos"`) faz o vídeo inteiro como um desenho animado: personagens 2D articulados dentro de cenários 3D, com câmera de chicote entre os cenários. O ponto de partida é a demonstração 2 (`obra/demo-2d3d-2/`: `boneco.js`, `cena.html`, `render.py`, `montar.py`), que o dono aprovou como vídeo.

O motor serve aos canais de curiosidade e de "como funciona". Uma história com personagens conversando prende mais do que narração sobre imagem. O personagem que volta de um vídeo para o outro cria reconhecimento.

Sucesso, nesta ordem:
- o motor refaz a demonstração 2 a partir de um JSON;
- o dono aprova os vídeos de teste;
- só depois os canais trocam de motor.

## Objetivos, fora do escopo e antiobjetivos

Objetivos:
- Vídeo vertical (30 a 90 s) e longo (8 a 10 min) no mesmo motor.
- Elenco por vídeo, de 1 a 3 personagens, tirado de um grupo fixo do canal (4 a 6). Às vezes entra um convidado criado pela história.
- O narrador do canal abre com o gancho e fecha com a chamada final. Os personagens conversam no meio. Cada personagem tem a sua voz.
- O Claude escreve a coreografia (cenário, câmera, gestos, expressões, objetos) em JSON, conferido campo a campo antes de renderizar.
- O efeito especial vem em código 3D à parte (`cenas/<slug>.3d.js`), só quando a história pede.
- Roda em qualquer PC: placa de vídeo, depois WARP, depois SwiftShader, com qualidade automática.

Fora do escopo da 1ª versão:
- Boca tirada do áudio (Rhubarb Lip Sync fica para depois; a boca vem das letras com o tempo de cada palavra).
- Personagem 3D com esqueleto (os personagens são 2D em cartão, como na demonstração).
- Edição da coreografia à mão no Estúdio (o dono aprova o vídeo, não o JSON).
- Mudança automática do formato do canal (o longo só entra num canal com a troca de formato aprovada).
- Identidade nova das contas no estilo dos bonecos (a foto e a capa continuam as de hoje até o dono pedir).

Antiobjetivos (falha mesmo funcionando):
- Vídeos parecidos entre si: o YouTube desmonetiza conteúdo repetitivo.
- Um vídeo que trava a fila ou o outro canal.
- Qualquer rosto de pessoa real, ou a cara de outro canal.
- Um PC sem placa de vídeo que não consegue produzir.

## Restrições

- **Versões:** three.js `^0.187.0` e GSAP `^3.15.1`, servidos de `web/node_modules` (`web/package.json`, lido em 2026-12-20). Nada novo de terceiros.
- **Render:** só pelo palco 3D (Chromium do projeto pelo Playwright, `palco_web._abrir`, motores `gpu`, `warp` e `swiftshader`, `QUALIDADES`, `ALVO_MS`). O renderizador próprio (`renderizador.py`) desenha pelo processador com `--disable-gpu` e não serve para o 3D.
- **Animação determinística:** a timeline GSAP fica pausada e anda por `tl.seek`. O sorteio usa semente. Nada de `Math.random`, relógio, `setTimeout` ou `letterSpacing` animado. Movimento por `docs/movimento.md` (`TEMPO` e `CURVA` de `camada.py`).
- **Claude Code só por `leva.rodar_claude`**, com as ferramentas da tarefa listadas, `NEGADOS` e o ambiente sem segredos. A coreografia grava só `cenas/*.bonecos.json` e `cenas/*.3d.js`.
- **Vozes:** o catálogo tem 25 vozes grátis do Azure em pt-BR, 13 F e 12 M (`vozes.catalogo("pt-BR")["gratis"]`, contado em 2026-12-20). Sem o Azure, `narracao.reserva` cai no Kokoro, que tem só 3 vozes pt-BR.
- **Tempo medido:** a demonstração 2 levou 1902 quadros em 260 s numa RTX 3050, cerca de 137 ms por quadro. Pelas medidas do palco 3D, o WARP custa cerca de 4 vezes a placa e o SwiftShader cerca de 15 vezes.
- **Repositório público:** este documento, as skills e os docs não citam canal nenhum.
- **Telas do Estúdio:**
  - sem JavaScript dentro do HTML (`nonce` e `data-*`);
  - de 320 a 1920 px sem rolagem lateral;
  - cores por variável, com contraste AA no claro e no escuro.

## Caminho

Escolhido (A): **coreografia em JSON com componentes, no molde da Prancha.** É o mesmo trajeto já testado na Prancha (`prancha.py`, `web/prancha/`) e no Nanquim (composição em JSON validada campo a campo). A conferência acha o erro antes do render, e cada vídeo sai diferente.

Recusados:
- B, código por vídeo no molde do palco 3D: quebra mais, o erro só aparece depois do render e a qualidade varia.
- C, modelos de plano prontos: é o mais firme, mas os vídeos saem parecidos (risco de conteúdo repetitivo) e a câmera perde o chicote.

## Desenho

### Arquitetura

- **`darkops/bonecos.py`**, no molde de `prancha.py`:
  - `arquivo(slug)`, `usa(roteiro, slug)`, `validar(coreo, roteiro, elenco)`, `simples(roteiro, elenco)` (a coreografia automática);
  - `dados(...)`, `montar(...)`, `conferir(...)`, `renderizar(...)`;
  - `produzir(roteiro, slug, obra, narrar, pausa_padrao) -> (cena, duracoes, efeitos)`;
  - `testar(caminho)`, `escrever(perfil, caminho, refazer)`;
  - `elenco_criar(perfil)`, `elenco_ler(perfil)`.
- **`web/bonecos/`:**
  - `boneco.js`: o rig da demonstração 2, generalizado para as medidas do personagem;
  - `bonecos.js`: o runtime com cenários, câmeras, gestos, expressões, piadas, objetos, cartões e a camada procedural;
  - `bonecos.html`: a página fixa, com importmap para `three` e `gsap`;
  - `cenarios/` e `pecas/`.
- **`cenas/<slug>.bonecos.json`:** a coreografia do vídeo. **`cenas/<slug>.3d.js`** (opcional): o efeito especial, carregado como módulo com o kit de `cenas/comum3d.js`.
- **`perfis/<id>/elenco.json`:** o grupo do canal (escolha do agente: arquivo próprio, fora do `perfil.json`, porque o grupo é aprovado à parte).
- **Estúdio:** a aba **Elenco** do canal (`/p/<id>/elenco`). Mostra cada personagem desenhado e o papel dele. A voz se escolhe ouvindo, com `_vozes.html`. Há os botões Aprovar e Refazer.
- **Skill `.claude/skills/coreografar-bonecos/SKILL.md`:** as regras da coreografia, no molde de `/desenhar-prancha`.
- **Encaixes:**
  - **Produção:** `producao.py` ganha o desvio `bonecos.usa(...)` ao lado do da Prancha.
  - **Leva:**
    - `leva.py` pede o roteiro em diálogo quando o motor é "bonecos";
    - chama `bonecos.escrever` depois do roteiro;
    - inclui o elenco em `falta_configurar`.
  - **Tarefas do Claude:** `leva.ESFORCO` e `leva.MODELO` ganham `bonecos` (alto, modelo padrão) e `elenco` (médio, Sonnet).
  - **Comandos:** `__main__.py` ganha `bonecos-testar`, `bonecos-escrever` e `elenco`.
  - **Custos:** `custos.py` conta a coreografia como parte do custo do vídeo.
  - **Visual de cada canal:** `aparencia.py` dá luz, cores, roupas e legenda.
  - **Cartões do Nanquim:** usam `ilustrador.traco` no traço cartoon.
- **Troca de motor nos canais:** por proposta de `ajustar-canal` (`canal_ia` já aceita `motor_cena`), aprovada pelo dono. Os roteiros que já estão na fila saem no motor antigo.

### Componentes

**Coreografia.** É uma lista de planos. Cada plano diz:
- o cenário;
- a câmera;
- os objetos;
- as ações.

Toda ação se prende a uma palavra de uma fala, como na Prancha. As ações são:
- gesto;
- expressão;
- olhar;
- piada visual;
- entrar e sair;
- andar até um ponto.

O Claude não escreve a camada miúda. Boca por visemas, piscadas com semente, respiração, balanço, olhar para quem fala, aceno no começo de palavra longa e ação sobreposta saem sozinhos, como na demonstração 2.

**Catálogo da 1ª versão:**
- **Cenários (6):** sala, laboratório, oficina, campo aberto, cidade e espaço.
- **Câmeras (8):**
  - plano geral;
  - aproxima;
  - afasta;
  - gira em volta;
  - segue;
  - sobe e desce;
  - chicote (troca de cenário);
  - mergulho até um objeto.
- **Gestos (14):**
  - falar;
  - apontar;
  - explicar com as mãos;
  - pensar;
  - espantar-se;
  - rir;
  - cruzar os braços;
  - acenar;
  - pular;
  - agachar;
  - cair sentado;
  - segurar objeto;
  - empurrar;
  - andar.
- **Expressões (8):** neutra, feliz, surpresa, medo, dúvida, brava, triste e marota.
- **Piadas visuais:** fuligem, arrepio, cabelo em pé e tremor.
- **Objetos:**
  - peças 3D com medidas ajustáveis: caixa, cilindro, globo, seta, engrenagem, alavanca, mola e foguete;
  - qualquer peça de `web/ilustrador/pecas/` como cartão plano no cenário.

**Personagem.** A aparência vem de medidas, cada uma com faixa conferida:
- altura e corpo;
- cabeça;
- tipo e cor do cabelo;
- pele;
- roupa e cores;
- um acessório: óculos, jaleco, capacete ou chapéu.

O convidado usa as mesmas medidas. Nunca há rosto de pessoa real. Um canal que tem mascote própria pode ter a mascote como personagem especial, desenhada no mesmo traço; a versão da foto do canal continua a mesma.

**Abertura e fim** (palpite do agente, pode mudar no plano):
- No gancho do narrador, a câmera sobrevoa o cenário até achar os personagens.
- Na chamada final, os personagens fazem um gesto para a câmera.
- O quadro 0 mostra o título por cima do primeiro plano. É a capa que o Reel exige; o `conferir` já dá erro sem ela.

**Legenda.** Acende a palavra falada. A cor muda de acordo com quem fala (palpite do agente). A fonte é a do canal.

**Visual por canal.** O traço e o rig são iguais em todos os canais. Muda o resto, vindo do tema (`aparencia.py`):
- luz;
- paleta;
- névoa;
- roupas;
- legenda.

### Fluxo de dados

1. **Troca de motor:** a proposta aprovada põe `motor_cena: "bonecos"` no perfil.
2. **Elenco:**
   - `elenco_criar` pede ao Claude (tarefa `elenco`, sem ferramentas, resposta em JSON validado) de 4 a 6 personagens a partir do tema e da aparência do canal;
   - cada personagem ganha uma voz do catálogo pelo gênero e pelo papel;
   - o dono aprova na aba Elenco;
   - sem elenco aprovado, `falta_configurar` não fica vazio e nenhuma leva roda.
3. **Roteiro:**
   - a skill `/escrever-roteiro` escreve em diálogo: cada cena ganha `"quem"` (o id de um personagem, de um convidado ou `"narrador"`);
   - a primeira e a última cena são do narrador;
   - um convidado vai em `"convidados"`, com medidas e voz;
   - a auditoria confere o tamanho pela duração do canal, a cara de texto de IA e se todo `quem` existe.
4. **Coreografia:**
   - `bonecos.escrever` chama o Claude (tarefa `bonecos`, skill `/coreografar-bonecos`);
   - as ferramentas são só `Read`, `Glob`, `Grep`, `Skill`, `Write`/`Edit` de `cenas/*.bonecos.json` e `cenas/*.3d.js`, e o comando `bonecos-testar`;
   - o Claude corrige até o teste sair sem PROBLEMA, como na Prancha;
   - sem coreografia válida, a produção usa `simples`.
5. **Produção:**
   - `bonecos.produzir` narra cada cena com a voz de quem fala, pelo `narracao.fala_da_cena`, com o tempo de cada palavra e a `pronuncia`;
   - prende cada ação ao instante da palavra;
   - monta os dados da página;
   - renderiza na placa em trechos, com a qualidade medida no primeiro trecho;
   - devolve a cena, as durações e os efeitos sonoros tirados das ações (pulo, chicote, efeito);
   - a mixagem é a de sempre: `sincronia.trilha_efeitos` e `render.juntar`.
6. **Conferência e postagem iguais a hoje:**
   - `conferir`, revisão visual com nota 7 ou mais e aprovação automática;
   - o agendador posta às 12h e às 19h;
   - o longo, em PC sem placa, produz de madrugada, com o tempo previsto no Estúdio.

### Quando algo dá errado

| Falha | Resposta |
|---|---|
| A coreografia não passa no teste | `simples(roteiro, elenco)`: quem fala ganha a câmera e um gesto padrão, e os cenários alternam. O motivo vai para a conferência. |
| O Claude bate no limite | Igual a hoje: reserva do Muse, depois `leva-adiada.json` com `retomar_em`. |
| O efeito `3d.js` é recusado ou quebra | O efeito sai, o plano fica sem ele, e há aviso. |
| A ação está presa a uma palavra que não existe na fala | Vai para a palavra mais próxima ou para o começo da fala, com aviso. |
| O convidado vem com medida fora da faixa | A medida vai para o valor mais próximo que vale. Se não der, entra um personagem do grupo. |
| O Azure fica fora do ar ou sem chave | `narracao.reserva` usa o Kokoro do mesmo gênero. Voz repetida vira aviso. |
| A placa falha | Próximo motor da lista e qualidade menor. |
| O render é interrompido | Os trechos prontos ficam em `obra/` e o render continua do primeiro que falta. |
| Nada resolve | O vídeo fica na fila com o motivo, `registrar-falha` anota, e o próximo canal segue. |

Conferências próprias do motor:
- quem fala está dentro do quadro;
- nenhum personagem fica cortado pela borda nem escondido;
- nenhum trecho passa de 3 s sem nada novo;
- o quadro 0 tem o título.

Segurança:
- a página roda com a rede bloqueada, como o Nanquim;
- o `3d.js` só vale dentro de `cenas/` (`producao.caminhos_inseguros`) e passa pela mesma checagem de relógio, sorteio e rede do `renderizador.conferir`.

### Testes

`tests/test_bonecos.py`, nos três sistemas e no GitHub Actions:
- **Validação da coreografia:** aceita a certa. Recusa cenário, câmera, gesto ou expressão desconhecidos, palavra ausente, medida fora da faixa e `3d.js` com `Math.random`, `Date`, `setTimeout` ou `fetch`.
- **Tempo:** ação presa à palavra cai no instante certo.
- **Coreografia automática:** `simples` sai sempre válida, para qualquer roteiro.
- **Roteiro:** o narrador está na primeira e na última cena, e todo `quem` existe.
- **Leva:** sem elenco aprovado, não roda.
- **Segurança:** a tarefa `bonecos` só tem as ferramentas listadas, e `NEGADOS` vale.
- **Quadro determinístico:** o mesmo quadro sai igual em ordem e pulando direto. No CI usa o SwiftShader, qualidade `minima`, numa cena de 2 s.
- **Aba Elenco:** abre em `tests/navegadores.py` (Chromium, Firefox, WebKit), de 320 a 1920 px, claro e escuro, com o contraste conferido.
- **Movimento:** curvas e tempos de `docs/movimento.md`.

## Especificação

### Entradas

| Entrada | Tipo | Obrigatória | Restrições | Padrão |
|---|---|---|---|---|
| `perfil.dados["motor_cena"]` | texto | sim | `"bonecos"` liga o motor | outro motor |
| `perfis/<id>/elenco.json` | JSON | sim | 4 a 6 personagens. Cada um com `id`, `nome`, `papel`, `aparencia` (medidas nas faixas), `voz` do catálogo, e o grupo com `aprovado` | criado por `elenco_criar` |
| `roteiro.cenas[].quem` | texto | sim | id do elenco, de convidado ou `"narrador"`. 1ª e última cena: `"narrador"` | `"narrador"` |
| `roteiro.convidados[]` | lista | não | até 1 por vídeo (escolha do agente). Medidas nas faixas, voz do catálogo | vazia |
| `cenas/<slug>.bonecos.json` | JSON | não | planos com `cenario`, `camera`, `objetos` e `acoes`. Cada ação com `quem`, o tipo, `palavra` e `cena` (índice da fala) | `simples(...)` |
| `cenas/<slug>.3d.js` | módulo JS | não | só em `cenas/`, sem relógio, sorteio sem semente nem rede | nenhum |
| `DARKOPS_3D_MOTOR` e `DARKOPS_3D_QUALIDADE` | ambiente | não | os mesmos do palco 3D | automático |

### Saídas

| Caso | Resultado | Forma |
|---|---|---|
| Sucesso | cena muda renderizada, durações por cena e efeitos | `(Path, list[float], list)`, igual a `prancha.produzir` |
| Coreografia inválida | `simples` no lugar, com aviso na conferência | mesma forma |
| Elenco não aprovado | a leva não roda; o pedido fica em `leva-adiada.json` | item em `falta_configurar` |
| Render impossível | o vídeo fica na fila com o motivo | `registrar-falha` com a etapa |
| `bonecos-testar` | lista de PROBLEMA e AVISO, folha de contato | código de saída 0 sem PROBLEMA |

### Casos de borda

| Caso | Entrada | Comportamento |
|---|---|---|
| Fala sem personagem em cena | `quem` válido, mas o plano não mostra a pessoa | a conferência dá PROBLEMA, e a coreografia volta ao Claude |
| Três personagens no plano | `acoes` com 3 `quem` | a câmera enquadra os três; um corte pela borda dá PROBLEMA |
| Palavra repetida na fala | `palavra` que aparece 2 vezes | vale a 1ª, ou `ocorrencia: n` |
| Roteiro sem diálogo | todas as cenas com o narrador | vale; os personagens reagem calados |
| Vídeo longo | mais de 120 cenas | mesmo formato; render em trechos; retoma depois de interrupção |
| Voz repetida | Kokoro de reserva | aviso, não erro |
| Texto com acento e emoji na fala | unicode | legenda e visemas ignoram o que não é letra |
| Duas produções ao mesmo tempo | dois canais | os Chromiums se dividem pela placa, como hoje |

### Critérios de aceite

- [ ] Uma coreografia em JSON escrita para a história da demonstração 2 gera um vídeo cuja folha de quadros é equivalente à da demonstração, sem código à mão.
- [ ] `validar` recusa cada campo desconhecido ou fora da faixa e aceita a coreografia certa (testes por campo).
- [ ] `simples(roteiro, elenco)` sai válida para todos os roteiros de exemplo do repositório.
- [ ] O mesmo quadro sai igual em ordem e pulando direto.
- [ ] Sem elenco aprovado, `leva.falta_configurar` não fica vazio.
- [ ] A tarefa `bonecos` só grava `cenas/*.bonecos.json` e `cenas/*.3d.js`.
- [ ] Um `3d.js` com `Math.random`, `Date`, `setTimeout` ou `fetch` é recusado.
- [ ] A aba Elenco passa em `tests/navegadores.py` de 320 a 1920 px, no claro e no escuro.
- [ ] `bonecos-testar` gera 3 verticais por canal escolhido e 1 longo. Todos sem erro no `conferir` e com nota 7 ou mais na revisão visual.
- [ ] O tempo de um vertical de 60 s é medido na placa e com `DARKOPS_3D_MOTOR=warp`, e fica registrado no doc do motor.
- [ ] A troca de `motor_cena` dos canais sai por proposta e só depois da aprovação dos vídeos de teste.

### Fora do escopo

- Boca pelo áudio (Rhubarb Lip Sync), personagem 3D com esqueleto e edição da coreografia no Estúdio.
- Troca automática de formato do canal e identidade nova das contas.

## Decisões

Do dono, em 2026-12-19 e 2026-12-20:
- motor completo (opção A da análise);
- caminho misto: catálogo validado mais código 3D só para efeito;
- elenco muda por vídeo, de 1 a 3, tirado de um grupo fixo de 4 a 6 com convidado ocasional;
- o narrador abre e fecha, e os personagens conversam no meio;
- vertical e longo já na 1ª versão;
- o longo vale em qualquer PC, mais lento e em qualidade menor sem placa;
- estreia direto nos canais atuais, substituindo o motor deles (avisado de que um deles tem os melhores números no motor atual);
- mesmo estilo de desenho em todos os canais, com a identidade de cada um;
- caminho A de construção;
- as cinco partes do desenho aprovadas.

Do agente (o dono pode corrigir):
- elenco em `perfis/<id>/elenco.json`, aprovado em grupo;
- até 1 convidado por vídeo;
- `quem` por cena no roteiro, com `"narrador"` como padrão;
- os roteiros já na fila saem no motor antigo;
- as vozes dos personagens vêm do Azure, e a voz repetida no Kokoro é aviso;
- a foto e a capa das contas não mudam;
- a abertura e o fim seguem o palpite acima;
- a cor da legenda muda por quem fala;
- até 2 Chromiums ao mesmo tempo na placa (a medir no plano);
- este documento não cita canal nenhum, porque o repositório é público.

Da leitura como quem vai construir (2026-12-20), resolvidas pelo agente:
- **Quando nasce o elenco:**
  - o Estúdio cria o elenco sozinho quando o `motor_cena` vira `"bonecos"`;
  - a aba Elenco também tem o botão Criar elenco;
  - a falta do elenco aparece como etapa em `plataformas.pendencias`, e por isso a tela Progresso mostra o passo.
- **Coreografia do vídeo longo:** é a mesma chamada, com o arquivo escrito por partes (`Edit`) e prazo de 60 min no lugar dos 40 da Prancha.
- **Roteiros derivados:** cada roteiro (longo ou vertical derivado) tem a própria coreografia.
- **Legenda e título:** são desenhados dentro da página, como na Prancha. Não há camada por cima.
- **Mascote como personagem especial:** é uma variação do rig (corpo, pernas e antenas próprios), com as mesmas ações do catálogo.
- **"Equivalente à demonstração 2":** quem julga é o dono, olhando as duas folhas de quadros lado a lado.

## Fontes

- `obra/demo-2d3d-2/` (demonstração 2, 2026-12-19) e a nota "Personagem 2D dentro de cenário 3D com chicote de câmera" do Segundo Cérebro.
- `darkops/prancha.py`, `darkops/palco_web.py`, `darkops/leva.py`, `darkops/producao.py`, `darkops/canal_ia.py`, `darkops/camada.py`, `darkops/vozes.py` e `web/package.json`, lidos em 2026-12-20.
- Rhubarb Lip Sync, reconhecedor fonético para línguas que não são o inglês: <https://github.com/wzpan/rhubarb-lip-sync> (visto em 2026-12-20; a licença ainda precisa ser conferida no `LICENSE`).
- YouTube e conteúdo repetitivo, Programa de Parcerias: <https://support.google.com/youtube/answer/72851> (visto em 2026-12-19).

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
