# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""O que muda entre Windows, macOS e Linux, num lugar só.

Todo o resto do código pergunta aqui: nome de executável (.exe ou não), o Python do .venv, como rodar um programa
sem abrir janela de terminal, como abrir um arquivo ou endereço, onde fica a pasta Downloads e onde o sistema guarda
os dados do usuário. Assim o app roda igual nos três sistemas sem `if os.name` espalhado."""
from __future__ import annotations

import contextlib
import os
import platform
import re
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

WINDOWS = os.name == "nt"
MACOS = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
NOME = "Windows" if WINDOWS else "macOS" if MACOS else "Linux" if LINUX else platform.system() or "outro"


def exe(nome: str) -> str:
    """Nome do executável neste sistema: ffmpeg.exe no Windows, ffmpeg no resto."""
    return f"{nome}.exe" if WINDOWS and not nome.lower().endswith((".exe", ".cmd", ".bat")) else nome


def cmd(nome: str) -> str:
    """Programa de linha de comando do Node (npm, npx): npm.cmd no Windows, npm no resto."""
    return f"{nome}.cmd" if WINDOWS else nome


def venv_python(raiz: Path) -> Path:
    """O Python do ambiente do projeto (.venv)."""
    return raiz / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def sem_janela() -> dict:
    """Argumentos do subprocess para não abrir janela de terminal (só o Windows abre)."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


_NOVO_CONSOLE, _SOLTO, _SEM_JANELA = 0x10, 0x08, 0x08000000  # CREATE_NEW_CONSOLE, DETACHED_PROCESS, CREATE_NO_WINDOW


def _com_janela_escondida(args: tuple, kw: dict) -> dict:
    """Os argumentos de um Popen com CREATE_NO_WINDOW, a menos que a chamada já escolha o próprio console."""
    if len(args) > 13:  # creationflags veio pela posição: a chamada já decidiu
        return kw
    flags = kw.get("creationflags") or 0
    if flags & (_NOVO_CONSOLE | _SOLTO | _SEM_JANELA):
        return kw
    return {**kw, "creationflags": flags | _SEM_JANELA}


def esconder_janelas() -> None:
    """Sem terminal (o Estúdio e as rotinas rodam no pythonw), cada programa de terminal que o app chama (node,
    ffmpeg, powershell, python) ganhava uma janela nova do Windows, e uma rotina piscava várias na tela. Num processo
    sem console, todo processo filho sai com CREATE_NO_WINDOW. Com terminal (dark.ps1) ou console escondido nada muda:
    os filhos usam o mesmo console e a saída continua nele."""
    if not WINDOWS or getattr(subprocess.Popen, "_sem_janela", False):
        return
    import ctypes
    try:
        if ctypes.windll.kernel32.GetConsoleCP():  # tem console (visível ou escondido): os filhos usam o mesmo
            return
    except (AttributeError, OSError):
        return
    original = subprocess.Popen.__init__

    def __init__(self, *args, **kw):
        original(self, *args, **_com_janela_escondida(args, kw))

    setattr(subprocess.Popen, "__init__", __init__)
    setattr(subprocess.Popen, "_sem_janela", True)


def em_segundo_plano() -> dict:
    """Argumentos para um processo que continua depois que este fecha, sem janela."""
    if WINDOWS:
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def npm() -> str | None:
    """O npm do Node portátil do projeto, ou o do sistema."""
    from . import apps
    local = apps.NODE / ("npm.cmd" if WINDOWS else "bin/npm")
    return str(local) if local.exists() else shutil.which(cmd("npm")) or shutil.which("npm")


def abrir(alvo: str | Path) -> None:
    """Abre um arquivo, pasta ou endereço com o programa padrão do sistema."""
    alvo = str(alvo)
    if alvo.startswith(("http://", "https://")):
        webbrowser.open(alvo)
    elif WINDOWS:
        os.startfile(alvo)  # noqa: S606 — caminho do próprio app
    else:
        subprocess.Popen(["open" if MACOS else "xdg-open", alvo], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)


def pastas_downloads() -> list[Path]:
    """A pasta Downloads de verdade (no Windows pode ter sido movida) e a padrão em ~/Downloads."""
    pastas = []
    if WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as chave:
                valor, _ = winreg.QueryValueEx(chave, "{374DE290-123F-4565-9164-39C4925E467B}")
                pastas.append(Path(os.path.expandvars(valor)))
        except OSError:
            pass
    elif LINUX:  # xdg-user-dirs: a pasta pode ter outro nome (Transferências, Downloads...)
        try:
            r = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5)
            if r.stdout.strip():
                pastas.append(Path(r.stdout.strip()))
        except (OSError, subprocess.SubprocessError):
            pass
    pastas.append(Path.home() / "Downloads")
    vistas, saida = set(), []
    for p in pastas:
        chave = str(p).lower() if WINDOWS else str(p)
        if chave not in vistas and p.is_dir():
            vistas.add(chave)
            saida.append(p)
    return saida


def pasta_usuario() -> Path:
    """Onde o app guarda o que não pode ir junto com a pasta do projeto (a chave do cofre no Linux sem chaveiro)."""
    if WINDOWS:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif MACOS:
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "projeto-canais"


def arquitetura() -> str:
    """x64 ou arm64, no formato dos downloads do Node e do ffmpeg."""
    m = platform.machine().lower()
    return "arm64" if m in ("arm64", "aarch64") else "x64"


def ligado_desde() -> float:
    """Quando o computador ligou (segundos desde 1970), ou 0 se não der para saber."""
    import time
    try:
        if WINDOWS:
            import ctypes
            ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_uint64
            return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000
        if MACOS:
            saida = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True).stdout
            return float(saida.split("sec =")[1].split(",")[0])
        return time.time() - float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError, AttributeError):
        return 0.0


def env_sem_segredos() -> dict:
    """O ambiente deste processo sem as chaves e tokens do .env, para programas que não precisam deles (o Claude
    Code das tarefas automáticas lê páginas e comentários de fora; se for enganado, não tem segredo para vazar)."""
    from .cofre import segredo_env
    return {k: v for k, v in os.environ.items()
            if not segredo_env(k) or k.startswith(("ANTHROPIC_", "CLAUDE_"))}


def nuvem_ci() -> bool:
    """Rodando no GitHub Actions (a nuvem do app ou os testes do repositório)."""
    return os.environ.get("GITHUB_ACTIONS") == "true"


def python_sem_janela(raiz: Path) -> Path:
    """O Python do .venv que não abre janela de terminal: pythonw.exe no Windows, o python de sempre no resto."""
    python = venv_python(raiz)
    if WINDOWS and python.with_name("pythonw.exe").exists():
        return python.with_name("pythonw.exe")
    return python if python.exists() else Path(sys.executable)


@contextlib.contextmanager
def trava_exclusiva(caminho: Path):
    """Trava de arquivo do próprio sistema (msvcrt no Windows, flock no resto): entrega True para quem pegou e
    False se outro processo já tem. Se o processo morrer, o sistema solta a trava sozinho (nada fica preso)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    arquivo = open(caminho, "a+b")  # noqa: SIM115 — fica aberto enquanto a trava vale
    pegou = False
    try:
        try:
            if WINDOWS:
                import msvcrt
                arquivo.seek(0)
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            pegou = True
        except OSError:
            pegou = False
        yield pegou
    finally:
        if pegou:
            try:
                if WINDOWS:
                    import msvcrt
                    arquivo.seek(0)
                    msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        arquivo.close()


# ---------- tarefa periódica do sistema (roda com o app fechado) ----------
# Windows: Agendador de Tarefas, só do usuário, sem administrador e sem janela (pythonw). Linux: crontab do usuário.
# macOS: LaunchAgent do usuário. Sempre a pasta do projeto como pasta de trabalho.

def _slug(nome: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")


def _plist(nome: str) -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"com.{_slug(nome)}.plist"


def _xml_tarefa(programa: Path, argumentos: list[str], pasta: Path, a_cada_min: int, descricao: str) -> str:
    from xml.sax.saxutils import escape
    args = subprocess.list2cmdline(argumentos)
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Author>Projeto Canais</Author><Description>{escape(descricao)}</Description></RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <Repetition><Interval>PT{int(a_cada_min)}M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
      <StartBoundary>2026-01-01T00:00:00</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>Parallel</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT8H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(programa))}</Command>
      <Arguments>{escape(args)}</Arguments>
      <WorkingDirectory>{escape(str(pasta))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def tarefa_periodica_instalar(nome: str, programa: Path, argumentos: list[str], pasta: Path, a_cada_min: int = 5,
                              descricao: str = "") -> str:
    """Instala (ou troca) uma tarefa do usuário que roda `programa argumentos` a cada `a_cada_min` minutos, com
    `pasta` como pasta de trabalho, sem janela. Devolve onde ficou."""
    if WINDOWS:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "tarefa.xml"
            xml.write_text(_xml_tarefa(programa, argumentos, pasta, a_cada_min, descricao), encoding="utf-16")
            r = subprocess.run(["schtasks", "/Create", "/TN", nome, "/XML", str(xml), "/F"], capture_output=True,
                               text=True, errors="replace", **sem_janela())
        if r.returncode != 0:
            raise SystemExit(f"o Agendador de Tarefas recusou: {(r.stdout + r.stderr).strip()[-300:]}")
        return f"Agendador de Tarefas do Windows: {nome}"
    import shlex
    if MACOS:
        destino = _plist(nome)
        rotulo = f"com.{_slug(nome)}"
        argumentos_xml = "".join(f"<string>{_escape_xml(c)}</string>" for c in [str(programa), *argumentos])
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
            f"<key>Label</key><string>{rotulo}</string>"
            f"<key>ProgramArguments</key><array>{argumentos_xml}</array>"
            f"<key>WorkingDirectory</key><string>{_escape_xml(str(pasta))}</string>"
            f"<key>StartInterval</key><integer>{int(a_cada_min) * 60}</integer>"
            "<key>RunAtLoad</key><true/>"
            "<key>StandardOutPath</key><string>/dev/null</string><key>StandardErrorPath</key><string>/dev/null</string>"
            "</dict></plist>\n", encoding="utf-8")
        alvo = f"gui/{os.getuid()}"
        subprocess.run(["launchctl", "bootout", alvo, str(destino)], capture_output=True)
        r = subprocess.run(["launchctl", "bootstrap", alvo, str(destino)], capture_output=True, text=True)
        if r.returncode != 0:  # macOS antigo
            subprocess.run(["launchctl", "load", "-w", str(destino)], capture_output=True)
        return f"LaunchAgent: {destino}"
    if not shutil.which("crontab"):
        raise SystemExit("este Linux não tem o cron (crontab): instale o pacote cron e rode de novo")
    marca = f"# projeto-canais:{_slug(nome)}"
    linha = (f"*/{int(a_cada_min)} * * * * cd {shlex.quote(str(pasta))} && "
             f"{' '.join(shlex.quote(c) for c in [str(programa), *argumentos])} >/dev/null 2>&1 {marca}")
    linhas = [x for x in _crontab().splitlines() if marca not in x] + [linha]
    r = subprocess.run(["crontab", "-"], input="\n".join(linhas) + "\n", capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"o cron recusou: {(r.stdout + r.stderr).strip()[-300:]}")
    return "crontab do usuário"


def _escape_xml(texto: str) -> str:
    from xml.sax.saxutils import escape
    return escape(texto)


def _crontab() -> str:
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    except OSError:
        return ""
    return r.stdout if r.returncode == 0 else ""  # sem crontab ainda: "no crontab for ..."


def tarefa_periodica_existe(nome: str) -> bool:
    if WINDOWS:
        try:
            r = subprocess.run(["schtasks", "/Query", "/TN", nome], capture_output=True, text=True, errors="replace",
                               timeout=20, **sem_janela())
        except (OSError, subprocess.SubprocessError):
            return False
        return r.returncode == 0
    if MACOS:
        return _plist(nome).exists()
    return f"# projeto-canais:{_slug(nome)}" in _crontab()


def tarefa_periodica_remover(nome: str) -> bool:
    """Tira a tarefa (True se havia uma)."""
    if not tarefa_periodica_existe(nome):
        return False
    if WINDOWS:
        subprocess.run(["schtasks", "/Delete", "/TN", nome, "/F"], capture_output=True, **sem_janela())
    elif MACOS:
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(_plist(nome))], capture_output=True)
        _plist(nome).unlink(missing_ok=True)
    else:
        marca = f"# projeto-canais:{_slug(nome)}"
        linhas = [x for x in _crontab().splitlines() if marca not in x]
        subprocess.run(["crontab", "-"], input="\n".join(linhas) + ("\n" if linhas else ""), capture_output=True, text=True)
    return True
