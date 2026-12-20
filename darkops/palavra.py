# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Chamada final que divulga o Projeto Canais e manda o link do repositório para quem comenta a palavra-chave.

Decisão do dono em 2026-11-11: com o gancho final "app", o fim do vídeo diz que o vídeo foi feito pelo app, com
"Comenta DARK que eu te mando o projeto". Quem comenta a palavra recebe o link:
- Instagram: resposta privada (DM) ao comentário pela API oficial (POST /<IG_ID>/messages com recipient.comment_id,
  permissões instagram_business_basic e instagram_business_manage_comments, e instagram_business_manage_messages
  por garantia, até 7 dias depois do comentário, uma por comentário) e uma resposta curta no comentário avisando
  que foi na DM e que ela pode estar em Solicitações de mensagem (DM de conta comercial para quem não segue cai
  lá). Recusa por permissão não marca o comentário: vira aviso na tela Comentários e tenta de novo.
- YouTube: não existe mensagem direta; a resposta vai no próprio comentário, com o link.
Uma resposta por pessoa e por vídeo, frases fixas (nada de IA), sem @ e sem pedir nada em troca.
Correção do dono em 2026-11-12: divulgar o repositório é só nos canais dele. Cada canal escolhe o gancho final em
"gancho_final" (GANCHOS, Ajustes do canal > Fim do vídeo); o padrão é o comentário com uma palavra do tema, e "app"
(esta chamada) é uma das opções. A palavra fica em "palavra_app" (padrão DARK)."""
from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime, timedelta, timezone

import requests

REPO = "https://github.com/VincFreitas/projeto-canais"
PALAVRA_PADRAO = "DARK"
LIMITE_DIA = 200  # respostas por canal por dia, somando as duas plataformas
DIAS_INSTAGRAM = 7  # a Meta só aceita a resposta privada até 7 dias depois do comentário
FORA_DO_PRAZO = 2534022  # error_subcode da Meta para resposta privada fora da janela permitida
AVISO_SEM_PERMISSAO = ("Instagram: a mensagem com o link do projeto (palavra-chave) foi recusada por permissão. Conecte "
                       "o Instagram de novo em Ajustes > Contas, aceitando todas as permissões. No app da Meta, em "
                       "Instagram > Configuração da API com login do Instagram, confira se instagram_business_manage_"
                       "messages e instagram_business_manage_comments estão na lista. Os comentários com a palavra "
                       "esperam e recebem o link quando a permissão voltar (até 7 dias depois do comentário).")


class SemPermissao(RuntimeError):
    """O Instagram recusou a resposta privada por falta de permissão: vale para todos os comentários do canal."""

# frases por língua do mercado (mercados.de(...)["codigo"][:2]); a escolha é pelo id do comentário (sem acaso)
TEXTOS = {
    "pt": {
        "dm": ("Oi! Aqui está o Projeto Canais, o app aberto que fez esse vídeo: {repo}\n\n"
               "Ele roda no seu PC e o passo a passo está no README. Se curtir, deixa uma ⭐ lá no GitHub!"),
        "publica_instagram": ["Te mandei na DM! Se não aparecer, olha em Solicitações de mensagem 📩",
                              "Enviado na sua DM 😉 Se não achar, confere em Solicitações",
                              "Olha a DM! 📬 Pode ter caído em Solicitações de mensagem"],
        "publica_youtube": ["Aqui está o projeto que fez esse vídeo: {repo}",
                            "Tá aqui o app que fez esse vídeo: {repo} (o passo a passo está no README)",
                            "Projeto aberto que fez esse vídeo: {repo}"],
        "chamada": ["Esse vídeo foi feito inteiro por um app. Comenta {palavra} que eu te mando o projeto.",
                    "Ninguém editou esse vídeo: um app fez tudo sozinho. Comenta {palavra} e eu te mando o link.",
                    "Quer fazer vídeos assim sem aparecer? Comenta {palavra} que eu te mando o app que fez esse."],
        "descricao": "Esse vídeo foi feito por um app aberto. Comenta {palavra} que eu te mando o projeto.",
    },
    "en": {
        "dm": ("Hi! Here's Projeto Canais, the open app that made this video: {repo}\n\n"
               "It runs on your PC and the README has the step by step. If you like it, leave a ⭐ on GitHub!"),
        "publica_instagram": ["Sent it to your DMs! If it's not there, check your message requests 📩",
                              "Check your DMs 😉 It may be under message requests",
                              "It's in your DMs! 📬 Not there? Look in message requests"],
        "publica_youtube": ["Here's the project that made this video: {repo}",
                            "Here's the app that made this video: {repo} (the README has the step by step)",
                            "Open project that made this video: {repo}"],
        "chamada": ["This whole video was made by an app. Comment {palavra} and I'll send you the project.",
                    "Nobody edited this video: an app did it all. Comment {palavra} and I'll send you the link.",
                    "Want to make videos like this without showing your face? Comment {palavra} for the app."],
        "descricao": "This video was made by an open app. Comment {palavra} and I'll send you the project.",
    },
    "es": {
        "dm": ("¡Hola! Aquí está Projeto Canais, la app abierta que hizo este video: {repo}\n\n"
               "Funciona en tu PC y el paso a paso está en el README. Si te gusta, ¡deja una ⭐ en GitHub!"),
        "publica_instagram": ["¡Te lo mandé por DM! Si no aparece, mira en Solicitudes de mensajes 📩",
                              "Revisa tu DM 😉 Puede estar en Solicitudes de mensajes",
                              "¡Está en tu DM! 📬 ¿No lo ves? Mira en Solicitudes"],
        "publica_youtube": ["Aquí está el proyecto que hizo este video: {repo}",
                            "Esta es la app que hizo este video: {repo} (el paso a paso está en el README)",
                            "Proyecto abierto que hizo este video: {repo}"],
        "chamada": ["Este video lo hizo entero una app. Comenta {palavra} y te mando el proyecto.",
                    "Nadie editó este video: una app lo hizo todo. Comenta {palavra} y te mando el link.",
                    "¿Quieres hacer videos así sin mostrar la cara? Comenta {palavra} y te mando la app."],
        "descricao": "Este video lo hizo una app abierta. Comenta {palavra} y te mando el proyecto.",
    },
}


# o que a última frase do vídeo pede (escolha do canal em Ajustes > Fim do vídeo)
GANCHOS = {
    "comentario": "Comentário com uma palavra do assunto (Comenta GELO...)",
    "pergunta": "Pergunta para o público responder",
    "enviar": "Pedir para mandar o vídeo para alguém",
    "app": "Divulgar o Projeto Canais (quem comenta a palavra recebe o link)",
    "legenda": "Sem chamada falada (o convite fica na descrição)",
    "loop": "Fim em loop: a última frase emenda na primeira e o vídeo recomeça sem corte",
}
GANCHO_PADRAO = "comentario"
SEM_CHAMADA = ("legenda", "loop")  # fins sem chamada falada: o convite para comentar fica na descrição

_INSTRUCAO = {
    "comentario": ("a ÚLTIMA frase pede um comentário com UMA palavra ligada ao assunto do vídeo, sempre em MAIÚSCULAS "
                   "(ex.: «Comenta GELO se você não sabia disso»)"),
    "pergunta": ("a ÚLTIMA frase é uma pergunta curta e concreta sobre o assunto, que dá vontade de responder nos "
                 "comentários (ex.: «E você, teria coragem de entrar nessa caverna?»)"),
    "enviar": ("a ÚLTIMA frase pede para mandar o vídeo para uma pessoa certa, ligada ao assunto (ex.: «Manda pra quem "
               "ainda acha que raio não cai duas vezes no mesmo lugar»)"),
    "legenda": ("sem chamada falada, a ÚLTIMA frase fecha o assunto com a revelação ou com a opinião do canal; o "
                "convite para comentar fica só na descrição"),
    # reel cíclico (visto no concorrente Fabio-araujo-silva/maquina-de-reels, 2026-11-23): quem assiste até o fim cai
    # de novo no começo sem perceber, e a revisualização conta para o alcance
    "loop": ("fim em LOOP: sem chamada falada, a ÚLTIMA frase fica incompleta e se completa com a PRIMEIRA frase do "
             "vídeo, que é a mesma do gancho (ex.: a 1ª é «Esse pilar não enferruja há mil e seiscentos anos.» e a "
             "última termina em «...e é por isso que»). A última frase não termina com ponto. O convite para comentar "
             "fica só na descrição"),
}
_DESCRICAO = {
    "comentario": "A chamada da descrição pede o comentário com a mesma palavra em MAIÚSCULAS do fim do vídeo. ",
    "pergunta": "A chamada da descrição repete a pergunta do fim do vídeo. ",
    "enviar": "A chamada da descrição pede para mandar o vídeo para alguém, como no fim do vídeo. ",
    "legenda": "O vídeo não tem chamada falada: a descrição termina com uma pergunta ligada ao assunto. ",
    "loop": ("O vídeo termina emendando no começo (loop), sem chamada falada: a descrição termina com uma pergunta "
             "ligada ao assunto. "),
}


def gancho(perfil_ou_dados) -> str:
    """O gancho final do canal (GANCHOS); sem escolha, o comentário com uma palavra do assunto."""
    dados = getattr(perfil_ou_dados, "dados", perfil_ou_dados) or {}
    valor = dados.get("gancho_final")
    return valor if valor in GANCHOS else GANCHO_PADRAO


def ligado(perfil_ou_dados) -> bool:
    """A chamada do app (divulgar o repositório e mandar o link a quem comenta a palavra) está ligada no canal."""
    return gancho(perfil_ou_dados) == "app"


def palavra(perfil_ou_dados) -> str:
    dados = getattr(perfil_ou_dados, "dados", perfil_ou_dados) or {}
    valor = re.sub(r"[^A-Za-zÀ-ÿ0-9]", "", str(dados.get("palavra_app") or "")).upper()
    return valor[:20] or PALAVRA_PADRAO


def _textos(dados: dict) -> dict:
    from .mercados import de
    return TEXTOS.get(de(dados)["codigo"][:2].lower(), TEXTOS["en"])


def _escolher(opcoes: list[str], chave: str) -> str:
    return opcoes[int(hashlib.sha1(chave.encode()).hexdigest(), 16) % len(opcoes)]


def instrucao_roteiro(dados: dict) -> str:
    """O que o pedido de roteiro diz sobre a última frase, conforme o gancho final do canal."""
    if not ligado(dados):
        return (f"Fim do vídeo (escolha do canal): {_INSTRUCAO[gancho(dados)]}. Varie a frase de um vídeo para outro, "
                "na língua do roteiro, até 20 palavras, sem \"link na bio\" e sem \"se inscreva\". ")
    t, p = _textos(dados), palavra(dados)
    exemplos = " | ".join(f"«{x.format(palavra=p)}»" for x in t["chamada"])
    return (f"Fim do vídeo (escolha do canal): a ÚLTIMA frase da narração não pede comentário sobre o tema; ela conta, "
            f"no tom do canal, que o vídeo foi feito por um app e pede para comentar {p} (sempre em MAIÚSCULAS, "
            f"exatamente essa palavra) para receber o projeto. Varie a frase de um vídeo para outro, na língua do "
            f"roteiro, até 20 palavras, sem \"link na bio\", sem \"se inscreva\" e sem prometer nada além do link do "
            f"projeto. Exemplos (não copie sempre o mesmo): {exemplos}. ")


def instrucao_descricao(dados: dict) -> str:
    """O que o pedido da descrição diz sobre a chamada (a mesma do fim do vídeo)."""
    if not ligado(dados):
        return _DESCRICAO[gancho(dados)]
    return (f"A chamada da descrição é a mesma do fim do vídeo: comentar {palavra(dados)} (em MAIÚSCULAS) para "
            f"receber o projeto que fez o vídeo, por exemplo «{_textos(dados)['descricao'].format(palavra=palavra(dados))}». "
            "Não escreva o link nem \"link na bio\". ")


def chamada_descricao(dados: dict) -> str:
    return _textos(dados)["descricao"].format(palavra=palavra(dados)) if ligado(dados) else ""


def bate(texto: str, chave: str) -> bool:
    """O comentário traz a palavra sozinha (DARK, dark, Dark!, #dark), não dentro de outra palavra."""
    return bool(re.search(rf"(?<![A-Za-zÀ-ÿ0-9]){re.escape(chave)}(?![A-Za-zÀ-ÿ0-9])", texto or "", re.I))


def _recente(data: str, dias: int) -> bool:
    try:
        quando = datetime.strptime(data[:16], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return datetime.now(timezone.utc) - quando <= timedelta(days=dias)


def _dm_instagram(perfil, comentario_id: str, texto: str) -> None:
    from .comentarios import _token_instagram
    from .instagram import GRAPH
    tk = _token_instagram(perfil)
    eu = requests.get(f"{GRAPH}/me", params={"fields": "user_id", "access_token": tk}, timeout=30).json()
    if "error" in eu and _e_permissao(eu["error"]):
        raise SemPermissao(eu["error"].get("message", "token do Instagram recusado"))
    if "error" in eu or not eu.get("user_id"):
        raise RuntimeError((eu.get("error") or {}).get("message", "não achei a conta do Instagram"))
    r = requests.post(f"{GRAPH}/{eu['user_id']}/messages", timeout=30, headers={"Authorization": f"Bearer {tk}"},
                      json={"recipient": {"comment_id": comentario_id}, "message": {"text": texto}}).json()
    if "error" in r:
        erro = r["error"]
        mensagem = erro.get("message", "o Instagram recusou a mensagem")
        if _e_permissao(erro):
            raise SemPermissao(mensagem)
        raise RuntimeError(mensagem)


def _e_permissao(erro: dict) -> bool:
    """Erro da Graph API por permissão do app ou do token (códigos 3, 10, 190 e 200 a 299), não do comentário."""
    codigo, sub = erro.get("code"), erro.get("error_subcode")
    if sub == FORA_DO_PRAZO:
        return False
    return codigo in (3, 10, 190) or (isinstance(codigo, int) and 200 <= codigo <= 299) or _parece_permissao(
        erro.get("message", ""))


def _parece_permissao(texto: str) -> bool:
    return bool(re.search(r"permiss|capability", texto or "", re.I))


def responder(perfil, dados: dict | None = None, avisar=print) -> int:
    """Manda o link para quem comentou a palavra-chave. Devolve quantas pessoas receberam."""
    from . import comentarios
    from .seguranca import ocultar
    if not ligado(perfil):
        return 0
    dados = dados or comentarios.ler(perfil)
    chave, t = palavra(perfil), _textos(perfil.dados)
    hoje = time.strftime("%Y-%m-%d")
    contagem = dados.setdefault("palavra_hoje", {})
    feitos = contagem.get(hoje, 0)
    ja = {(c["plataforma"], c.get("video_id"), c.get("autor")) for c in dados["comentarios"].values()
          if c.get("por") == "palavra"}
    enviados = 0
    sem_dm = False  # a primeira recusa por permissão vale para todos: não insiste com os outros nesta rodada
    for c in sorted(dados["comentarios"].values(), key=lambda x: x.get("data") or ""):
        if feitos + enviados >= LIMITE_DIA:
            break
        if c.get("estado") == "respondido" or not bate(c.get("texto", ""), chave):
            continue
        if c.get("palavra_erro"):
            if c["plataforma"] != "instagram" or not _parece_permissao(c["palavra_erro"]):
                continue
            c.pop("palavra_erro")  # recusa antiga por permissão: tenta de novo (o dono pode ter reconectado)
        if c["plataforma"] == "instagram" and sem_dm:
            continue
        quem = (c["plataforma"], c.get("video_id"), c.get("autor"))
        if quem in ja:
            c.update({"estado": "ignorado", "por": "palavra-repetida"})  # a mesma pessoa já recebeu neste vídeo
            continue
        try:
            if c["plataforma"] == "instagram":
                if not _recente(c.get("data", ""), DIAS_INSTAGRAM):
                    continue
                _dm_instagram(perfil, c["id"], t["dm"].format(repo=REPO))
                publica = _escolher(t["publica_instagram"], c["id"])
                from .instagram import GRAPH
                r = requests.post(f"{GRAPH}/{c['id']}/replies", timeout=30,
                                  data={"message": publica, "access_token": comentarios._token_instagram(perfil)}).json()
                resposta = publica + " (link na DM)" if "error" not in r else "(link na DM)"
            else:
                if not comentarios.pode_responder_youtube(perfil):
                    c["palavra_erro"] = "falta liberar os comentários do YouTube"
                    continue
                resposta = _escolher(t["publica_youtube"], c["id"]).format(repo=REPO)
                yt, _ = comentarios._youtube(perfil)
                yt.comments().insert(part="snippet", body={"snippet": {"parentId": c["id"],
                                                                       "textOriginal": resposta}}).execute()
        except SemPermissao as erro:
            sem_dm = True  # o comentário fica sem marca de erro e recebe o link quando a permissão voltar
            avisos = dados.setdefault("avisos", [])
            if AVISO_SEM_PERMISSAO not in avisos:
                avisos.append(AVISO_SEM_PERMISSAO)
            avisar(f"  Instagram recusou a mensagem por permissão: {ocultar(erro)[:160]}")
            continue
        except requests.RequestException as erro:  # sem internet: nada marcado, tenta na próxima rodada
            avisar(f"  sem conexão para mandar o link agora: {ocultar(erro)[:160]}")
            break
        except Exception as erro:  # noqa: BLE001 — um comentário que falha não para os outros
            c["palavra_erro"] = ocultar(erro)[:200]
            avisar(f"  não mandou o link para {c.get('autor')}: {c['palavra_erro']}")
            continue
        c.update({"estado": "respondido", "resposta": resposta, "por": "palavra", "categoria": "conversa",
                  "respondido_em": time.strftime("%Y-%m-%d %H:%M")})
        ja.add(quem)
        enviados += 1
    contagem.clear()
    contagem[hoje] = feitos + enviados
    comentarios._gravar(perfil, dados)
    if enviados:
        avisar(f"  link do projeto enviado para {enviados} pessoa(s) que comentaram {chave}")
    return enviados

