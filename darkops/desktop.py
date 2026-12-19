# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""O Projeto Canais como aplicativo instalável (Tauri 2, pasta desktop/; decisão do dono em 2026-12-19).

O app é só a casca: abre o Estúdio (o mesmo Flask, num processo à parte em 127.0.0.1) numa janela própria (WebView2
no Windows, WebKit no macOS e no Linux), põe um ícone na bandeja com o estado do agendador e das postagens, avisa
pelo sistema quando um vídeo sai ou uma etapa falha e se atualiza sozinho pelos releases do GitHub (updater assinado
do Tauri). O Estúdio continua igual no navegador, e as travas dele (Host, Origin e CSP) não mudam: a página do
Estúdio abre na janela como endereço remoto, sem acesso ao IPC do Tauri.

Daqui saem a rota /desktop.json (o que a bandeja mostra), o preparo do Rust (fora do AppData, em dados/apps), a
compilação do instalador e o latest.json do release."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from . import config, sistema
from .seguranca import ocultar

PASTA = config.RAIZ / "desktop"
TAURI = PASTA / "src-tauri"
CONF = TAURI / "tauri.conf.json"
CARGO = TAURI / "Cargo.toml"
ICONES = TAURI / "icons"
APPS = config.RAIZ / "dados" / "apps"
RUST = APPS / "rust"
MINGW = APPS / "mingw"
# a chave que assina as versões novas: fora do Git, cifrada pelo cofre (a pública vai no tauri.conf.json)
CHAVE = config.RAIZ / "credenciais" / "tauri-atualizacao.key"
REPO = "VincFreitas/projeto-canais"
ENDPOINT = f"https://github.com/{REPO}/releases/latest/download/latest.json"
# instalador oficial do Rust (o .sha256 vem do mesmo servidor); no Windows, o alvo GNU com o MinGW abaixo dispensa
# o Visual Studio (que pede administrador e aceite de licença)
RUSTUP = {"windows": "https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-gnu/rustup-init.exe",
          "posix": "https://sh.rustup.rs"}
MINGW_ZIP = ("https://github.com/brechtsanders/winlibs_mingw/releases/download/16.2.0posix-23.1.3-14.0.0-msvcrt-r3/"
             "winlibs-x86_64-posix-seh-gcc-16.2.0-mingw-w64msvcrt-14.0.0-r3.zip",
             "62af32ea58acdea1318ea5dd8eb7017eaee694dd40b269d52a59c769dcfefb82")
# o que vira aviso do sistema: o app compara uma leitura com a anterior
TEXTO_MAX = 180


# ---------- o que a bandeja mostra (/desktop.json) ----------

def _titulo(p, slug: str) -> str:
    for arquivo in sorted(p.publicados.glob(f"*{slug}.json"), reverse=True):
        try:
            return str(json.loads(arquivo.read_text(encoding="utf-8")).get("titulo") or slug)
        except (OSError, ValueError):
            break
    return slug.replace("-", " ")


def _canal(p, proximos) -> dict:
    from . import fila
    try:
        postados = json.loads((p.controle / "estado.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        postados = {}
    ultimo = list(postados)[-1] if isinstance(postados, dict) and postados else ""
    try:
        falha = (fila.falhas(p, ultimas=1) or [""])[-1]
    except (OSError, SystemExit):
        falha = ""
    return {"id": p.id, "nome": p.dados.get("nome") or p.id, "ativo": bool(p.dados.get("ativo", True)),
            "postados": len(postados) if isinstance(postados, dict) else 0,
            "ultimo": _titulo(p, ultimo) if ultimo else "",
            "falha": ocultar(falha)[:TEXTO_MAX], "proximo": (proximos(p, 1) or [""])[0]}


def _quando(texto: str) -> datetime:
    """"dd/mm HH:MM" dos próximos horários como data, com a virada do ano (31/12 vem antes de 01/01)."""
    agora = datetime.now()
    try:
        dia, hora = texto.split()
        d, m = (int(x) for x in dia.split("/"))
        h, mi = (int(x) for x in hora.split(":"))
        data = datetime(agora.year, m, d, h, mi)
    except ValueError:
        return datetime.max
    return data.replace(year=agora.year + 1) if (agora - data).days > 180 else data


def estado(proximos) -> dict:
    """Leitura curta para a bandeja e os avisos do app. `proximos(perfil, n)` dá os próximos horários do canal
    (no fuso do mercado dele). Sem segredo e sem endereço de API: só nomes, contagens e a última falha já limpa."""
    from . import __version__
    from .perfis import listar
    try:
        from . import agendador
        situacao = agendador.situacao()
    except ImportError:  # versão do projeto ainda sem o agendador próprio
        situacao = {}
    ultima = situacao.get("ultima") or {}
    canais = [_canal(p, proximos) for p in listar()]
    proxima = min(((c["proximo"], c["nome"]) for c in canais if c["ativo"] and c["proximo"]),
                  key=lambda par: _quando(par[0]), default=("", ""))
    return {"versao": __version__, "pasta": str(config.RAIZ),
            "agendador": {"ligado": bool(situacao.get("ligado")), "texto": situacao.get("texto", ""),
                          "ultima": {"resultado": ultima.get("resultado", ""), "fim": ultima.get("fim", ""),
                                     "texto": ocultar(str(ultima.get("texto", "")))[:TEXTO_MAX]}},
            "proxima": {"quando": proxima[0], "canal": proxima[1]}, "canais": canais}


# ---------- Rust e MinGW (só para compilar o app; quem instala pelo release não precisa) ----------

def ambiente() -> dict:
    """Ambiente com o Rust do projeto (dados/apps/rust), o MinGW no Windows e o Node do projeto na frente do PATH."""
    from .apps import env_node
    env = env_node()
    caminhos = []
    if (RUST / "cargo").exists():
        env["RUSTUP_HOME"], env["CARGO_HOME"] = str(RUST / "rustup"), str(RUST / "cargo")
        caminhos.append(RUST / "cargo" / "bin")
    if sistema.WINDOWS and (MINGW / "bin").exists():
        caminhos.append(MINGW / "bin")
    env["PATH"] = os.pathsep.join([*map(str, caminhos), env.get("PATH", "")])
    return env


def _baixar(url: str, destino: Path, sha256: str | None = None) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    pedido = urllib.request.Request(url, headers={"User-Agent": "projeto-canais"})
    with urllib.request.urlopen(pedido, timeout=600) as r, destino.open("wb") as f:
        shutil.copyfileobj(r, f)
    if sha256 and hashlib.sha256(destino.read_bytes()).hexdigest() != sha256:
        destino.unlink(missing_ok=True)
        raise SystemExit(f"o SHA-256 de {destino.name} não confere; nada foi instalado")
    return destino


def _cargo() -> Path | None:
    achado = RUST / "cargo" / "bin" / sistema.exe("cargo")
    return achado if achado.exists() else (Path(p) if (p := shutil.which("cargo")) else None)


def preparar() -> list[str]:
    """Rust em dados/apps/rust (sem mexer no PATH do usuário nem no AppData), o MinGW no Windows e o CLI do Tauri
    em desktop/node_modules (npm ci, nunca -g)."""
    feito = []
    if not _cargo():
        pasta = APPS / "instaladores"
        env = {**os.environ, "RUSTUP_HOME": str(RUST / "rustup"), "CARGO_HOME": str(RUST / "cargo")}
        if sistema.WINDOWS:
            soma = urllib.request.urlopen(RUSTUP["windows"] + ".sha256", timeout=60).read().decode()[:64]
            init = _baixar(RUSTUP["windows"], pasta / "rustup-init.exe", soma)
            comando = [str(init), "-y", "--default-host", "x86_64-pc-windows-gnu"]
        else:
            init = _baixar(RUSTUP["posix"], pasta / "rustup-init.sh")
            comando = ["sh", str(init), "-y"]
        subprocess.run([*comando, "--profile", "minimal", "--no-modify-path"], env=env, check=True,
                       capture_output=True, **sistema.sem_janela())
        feito.append("Rust instalado em dados/apps/rust")
    if sistema.WINDOWS and not (MINGW / "bin" / "gcc.exe").exists():
        arquivo = _baixar(MINGW_ZIP[0], APPS / "instaladores" / "mingw.zip", MINGW_ZIP[1])
        temporario = APPS / "mingw-tmp"
        shutil.rmtree(temporario, ignore_errors=True)
        with zipfile.ZipFile(arquivo) as z:
            z.extractall(temporario)
        shutil.rmtree(MINGW, ignore_errors=True)
        (temporario / "mingw64").rename(MINGW)
        shutil.rmtree(temporario, ignore_errors=True)
        feito.append("MinGW instalado em dados/apps/mingw")
    npm = sistema.npm()
    if not npm:
        raise SystemExit("falta o npm do Node.js (rode: python -m darkops instalar-apps)")
    _rodar([npm, "ci", "--no-audit", "--no-fund", "--loglevel=error"], PASTA)
    feito.append("CLI do Tauri em desktop/node_modules")
    return feito


def _rodar(comando: list[str], pasta: Path, env: dict | None = None, timeout: int = 3600) -> str:
    proc = subprocess.run(comando, cwd=pasta, env=env or ambiente(), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, **sistema.sem_janela())
    if proc.returncode != 0:
        raise SystemExit(f"{Path(comando[0]).name} falhou: {ocultar((proc.stderr or proc.stdout).strip()[-1500:])}")
    return proc.stdout


# ---------- versão, ícones e chave ----------

def sincronizar_versao() -> str:
    """A versão do app é a do Projeto Canais (darkops.__version__): tauri.conf.json, Cargo.toml e package.json."""
    from . import __version__
    conf = json.loads(CONF.read_text(encoding="utf-8"))
    if conf.get("version") != __version__:
        conf["version"] = __version__
        CONF.write_text(json.dumps(conf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    texto = CARGO.read_text(encoding="utf-8")
    novo = re.sub(r'(?m)^version = "[^"]+"', f'version = "{__version__}"', texto, count=1)
    if novo != texto:
        CARGO.write_text(novo, encoding="utf-8")
    pacote = PASTA / "package.json"
    dados = json.loads(pacote.read_text(encoding="utf-8"))
    if dados.get("version") != __version__:
        dados["version"] = __version__
        pacote.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return __version__


def _tauri() -> list[str]:
    local = PASTA / "node_modules" / ".bin" / sistema.cmd("tauri")
    if not local.exists():
        raise SystemExit("falta o CLI do Tauri: rode python -m darkops desktop --preparar")
    return [str(local)]


def icones() -> Path:
    """Ícones do app (Windows, macOS e Linux) a partir da logo (app.LOGO_ESTRELA no quadrado #ffc400)."""
    from .app import logo_imagem
    fonte = PASTA / "logo-1024.png"
    logo_imagem(1024).save(fonte)
    try:
        _rodar([*_tauri(), "icon", str(fonte), "-o", str(ICONES)], PASTA, timeout=600)
    finally:
        fonte.unlink(missing_ok=True)
    return ICONES


def chave_publica() -> str:
    return str(json.loads(CONF.read_text(encoding="utf-8")).get("plugins", {}).get("updater", {}).get("pubkey", ""))


def gerar_chave() -> str:
    """Par de chaves do updater: a privada fica em credenciais/ (cifrada pelo cofre, fora do Git) e a pública vai no
    tauri.conf.json. Nunca troque a chave depois do primeiro release: os apps instalados só aceitam a antiga."""
    from . import cofre
    if CHAVE.exists():
        return "a chave já existe"
    temporario = config.RAIZ / "dados" / "tauri-chave-tmp"
    shutil.rmtree(temporario, ignore_errors=True)
    temporario.mkdir(parents=True)
    try:
        _rodar([*_tauri(), "signer", "generate", "--ci", "-w", str(temporario / "chave")], PASTA, timeout=300)
        privada = (temporario / "chave").read_text(encoding="utf-8").strip()
        publica = (temporario / "chave.pub").read_text(encoding="utf-8").strip()
    finally:
        shutil.rmtree(temporario, ignore_errors=True)
    CHAVE.parent.mkdir(parents=True, exist_ok=True)
    cofre.gravar(CHAVE, privada)
    conf = json.loads(CONF.read_text(encoding="utf-8"))
    conf.setdefault("plugins", {}).setdefault("updater", {})["pubkey"] = publica
    CONF.write_text(json.dumps(conf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "chave criada: a privada em credenciais/ (guarde uma cópia), a pública no tauri.conf.json"


# ---------- compilar ----------

def pacotes_padrao() -> list[str]:
    if sistema.WINDOWS:
        return ["nsis"]  # o MSI sai no GitHub Actions (o WiX local pede o VBScript do Windows)
    return ["app", "dmg"] if sistema.MACOS else ["deb", "appimage"]


def compilar(pacotes: list[str] | None = None) -> list[Path]:
    """Compila o app e o instalador. Com a chave em credenciais/, também assina a versão para o updater."""
    from . import cofre
    sincronizar_versao()
    env = ambiente()
    if CHAVE.exists():
        env["TAURI_SIGNING_PRIVATE_KEY"] = cofre.ler(CHAVE).strip()
        env["TAURI_SIGNING_PRIVATE_KEY_PASSWORD"] = ""
    comando = [*_tauri(), "build", "--bundles", ",".join(pacotes or pacotes_padrao())]
    if sistema.WINDOWS:
        comando += ["--target", "x86_64-pc-windows-gnu"]
    if not CHAVE.exists():  # sem a chave, compila sem os arquivos do updater (teste local)
        comando += ["--config", json.dumps({"bundle": {"createUpdaterArtifacts": False}})]
    _rodar(comando, PASTA, env=env, timeout=7200)
    alvo = TAURI / "target"
    return sorted(p for p in alvo.glob("**/release/bundle/*/*") if p.is_file() and p.suffix != ".sig")


def instaladores() -> list[Path]:
    return sorted(p for p in (TAURI / "target").glob("**/release/bundle/*/*")
                  if p.is_file() and p.suffix in (".exe", ".msi", ".dmg", ".deb", ".AppImage"))


# ---------- release: latest.json do updater (em desktop_release.py, que o GitHub Actions roda sem o resto) ----------

from .desktop_release import PLATAFORMAS, latest_json  # noqa: E402,F401


def enviar_chave(repo: str = REPO) -> str:
    """Põe a chave privada no segredo TAURI_SIGNING_PRIVATE_KEY do repositório pelo gh (entrada padrão, nunca na
    tela nem em argumento), para o workflow desktop.yml assinar os releases."""
    from . import cofre
    if not CHAVE.exists():
        raise SystemExit("falta a chave: rode python -m darkops desktop --chave")
    gh = shutil.which("gh")
    if not gh:
        raise SystemExit("falta o GitHub CLI (gh) com login feito")
    proc = subprocess.run([gh, "secret", "set", "TAURI_SIGNING_PRIVATE_KEY", "--repo", repo],
                          input=cofre.ler(CHAVE).strip(), capture_output=True, text=True, timeout=120,
                          **sistema.sem_janela())
    if proc.returncode != 0:
        raise SystemExit(f"gh secret set falhou: {ocultar((proc.stderr or proc.stdout).strip()[-300:])}")
    return f"segredo TAURI_SIGNING_PRIVATE_KEY gravado em {repo}"


def chave_em_base64(texto: str) -> bool:
    """A chave pública do minisign que o Tauri usa vem em base64 (confere o formato, sem abrir o conteúdo)."""
    try:
        return b"untrusted comment" in base64.b64decode(texto, validate=True)
    except (ValueError, TypeError):
        return False
