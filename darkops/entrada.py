# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Outros jeitos de começar um vídeo: roteiro pronto (texto) ou narração pronta (áudio).

- roteiro pronto: o texto é dividido em cenas pelo ritmo do canal (ritmo_corte_s), sempre em fim de frase,
  e cada cena ganha uma busca de imagem com as palavras mais fortes dela (revise no editor de cenas).
- narração pronta: o áudio é transcrito pelo Azure Speech com o tempo de cada palavra, cortado em cenas
  nas pausas da fala e cada cena usa o próprio trecho do áudio (sem voz sintética).
"""
import json
import os
import re
import subprocess
import urllib.request
import wave
from pathlib import Path

import imageio_ffmpeg

from . import config

PALAVRAS_POR_S = 2.6  # ritmo médio de narração em português
TICKS = 10_000_000    # o Azure mede tempo em unidades de 100 ns
PARADAS = set("""a o as os um uma uns umas de da do das dos em na no nas nos por para pra com sem que e ou mas se
eu tu ele ela nós vós eles elas você vocês isso isto aquilo esse essa este esta aquele aquela seu sua seus suas meu
minha é são foi era ser ter tem tinha há mais menos muito muita muitos muitas já não sim também como quando onde
porque então assim ainda até só lá aqui ali bem tão the of and to in is it that""".split())


def _frases(texto: str) -> list[str]:
    texto = re.sub(r"\s+", " ", texto).strip()
    return [f.strip() for f in re.split(r"(?<=[.!?…])\s+", texto) if f.strip()]


def _conteudo(texto: str) -> list[str]:
    return [p for p in re.findall(r"[\wÀ-ÿ]+", texto.lower()) if p not in PARADAS and len(p) > 3]


def _tema(texto: str) -> str:
    """A palavra de conteúdo que mais se repete no roteiro inteiro (o assunto do vídeo)."""
    from collections import Counter
    contagem = Counter(_conteudo(texto))
    return contagem.most_common(1)[0][0] if contagem else ""


def _busca(texto: str, tema: str = "") -> str:
    """O assunto do vídeo + as palavras mais longas da cena: ponto de partida para a busca de imagem."""
    vistas = [p for p in dict.fromkeys(_conteudo(texto)) if p != tema]
    return " ".join(([tema] if tema else []) + sorted(vistas, key=len, reverse=True)[:3 - bool(tema)])


def cenas_de_texto(texto: str, ritmo_s: float = 4) -> list[dict]:
    """Agrupa as frases até chegar perto do tamanho de cena do ritmo do canal."""
    alvo = max(int(ritmo_s * PALAVRAS_POR_S), 6)
    cenas, atual = [], []
    for frase in _frases(texto):
        atual.append(frase)
        if sum(len(f.split()) for f in atual) >= alvo:
            cenas.append(" ".join(atual))
            atual = []
    if atual:
        if cenas and sum(len(f.split()) for f in atual) < alvo // 2:
            cenas[-1] += " " + " ".join(atual)  # sobra curta junta com a cena anterior
        else:
            cenas.append(" ".join(atual))
    tema = _tema(texto)
    return [{"texto": c, "visual": _busca(c, tema), "visual_idioma": "pt"} for c in cenas]


# ---------- narração pronta ----------

def _ffmpeg(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", *args], capture_output=True,
                          text=True, errors="replace")


def _duracao(wav: Path) -> float:
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


def _cortes(wav: Path, total: float, maximo: float = 50) -> list[float]:
    """Pontos de corte nas pausas da fala, com trechos de no máximo ~50 s (o limite do Azure é 60 s)."""
    saida = _ffmpeg("-i", str(wav), "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-").stderr
    pausas = [(float(a) + float(b)) / 2 for a, b in zip(re.findall(r"silence_start: ([\d.]+)", saida),
                                                        re.findall(r"silence_end: ([\d.]+)", saida))]
    cortes, inicio = [], 0.0
    while total - inicio > maximo:
        candidatas = [p for p in pausas if inicio + 10 < p <= inicio + maximo]
        corte = candidatas[-1] if candidatas else inicio + maximo
        cortes.append(corte)
        inicio = corte
    return cortes


def _transcrever_trecho(wav: Path, idioma: str) -> list[dict]:
    chave, regiao = os.getenv("AZURE_SPEECH_KEY", ""), os.getenv("AZURE_SPEECH_REGION", "brazilsouth")
    if not chave:
        raise SystemExit("a narração pronta precisa da chave do Azure Speech (Estúdio > Conexões)")
    lingua = {"pt": "pt-BR", "en": "en-US", "es": "es-MX"}.get(idioma, idioma)
    url = (f"https://{regiao}.stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1"
           f"?language={lingua}&format=detailed&wordLevelTimestamps=true")
    req = urllib.request.Request(url, data=wav.read_bytes(), headers={
        "Ocp-Apim-Subscription-Key": chave, "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000"})
    resposta = json.loads(urllib.request.urlopen(req, timeout=180).read())
    if resposta.get("RecognitionStatus") != "Success" or not resposta.get("NBest"):
        return []
    melhor = resposta["NBest"][0]
    exibidas = melhor.get("Display", "").split()
    palavras = melhor.get("Words", [])
    # o texto exibido tem pontuação e maiúsculas; usa ele quando bate palavra por palavra com os tempos
    usar_exibidas = len(exibidas) == len(palavras)
    return [{"texto": exibidas[i] if usar_exibidas else w["Word"],
             "inicio": w["Offset"] / TICKS, "fim": (w["Offset"] + w["Duration"]) / TICKS}
            for i, w in enumerate(palavras)]


def transcrever(audio: Path, idioma: str, pasta: Path) -> tuple[Path, list[dict]]:
    """WAV 16 kHz mono do áudio inteiro + palavras com tempo absoluto."""
    pasta.mkdir(parents=True, exist_ok=True)
    wav = pasta / "narracao-16k.wav"
    r = _ffmpeg("-loglevel", "error", "-y", "-i", str(audio), "-ac", "1", "-ar", "16000", str(wav))
    if r.returncode != 0:
        raise SystemExit(f"não consegui ler o áudio: {r.stderr[-300:]}")
    total = _duracao(wav)
    limites = [0.0, *_cortes(wav, total), total]
    palavras = []
    for i, (ini, fim) in enumerate(zip(limites, limites[1:])):
        trecho = pasta / f"trecho{i:02d}.wav"
        _ffmpeg("-loglevel", "error", "-y", "-ss", f"{ini:.3f}", "-to", f"{fim:.3f}", "-i", str(wav), str(trecho))
        palavras += [{**p, "inicio": p["inicio"] + ini, "fim": p["fim"] + ini}
                     for p in _transcrever_trecho(trecho, idioma)]
        trecho.unlink(missing_ok=True)
    return wav, palavras


def cenas_de_narracao(audio: Path, idioma: str, ritmo_s: float, pasta_midia: Path, nome: str) -> list[dict]:
    """Corta o áudio original em cenas (fim de frase perto do ritmo do canal) e guarda o tempo das palavras
    de cada cena, relativo ao começo dela, para a legenda sair sincronizada."""
    trabalho = config.OBRA / "narracoes" / nome
    _, palavras = transcrever(audio, idioma, trabalho)
    if not palavras:
        raise SystemExit("não reconheci fala nesse áudio")
    grupos, atual = [], []
    for i, p in enumerate(palavras):
        atual.append(p)
        duracao = p["fim"] - atual[0]["inicio"]
        fim_de_frase = p["texto"][-1:] in ".!?…"
        pausa = i + 1 < len(palavras) and palavras[i + 1]["inicio"] - p["fim"] > 0.35
        if duracao >= ritmo_s and (fim_de_frase or pausa) or duracao >= ritmo_s * 2.5:
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    pasta_midia.mkdir(parents=True, exist_ok=True)
    tema = _tema(" ".join(p["texto"] for p in palavras))
    cenas = []
    for n, g in enumerate(grupos, 1):
        # cada cena começa logo depois do fim da anterior, para não perder respiração nem cortar sílaba
        inicio = 0.0 if n == 1 else (grupos[n - 2][-1]["fim"] + g[0]["inicio"]) / 2
        fim = (g[-1]["fim"] + grupos[n][0]["inicio"]) / 2 if n < len(grupos) else g[-1]["fim"] + 0.4
        arquivo = pasta_midia / f"{nome}-narracao-{n:02d}.wav"
        _ffmpeg("-loglevel", "error", "-y", "-ss", f"{inicio:.3f}", "-to", f"{fim:.3f}", "-i", str(audio),
                "-ac", "2", "-ar", "48000", str(arquivo))
        texto = " ".join(p["texto"] for p in g)
        cenas.append({"texto": texto, "visual": _busca(texto, tema), "visual_idioma": "pt", "audio": f"midia/{arquivo.name}", "pausa": 0,
                      "palavras": [{"texto": p["texto"], "inicio": round(p["inicio"] - inicio, 3),
                                    "fim": round(p["fim"] - inicio, 3)} for p in g]})
    return cenas


# ---------- narração gravada pelo dono, para um roteiro que já está na fila ----------
# O dono lê o roteiro inteiro numa gravação só. O faster-whisper do PC (voz_local) ouve a gravação com o tempo de
# cada palavra, as palavras do roteiro são casadas com as ouvidas (difflib) e cada cena ganha o seu trecho do áudio e
# as palavras do roteiro no tempo da fala. Voz 100% própria, sem serviço de terceiros (pedido do dono, 2026-11-23;
# ideia vista no concorrente zebubit/maquina-de-reels).
COBERTURA_MIN = 0.6  # abaixo disso a gravação não é a leitura deste roteiro
# limpeza leve de gravação caseira: tira o grave do ambiente e o chiado, segura os picos e deixa a voz a -16 LUFS
# (a mixagem final leva o vídeo inteiro a -14 em render.juntar)
LIMPEZA = ("highpass=f=70,afftdn=nr=10:nf=-50,"
           "acompressor=threshold=-20dB:ratio=2.5:attack=10:release=150:makeup=1,loudnorm=I=-16:TP=-1.5:LRA=9")
PREFIXO_GRAVACAO = "-gravacao-"


def _normal(palavra: str) -> str:
    import unicodedata
    sem_acento = unicodedata.normalize("NFD", str(palavra)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sem_acento.lower())


def alinhar(textos: list[str], ouvidas: list[dict]) -> tuple[list[list[dict]], float, list[dict]]:
    """As palavras de cada cena do roteiro com o tempo achado na gravação.

    Devolve (palavras por cena, fração das palavras do roteiro achadas na gravação, sobras). Sobra é um trecho de 3
    ou mais palavras ouvidas que não estão no roteiro (frase repetida, comentário, erro): {"inicio", "fim", "texto"}.
    Palavra do roteiro que não foi achada fica entre as vizinhas."""
    import difflib
    tokens = [(k, w) for k, t in enumerate(textos) for w in str(t).split()]
    a = [_normal(w) for _, w in tokens]
    b = [_normal(p["texto"]) for p in ouvidas]
    inicios, fins = [0.0] * len(a), [0.0] * len(a)
    achou = [False] * len(a)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for bloco in sm.get_matching_blocks():
        for d in range(bloco.size):
            if a[bloco.a + d]:
                p = ouvidas[bloco.b + d]
                inicios[bloco.a + d], fins[bloco.a + d] = float(p["inicio"]), float(p["fim"])
                achou[bloco.a + d] = True
    achadas = sum(achou)
    # só o que sobra puro (insert): na troca (replace) a gravação disse outra coisa no lugar do texto, e fica
    sobras = [{"inicio": float(ouvidas[j1]["inicio"]), "fim": float(ouvidas[j2 - 1]["fim"]),
               "texto": " ".join(p["texto"] for p in ouvidas[j1:j2])[:80]}
              for tag, _, _, j1, j2 in sm.get_opcodes() if tag == "insert" and j2 - j1 >= 3]
    comeco = float(ouvidas[0]["inicio"]) if ouvidas else 0.0
    final = float(ouvidas[-1]["fim"]) if ouvidas else 0.0
    i = 0
    while i < len(a):  # sem par: divide o espaço entre a vizinha de antes e a de depois
        if achou[i]:
            i += 1
            continue
        j = i
        while j < len(a) and not achou[j]:
            j += 1
        de = fins[i - 1] if i else comeco
        ate = inicios[j] if j < len(a) else max(final, de)
        passo = max(ate - de, 0.0) / (j - i)
        for k in range(i, j):
            inicios[k], fins[k] = de + passo * (k - i), de + passo * (k - i + 1)
        i = j
    por_cena: list[list[dict]] = [[] for _ in textos]
    for (k, w), ini, fim in zip(tokens, inicios, fins):
        por_cena[k].append({"texto": w, "inicio": ini, "fim": fim})
    return por_cena, achadas / max(len(a), 1), sobras


def _sem_sobras(ini: float, fim: float, sobras: list[dict], folga: float = 0.06) -> list[tuple[float, float]]:
    """Os pedaços de [ini, fim] que ficam no áudio da cena, sem as sobras (erro e regravação) que caem dentro."""
    pedacos, pos = [], ini
    for s in sorted(sobras, key=lambda s: s["inicio"]):
        a, b = max(ini, s["inicio"] - folga), min(fim, s["fim"] + folga)
        if b <= a or b <= pos:
            continue
        if a > pos:
            pedacos.append((pos, a))
        pos = max(pos, b)
    if fim > pos:
        pedacos.append((pos, fim))
    return [(a, b) for a, b in pedacos if b - a > 0.02]


def _no_corte(t: float, pedacos: list[tuple[float, float]]) -> float:
    """Tempo t da gravação inteira no áudio da cena montado com os pedaços."""
    acumulado = 0.0
    for a, b in pedacos:
        if t <= b:
            return acumulado + max(0.0, t - a)
        acumulado += b - a
    return acumulado


def _salvar_roteiro(caminho: Path, roteiro: dict) -> None:
    caminho.write_text(json.dumps(roteiro, ensure_ascii=False, indent=2), encoding="utf-8")


def gravar_narracao(caminho: Path, audio: Path, idioma: str = "pt") -> dict:
    """Usa a gravação do dono como narração do roteiro (cenas[].audio e cenas[].palavras). Devolve o resumo."""
    from . import voz_local
    caminho, audio = Path(caminho), Path(audio)
    roteiro = json.loads(caminho.read_text(encoding="utf-8"))
    if roteiro.get("tipo") == "corte":
        raise SystemExit("corte de live já usa a voz da própria live")
    if not roteiro.get("cenas"):
        raise SystemExit("o roteiro não tem cenas")
    if not voz_local.tem_escuta():
        raise SystemExit("falta a transcrição no PC (faster-whisper): rode python -m darkops instalar-voz-local")
    slug = re.sub(r"[^\w-]", "", str(roteiro.get("slug") or caminho.stem)) or "roteiro"
    trabalho = config.OBRA / "narracoes" / slug
    trabalho.mkdir(parents=True, exist_ok=True)
    limpo = trabalho / "gravacao-limpa.wav"
    r = _ffmpeg("-loglevel", "error", "-y", "-i", str(audio), "-af", LIMPEZA, "-ac", "2", "-ar", "48000",
                "-c:a", "pcm_s16le", str(limpo))
    if r.returncode != 0:
        raise SystemExit(f"não consegui ler a gravação: {r.stderr[-300:]}")
    total = _duracao(limpo)
    print(f"ouvindo a gravação ({total:.0f} s) com o faster-whisper do PC")
    ouvidas = voz_local.transcrever(limpo, idioma, palavras=True).get("palavras") or []
    if not ouvidas:
        raise SystemExit("não reconheci fala nessa gravação")
    textos = [str(c.get("texto") or "") for c in roteiro["cenas"]]
    por_cena, cobertura, sobras = alinhar(textos, ouvidas)
    if cobertura < COBERTURA_MIN:
        raise SystemExit(f"a gravação não bate com o roteiro: só {cobertura:.0%} das palavras foram achadas. "
                         "Grave lendo o texto das cenas, na ordem")
    # corte entre cenas no meio do silêncio entre a última palavra de uma e a primeira da outra
    # cada cena vai de pouco antes da 1ª palavra a pouco depois da última (respiração curta, como a pausa da voz do
    # canal); o silêncio longo entre cenas e as sobras (erro e regravação) ficam fora
    pasta = caminho.parent / "midia"
    pasta.mkdir(parents=True, exist_ok=True)
    fim_anterior = 0.0
    for k, c in enumerate(roteiro["cenas"]):
        g = por_cena[k] or [{"texto": "", "inicio": fim_anterior, "fim": fim_anterior}]
        proxima = next((por_cena[n][0]["inicio"] for n in range(k + 1, len(por_cena)) if por_cena[n]), total)
        ini = max(fim_anterior, g[0]["inicio"] - 0.15)
        fim = min(proxima - 0.05, g[-1]["fim"] + 0.35) if k < len(por_cena) - 1 else min(total, g[-1]["fim"] + 0.4)
        fim = max(fim, ini + 0.1)
        fim_anterior = fim
        pedacos = _sem_sobras(ini, fim, sobras)
        arquivo = pasta / f"{slug}{PREFIXO_GRAVACAO}{k + 1:02d}.wav"
        filtro = "".join(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[p{n}];"
                         for n, (a, b) in enumerate(pedacos))
        filtro += "".join(f"[p{n}]" for n in range(len(pedacos))) + f"concat=n={len(pedacos)}:v=0:a=1[s]"
        r = _ffmpeg("-loglevel", "error", "-y", "-i", str(limpo), "-filter_complex", filtro, "-map", "[s]",
                    "-c:a", "pcm_s16le", str(arquivo))
        if r.returncode != 0:
            raise SystemExit(f"não consegui cortar a cena {k + 1}: {r.stderr[-200:]}")
        dur = sum(b - a for a, b in pedacos)
        c["audio"] = f"midia/{arquivo.name}"
        c["palavras"] = [{"texto": p["texto"], "inicio": round(min(dur, _no_corte(p["inicio"], pedacos)), 3),
                          "fim": round(min(dur, _no_corte(p["fim"], pedacos)), 3)} for p in por_cena[k]]
        c["pausa"] = 0  # a respiração já está no trecho
    roteiro["narracao_gravada"] = {"arquivo": audio.name, "quando": __import__("time").strftime("%Y-%m-%d %H:%M"),
                                   "cobertura": round(cobertura, 3), "duracao_s": round(total, 1)}
    reaprovar = bool(roteiro.get("aprovado"))
    if reaprovar:  # o vídeo vai mudar: o dono vê a prévia nova antes de sair
        roteiro["aprovado"] = False
    _salvar_roteiro(caminho, roteiro)
    return {"cenas": len(roteiro["cenas"]), "cobertura": cobertura, "sobras": sobras, "duracao_s": total,
            "reaprovar": reaprovar}


def remover_narracao(caminho: Path) -> int:
    """Volta o roteiro para a voz do canal: tira os trechos da gravação das cenas (os arquivos ficam em midia/)."""
    caminho = Path(caminho)
    roteiro = json.loads(caminho.read_text(encoding="utf-8"))
    n = 0
    for c in roteiro.get("cenas") or []:
        if PREFIXO_GRAVACAO in str(c.get("audio") or ""):
            for campo in ("audio", "palavras", "pausa"):
                c.pop(campo, None)
            n += 1
    if roteiro.pop("narracao_gravada", None) is not None or n:
        roteiro["aprovado"] = False
        _salvar_roteiro(caminho, roteiro)
    return n
