# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Ajuda de instalação: confere o que falta configurar.

  python -m darkops diagnostico           lista o que está pronto e o que falta, com o próximo passo

A postagem automática é do agendador próprio (agendador.py, `python -m darkops agendador`); o n8n não é mais
instalado nem gerado aqui (decisão do dono em 2026-11-18).
"""
import os

from . import config
from .apps import node_exe


def diagnostico() -> list[tuple[str, bool, str]]:
    """(item, pronto?, o que fazer) para cada peça do projeto."""
    from . import agendador
    from .leva import _claude
    from .narracao import aviso_uso_comercial
    from .perfis import listar
    env = {}
    arquivo_env = config.RAIZ / ".env"
    if arquivo_env.exists():
        for linha in arquivo_env.read_text(encoding="utf-8").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                env[k.strip()] = v.strip()
    perfis = listar()
    itens = [
        ("Python e dependências", True, ""),
        ("Arquivo .env", arquivo_env.exists(), "copie .env.example para .env (o instalador faz isso)"),
        ("Voz Azure (recomendado)", bool(env.get("AZURE_SPEECH_KEY")),
         "crie um recurso Speech F0 no portal.azure.com e cole a chave no Estúdio (Conexões)"),
        ("Imagens (Pixabay ou Pexels)", bool(env.get("PIXABAY_API_KEY") or env.get("PEXELS_API_KEY")),
         "pegue a chave grátis em pixabay.com/api/docs e cole no Estúdio"),
        ("App OAuth do Google (YouTube)", (config.RAIZ / "credenciais" / "client_secret.json").exists(),
         "Google Cloud: ative a YouTube Data API v3, crie um cliente OAuth 'App para computador' e baixe o JSON "
         "(o Estúdio pega sozinho da pasta Downloads, ou rode pegar-app-google)"),
        ("Desenho próprio das cenas (motor de ilustração)", _ilustrador_pronto(),
         "rode: python -m darkops instalar-apps (o Chromium do projeto desenha as cenas; nada de modelo para baixar)"),
        ("Pelo menos um perfil", bool(perfis), "crie no Estúdio: python -m darkops estudio"),
    ]
    for p in perfis:
        itens.append((f"YouTube do perfil {p.id}", p.token_youtube.exists() or not p.dados.get("youtube", True),
                      "Estúdio > Conexões > Conectar YouTube"))
        itens.append((f"Instagram do perfil {p.id}", p.token_instagram.exists() or not p.dados.get("instagram", True),
                      "Estúdio > Conexões > colar o token do app da Meta"))
        aviso = aviso_uso_comercial(p.dados.get("motor_voz"))
        if aviso:
            itens.append((f"Voz do perfil {p.id} serve para canal monetizado", False, aviso))
        ident = p.dados.get("identidade") or {}
        faltam = [n for n in ("youtube", "instagram") if p.dados.get(n, True) and n not in ident.get("aplicada", {})]
        itens.append((f"Identidade visual do perfil {p.id}", bool(ident.get("aprovada")) and not faltam,
                      "opcional: Estúdio > Identidade para aprovar, depois /identidade-visual no Claude"))
    itens += [
        ("Node.js", bool(node_exe()), "python -m darkops instalar-apps"),
        ("Postagem automática (agendador do Projeto Canais)", agendador.tarefa_instalada(),
         "abra o Estúdio (ele liga sozinho) ou rode: python -m darkops agendador --instalar"),
        ("Claude Code (escreve os roteiros)", bool(_claude()),
         "necessário: python -m darkops instalar-apps (instalador oficial) e depois o login, rodando: claude"),
    ]
    if agendador.n8n_cuida():  # PC que ainda posta pelo n8n antigo
        itens.append(("n8n antigo trocado pelo agendador", False,
                      "Estúdio > Conexões > Trocar o n8n, ou rode longe das 12h e 19h: python -m darkops agendador --trocar-n8n"))
    return itens


def _ilustrador_pronto() -> bool:
    """O motor de ilustração próprio só precisa do Chromium do projeto (o mesmo do palco 3D e da Prancha)."""
    from .apps import PLAYWRIGHT
    return any(PLAYWRIGHT.glob("chromium*"))
