# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Agendador próprio do Projeto Canais, no lugar do n8n (decisão do dono em 2026-11-18: a licença do n8n não é
aberta e ele já deixou canais sem postar; a 2.47 caía ao abrir de novo e o "Execute Once" do 2.x parou a Pulga).

  python -m darkops agendador --rodar            uma passada: roda o que venceu (a tarefa do sistema e o Estúdio usam)
  python -m darkops agendador --rodada postagem  roda uma rodada agora (teste: DARKOPS_SIMULAR=1)
  python -m darkops agendador --instalar | --remover | --status
  python -m darkops agendador --trocar-n8n       instala a tarefa, desliga o n8n antigo e tira o início dele

Rodadas (as mesmas do workflow do n8n, nos mesmos horários):
- postagem, a cada 30 min (:00 e :30): cada canal ativo com um horário de postar ainda sem post (no fuso do mercado
  dele, até nuvem.JANELA_SLOT_H depois) posta o próximo aprovado: fila-proximo, fila-produzir, publicar-youtube,
  publicar-instagram, fila-concluir e, no fim, leva --se-faltar --fundo. Um canal por vez, na ordem de
  perfis.listar(); a falha de um canal vira registrar-falha (com o nome da etapa) e o próximo canal segue;
- comentarios, a cada 3 horas (:15): comentarios --todos;
- aprender, todo dia às 20h: aprender;
- rotinas, todo dia às 3h: rotinas --vencidas (perto de um horário de postar, fica para a passada seguinte);
- whatsapp, às 21h: o resumo do dia, só com o WhatsApp ligado.
As rodadas gerais seguem o horário de Brasília (o n8n rodava em America/Sao_Paulo); a postagem, o fuso de cada canal.

Quem chama: o laço do Estúdio (a cada minuto, com ele aberto) e uma tarefa do sistema a cada A_CADA_MIN minutos
(Agendador de Tarefas no Windows, cron no Linux, launchd no macOS; sistema.tarefa_periodica_*), as duas com
`python -m darkops agendador --rodar` sem janela. Horário perdido com o PC desligado ou dormindo roda uma vez na
passada seguinte. Cada rodada tem uma trava do sistema (sistema.trava_exclusiva): duas passadas nunca rodam a mesma
rodada ao mesmo tempo. As travas da postagem continuam as de sempre, compartilhadas com a nuvem: slots.json e
estado.json, nuvem.reservar_slot, nuvem.postando_agora e a janela de 6 h. Cada passo da postagem é o mesmo comando
da CLI que o n8n chamava, num processo próprio: um erro num passo não derruba o agendador nem o Estúdio.

Migração sem perder post: enquanto o n8n antigo estiver de pé neste PC com o workflow de postagem ligado, ele
continua postando e o agendador só espera (nada sai duas vezes). `--trocar-n8n` (ou o botão em Conexões) instala a
tarefa do sistema primeiro e só então desliga o n8n e guarda o atalho de início dele em dados/n8n-aposentado/; o
n8n instalado e os dados dele ficam onde estão."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import config, sistema
from .seguranca import ocultar

PASTA = config.RAIZ / "dados" / "agendador"
REGISTRO = PASTA / "registro.log"
APOSENTADO = config.RAIZ / "dados" / "n8n-aposentado"
BRASILIA = ZoneInfo("America/Sao_Paulo")
TAREFA = "Projeto Canais - agendador"
A_CADA_MIN = 5
RODADAS = {
    "postagem": {"titulo": "Postagem (12h e 19h no fuso de cada canal)", "horas": tuple(range(24)), "minutos": (0, 30)},
    "comentarios": {"titulo": "Comentários: ler e rascunhar", "horas": tuple(range(0, 24, 3)), "minutos": (15,)},
    "aprender": {"titulo": "Aprender com o que funcionou", "horas": (20,), "minutos": (0,)},
    "rotinas": {"titulo": "Rotinas: integridade, atualizações e ferramentas", "horas": (3,), "minutos": (0,)},
    "whatsapp": {"titulo": "Resumo do dia no WhatsApp", "horas": (21,), "minutos": (0,)},
}
DO_N8N = {"postagem", "comentarios", "aprender", "rotinas"}  # o que o workflow antigo do n8n também roda
# as etapas da postagem têm os nomes dos nós do workflow antigo: o falhas.log, o histórico e o WhatsApp seguem iguais
ETAPAS = (("Produzir vídeo", "fila-produzir"), ("Publicar no YouTube", "publicar-youtube"),
          ("Publicar no Instagram", "publicar-instagram"), ("Registrar publicação", "fila-concluir"))
TEMPO_MAX_S = {"fila-proximo": 15 * 60, "fila-produzir": 3 * 3600, "publicar-youtube": 3600, "publicar-instagram": 3600,
               "fila-concluir": 15 * 60, "registrar-falha": 5 * 60, "leva": 10 * 60, "comentarios": 2 * 3600,
               "aprender": 2 * 3600, "rotinas": 6 * 3600, "whatsapp": 10 * 60}
ID_POSTAGEM_N8N = "516k0cfwhvZqU0cp"  # o "id" de n8n/workflow.modelo.json no n8n antigo do PC


# ---------- quando cada rodada vence ----------

def marco(nome: str, agora: datetime | None = None) -> datetime:
    """O último horário da rodada que já chegou, em Brasília."""
    r = RODADAS[nome]
    agora = (agora or datetime.now(BRASILIA)).astimezone(BRASILIA)
    for dias in range(3):
        dia = agora.date() - timedelta(days=dias)
        passados = [m for m in (datetime(dia.year, dia.month, dia.day, h, mi, tzinfo=BRASILIA)
                                for h in r["horas"] for mi in r["minutos"]) if m <= agora]
        if passados:
            return max(passados)
    raise ValueError(f"rodada sem horário: {nome}")


def _arquivo(nome: str) -> Path:
    return PASTA / f"{nome}.json"


def estado(nome: str) -> dict:
    try:
        return json.loads(_arquivo(nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar(nome: str, dados: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    temp = _arquivo(nome).with_suffix(".tmp")
    temp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(_arquivo(nome))


def aplicavel(nome: str) -> bool:
    if nome == "whatsapp":
        from . import whatsapp
        return whatsapp.configurado()
    return True


def _atendido(nome: str, agora: datetime | None = None) -> bool:
    """A rodada já rodou (ou foi tentada) no horário da vez? Sem registro nenhum, a postagem confere já e as outras
    esperam o próximo horário delas (o agendador recém-ligado não dispara tudo de uma vez)."""
    e = estado(nome)
    try:
        if e.get("tentar_depois") and datetime.fromisoformat(e["tentar_depois"]) > (agora or datetime.now(BRASILIA)):
            return True  # adiada há pouco (perto de postar): não dispara uma passada por minuto à toa
        return datetime.fromisoformat(e["marco"]) >= marco(nome, agora)
    except (KeyError, ValueError, TypeError):
        if nome == "postagem":
            return False
        _gravar(nome, {"marco": marco(nome, agora).isoformat(), "resultado": "inicio",
                       "texto": "agendador ligado: roda no próximo horário"})
        return True


def vencidas(agora: datetime | None = None) -> list[str]:
    """As rodadas cujo horário chegou e ainda não rodaram, na ordem de RODADAS (a postagem primeiro)."""
    return [n for n in RODADAS if aplicavel(n) and not _atendido(n, agora)]


def livre(nome: str) -> bool:
    """Nenhuma passada está rodando esta rodada agora."""
    with sistema.trava_exclusiva(PASTA / f"{nome}.trava") as pegou:
        return pegou


# ---------- o n8n antigo (só para a migração: o app não liga mais o n8n) ----------

def _n8n_workflow_ativo() -> bool:
    """O workflow de postagem está ligado no banco do n8n antigo deste PC?"""
    import sqlite3
    banco = Path(os.environ.get("N8N_USER_FOLDER") or Path.home()) / ".n8n" / "database.sqlite"
    if not banco.exists():
        return False
    try:
        con = sqlite3.connect(f"file:{banco}?mode=ro", uri=True, timeout=2)
        try:
            linha = con.execute("select active from workflow_entity where id = ?", (ID_POSTAGEM_N8N,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return False
    return bool(linha and linha[0])


def _n8n_escutando() -> bool:
    """Alguém escuta na porta do n8n (5678). Mais firme que o /healthz, que demora a responder com o n8n ocupado."""
    import socket
    with socket.socket() as teste:
        teste.settimeout(0.5)
        return teste.connect_ex(("127.0.0.1", 5678)) == 0


def n8n_cuida() -> bool:
    """O n8n antigo ainda posta neste PC: não foi aposentado, está de pé e com o workflow de postagem ligado."""
    from .app import ler
    if ler().get("n8n_aposentado") or not _n8n_escutando():
        return False
    return _n8n_workflow_ativo()


# ---------- uma rodada ----------

def _registrar(texto: str) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    try:
        if REGISTRO.exists() and REGISTRO.stat().st_size > 1_000_000:
            REGISTRO.replace(REGISTRO.with_suffix(".log.1"))
        with REGISTRO.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {ocultar(texto)}\n")
    except OSError:
        pass


def _resultado(saida: str) -> dict:
    """A última linha RESULTADO {...} que a CLI imprime (a mesma que o n8n lia)."""
    for linha in reversed((saida or "").splitlines()):
        if linha.startswith("RESULTADO "):
            try:
                return json.loads(linha[10:])
            except ValueError:
                return {}
    return {}


def _cli(pid: str | None, *args: str) -> tuple[bool, str, dict]:
    """Roda `python -m darkops [--perfil pid] args` num processo próprio, sem janela. (deu certo?, saída, RESULTADO)"""
    comando = [sys.executable, "-m", "darkops", *(["--perfil", pid] if pid else []), *args]
    tempo = TEMPO_MAX_S.get(args[0], 3600)
    try:
        proc = subprocess.run(comando, cwd=config.RAIZ, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=tempo, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                              **sistema.sem_janela())
    except subprocess.TimeoutExpired:
        texto = f"{args[0]} passou de {tempo // 60} min e foi interrompido"
        _registrar(f"{pid or '-'} {args[0]}: {texto}")
        return False, texto, {}
    except OSError as erro:
        return False, str(erro), {}
    saida = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    ultima = next((x for x in reversed(saida.strip().splitlines()) if x.strip()), "")
    _registrar(f"{pid or '-'} {args[0]}: {'ok' if proc.returncode == 0 else f'erro {proc.returncode}'} · {ultima[-200:]}")
    return proc.returncode == 0, saida, _resultado(proc.stdout)


def _mensagem(saida: str) -> str:
    """A mensagem de erro do jeito que o n8n mandava ao registrar-falha: sem caracteres de shell e até 300 letras."""
    texto = " ".join(x.strip() for x in (saida or "").strip().splitlines()[-4:]) or "erro sem mensagem"
    for c in "\"%&|<>^$`'!\r\n":
        texto = texto.replace(c, " ")
    return ocultar(texto.replace("\\", "/"))[-300:]


def _falha(pid: str, etapa: str, saida: str) -> None:
    _cli(pid, "registrar-falha", "--etapa", etapa, "--mensagem", _mensagem(saida))


def _roteiro_seguro(caminho: str) -> bool:
    """O roteiro que o fila-proximo devolveu fica dentro da pasta de perfis do projeto."""
    try:
        return Path(caminho).resolve().is_relative_to((config.RAIZ / "perfis").resolve())
    except (OSError, ValueError):
        return False


def postar_canal(pid: str) -> tuple[bool, str]:
    """O caminho do workflow antigo para um canal. (deu certo?, o que aconteceu)"""
    ok, saida, res = _cli(pid, "fila-proximo")
    if not ok or not res:
        _falha(pid, "Próximo da fila", saida if not ok else f"saída sem RESULTADO: {saida[-300:]}")
        return False, "falhou em Próximo da fila"
    if res.get("vazia"):
        quem = res.get("atendido_por")
        return True, f"nada para postar ({quem})" if quem else "nada para postar"
    roteiro = str(res.get("roteiro") or "")
    if not _roteiro_seguro(roteiro):
        _falha(pid, "Próximo da fila", f"roteiro fora da pasta de perfis: {roteiro}")
        return False, "falhou em Próximo da fila"
    for etapa, comando in ETAPAS:
        ok, saida, _ = _cli(pid, comando, roteiro)
        if not ok:
            _falha(pid, etapa, saida)
            return False, f"falhou em {etapa}"
    _cli(pid, "leva", "--se-faltar", "--fundo")  # reabastecer a fila: um erro aqui não desfaz a postagem
    return True, f"postado: {Path(roteiro).stem}"


def _postagem() -> tuple[str, str]:
    from .nuvem import slot_pendente
    from .perfis import listar
    canais = [p for p in listar() if p.dados.get("ativo") and slot_pendente(p)]
    if not canais:
        return "feito", "nenhum canal com horário de postar agora"
    resultados = [(p.id, *postar_canal(p.id)) for p in canais]  # um canal por vez, na ordem de sempre
    texto = "; ".join(f"{pid}: {o_que}" for pid, _, o_que in resultados)
    return ("feito" if all(ok for _, ok, _ in resultados) else "erro"), texto


def _comando(*args: str) -> tuple[str, str]:
    ok, saida, _ = _cli(None, *args)
    ultima = next((x for x in reversed(saida.strip().splitlines()) if x.strip()), "")
    return ("feito" if ok else "erro"), ocultar(ultima)[-300:] or ("pronto" if ok else "erro sem mensagem")


def _rotinas() -> tuple[str, str]:
    from . import rotinas
    if rotinas._perto_de_postar():  # manutenção nunca perto de um horário de postar
        return "adiado", "perto de um horário de postar: fica para a próxima passada"
    return _comando("rotinas", "--vencidas")


EXECUTAR = {
    "postagem": _postagem,
    "comentarios": lambda: _comando("comentarios", "--todos"),
    "aprender": lambda: _comando("aprender"),
    "rotinas": _rotinas,
    "whatsapp": lambda: _comando("whatsapp", "resumo"),
}


def rodar(nome: str, forcar: bool = False) -> dict:
    """Roda uma rodada (com a trava dela). `forcar`: roda mesmo fora do horário (teste ou o botão do Estúdio)."""
    if nome not in RODADAS:
        raise SystemExit(f"rodada desconhecida: {nome} (use {', '.join(RODADAS)})")
    with sistema.trava_exclusiva(PASTA / f"{nome}.trava") as pegou:
        if not pegou:
            return {"resultado": "ocupado", "texto": "já está rodando em outra passada"}
        if not forcar and _atendido(nome):  # outra passada rodou enquanto esta esperava
            return {"resultado": "em-dia", "texto": "já rodou neste horário"}
        anterior, agora = estado(nome), datetime.now(BRASILIA)
        m = marco(nome, agora).isoformat()
        if nome in DO_N8N and n8n_cuida():
            dados = {"marco": m, "inicio": agora.isoformat(timespec="seconds"), "resultado": "n8n",
                     "texto": "o n8n antigo ainda faz esta rodada neste PC (troque em Conexões)"}
            _gravar(nome, dados)
            return dados
        # o horário fica marcado já no começo: se o processo cair no meio, a rodada volta no próximo horário dela
        # (na postagem, a reserva do horário vence em nuvem.RESERVA_MIN e a passada seguinte tenta de novo)
        _gravar(nome, {**anterior, "marco": m, "inicio": agora.isoformat(timespec="seconds"), "resultado": "rodando"})
        inicio = time.time()
        _registrar(f"rodada {nome}: começou")
        try:
            resultado, texto = EXECUTAR[nome]()
        except Exception as erro:  # noqa: BLE001 — uma rodada nunca derruba quem chamou; vira erro na tela
            resultado, texto = "erro", f"a rodada falhou: {ocultar(erro)}"
        dados = {"marco": m, "inicio": agora.isoformat(timespec="seconds"),
                 "fim": datetime.now(BRASILIA).isoformat(timespec="seconds"), "duracao_s": round(time.time() - inicio, 1),
                 "resultado": resultado, "texto": texto}
        if resultado == "adiado":  # não conta como feita: tenta de novo daqui a 10 min
            dados["marco"] = anterior.get("marco") or (marco(nome, agora) - timedelta(seconds=1)).isoformat()
            dados["tentar_depois"] = (datetime.now(BRASILIA) + timedelta(minutes=10)).isoformat(timespec="seconds")
        _gravar(nome, dados)
        _registrar(f"rodada {nome}: {resultado} · {texto}")
        return dados


def rodar_vencidas() -> list[tuple[str, dict]]:
    """Uma passada: roda as rodadas vencidas, a postagem primeiro. Na nuvem quem agenda é o GitHub Actions."""
    if os.environ.get("DARKOPS_NUVEM") == "1":
        return []
    return [(nome, rodar(nome)) for nome in vencidas()]


def disparar() -> bool:
    """O Estúdio dispara uma passada num processo à parte (sobrevive ao Estúdio reiniciar no meio de uma postagem)."""
    if not [n for n in vencidas() if livre(n)]:
        return False
    comando = [str(sistema.python_sem_janela(config.RAIZ)), "-m", "darkops", "agendador", "--rodar"]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    nada = subprocess.DEVNULL
    if sistema.WINDOWS:
        flags = sistema.em_segundo_plano()["creationflags"]
        try:  # sai do "job" do Estúdio (terminal de um agente, por exemplo), senão morre junto com ele
            subprocess.Popen(comando, cwd=config.RAIZ, env=env, stdin=nada, stdout=nada, stderr=nada, close_fds=True,
                             creationflags=flags | 0x01000000)
        except OSError:
            subprocess.Popen(comando, cwd=config.RAIZ, env=env, stdin=nada, stdout=nada, stderr=nada, close_fds=True,
                             creationflags=flags)
        return True
    subprocess.Popen(comando, cwd=config.RAIZ, env=env, stdin=nada, stdout=nada, stderr=nada, close_fds=True,
                     start_new_session=True)
    return True


# ---------- tarefa do sistema ----------

_CACHE: dict = {}


def tarefa_instalada(cache_s: int = 60) -> bool:
    if time.time() - _CACHE.get("quando", 0) > cache_s:
        _CACHE.update(quando=time.time(), instalada=sistema.tarefa_periodica_existe(TAREFA))
    return bool(_CACHE["instalada"])


def instalar() -> str:
    """A tarefa do sistema que roda o agendador a cada A_CADA_MIN minutos, com o Estúdio aberto ou fechado."""
    onde = sistema.tarefa_periodica_instalar(
        TAREFA, sistema.python_sem_janela(config.RAIZ), ["-m", "darkops", "agendador", "--rodar"], config.RAIZ,
        A_CADA_MIN, "Posta os vídeos aprovados às 12h e 19h e roda as rotinas do Projeto Canais, sem janela.")
    _CACHE.clear()
    return onde


def remover() -> bool:
    _CACHE.clear()
    return sistema.tarefa_periodica_remover(TAREFA)


def garantir_tarefa() -> str:
    """O Estúdio liga a tarefa sozinho ao abrir (como ligava o n8n), salvo se o dono desligou em app.json
    ("agendador_sistema": false). Nunca nos testes nem no GitHub Actions."""
    from .app import ler
    if sistema.nuvem_ci() or os.environ.get("DARKOPS_NUVEM") == "1" or not ler().get("agendador_sistema", True):
        return "desligado"
    if tarefa_instalada(cache_s=0):
        return "instalada"
    try:
        instalar()
        return "instalada agora"
    except (SystemExit, OSError) as erro:
        _registrar(f"tarefa do sistema não instalou: {erro}")
        return f"não instalou: {ocultar(erro)}"


def situacao() -> dict:
    """O que as telas mostram sobre a postagem automática deste PC."""
    tarefa, n8n = tarefa_instalada(), n8n_cuida()
    ultima = estado("postagem")
    if n8n:
        texto = "O n8n antigo ainda posta neste PC. Troque pelo agendador do Projeto Canais em Conexões."
    elif tarefa:
        texto = "Ligado: posta às 12h e 19h (no fuso de cada canal), com o Estúdio aberto ou fechado."
    else:
        texto = "Só com o Estúdio aberto: falta a tarefa do sistema (botão Ligar em Conexões)."
    return {"ligado": tarefa or n8n, "tarefa": tarefa, "n8n": n8n, "texto": texto, "ultima": ultima,
            "rodadas": {n: {"titulo": r["titulo"], **estado(n)} for n, r in RODADAS.items() if aplicavel(n)}}


# ---------- troca do n8n pelo agendador ----------

def _guardar(arquivo: Path) -> str:
    """Tira um arquivo de início automático do n8n do lugar, guardando uma cópia (nada do dono é apagado)."""
    APOSENTADO.mkdir(parents=True, exist_ok=True)
    destino = APOSENTADO / arquivo.name
    shutil.move(str(arquivo), str(destino))
    return f"início automático do n8n guardado em {destino}"


def _tirar_inicio_n8n() -> list[str]:
    feitos = []
    if sistema.WINDOWS:
        from .app import atalho_logon_n8n
        atalho = atalho_logon_n8n()
        if atalho.exists():
            feitos.append(_guardar(atalho))
    elif sistema.MACOS:
        plist = Path.home() / "Library" / "LaunchAgents" / "com.projeto-canais.n8n.plist"
        if plist.exists():
            subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist)], capture_output=True)
            feitos.append(_guardar(plist))
    else:
        desktop = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / \
            "projeto-canais-n8n.desktop"
        if desktop.exists():
            feitos.append(_guardar(desktop))
    return feitos


def trocar_n8n(forcar_horario: bool = False) -> list[str]:
    """A tarefa do sistema assume primeiro; só então o n8n é desligado e deixa de abrir com o computador. Nunca perto
    de um horário de postar nem com uma postagem em andamento."""
    from . import app, mercados, nuvem
    from .perfis import listar
    ativos = [p for p in listar() if p.dados.get("ativo")]
    if not forcar_horario and mercados.perto_de_postar([p.dados for p in ativos] or [{"horarios": ["12:00", "19:00"]}],
                                                       antes_min=30, depois_min=90):
        raise SystemExit("perto de um horário de postar: troque depois (nunca de 30 min antes a 1h30 depois)")
    postando = [p.id for p in ativos if nuvem.postando_agora(p)]
    if postando:
        raise SystemExit(f"uma postagem está em andamento em {', '.join(postando)}: tente daqui a pouco")
    feitos = [f"agendador instalado ({instalar()}, a cada {A_CADA_MIN} min)"]
    if not tarefa_instalada(cache_s=0):
        raise SystemExit("a tarefa do sistema não ficou instalada; o n8n continua ligado como estava")
    feitos += _tirar_inicio_n8n()
    app.salvar({"n8n_aposentado": datetime.now(BRASILIA).isoformat(timespec="minutes")})  # daqui em diante, o agendador posta
    if app.n8n_ligado():
        app.parar_n8n(forcar=True)
        feitos.append("n8n desligado" if not app.n8n_ligado() else
                      "o n8n não fechou sozinho: feche a janela dele (o agendador já não espera por ele)")
    return feitos
