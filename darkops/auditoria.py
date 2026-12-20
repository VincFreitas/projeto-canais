# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Auditoria do roteiro antes de ir para a fila: gancho, estrutura e voz do canal.

Cinco checagens, as mesmas que um roteirista faria:
- Gancho: a 1ª fala cabe nos 3 primeiros segundos, não começa com abertura genérica ("oi", "hoje eu trago",
  "neste vídeo") e cria tensão (pergunta, número, contraste ou algo que parece errado).
- Estrutura: Gancho, Problema, Solução, Prova e CTA. A prova é um dado, nome, data ou fonte; o CTA do fim pede
  uma ação com palavra-chave ("Comenta NAZCA").
- Tamanho: a fala cabe na duração do vídeo ("duracao_alvo_s" do roteiro ou "duracao_s" do canal).
- Texto humano: nada dos vícios de texto de IA (CARA_DE_IA: "mergulhe", "desvende", "não é apenas X, é Y",
  travessão em excesso...) e um ponto de vista próprio ("ponto_de_vista" no roteiro). Vídeo automático sem
  opinião vira a média do que já existe, e o YouTube trata produção em massa sem valor como "inautêntica".
- Voz: o canal tem uma voz própria. referencias_de_voz devolve as narrações dos vídeos que mais funcionaram, para
  o pedido de roteiro imitar o ritmo e o jeito de falar do próprio canal (não o de outro canal).

Uso: python -m darkops roteiro-auditar perfis/<perfil>/fila/<arquivo>.json (sai com erro se algo estiver fora).
"""
import json
import re
from pathlib import Path

# 3 segundos de fala: a voz fala ~2,5 palavras por segundo
GANCHO_MAX_PALAVRAS = 14
GENERICOS = ("oi", "olá", "ola", "fala galera", "e aí", "e ai", "hoje eu", "hoje vamos", "hoje vou", "neste vídeo",
             "nesse vídeo", "no vídeo de hoje", "você sabia", "voce sabia", "bem-vindo", "bem vindo", "seja bem",
             "vamos falar", "eu trago", "trago pra vocês", "trago para vocês", "sabia que")
TENSAO = re.compile(r"\?|\d|\b(nunca|ninguém|ninguem|sem|mas|errado|impossível|impossivel|segredo|ninguém sabe|"
                    r"proibid|mistério|misterio|sumiu|desapareceu|até hoje|ate hoje|por que|como)\b", re.I)
CTA = re.compile(r"\b(comenta|comente|escreve|escreva|manda|mande|envia|envie|marca|marque|salva|salve|segue|siga|"
                 r"compartilha)\b", re.I)
PALAVRA_CHAVE = re.compile(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{3,}\b")
# vícios de texto de IA, em português e inglês: cada um soa genérico e denuncia a produção em massa
CARA_DE_IA = [
    (r"\bmergulh(e|ar|ando|emos)\b", "mergulhe/mergulhar"), (r"\bdesvend(e|ar|amos|ando)\b", "desvende/desvendar"),
    (r"\bn[ãa]o [ée] (apenas|s[óo]) .{1,60}?[,;—-] ?[ée]\b", "\"não é apenas X, é Y\""),
    (r"\bno (vasto |fascinante |incr[íi]vel )?(mundo|universo) d[aeo]s?\b", "\"no mundo de...\""),
    (r"\b(fascinante|intrigante|enigm[áa]tic[ao]) jornada\b", "\"jornada fascinante\""),
    (r"\bprepare-se para\b", "\"prepare-se para\""), (r"\bvamos explorar\b", "\"vamos explorar\""),
    (r"\bem um mundo onde\b", "\"em um mundo onde\""), (r"\b[ée] crucial\b", "\"é crucial\""),
    (r"\bnos dias de hoje\b", "\"nos dias de hoje\""),
    (r"\bdelve|tapestry|in today's (fast-paced )?world|it's not just .{1,40}, it's\b", "clichê de IA em inglês"),
    (r"\b(al[ée]m disso|ademais|outrossim)\b", "\"além disso/ademais\" (escrita, não fala)"),
]
# ritmo da narração a +0%, com as pausas entre cenas (medido em 2026-11-15: ~3,2 palavras/s a +15%)
PALAVRAS_POR_S = 2.8
TAMANHO_MAX = 1.3  # fala estimada acima de 130% da duração do canal trava


def palavras_por_segundo(velocidade: str | None) -> float:
    """Palavras faladas por segundo na velocidade do roteiro ou do canal ("+15%", "-5%")."""
    m = re.fullmatch(r"\s*([+-]?\d+)\s*%\s*", str(velocidade or ""))
    return PALAVRAS_POR_S * (1 + (int(m.group(1)) if m else 0) / 100)


def palavras_alvo(duracao_s: float, velocidade: str | None) -> tuple[int, int]:
    """Faixa de palavras de fala (mínimo, máximo) para a duração pedida."""
    alvo = duracao_s * palavras_por_segundo(velocidade)
    return round(alvo * .85), round(alvo * 1.05)


PROVA = re.compile(r"\d|\b(mil|cem|cento|milhões|milhoes|metros|toneladas|anos|séculos|seculos|graus|segundo|pesquisa|estudo|arqueólog|cientista|registro|documento|teste|confirm|"
                   r"descobri|encontr|mediu|datação|datacao)\w*", re.I)


def _fala(cena: dict) -> str:
    return str(cena.get("texto") or cena.get("narracao") or "").strip()


def _primeira_frase(texto: str) -> str:
    return re.split(r"(?<=[.!?…])\s", texto, maxsplit=1)[0]


def auditar(roteiro: dict, perfil_dados: dict | None = None) -> list[dict]:
    """Lista de problemas: {"parte", "nivel" ("erro" trava, "aviso" só informa), "texto"}.
    perfil_dados traz o gancho final do canal (palavra.GANCHOS): com "app", a última fala precisa pedir a palavra do
    canal; com "pergunta", termina em pergunta; com "legenda", não precisa de chamada falada."""
    cenas = roteiro.get("cenas") or []
    falas = [_fala(c) for c in cenas if _fala(c)]
    problemas: list[dict] = []
    if not falas:
        return [{"parte": "roteiro", "nivel": "erro", "texto": "o roteiro não tem fala"}]

    # 1. gancho
    gancho = _primeira_frase(falas[0])
    inicio = gancho.lower().strip("\"'“ ")
    generico = next((g for g in GENERICOS if inicio.startswith(g)), None)
    if generico:
        problemas.append({"parte": "gancho", "nivel": "erro",
                          "texto": f"abertura genérica (\"{generico}...\"): comece pelo fato estranho, pela pergunta "
                                   "ou pelo número"})
    if len(gancho.split()) > GANCHO_MAX_PALAVRAS:
        problemas.append({"parte": "gancho", "nivel": "aviso",
                          "texto": f"a 1ª frase tem {len(gancho.split())} palavras (passa dos 3 segundos); corte "
                                   f"para até {GANCHO_MAX_PALAVRAS}"})
    if not TENSAO.search(falas[0]):
        problemas.append({"parte": "gancho", "nivel": "aviso",
                          "texto": "a 1ª cena não tem tensão (pergunta, número, contraste ou algo que parece "
                                   "errado)"})

    # 2. estrutura: problema e solução no meio, prova com dado, CTA com palavra-chave no fim
    meio = " ".join(falas[1:-1])
    if len(falas) >= 4 and not re.search(r"\b(mas|só que|so que|problema|então|entao|por isso|o truque|"
                                         r"a resposta|o segredo)\b", meio, re.I):
        problemas.append({"parte": "estrutura", "nivel": "aviso",
                          "texto": "o meio não marca a virada (problema → solução): use \"mas\", \"então\", "
                                   "\"o truque é\""})
    if not PROVA.search(meio) or not roteiro.get("fontes"):
        problemas.append({"parte": "prova", "nivel": "erro" if not roteiro.get("fontes") else "aviso",
                          "texto": "falta a prova: um dado, nome, data ou teste, com o link em \"fontes\""})
    fim = falas[-1]
    from . import palavra
    gancho = palavra.gancho(perfil_dados) if perfil_dados is not None else palavra.GANCHO_PADRAO
    if gancho == "loop":  # a última frase emenda na primeira: sem ponto final e sem chamada falada
        if re.search(r"[.!?…]\W*$", fim):
            problemas.append({"parte": "cta", "nivel": "aviso",
                              "texto": "fim em loop: a última frase precisa ficar incompleta e se completar com a "
                                       "primeira frase do vídeo (sem ponto final)"})
    elif gancho in palavra.SEM_CHAMADA:
        pass  # o canal escolheu fechar sem chamada falada
    elif gancho == "pergunta":
        if "?" not in fim:
            problemas.append({"parte": "cta", "nivel": "erro",
                              "texto": "o fim precisa ser uma pergunta para o público responder (gancho final do canal)"})
    elif not CTA.search(fim):
        problemas.append({"parte": "cta", "nivel": "erro",
                          "texto": "o fim não pede ação: termine com \"Comenta PALAVRA...\" ou \"Salva pra...\""})
    elif re.search(r"\b(comenta|comente|escreve|escreva)\b", fim, re.I) and not PALAVRA_CHAVE.search(fim):
        problemas.append({"parte": "cta", "nivel": "aviso",
                          "texto": "o CTA de comentário não tem palavra-chave em MAIÚSCULAS (ex.: Comenta NAZCA)"})
    if perfil_dados is not None and palavra.ligado(perfil_dados) and palavra.palavra(perfil_dados) not in fim:
        problemas.append({"parte": "cta", "nivel": "erro",
                          "texto": f"a última fala precisa ser a chamada do app: diga que o vídeo foi feito por um "
                                   f"app e peça para comentar {palavra.palavra(perfil_dados)} (em MAIÚSCULAS)"})
    # 3. tamanho: a fala cabe na duração pedida (o Enigma saiu com 90 a 113 s num canal de 60, em 2026-11-15)
    dados = perfil_dados or {}
    alvo_s = roteiro.get("duracao_alvo_s") or (dados.get("duracao_s") if dados.get("formato", "vertical") == "vertical"
                                                else None)
    from .narracao import falado, pronuncia_da_cena
    if alvo_s and roteiro.get("formato", "vertical") == "vertical" and roteiro.get("tipo") != "corte":
        # conta o que a voz fala de verdade: "1839" com pronúncia "mil oitocentos e trinta e nove" são 6 palavras
        total = sum(len(falado(_fala(c), pronuncia_da_cena(roteiro, c))[0].split()) for c in cenas if _fala(c))
        velocidade = roteiro.get("velocidade") or dados.get("velocidade")
        estimado = total / palavras_por_segundo(velocidade)
        if estimado > alvo_s * TAMANHO_MAX:
            problemas.append({"parte": "tamanho", "nivel": "erro",
                              "texto": f"a fala tem {total} palavras, uns {estimado:.0f} s; o vídeo pede cerca de "
                                       f"{alvo_s:.0f} s: corte para até {palavras_alvo(alvo_s, velocidade)[1]} "
                                       "palavras"})

    # 4. texto humano: vícios de texto de IA e um ponto de vista do canal
    todo = " ".join(falas + [str((roteiro.get("metadados") or {}).get(k) or "") for k in ("titulo", "descricao")])
    achados = sorted({nome for padrao, nome in CARA_DE_IA if re.search(padrao, todo, re.I)})
    if todo.count("—") + todo.count(" – ") > max(1, len(falas) // 3):
        achados.append("travessão demais (fala não tem travessão; use ponto ou vírgula)")
    if achados:
        problemas.append({"parte": "texto", "nivel": "erro" if len(achados) >= 2 else "aviso",
                          "texto": "cara de texto de IA: " + "; ".join(achados) + ". Reescreva como alguém falaria"})
    if not str(roteiro.get("ponto_de_vista") or "").strip():
        problemas.append({"parte": "texto", "nivel": "aviso",
                          "texto": "falta o \"ponto_de_vista\": em uma frase, a posição do canal sobre o assunto "
                                   "(o que ele defende, com base nos fatos), e use-a no fechamento"})

    # 5. pronúncia: a troca que não acha o trecho na fala não muda nada (texto reescrito ou maiúscula diferente)
    for dono, fonte, textos in [("roteiro", roteiro.get("pronuncia"), falas)] + \
            [(f"cena {i}", c.get("pronuncia"), [_fala(c)]) for i, c in enumerate(cenas, 1) if "pronuncia" in c]:
        if fonte is None:
            continue
        if not isinstance(fonte, dict):
            problemas.append({"parte": "pronuncia", "nivel": "aviso",
                              "texto": f"\"pronuncia\" ({dono}) precisa ser {{\"texto\": \"como falar\"}}"})
            continue
        perdidas = [k for k in map(str.strip, map(str, fonte)) if k and not any(falado(t, {k: "x"})[1] for t in textos)]
        if perdidas:
            problemas.append({"parte": "pronuncia", "nivel": "aviso",
                              "texto": f"pronúncia sem uso ({dono}): {', '.join(perdidas[:5])} não aparece igual na "
                                       "fala (confira maiúsculas e o trecho inteiro)"})
    if (perfil_dados or {}).get("motor_cena") == "bonecos":
        problemas += _quem(roteiro, (perfil_dados or {}).get("_elenco"))
    return problemas


def _quem(roteiro: dict, elenco: dict | None) -> list[dict]:
    """Canal de bonecos: o narrador abre e fecha, e quem fala no meio é do elenco (do canal ou do roteiro) ou convidado."""
    from .bonecos import NARRADOR, _ids_personagens
    cenas = [c for c in roteiro.get("cenas") or [] if _fala(c)]
    if not cenas:
        return []
    problemas = []
    quem = [c.get("quem") or NARRADOR for c in cenas]
    if quem[0] != NARRADOR or quem[-1] != NARRADOR:
        problemas.append({"parte": "dialogo", "nivel": "erro",
                          "texto": "no canal de bonecos o narrador abre e fecha: ponha \"quem\": \"narrador\" na primeira "
                                   "e na última cena"})
    pessoas = _ids_personagens(roteiro, elenco)
    fora = sorted({q for q in quem if q != NARRADOR and q not in pessoas})
    if fora:
        problemas.append({"parte": "dialogo", "nivel": "erro",
                          "texto": f"quem fala não está no elenco nem nos convidados: {', '.join(fora)} "
                                   f"(elenco: {', '.join(sorted(pessoas)) or 'nenhum'})"})
    if sum(1 for c in cenas if not c.get("quem")):
        problemas.append({"parte": "dialogo", "nivel": "aviso",
                          "texto": "cena sem \"quem\" vai na voz do narrador; no diálogo, diga quem fala em cada cena"})
    return problemas


def referencias_de_voz(perfil, quantidade: int = 3, limite: int = 700) -> list[str]:
    """Narrações dos vídeos do canal que mais funcionaram (nota do aprendizado), para o roteiro novo soar como o
    canal. Sem números ainda, usa os últimos publicados."""
    from .aprendizado import _pontuar, _publicados, _videos_do_ciclo
    from .estatisticas import ler
    publicados = _publicados(perfil)
    arquivos = [p["arquivo"] for p in publicados]
    videos = _videos_do_ciclo(perfil, arquivos, ler(perfil)) if arquivos else []
    escolhidos = [v["arquivo"] for v in _pontuar(videos)[:quantidade]] if len(videos) >= 2 else arquivos[-quantidade:]
    saida = []
    for nome in escolhidos:
        try:
            roteiro = json.loads((perfil.publicados / nome).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        texto = " ".join(_fala(c) for c in roteiro.get("cenas") or [])
        if texto:
            saida.append(texto[:limite])
    return saida


def _dados_do_perfil(caminho: Path) -> dict | None:
    """perfis/<id>/fila/<arquivo>.json: o perfil dono do roteiro (roteiro solto, fora de um perfil, não tem)."""
    pasta = caminho.resolve().parent
    arquivo = pasta.parent / "perfil.json"
    if pasta.name not in ("fila", "publicados") or not arquivo.exists():
        return None
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except ValueError:
        return None


def com_elenco(dados: dict | None, pasta: Path) -> dict | None:
    """Canal de bonecos: os dados do perfil (pasta perfis/<id>) com o elenco do canal, para conferir quem fala."""
    if not dados or dados.get("motor_cena") != "bonecos" or "_elenco" in dados:
        return dados
    from types import SimpleNamespace

    from .bonecos import elenco_ler
    return {**dados, "_elenco": elenco_ler(SimpleNamespace(pasta=Path(pasta)))}


def relatorio(caminho: Path) -> tuple[bool, str]:
    """(passou, texto para mostrar). Passa quando não há nenhum "erro"."""
    roteiro = json.loads(caminho.read_text(encoding="utf-8"))
    problemas = auditar(roteiro, com_elenco(_dados_do_perfil(caminho), caminho.resolve().parent.parent))
    if not problemas:
        return True, f"{caminho.name}: gancho, estrutura e CTA ok"
    linhas = [f"{caminho.name}:"] + [f"  {p['nivel'].upper():5} {p['parte']}: {p['texto']}" for p in problemas]
    return not any(p["nivel"] == "erro" for p in problemas), "\n".join(linhas)
