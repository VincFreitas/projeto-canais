# Motor de bonecos

Com `"motor_cena": "bonecos"` no perfil, o vídeo inteiro vira um desenho animado. Personagens 2D articulados, no estilo
"rubber hose" (braços e pernas de mangueira, mãos e pés por cinemática inversa), atuam dentro de cenários 3D. Entre os
cenários, a câmera faz um chicote. O narrador (a voz do canal) abre e fecha cada vídeo, fora da tela. No meio, de 1 a 3
personagens do elenco do canal conversam, cada um com a sua voz.

Código em `darkops/bonecos.py`. A página que desenha fica em `web/bonecos/`: `bonecos.js` (montagem e timeline),
`boneco.js` (o desenho), `gestos.js`, `cameras.js`, `pecas.js` e `cenarios/`. Ela usa o three.js e a GSAP de
`web/node_modules` e roda no Chromium do projeto (o mesmo do palco 3D).

## Elenco do canal

- O arquivo é `perfis/<id>/elenco.json` (fora do Git): `{"aprovado": bool, "personagens": [...]}`, com 4 a 6
  personagens.
- Cada personagem tem `id`, `nome`, `papel`, `genero`, `voz` e `aparencia`. A `aparencia` traz altura, corpo, cabeça,
  cabelo, cores, manga, acessório e detalhe. As faixas estão em `bonecos.validar_personagem`.
- A voz vem do catálogo grátis do mercado do canal, com motor `auto`: Azure com a chave, senão edge. Cada personagem tem
  uma voz diferente, do mesmo gênero dele.
- `elenco --criar` pede o elenco ao Claude (tarefa `elenco`, Sonnet, sem ferramentas) e desenha o retrato de cada
  personagem em `perfis/<id>/elenco/`. O elenco nasce com `"aprovado": false`.
- Quando um canal passa para bonecos e ainda não tem elenco, o Estúdio começa essa tarefa sozinho
  (`_elenco_automatico`, no laço de 2 min). Se ela não der certo, tenta de novo depois de 1 hora.
- Na aba **Elenco** do Estúdio o dono vê os retratos e ouve a voz de cada personagem. Em "Ouvir outras vozes e trocar",
  ele ouve as vozes livres do mesmo gênero antes de escolher. Depois, aprova. Trocar uma voz devolve o elenco para a
  aprovação.
- Enquanto o elenco não está aprovado, a configuração do canal fica pendente e nenhuma leva roda
  (`plataformas.pendencias`).
- Convidado: no máximo 1 por vídeo, no campo `convidados` do roteiro, com os mesmos campos de um personagem. Uma medida
  fora da faixa é ajustada para a ponta da faixa, com um aviso.
- Um roteiro avulso pode trazer o próprio `"elenco"`. Esse elenco só vale quando o canal não tem elenco: o exemplo
  `roteiros/exemplo-bonecos.json` e o teste de um roteiro solto. Num canal com elenco, vale sempre o elenco do canal.
- A voz de cada personagem e convidado tem de estar no catálogo do mercado (`bonecos.vozes_do_video`). Uma voz fora do
  catálogo, ou já usada por outro, vira a primeira voz livre do mesmo gênero.

## Roteiro e coreografia

1. **Roteiro em diálogo.** Na leva, o pedido do roteiro manda `quem` em cada cena: `narrador` na primeira e na
   última, o elenco no meio (`bonecos.instrucao_roteiro`). A auditoria dá erro quando o narrador falta numa das pontas
   e quando um `quem` está fora do elenco.
   Cada fala é narrada pela `narracao.fala_da_cena`, como na Prancha: a `pronuncia` do roteiro e o trecho gravado
   pelo dono valem também nos bonecos.
2. **Coreografia.** Depois do roteiro, a leva chama `bonecos.escrever`. Essa chamada usa a skill
   `/coreografar-bonecos` e a tarefa `bonecos`. Ela só pode gravar `cenas/*.bonecos.json` e `cenas/*.3d.js` e rodar
   `bonecos-testar`. O formato completo e o catálogo estão na skill:
   - planos: cenário e câmera;
   - objetos: peças 3D e cartões do ilustrador;
   - ações presas a palavras da fala: gesto, expressão, olhar, piada, entrada e saída.
3. **Efeito especial (opcional).** O arquivo é `cenas/<slug>.3d.js` e exporta `efeito(kit, cena)`. É JavaScript que
   desenha algo fora do catálogo dentro do plano. A conferência recusa rede, `import`, relógio, `Math.random`, `eval` e
   acesso à página. Se o efeito lançar um erro, ele é desligado e o vídeo segue. Exemplo:
   `tests/dados/bonecos/exemplo-bonecos.3d.js`.

Sem coreografia, ou com uma coreografia inválida, a produção usa a **coreografia simples**: um plano por quem fala,
câmera geral e um gesto por fala. O mesmo acontece quando a coreografia passa na validação mas a conferência acha um
problema nela. O motivo vai para o relatório.

## Comandos

```
.\dark.ps1 elenco [--criar | --refazer | --retratos | --mostrar]
.\dark.ps1 bonecos-escrever perfis\<perfil>\fila\<roteiro>.json [--refazer]
.\dark.ps1 bonecos-testar <roteiro.json> [--coreografia <arquivo.bonecos.json>]
.\dark.ps1 produzir <roteiro.json>
```

`bonecos-testar` narra (com o cache), valida, abre a página e confere cada fala sem gravar vídeo. Ele imprime
`PROBLEMA` e `AVISO` e grava a folha de contato em `obra/<slug>/<formato>/bonecos-folha.jpg`.

## Render

- Saída de 1080x1920 (vertical) ou 1920x1080 (longo), a 30 quadros por segundo.
- O vídeo sai em trechos de 6 s (`trecho-NNN.mp4`), emendados sem recodificar. Um trecho que já está pronto não é
  refeito, então uma produção interrompida continua de onde parou. A assinatura do conteúdo (fala, vozes,
  coreografia e efeito) e a qualidade ficam em `trechos.json`. Quando o conteúdo muda, os trechos velhos são apagados.
  Quando a produção continua, ela usa a qualidade guardada.
- Cada quadro é uma foto JPEG do Chromium pelo DevTools, codificada pelo ffmpeg do projeto (libx264).
- Com placa de vídeo, rodam até 2 Chromiums ao mesmo tempo; sem placa, 1.
- Quem desenha segue o palco 3D (`palco_web._abrir`): placa de vídeo, depois WARP, depois SwiftShader
  (`DARKOPS_3D_MOTOR` fixa um).
- Sem placa de vídeo, a qualidade é escolhida pelo tempo de 10 quadros (`DARKOPS_3D_QUALIDADE` fixa uma).

Tempo de um vertical de 60 s (o `exemplo-bonecos`, 12 falas, 8 planos e o efeito), medido em 2026-12-20 com a máquina
livre, num notebook com RTX 3050:

| Motor de desenho | Tempo do render | Por quadro |
|---|---|---|
| Placa de vídeo (qualidade alta, 2 Chromiums) | 3,1 min | 102 ms |
| WARP, sem placa (qualidade mínima escolhida sozinha, 1 Chromium) | 10,3 min | 344 ms |

A narração e a mixagem somam de 1 a 2 minutos.

## Conferências

`bonecos.conferir` confere um quadro por fala e o quadro 0:

- **Problema:**
  - o rosto de quem fala está mais de 15% fora do quadro (só nas laterais e no topo);
  - num plano aberto (`geral` ou `afasta`), quem escuta aparece cortado pela borda;
  - dois personagens cobrem mais de 60% um do outro;
  - o quadro 0 (a capa) está vazio.
- **Aviso:**
  - um trecho de mais de 3 s sem gesto nem troca de plano;
  - uma voz repetida entre os personagens do vídeo;
  - um personagem que falou na voz de reserva (Piper), porque o Azure e o edge falharam;
  - uma palavra da coreografia que não existe na fala;
  - um efeito recusado.

O relatório fica em `obra/<slug>/<formato>/bonecos-conferencia.json` e a folha de contato tem 12 quadros. A revisão
visual da IA e o `conferir` do vídeo pronto rodam depois, como em qualquer motor. Um problema que sobra no relatório,
mesmo com a coreografia simples, segura a aprovação automática (`aprovacao.avaliar`).

## Segurança

- A página abre com a rede fechada. As rotas do Playwright recusam todo HTTP de fora e fecham todo WebSocket. O Chromium
  ainda abre com um proxy que não existe (até para 127.0.0.1) e com o WebRTC sem UDP (`bonecos.REDE_FECHADA`).
- Ela só recebe arquivos de `web/bonecos`, `web/ilustrador`, do three.js, da GSAP e de `cenas/<slug>.3d.js`
  (`bonecos._ENTREGA`). Nada de `.env`, `credenciais/` ou `dados/`.
- O efeito só é carregado depois de passar por `conferir_efeito`.
- A coreografia é só dado: o Python valida campo a campo (`bonecos.validar`). Cores, fontes e tempos em segundos não
  entram por ela.

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
