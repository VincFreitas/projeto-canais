// SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
// Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
//! O Projeto Canais como aplicativo: a casca que abre o Estúdio (o Flask de sempre, num processo à parte em
//! 127.0.0.1) numa janela própria, com ícone na bandeja, avisos do sistema e atualização sozinha.
//!
//! Segurança: a página do Estúdio abre como endereço remoto, sem acesso ao IPC (capabilities vazias, sem o plugin
//! shell). A janela só navega dentro do Estúdio; link de fora abre no navegador do sistema, e só http ou https.
//! As travas do Estúdio (Host, Origin, CSP) continuam valendo, porque a origem da página é a mesma do navegador.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, OpenOptions};
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use serde_json::Value;
use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::webview::NewWindowResponse;
use tauri::{AppHandle, Manager, Url, WebviewUrl, WebviewWindowBuilder, WindowEvent, Wry};
use tauri_plugin_dialog::{DialogExt, MessageDialogKind};
use tauri_plugin_notification::NotificationExt;
use tauri_plugin_opener::OpenerExt;
use tauri_plugin_updater::UpdaterExt;

const JANELA: &str = "principal";
const BANDEJA: &str = "bandeja";
const PORTA_PADRAO: u16 = 8765;
const ESPERA_ABRIR: Duration = Duration::from_secs(150);
const A_CADA: Duration = Duration::from_secs(30);
const ATUALIZACAO: Duration = Duration::from_secs(6 * 3600);

struct Itens {
    agendador: MenuItem<Wry>,
    proxima: MenuItem<Wry>,
    ultima: MenuItem<Wry>,
}

#[derive(Default)]
struct Pasta(Mutex<Option<PathBuf>>);

static AVISOU_BANDEJA: AtomicBool = AtomicBool::new(false);

fn porta() -> u16 {
    std::env::var("DARKOPS_PORTA").ok().and_then(|p| p.parse().ok()).unwrap_or(PORTA_PADRAO)
}

fn base(porta: u16) -> String {
    format!("http://127.0.0.1:{porta}")
}

// ---------- navegação: só o Estúdio e a tela de abertura ----------

/// A janela pode ir para cá: o Estúdio desta porta ou a tela de abertura do próprio app.
fn interno(url: &Url, porta: u16) -> bool {
    match url.scheme() {
        "http" => {
            (url.host_str() == Some("127.0.0.1") && url.port() == Some(porta))
                || (url.host_str() == Some("tauri.localhost") && url.port().is_none())
        }
        "https" => url.host_str() == Some("tauri.localhost") && url.port().is_none(),
        "tauri" => url.host_str() == Some("localhost"),
        "about" => url.as_str() == "about:blank",
        _ => false,
    }
}

/// O que vai para o navegador do sistema: só http e https (nada de file:, javascript: ou outro protocolo).
fn externo(url: &Url) -> bool {
    matches!(url.scheme(), "http" | "https") && url.host_str().is_some()
}

fn abrir_fora(app: &AppHandle, url: &Url) {
    if externo(url) {
        let _ = app.opener().open_url(url.as_str(), None::<&str>);
    }
}

// ---------- conversa com o Estúdio (HTTP simples em 127.0.0.1, sem dependência de TLS) ----------

fn pedir(porta: u16, caminho: &str) -> Option<Value> {
    let endereco = SocketAddr::from(([127, 0, 0, 1], porta));
    let mut conexao = TcpStream::connect_timeout(&endereco, Duration::from_millis(800)).ok()?;
    conexao.set_read_timeout(Some(Duration::from_secs(15))).ok()?;
    write!(conexao, "GET {caminho} HTTP/1.0\r\nHost: 127.0.0.1:{porta}\r\nAccept: application/json\r\n\r\n").ok()?;
    let mut bruto = Vec::new();
    conexao.read_to_end(&mut bruto).ok()?;
    let texto = String::from_utf8_lossy(&bruto);
    let (cabeca, corpo) = texto.split_once("\r\n\r\n")?;
    let status = cabeca.split_whitespace().nth(1)?;
    if status != "200" {
        return None;
    }
    serde_json::from_str(corpo).ok()
}

fn estudio_no_ar(porta: u16) -> bool {
    pedir(porta, "/versao.json").and_then(|v| v.get("versao").cloned()).is_some()
}

// ---------- a pasta do projeto ----------

fn python(pasta: &Path) -> Option<PathBuf> {
    let opcoes: Vec<PathBuf> = if cfg!(windows) {
        vec![pasta.join(".venv/Scripts/pythonw.exe"), pasta.join(".venv/Scripts/python.exe")]
    } else {
        vec![pasta.join(".venv/bin/python3"), pasta.join(".venv/bin/python")]
    };
    opcoes.into_iter().find(|p| p.is_file())
}

fn e_projeto(pasta: &Path) -> bool {
    pasta.join("darkops").join("__init__.py").is_file() && python(pasta).is_some()
}

fn arquivo_da_pasta(app: &AppHandle) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|d| d.join("pasta.txt"))
}

fn lembrar(app: &AppHandle, pasta: &Path) {
    if let Some(arquivo) = arquivo_da_pasta(app) {
        if let Some(dir) = arquivo.parent() {
            let _ = fs::create_dir_all(dir);
        }
        let _ = fs::write(arquivo, pasta.to_string_lossy().as_bytes());
    }
    *app.state::<Pasta>().0.lock().unwrap() = Some(pasta.to_path_buf());
}

/// Onde está o Projeto Canais: DARKOPS_PASTA, a pasta lembrada, a do Estúdio já aberto, a do próprio executável
/// (compilado dentro do projeto) e as pastas de costume na pasta do usuário.
fn achar_pasta(app: &AppHandle, porta: u16) -> Option<PathBuf> {
    let mut opcoes: Vec<PathBuf> = Vec::new();
    if let Ok(p) = std::env::var("DARKOPS_PASTA") {
        opcoes.push(PathBuf::from(p));
    }
    if let Some(texto) = arquivo_da_pasta(app).and_then(|a| fs::read_to_string(a).ok()) {
        opcoes.push(PathBuf::from(texto.trim()));
    }
    if let Some(p) = pedir(porta, "/desktop.json").and_then(|v| v.get("pasta").and_then(Value::as_str).map(PathBuf::from)) {
        opcoes.push(p);
    }
    if let Ok(exe) = std::env::current_exe() {
        opcoes.extend(exe.ancestors().skip(1).map(Path::to_path_buf));
    }
    if let Ok(casa) = app.path().home_dir() {
        for nome in ["projeto-canais", "canais-dark", "Documents/projeto-canais", "Documentos/projeto-canais"] {
            opcoes.push(casa.join(nome));
        }
    }
    opcoes.into_iter().find(|p| e_projeto(p))
}

fn escolher_pasta(app: &AppHandle) -> Option<PathBuf> {
    app.dialog()
        .message("Não achei a pasta do Projeto Canais neste computador. Escolha a pasta onde ele foi instalado (a que tem a pasta darkops e o .venv).")
        .title("Projeto Canais")
        .blocking_show();
    loop {
        let escolhida = app.dialog().file().set_title("Pasta do Projeto Canais").blocking_pick_folder()?;
        let pasta = escolhida.into_path().ok()?;
        if e_projeto(&pasta) {
            return Some(pasta);
        }
        app.dialog()
            .message("Essa pasta não é a do Projeto Canais (falta a pasta darkops ou o .venv). Escolha outra.")
            .title("Projeto Canais")
            .kind(MessageDialogKind::Warning)
            .blocking_show();
    }
}

// ---------- o Estúdio num processo à parte ----------

fn iniciar_estudio(pasta: &Path, porta: u16) -> Result<(), String> {
    let python = python(pasta).ok_or("falta o .venv do Projeto Canais (rode o instalador do projeto)")?;
    let dados = pasta.join("dados");
    fs::create_dir_all(&dados).map_err(|e| e.to_string())?;
    let registro = OpenOptions::new().create(true).append(true).open(dados.join("estudio.log")).map_err(|e| e.to_string())?;
    let erro = registro.try_clone().map_err(|e| e.to_string())?;
    let mut comando = Command::new(&python);
    comando
        .args(["-m", "darkops", "estudio", "--sem-navegador", "--porta", &porta.to_string()])
        .current_dir(pasta)
        .env("PYTHONIOENCODING", "utf-8")
        .env("DARKOPS_APP", "1")
        .stdin(Stdio::null())
        .stdout(registro)
        .stderr(erro);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        // sem janela, grupo próprio e fora do "job" do app: o Estúdio continua quando o app fecha ou se atualiza
        const SEM_JANELA: u32 = 0x0800_0000;
        const GRUPO: u32 = 0x0000_0200;
        const FORA_DO_JOB: u32 = 0x0100_0000;
        comando.creation_flags(SEM_JANELA | GRUPO | FORA_DO_JOB);
        if comando.spawn().is_ok() {
            return Ok(());
        }
        comando.creation_flags(SEM_JANELA | GRUPO);
    }
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        comando.process_group(0);
    }
    comando.spawn().map(|_| ()).map_err(|e| e.to_string())
}

fn esperar(porta: u16, limite: Duration, mut a_cada: impl FnMut(u64)) -> bool {
    let inicio = Instant::now();
    while inicio.elapsed() < limite {
        if estudio_no_ar(porta) {
            return true;
        }
        a_cada(inicio.elapsed().as_secs());
        thread::sleep(Duration::from_millis(700));
    }
    false
}

// ---------- janela ----------

fn janela(app: &AppHandle) -> Option<tauri::WebviewWindow> {
    app.get_webview_window(JANELA)
}

fn mostrar(app: &AppHandle) {
    if let Some(w) = janela(app) {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
}

fn status(app: &AppHandle, texto: &str, erro: bool) {
    if let Some(w) = janela(app) {
        let texto = serde_json::to_string(texto).unwrap_or_else(|_| "\"\"".into());
        let _ = w.eval(&format!("window.mostrar && window.mostrar({texto}, {erro})"));
    }
}

fn ir_para(app: &AppHandle, caminho: &str) {
    if let (Some(w), Ok(url)) = (janela(app), Url::parse(&format!("{}{caminho}", base(porta())))) {
        let _ = w.navigate(url);
    }
}

fn erro_ao_abrir(app: &AppHandle, motivo: &str) {
    status(app, &format!("O Estúdio não abriu: {motivo}"), true);
    app.dialog()
        .message(format!("O Estúdio não abriu.\n\n{motivo}\n\nO registro fica em dados/estudio.log, na pasta do projeto."))
        .title("Projeto Canais")
        .kind(MessageDialogKind::Error)
        .blocking_show();
}

/// Acha o projeto, abre o Estúdio se ainda não estiver aberto e leva a janela até ele.
fn abrir_estudio(app: AppHandle) {
    let porta = porta();
    if estudio_no_ar(porta) {
        if let Some(pasta) = achar_pasta(&app, porta) {
            lembrar(&app, &pasta);
        }
        ir_para(&app, "/");
        return;
    }
    let pasta = match achar_pasta(&app, porta).or_else(|| escolher_pasta(&app)) {
        Some(p) => p,
        None => {
            erro_ao_abrir(&app, "a pasta do Projeto Canais não foi escolhida");
            return;
        }
    };
    lembrar(&app, &pasta);
    status(&app, "Abrindo o Estúdio…", false);
    if let Err(motivo) = iniciar_estudio(&pasta, porta) {
        erro_ao_abrir(&app, &motivo);
        return;
    }
    let pronto = esperar(porta, ESPERA_ABRIR, |s| {
        if s >= 8 {
            status(&app, &format!("Abrindo o Estúdio… ({s} s; a primeira vez demora mais)"), false);
        }
    });
    if pronto {
        ir_para(&app, "/abertura");
    } else {
        erro_ao_abrir(&app, "ele não respondeu em 150 segundos");
    }
}

// ---------- bandeja e avisos ----------

fn texto(v: &Value, caminho: &[&str]) -> String {
    let mut atual = v;
    for parte in caminho {
        match atual.get(*parte) {
            Some(prox) => atual = prox,
            None => return String::new(),
        }
    }
    atual.as_str().map(str::to_string).unwrap_or_default()
}

fn curto(texto: &str, limite: usize) -> String {
    if texto.chars().count() <= limite {
        return texto.to_string();
    }
    let mut saida: String = texto.chars().take(limite.saturating_sub(1)).collect();
    saida.push('…');
    saida
}

fn linha_agendador(v: &Value) -> String {
    let ligado = v.get("agendador").and_then(|a| a.get("ligado")).and_then(Value::as_bool).unwrap_or(false);
    if ligado { "Agendador: ligado".into() } else { "Agendador: desligado".into() }
}

fn linha_proxima(v: &Value) -> String {
    let quando = texto(v, &["proxima", "quando"]);
    if quando.is_empty() {
        "Próxima postagem: nenhuma marcada".into()
    } else {
        curto(&format!("Próxima postagem: {} · {}", texto(v, &["proxima", "canal"]), quando), 60)
    }
}

fn linha_ultima(v: &Value) -> String {
    let resultado = texto(v, &["agendador", "ultima", "resultado"]);
    if resultado.is_empty() {
        return "Última rodada: ainda nenhuma".into();
    }
    let fim = texto(v, &["agendador", "ultima", "fim"]);
    let hora = fim.get(11..16).unwrap_or("");
    curto(&format!("Última rodada: {resultado} {hora}").trim_end().to_string(), 60)
}

fn atualizar_bandeja(app: &AppHandle, leitura: Option<&Value>, aberto: bool) {
    let itens = app.state::<Itens>();
    let dica = match leitura {
        Some(v) => {
            let (a, p, u) = (linha_agendador(v), linha_proxima(v), linha_ultima(v));
            let _ = itens.agendador.set_text(&a);
            let _ = itens.proxima.set_text(&p);
            let _ = itens.ultima.set_text(&u);
            curto(&format!("Projeto Canais {}\n{a}\n{p}", texto(v, &["versao"])), 120)
        }
        None if aberto => {
            let _ = itens.agendador.set_text("Estúdio aberto (atualize o projeto para ver o estado aqui)");
            "Projeto Canais: o Estúdio está aberto".to_string()
        }
        None => {
            let _ = itens.agendador.set_text("Estúdio fechado");
            "Projeto Canais: o Estúdio está fechado".to_string()
        }
    };
    if let Some(bandeja) = app.tray_by_id(BANDEJA) {
        let _ = bandeja.set_tooltip(Some(dica));
    }
}

fn avisar(app: &AppHandle, titulo: &str, corpo: &str) {
    let _ = app.notification().builder().title(titulo).body(curto(corpo, 180)).show();
}

/// O que mudou entre duas leituras e vira aviso: vídeo postado, falha nova, agendador que desligou.
fn novidades(antes: &Value, agora: &Value) -> Vec<(String, String)> {
    let mut saida = Vec::new();
    let vazio = Vec::new();
    let anteriores = antes.get("canais").and_then(Value::as_array).unwrap_or(&vazio);
    for canal in agora.get("canais").and_then(Value::as_array).unwrap_or(&vazio) {
        let id = texto(canal, &["id"]);
        let nome = texto(canal, &["nome"]);
        let Some(velho) = anteriores.iter().find(|c| texto(c, &["id"]) == id) else { continue };
        let (postados, antes_postados) = (
            canal.get("postados").and_then(Value::as_u64).unwrap_or(0),
            velho.get("postados").and_then(Value::as_u64).unwrap_or(0),
        );
        if postados > antes_postados {
            saida.push((format!("Vídeo postado · {nome}"), texto(canal, &["ultimo"])));
        }
        let falha = texto(canal, &["falha"]);
        if !falha.is_empty() && falha != texto(velho, &["falha"]) {
            saida.push((format!("Falha · {nome}"), falha));
        }
    }
    let ligado = |v: &Value| v.get("agendador").and_then(|a| a.get("ligado")).and_then(Value::as_bool).unwrap_or(false);
    if ligado(antes) && !ligado(agora) {
        saida.push(("O agendador desligou".into(), texto(agora, &["agendador", "texto"])));
    }
    saida
}

fn vigiar(app: AppHandle) {
    let porta = porta();
    let mut anterior: Option<Value> = None;
    let mut fora = 0u32;
    loop {
        thread::sleep(A_CADA);
        match pedir(porta, "/desktop.json") {
            Some(leitura) => {
                if fora >= 2 {
                    // o Estúdio voltou (reaberto daqui, ou depois de não abrir de primeira): leva a janela até ele
                    ir_para(&app, "/");
                }
                fora = 0;
                if let Some(antes) = &anterior {
                    for (titulo, corpo) in novidades(antes, &leitura) {
                        avisar(&app, &titulo, &corpo);
                    }
                }
                atualizar_bandeja(&app, Some(&leitura), true);
                anterior = Some(leitura);
            }
            None => {
                // Estúdio de versão antiga (sem /desktop.json) continua aberto: só a bandeja fica sem o estado
                let aberto = estudio_no_ar(porta);
                fora = if aberto { 0 } else { fora + 1 };
                atualizar_bandeja(&app, None, aberto);
                // fora do ar por um minuto: abre de novo (se outro Estúdio subir antes, o novo só confere e sai)
                if fora == 2 {
                    let pasta = app.state::<Pasta>().0.lock().unwrap().clone();
                    if let Some(pasta) = pasta {
                        let _ = iniciar_estudio(&pasta, porta);
                    }
                }
            }
        }
    }
}

// ---------- atualização do app (updater assinado, releases do GitHub) ----------

async fn procurar_versao(app: AppHandle, pedido: bool) {
    let atualizador = match app.updater() {
        Ok(a) => a,
        Err(e) => {
            if pedido {
                avisar(&app, "Atualização do app", &format!("Não deu para procurar: {e}"));
            }
            return;
        }
    };
    match atualizador.check().await {
        Ok(Some(versao)) => {
            avisar(&app, "Versão nova do app", &format!("Instalando a {} (o Estúdio continua aberto)", versao.version));
            match versao.download_and_install(|_, _| {}, || {}).await {
                Ok(()) => app.restart(),
                Err(e) => avisar(&app, "Atualização do app", &format!("Não instalou: {e}")),
            }
        }
        Ok(None) => {
            if pedido {
                avisar(&app, "Atualização do app", "O app já está na versão mais nova.");
            }
        }
        Err(e) => {
            if pedido {
                avisar(&app, "Atualização do app", &format!("Não deu para procurar: {e}"));
            }
        }
    }
}

fn vigiar_versoes(app: AppHandle) {
    if cfg!(debug_assertions) {
        return;
    }
    thread::sleep(Duration::from_secs(90));
    loop {
        tauri::async_runtime::block_on(procurar_versao(app.clone(), false));
        thread::sleep(ATUALIZACAO);
    }
}

// ---------- montagem ----------

fn montar_bandeja(app: &AppHandle) -> tauri::Result<()> {
    let abrir = MenuItem::with_id(app, "abrir", "Abrir o Projeto Canais", true, None::<&str>)?;
    let agendador = MenuItem::with_id(app, "agendador", "Agendador: …", false, None::<&str>)?;
    let proxima = MenuItem::with_id(app, "proxima", "Próxima postagem: …", false, None::<&str>)?;
    let ultima = MenuItem::with_id(app, "ultima", "Última rodada: …", false, None::<&str>)?;
    let versao = MenuItem::with_id(app, "versao", "Procurar versão nova do app", true, None::<&str>)?;
    let sair = MenuItem::with_id(app, "sair", "Sair (o Estúdio continua)", true, None::<&str>)?;
    let menu = Menu::with_items(
        app,
        &[
            &abrir,
            &PredefinedMenuItem::separator(app)?,
            &agendador,
            &proxima,
            &ultima,
            &PredefinedMenuItem::separator(app)?,
            &versao,
            &sair,
        ],
    )?;
    let mut bandeja = TrayIconBuilder::with_id(BANDEJA)
        .tooltip("Projeto Canais")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, evento| match evento.id().as_ref() {
            "abrir" => mostrar(app),
            "versao" => {
                let app = app.clone();
                tauri::async_runtime::spawn(procurar_versao(app, true));
            }
            "sair" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|bandeja, evento| {
            if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = evento {
                mostrar(bandeja.app_handle());
            }
        });
    if let Some(icone) = app.default_window_icon() {
        bandeja = bandeja.icon(icone.clone());
    }
    bandeja.build(app)?;
    app.manage(Itens { agendador, proxima, ultima });
    Ok(())
}

fn main() {
    tauri::Builder::default()
        // um app só: abrir de novo traz a janela que já existe
        .plugin(tauri_plugin_single_instance::init(|app, _args, _pasta| mostrar(app)))
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(Pasta::default())
        .setup(|app| {
            let handle = app.handle().clone();
            let porta = porta();
            let (na_janela, nova_janela) = (handle.clone(), handle.clone());
            WebviewWindowBuilder::new(app, JANELA, WebviewUrl::App("index.html".into()))
                .title("Projeto Canais")
                .inner_size(1280.0, 820.0)
                .min_inner_size(360.0, 560.0)
                .center()
                .on_navigation(move |url| {
                    if interno(url, porta) {
                        return true;
                    }
                    abrir_fora(&na_janela, url);
                    false
                })
                .on_new_window(move |url, _| {
                    abrir_fora(&nova_janela, &url);
                    NewWindowResponse::Deny
                })
                .build()?;
            montar_bandeja(&handle)?;
            let (a, b, c) = (handle.clone(), handle.clone(), handle);
            thread::spawn(move || abrir_estudio(a));
            thread::spawn(move || vigiar(b));
            thread::spawn(move || vigiar_versoes(c));
            Ok(())
        })
        .on_window_event(|w, evento| {
            // fechar a janela só a esconde: a bandeja continua mostrando o agendador e as postagens
            if let WindowEvent::CloseRequested { api, .. } = evento {
                if w.label() == JANELA {
                    api.prevent_close();
                    let _ = w.hide();
                    if !AVISOU_BANDEJA.swap(true, Ordering::SeqCst) {
                        avisar(w.app_handle(), "O Projeto Canais continua aqui", "Ele fica na bandeja, perto do relógio. Para fechar, use Sair no menu do ícone.");
                    }
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("o Projeto Canais não abriu")
        .run(|_app, _evento| {
            #[cfg(target_os = "macos")]
            if let tauri::RunEvent::Reopen { .. } = _evento {
                mostrar(_app);
            }
        });
}

#[cfg(test)]
mod testes {
    use super::*;

    fn url(texto: &str) -> Url {
        Url::parse(texto).unwrap()
    }

    #[test]
    fn so_navega_no_estudio() {
        assert!(interno(&url("http://127.0.0.1:8765/p/x"), 8765));
        assert!(interno(&url("http://tauri.localhost/index.html"), 8765));
        assert!(interno(&url("tauri://localhost/index.html"), 8765));
        assert!(!interno(&url("http://127.0.0.1:9999/"), 8765));
        assert!(!interno(&url("http://localhost:8765/"), 8765));
        assert!(!interno(&url("http://tauri.localhost:8765/"), 8765));
        assert!(!interno(&url("https://github.com/"), 8765));
        assert!(!interno(&url("file:///C:/Windows/"), 8765));
        assert!(!interno(&url("javascript:alert(1)"), 8765));
    }

    #[test]
    fn fora_so_http() {
        assert!(externo(&url("https://github.com/VincFreitas/projeto-canais")));
        assert!(!externo(&url("file:///C:/Windows/system32/cmd.exe")));
        assert!(!externo(&url("ms-settings:privacy")));
        assert!(!externo(&url("javascript:alert(1)")));
    }

    #[test]
    fn avisa_postagem_e_falha() {
        let antes: Value = serde_json::json!({"agendador": {"ligado": true}, "canais": [
            {"id": "a", "nome": "A", "postados": 3, "falha": ""}]});
        let agora: Value = serde_json::json!({"agendador": {"ligado": false, "texto": "x"}, "canais": [
            {"id": "a", "nome": "A", "postados": 4, "ultimo": "Vídeo novo", "falha": "2026-12-19 [Publicar] erro"}]});
        let avisos = novidades(&antes, &agora);
        assert_eq!(avisos.len(), 3);
        assert!(avisos[0].0.contains("postado") && avisos[0].1 == "Vídeo novo");
        assert!(novidades(&agora, &agora).is_empty());
    }

    #[test]
    fn texto_curto() {
        assert_eq!(curto("abc", 5), "abc");
        assert_eq!(curto("abcdef", 4).chars().count(), 4);
    }
}
