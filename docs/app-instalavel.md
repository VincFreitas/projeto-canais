# App instalável (Tauri 2)

O Projeto Canais também vem como programa de verdade, com instalador e ícone da estrela: a pasta `desktop/` é um app em [Tauri 2](https://v2.tauri.app) que abre o Estúdio numa janela própria. Ele não substitui nada: o Estúdio continua o mesmo Flask, rodando num processo à parte em `127.0.0.1:8765`, e continua abrindo pelo navegador e pelo atalho de sempre, no Windows, no macOS e no Linux.

O dono escolheu o Tauri 2 em 2026-12-19, entre o Tauri, o Electron e só uma janela do Edge. O Tauri usa o navegador que o sistema já tem (WebView2 no Windows, WebKit no macOS e no Linux), por isso o instalador fica pequeno e não carrega um Chromium inteiro.

## O que o app faz

- **Janela própria**: mostra a tela de abertura (a estrela girando) enquanto o Estúdio sobe e depois leva a janela até ele. Se o Estúdio já estiver aberto, só abre a janela.
- **Bandeja**: o ícone perto do relógio mostra se o agendador está ligado, a próxima postagem (canal e horário, no fuso do mercado do canal) e a última rodada. Clique para abrir. Fechar a janela só a esconde; **Sair** no menu fecha o app e deixa o Estúdio rodando, para nunca cortar um vídeo no meio.
- **Avisos do sistema**: a cada 30 s o app lê `/desktop.json` e avisa quando um vídeo foi postado, quando uma etapa falhou (a última linha de `controle/falhas.log`, já limpa por `seguranca.ocultar`) e quando o agendador desligou.
- **Atualização sozinha**: o app procura versão nova 90 s depois de abrir e a cada 6 horas (e no menu **Procurar versão nova do app**). A versão vem dos releases do GitHub, assinada; o app instala sem perguntar (modo passivo) e reabre. O Estúdio em si continua se atualizando pelo `atualizar` de sempre.
- **Um app só**: abrir de novo traz a janela que já existe.
- Se o Estúdio cair por um minuto, o app o abre de novo. Se outro Estúdio subir antes, o novo só confere a porta e sai.

## Onde ele acha o projeto

O instalador traz só a casca (a tela de abertura e os ícones), sem Python e sem segredo nenhum. O app procura a pasta do projeto nesta ordem:

1. a variável `DARKOPS_PASTA`;
2. a pasta lembrada da última vez (`pasta.txt` na pasta de configuração do app);
3. a pasta do Estúdio que já estiver aberto (o campo `pasta` de `/desktop.json`);
4. as pastas acima do próprio executável (o app compilado dentro do projeto);
5. `~/projeto-canais`, `~/canais-dark`, `~/Documents/projeto-canais` e `~/Documentos/projeto-canais`.

Se não achar, ele pergunta. A pasta certa tem `darkops/__init__.py` e o `.venv`. O Estúdio sobe com o Python sem janela do `.venv` (`pythonw` no Windows): `-m darkops estudio --sem-navegador`. O registro vai para `dados/estudio.log`.

Quem ainda não tem o projeto instala primeiro pelo [passo a passo](instalacao.md) (`instalar.ps1` ou `instalar.sh`) e depois o app.

## Segurança

Nada muda nas travas do Estúdio. Ele continua aceitando só `127.0.0.1`, conferindo o Host e exigindo Origin ou Referer local em todo POST, com a mesma CSP. A página do Estúdio abre na janela com a mesma origem do navegador (`http://127.0.0.1:8765`), então não foi preciso acrescentar a origem do Tauri.

- **Sem permissão nenhuma**: `desktop/src-tauri/capabilities/principal.json` está vazio, e o Estúdio é endereço remoto sem IPC. A página não chama nada do Tauri, e a bandeja, os avisos, a atualização e a escolha de pasta rodam só no Rust.
- **Sem shell**: não há o plugin `shell`. O único processo que o app abre é o Python do `.venv` da pasta conferida, com argumentos fixos.
- **Navegação presa**: a janela só vai para o Estúdio daquela porta e para a tela de abertura. Link de fora abre no navegador do sistema, e só `http` ou `https`. Janela nova (`target=_blank`) segue a mesma regra.
- A tela de abertura tem CSP própria, sem script inline, e o texto entra por `textContent`.
- `/desktop.json` é só leitura e passa pelas mesmas travas: outro site não lê, porque não tem CORS e tem `Cross-Origin-Resource-Policy: same-origin`. Ela devolve só nomes, contagens, horários e a última falha já limpa.
- **Chave das atualizações**: a privada fica em `credenciais/tauri-atualizacao.key`, cifrada pelo cofre e fora do Git. A pública vai no `tauri.conf.json`. No GitHub, a privada é o segredo `TAURI_SIGNING_PRIVATE_KEY`, que `desktop --enviar-chave` grava pelo `gh` sem mostrar. **Nunca troque essa chave depois do primeiro release**: os apps instalados só aceitam versões assinadas por ela. Guarde uma cópia do arquivo fora do PC.

## Compilar no PC

Quem só usa o app não precisa disto: o instalador sai pronto no release. Para compilar:

```bash
python -m darkops desktop --preparar   # Rust em dados/apps/rust, MinGW (Windows) em dados/apps/mingw e o CLI do Tauri em desktop/
python -m darkops desktop --compilar   # instalador em desktop/src-tauri/target/.../bundle/
```

- Tudo fica dentro do projeto, fora do AppData (regra do app Claude para Windows, que desvia o AppData), e nada vai para o PATH do usuário. O npm roda `npm ci` em `desktop/`, nunca `-g`.
- No Windows, o Rust é o alvo GNU (`x86_64-pc-windows-gnu`) com o MinGW do WinLibs (SHA-256 conferido). Assim não precisa do Visual Studio, que pede administrador e aceite de licença. O instalador local é o NSIS, só do usuário, sem administrador. O MSI sai no GitHub Actions.
- `bundle.useLocalToolsDir` deixa o NSIS e o WiX que o Tauri baixa em `target/`, não no AppData.
- Com a chave em `credenciais/`, a compilação também assina (`.sig`). Sem ela, compila sem os arquivos do updater, para teste.
- `desktop --icones` refaz os ícones a partir de `app.LOGO_ESTRELA` no quadrado `#ffc400`.
- Testes: `python -m unittest tests.test_desktop` e, em `desktop/src-tauri`, `cargo test` (navegação presa, links de fora e avisos).

## Release

`.github/workflows/desktop.yml` roda quando `desktop/` muda na `main` com uma versão que ainda não tem release, ou à mão. Ele confere que o `tauri.conf.json` está na versão do app, compila no Windows (NSIS e MSI), no macOS (Apple Silicon, `.app` e `.dmg`) e no Linux (`.deb` e AppImage), assina cada um e publica o release `v<versão>` com o `latest.json` (`darkops/desktop_release.py`).

O repositório só aceita ações do próprio GitHub, então o workflow roda o CLI do Tauri direto, sem a `tauri-action`.

- A versão do app é a do projeto (`darkops.__version__`). `python -m darkops desktop` copia a versão para o `tauri.conf.json`, o `Cargo.toml` e o `package.json`, e o teste confere.
- Sem o segredo `TAURI_SIGNING_PRIVATE_KEY`, o workflow para com um aviso.
- O app de macOS não é assinado pela Apple. Na primeira vez, abra com o botão direito e escolha **Abrir**. O instalador do Windows também não tem certificado de código, por isso o SmartScreen pode avisar.
<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
