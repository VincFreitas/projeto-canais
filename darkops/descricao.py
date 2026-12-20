# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Descrição e tags de cada vídeo: escritas por você ou criadas pela IA, com as regras de alcance de cada plataforma.

  python -m darkops descricao <roteiro.json> [--refazer]   cria (pela IA) a descrição e as tags que estiverem no modo automático

Ficam num arquivo ao lado, perfis/<id>/controle/descricoes/<roteiro>.json, para não marcar a prévia como
desatualizada a cada ajuste de texto. As regras seguem docs/viralizacao.md:
- 1ª linha com a palavra principal e o gancho (o Instagram corta a legenda em ~125 caracteres);
- de 3 a 5 hashtags no fim (o Instagram aceita no máximo 5; o YouTube ignora todas acima de 60);
- tags do YouTube só com termos do vídeo (pesam pouco; servem para grafias erradas comuns), até 500 caracteres;
- nada de lista de palavras-chave na descrição (o YouTube trata como spam).
"""
import json
import re
import subprocess
from pathlib import Path

from . import config  # noqa: F401 (carrega o .env)

LIMITE_LINHA_1 = 125
MAX_HASHTAGS = 5
MAX_TAGS_CHARS = 500
MODOS = {"ia": "A IA cria automaticamente", "manual": "Eu escrevo"}
# palavras comuns que não dizem o assunto do vídeo (ficam fora das tags e da checagem do título)
GENERICAS = {"dentro", "fora", "sozinho", "sozinha", "lugar", "mesmo", "mesma", "coisa", "coisas", "sempre", "nunca",
             "agora", "depois", "antes", "tudo", "nada", "parte", "jeito", "forma", "vezes", "todo", "toda", "isso",
             "você", "então", "esse", "essa", "quando", "porque", "pronto", "comenta", "acabou"}


def _arquivo(perfil, roteiro_nome: str) -> Path:
    return perfil.controle / "descricoes" / (Path(roteiro_nome).stem + ".json")


def ler(perfil, roteiro_nome: str) -> dict:
    caminho = _arquivo(perfil, roteiro_nome)
    dados = json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}
    return {"descricao_modo": "ia", "tags_modo": "ia", "descricao": "", "tags": [], "hashtags": [], **dados}


def salvar(perfil, roteiro_nome: str, dados: dict) -> None:
    caminho = _arquivo(perfil, roteiro_nome)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps({**ler(perfil, roteiro_nome), **dados}, ensure_ascii=False, indent=2), encoding="utf-8")


def _limpar_tags(texto_ou_lista) -> list[str]:
    itens = texto_ou_lista if isinstance(texto_ou_lista, list) else re.split(r"[,\n]", texto_ou_lista or "")
    tags = []
    for t in itens:
        t = t.strip().lstrip("#").strip()
        if t and t.lower() not in [x.lower() for x in tags]:
            tags.append(t[:60])
    return tags


def _limpar_hashtags(itens) -> list[str]:
    saida = []
    for h in itens or []:
        h = "#" + re.sub(r"[^\wÀ-ÿ]", "", str(h).lstrip("#"))
        if len(h) > 1 and h.lower() not in [x.lower() for x in saida]:
            saida.append(h)
    return saida[:MAX_HASHTAGS]


def checar(descricao: str, tags: list[str], hashtags: list[str]) -> list[str]:
    """Avisos sobre os limites e as boas práticas (vazia = tudo certo)."""
    avisos = []
    linha_1 = (descricao or "").strip().splitlines()[0] if (descricao or "").strip() else ""
    if not linha_1:
        avisos.append("a descrição está vazia")
    elif len(linha_1) > LIMITE_LINHA_1:
        avisos.append(f"a 1ª linha tem {len(linha_1)} caracteres; o Instagram corta em ~{LIMITE_LINHA_1}")
    no_texto = re.findall(r"#\w+", descricao or "")
    if len(set(no_texto) | set(hashtags)) > MAX_HASHTAGS:
        avisos.append(f"mais de {MAX_HASHTAGS} hashtags: o Instagram não aceita e o excesso não ajuda no YouTube")
    if len(", ".join(tags)) > MAX_TAGS_CHARS:
        avisos.append(f"as tags passam de {MAX_TAGS_CHARS} caracteres (limite do YouTube)")
    if len(re.findall(r",", descricao or "")) > 25:
        avisos.append("a descrição parece uma lista de palavras-chave (o YouTube trata como spam)")
    if any(_CONVERSA.match(linha) for linha in (descricao or "").splitlines()):
        avisos.append("a descrição tem uma frase do assistente de IA falando com você (sai na hora de publicar)")
    return avisos


def _regras(roteiro: dict, perfil) -> dict:
    """Versão sem IA: usada quando o Claude Code não está disponível."""
    from .entrada import _conteudo, _tema
    texto = " ".join(c.get("texto", "") for c in roteiro.get("cenas", []))
    tema = _tema(texto)
    titulo = roteiro.get("titulo") or roteiro.get("manchete") or ""
    primeira = (roteiro.get("manchete") or titulo).strip()
    resumo = roteiro.get("cenas", [{}])[0].get("texto", "").strip()
    from .mercados import texto as frase
    from .palavra import chamada_descricao
    chamada = chamada_descricao(perfil.dados)  # a mesma chamada do fim do vídeo (Comenta DARK...)
    linhas = [primeira[:LIMITE_LINHA_1], "", resumo, "", *([chamada, ""] if chamada else []),
              frase(perfil.dados, "seguir", arroba=perfil.dados.get("arroba", ""))]
    from collections import Counter
    # as palavras que mais se repetem dizem o assunto melhor que as mais compridas
    contagem = Counter(p for p in _conteudo(texto) if p not in GENERICAS)
    palavras = list(dict.fromkeys([tema] + [p for p, _ in contagem.most_common(12)]))[:8]
    nicho = (perfil.dados.get("nicho") or "curiosidades").split(",")[0].strip()
    hashtags = _limpar_hashtags([nicho, tema] + [h.lstrip("#") for h in frase(perfil.dados, "hashtags")][1:])
    return {"descricao": "\n".join(linhas), "tags": _limpar_tags([titulo, nicho] + palavras), "hashtags": hashtags}


def _com_ia(roteiro: dict, perfil) -> dict | None:
    from . import palavra
    from .leva import _claude, rodar_claude
    from .mercados import de as mercado_de
    from .perfis import resumo_persona
    if not _claude():
        return None
    mercado = mercado_de(perfil.dados)
    falas = "\n".join(c.get("texto", "") for c in roteiro.get("cenas", []))
    pedido = (
        "Escreva a descrição, as tags e as hashtags para publicar este vídeo curto no YouTube e no Instagram. "
        "Responda APENAS com um JSON: {\"descricao\": \"...\", \"tags\": [\"...\"], \"hashtags\": [\"#...\"]}.\n"
        f"Regras: a 1ª linha da descrição tem até {LIMITE_LINHA_1} caracteres, traz a palavra que as pessoas buscariam "
        "e um gancho que dá vontade de assistir, sem entregar a resposta; depois 2 ou 3 frases que resumem o que o vídeo "
        "ensina e uma chamada para comentar ou mandar para alguém. Nunca ponha fontes, links nem endereços de site. "
        + palavra.instrucao_descricao(perfil.dados)
        + "Nada de lista de palavras-chave, "
        "nada de promessa que o vídeo não cumpre. Tags: de 8 a 15 termos do assunto, do mais específico ao mais geral, "
        f"incluindo grafias erradas comuns, até {MAX_TAGS_CHARS} caracteres no total. Hashtags: de 3 a 5, ligadas ao "
        f"assunto (nunca mais de {MAX_HASHTAGS}). Tudo em {mercado['lingua']}, para o {mercado['publico']}: as tags e "
        "hashtags são as que esse público digita na busca.\n"
        + (f"Personalidade do canal: {resumo_persona(perfil.dados)}\n" if resumo_persona(perfil.dados) else "")
        + f"Canal: {perfil.dados.get('nome')} ({perfil.dados.get('arroba')}), nicho {perfil.dados.get('nicho')}.\n"
        f"Título: {roteiro.get('titulo')}\nNarração:\n{falas}"
    )
    try:
        proc = rodar_claude(pedido, timeout=5 * 60, tarefa="descricao")  # sem ferramentas: só escreve o texto
        bloco = re.search(r"\{.*\}", proc.stdout, re.S)
        dados = json.loads(bloco.group(0)) if bloco else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None
    if not dados or not dados.get("descricao"):
        return None
    return {"descricao": sem_fontes(str(dados["descricao"])), "tags": _limpar_tags(dados.get("tags", [])),
            "hashtags": _limpar_hashtags(dados.get("hashtags", []))}


def gerar(perfil, caminho: Path, refazer: bool = False) -> dict:
    """Preenche o que estiver no modo automático e ainda vazio (ou tudo, com refazer)."""
    atual = ler(perfil, caminho.name)
    precisa_desc = atual["descricao_modo"] == "ia" and (refazer or not atual["descricao"])
    precisa_tags = atual["tags_modo"] == "ia" and (refazer or not atual["tags"])
    if not (precisa_desc or precisa_tags):
        return atual
    roteiro = json.loads(caminho.read_text(encoding="utf-8"))
    novo = _com_ia(roteiro, perfil)
    origem = "claude" if novo else "regras"
    novo = novo or _regras(roteiro, perfil)
    mudancas = {"gerado_por": origem}
    if precisa_desc:
        mudancas["descricao"] = novo["descricao"]
    if precisa_tags:
        mudancas["tags"], mudancas["hashtags"] = novo["tags"], novo["hashtags"]
    salvar(perfil, caminho.name, mudancas)
    return ler(perfil, caminho.name)


def para_publicar(perfil, caminho: Path) -> dict:
    """O que a publicação usa: garante que nada vá ao ar sem descrição (gera na hora se faltar)."""
    dados = gerar(perfil, caminho)
    if not dados["descricao"].strip():
        dados = {**dados, **_regras(json.loads(caminho.read_text(encoding="utf-8")), perfil)}
    return {**dados, "descricao": sem_fontes(dados["descricao"])}


# cabeçalho de lista de fontes em qualquer língua do mercados.py (e variações comuns)
_CABECALHO_FONTES = re.compile(r"^\s*(fontes?|sources?|fuentes?|fonti|quellen|refer[eê]ncias?|references?)\s*:?\s*$",
                               re.I)
_LINK = re.compile(r"https?://\S+|www\.\S+", re.I)


def sem_fontes(texto: str) -> str:
    """Tira da descrição a lista de fontes e qualquer link (decisão do dono em 2026-11-10: as fontes ficam só no
    roteiro, em "fontes", nunca no texto publicado). Crédito de música e da NASA continua, sem link. Também tira a
    frase do assistente de IA dirigida a quem pediu o texto (sem_conversa)."""
    saida, na_lista = [], False
    for linha in (texto or "").splitlines():
        if _CABECALHO_FONTES.match(linha):
            na_lista = True
            continue
        if na_lista and (not linha.strip() or linha.lstrip().startswith(("-", "•", "*")) or _LINK.search(linha)):
            continue  # itens da lista de fontes; a lista acaba na primeira linha de texto comum
        na_lista = False
        if _LINK.search(linha):
            linha = re.sub(r"\s{2,}", " ", _LINK.sub("", linha)).rstrip(" :-–")
            if not linha.strip() or _CABECALHO_FONTES.match(linha):
                continue  # a linha era só um link (ou "Fontes: link, link")
        saida.append(linha)
    return sem_conversa(re.sub(r"\n{3,}", "\n\n", "\n".join(saida)).strip())


# frase do assistente de IA que vaza para o texto publicado (8ª leva de reels, 2026-12-18: uma legenda saiu com
# "Se quiser, já começo o roteiro do episódio 2..."). Só a frase dirigida a quem pediu o texto: "Se quiser saber
# mais, comenta DARK" é chamada do canal e fica.
_CONVERSA = re.compile(
    r"^\s*(?:"
    r"(?:se quiser|caso queira|se preferir)\b.{0,80}?\b(?:posso|fa[çc]o|come[çc]o|escrevo|crio|preparo|monto|ajusto|"
    r"gero|refa[çc]o|adapto)\b"
    r"|(?:posso|quer que eu|gostaria que eu|deseja que eu)\b.{0,120}?\b(?:roteiro|descri[çc][ãa]o|legenda|vers[ãa]o|"
    r"epis[óo]dio|texto|hashtags?|tags?|t[íi]tulo)"
    r"|(?:aqui est[áa]|segue|seguem)\b.{0,40}?\b(?:a descri[çc][ãa]o|a legenda|o texto|as tags|as hashtags|o roteiro|"
    r"o t[íi]tulo)\b"
    r"|(?:espero que (?:isso|essa|esta|este|a descri)|me avise se|fico [àa] disposi[çc][ãa]o)"
    r"|(?:here is|here's) (?:the|your)\b|let me know if\b|if you(?:'d)? like,? i\b"
    r")", re.I)


def sem_conversa(texto: str) -> str:
    """Tira as linhas em que o assistente de IA fala com quem pediu o texto, em vez de falar com o público."""
    linhas = [linha for linha in (texto or "").splitlines() if not _CONVERSA.match(linha)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()


def limpar_publicadas(perfil, aplicar: bool = False) -> list[dict]:
    """Tira fontes e links das descrições dos vídeos que já estão no YouTube (videos.update, pede youtube.force-ssl).
    Sem aplicar, só lista o que mudaria. O Instagram não deixa editar a legenda pela API: isso fica com o dono."""
    from . import seguranca
    from .publicar import _servico
    arquivo = perfil.controle / "estado.json"
    if not arquivo.exists():
        return []  # canal sem nada publicado
    estado = json.loads(arquivo.read_text(encoding="utf-8"))
    ids = {v["youtube"]: slug for slug, v in estado.items() if isinstance(v, dict) and v.get("youtube")}
    servico, mudados = _servico(), []
    lista = list(ids)
    for i in range(0, len(lista), 50):
        resposta = servico.videos().list(part="snippet", id=",".join(lista[i:i + 50])).execute()
        for item in resposta.get("items", []):
            snippet = item["snippet"]
            limpa = sem_fontes(snippet.get("description", ""))
            if limpa == snippet.get("description", "").strip():
                continue
            mudados.append({"id": item["id"], "slug": ids[item["id"]], "titulo": snippet.get("title", "")})
            if aplicar:
                corpo = {"id": item["id"], "snippet": {"title": snippet["title"], "description": limpa,
                                                       "categoryId": snippet["categoryId"],
                                                       **{k: snippet[k] for k in ("tags", "defaultLanguage",
                                                                                  "defaultAudioLanguage")
                                                          if k in snippet}}}
                try:
                    servico.videos().update(part="snippet", body=corpo).execute()
                except Exception as erro:  # noqa: BLE001 — um vídeo que falha não para os outros
                    mudados[-1]["erro"] = seguranca.ocultar(erro)[:200]
    return mudados
