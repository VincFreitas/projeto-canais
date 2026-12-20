---
name: atualizar-app
description: Atualiza o Projeto Canais para a versão nova do GitHub e confere as dependências de terceiros, sem cortar uma postagem no meio. Use quando alguém pedir para atualizar o app, "pegar a versão nova" ou quando a tela Saúde do app mostrar atualizações.
---
# Atualizar o app

1. Confira o horário: perto das 12h e das 19h do fuso do canal, espere (postagem em andamento).
2. `atualizar --verificar` mostra se há versão nova. Com versão nova, rode `atualizar`; o Estúdio aberto reinicia sozinho quando nenhuma tarefa estiver rodando. Se a atualização parar porque um arquivo local mudou, mostre qual e pergunte à pessoa; nunca descarte mudança dela.
3. `atualizar-dependencias` lista o que é de terceiros com versão nova (Python, Node, GSAP e Three.js do `web/`, Claude Code e o sd.cpp só com o Z-Image ligado...). A rotina diária já aplica sozinha (decisão do dono em 2026-11-13): não pergunte, rode `rotinas --rodar atualizacoes` (ou `atualizar-dependencias --aplicar --itens <ids>` para itens escolhidos). Cada grupo é conferido no app de verdade e o que quebrar volta sozinho para a versão anterior; num PC que ainda tem o n8n antigo ligado, o Node fica para depois da troca pelo agendador. Leia o resultado de cada item e explique o que voltou e por quê (`dados/rotinas/recusadas.json`).
4. O app instalável (pasta `desktop/`, Tauri) se atualiza sozinho pelo release do GitHub, 90 s depois de abrir e a cada 6 horas, e o menu da bandeja tem **Procurar versão nova do app**. Quem mexe na casca: suba a versão do projeto, rode `desktop` (copia a versão para o `tauri.conf.json`, o `Cargo.toml` e o `package.json`), e o push na `main` faz o release pelo `.github/workflows/desktop.yml`, assinado com o segredo `TAURI_SIGNING_PRIVATE_KEY`. Nunca troque a chave `credenciais/tauri-atualizacao.key` depois do primeiro release.
5. No fim, rode `integridade` e `diagnostico` para conferir que nada quebrou.

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
