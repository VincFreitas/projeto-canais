# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Narração com motores plugáveis e legendas ASS sincronizadas por palavra.

Motores:
- edge: vozes neurais da Microsoft via edge-tts. Grátis, mas é um serviço não oficial, sem contrato de uso
  comercial, que às vezes recusa conexões. Só para quem escolhe de propósito (a tela e o diagnóstico avisam).
- piper: offline, grátis, roda na máquina. Qualidade média. A voz pt_BR-faber tem gravações CC BY na cadeia de
  treino (e a base lessac nas cópias antigas): também só de propósito, com aviso.
- elevenlabs: pago (ELEVENLABS_API_KEY), melhor qualidade, tempos por caractere.
- azure: oficial da Microsoft (AZURE_SPEECH_KEY + AZURE_SPEECH_REGION), mesmas vozes do edge,
  camada grátis de 500 mil caracteres/mês.
- chirp: Google Cloud Text-to-Speech, vozes Chirp 3 HD (GOOGLE_TTS_API_KEY), 1 milhão de caracteres grátis/mês.
- gemini: Gemini TTS (GEMINI_API_KEY), voz dirigida por instrução; cota grátis pequena e não publicada.
- chatterbox: Chatterbox Multilingual (MIT) no próprio PC, no ambiente dados/apps/vozes; clona voz própria.
- kokoro: Kokoro-82M (Apache 2.0) no próprio PC, grátis e sem chave, no ambiente dados/apps/voz-local (voz_local.py).
Os três últimos não devolvem o tempo das palavras: ele é estimado por frase, como no Piper.
"""
import asyncio
import base64
import io
import json
import re
import wave
from pathlib import Path
from xml.sax.saxutils import escape

import edge_tts
import requests

from . import config

TICKS = 10_000_000  # edge-tts mede offset em unidades de 100 ns
VOZES_PIPER = {"pt": "pt_BR-faber-medium", "en": "en_US-ryan-high", "es": "es_MX-ald-medium"}
PASTA_PIPER = config.RAIZ / "assets" / "vozes"


def _fator(velocidade: str) -> float:
    """'+10%' -> 1.10"""
    achado = re.fullmatch(r"([+-]\d+)%", velocidade.strip())
    return 1 + int(achado.group(1)) / 100 if achado else 1.0


def _frases(texto: str) -> list[str]:
    return [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f]


def _estimar(frases_pcm: list[tuple[str, bytes]], taxa: int, destino: Path) -> list[dict]:
    """Junta o PCM das frases num WAV e divide o tempo de cada frase entre as palavras pelo tamanho delas."""
    palavras, t = [], 0.0
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        for frase, pcm in frases_pcm:
            w.writeframes(pcm)
            dur = len(pcm) / 2 / taxa
            tokens = frase.split()
            pesos = [len(p) + 1 for p in tokens]
            total, acumulado = sum(pesos), 0
            for p, peso in zip(tokens, pesos):
                inicio = t + dur * acumulado / total
                acumulado += peso
                palavras.append({"texto": p, "inicio": inicio, "fim": t + dur * acumulado / total})
            t += dur
    return palavras


# ---------- motores ----------

async def _edge_async(texto: str, voz: str, velocidade: str, mp3: Path) -> list[dict]:
    com = edge_tts.Communicate(texto, voz, rate=velocidade, boundary="WordBoundary")
    palavras = []
    with open(mp3, "wb") as f:
        async for pedaco in com.stream():
            if pedaco["type"] == "audio":
                f.write(pedaco["data"])
            elif pedaco["type"] == "WordBoundary":
                palavras.append({
                    "texto": pedaco["text"],
                    "inicio": pedaco["offset"] / TICKS,
                    "fim": (pedaco["offset"] + pedaco["duration"]) / TICKS,
                })
    return palavras


def _edge(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    mp3 = base.with_suffix(".mp3")
    ultimo = None
    for _ in range(3):
        try:
            return mp3, asyncio.run(_edge_async(texto, voz, velocidade, mp3))
        except Exception as erro:  # o serviço derruba conexões com frequência
            ultimo = erro
    raise ConnectionError(f"edge-tts indisponível: {ultimo}")


def _piper(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    from piper import PiperVoice, SynthesisConfig
    from piper.download_voices import download_voice

    modelo = PASTA_PIPER / f"{voz}.onnx"
    if not modelo.exists():
        print(f"  baixando voz Piper {voz}")
        PASTA_PIPER.mkdir(parents=True, exist_ok=True)
        download_voice(voz, PASTA_PIPER)
    voice = PiperVoice.load(str(modelo))
    ajuste = SynthesisConfig(length_scale=1 / _fator(velocidade))
    partes = []
    for frase in _frases(texto):
        pcm = b"".join(c.audio_int16_bytes for c in voice.synthesize(frase, syn_config=ajuste))
        partes.append((frase, pcm))
    wav = base.with_suffix(".wav")
    return wav, _estimar(partes, voice.config.sample_rate, wav)


def _elevenlabs(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    if not config.ELEVENLABS_API_KEY:
        raise SystemExit("motor elevenlabs exige ELEVENLABS_API_KEY no .env")
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voz}/with-timestamps",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": config.ELEVENLABS_API_KEY},
        json={"text": texto, "model_id": config.ELEVENLABS_MODELO,
              "voice_settings": {"speed": max(0.7, min(1.2, _fator(velocidade)))}},
        timeout=300,
    )
    r.raise_for_status()
    dados = r.json()
    mp3 = base.with_suffix(".mp3")
    mp3.write_bytes(base64.b64decode(dados["audio_base64"]))
    al = dados["alignment"]
    palavras, atual = [], None
    for ch, ini, fim in zip(al["characters"], al["character_start_times_seconds"],
                            al["character_end_times_seconds"]):
        if ch.isspace():
            atual = None
            continue
        if atual is None:
            atual = {"texto": "", "inicio": ini, "fim": fim}
            palavras.append(atual)
        atual["texto"] += ch
        atual["fim"] = fim
    return mp3, palavras


def _azure(texto: str, voz: str, velocidade: str, base: Path, fala: str | None = None) -> tuple[Path, list[dict]]:
    """fala = língua do roteiro (ex.: "pt-BR"). Voz Multilingual de outro país (fr-FR-Remy...) fala nessa língua."""
    if not (config.AZURE_SPEECH_KEY and config.AZURE_SPEECH_REGION):
        raise SystemExit("motor azure exige AZURE_SPEECH_KEY e AZURE_SPEECH_REGION no .env")
    lingua = "-".join(voz.split("-")[:2])
    trocar = bool(fala) and "Multilingual" in voz and fala != lingua
    partes = []
    for frase in _frases(texto):
        corpo = f"<lang xml:lang='{fala}'>{escape(frase)}</lang>" if trocar else escape(frase)
        ssml = (f"<speak version='1.0' xml:lang='{lingua}'><voice name='{voz}'>"
                f"<prosody rate='{velocidade}'>{corpo}</prosody></voice></speak>")
        r = requests.post(
            f"https://{config.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1",
            headers={"Ocp-Apim-Subscription-Key": config.AZURE_SPEECH_KEY,
                     "Content-Type": "application/ssml+xml",
                     "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm", "User-Agent": "canais-dark"},
            data=ssml.encode("utf-8"), timeout=120,
        )
        r.raise_for_status()
        with wave.open(io.BytesIO(r.content)) as w:
            partes.append((frase, w.readframes(w.getnframes())))
    wav = base.with_suffix(".wav")
    return wav, _estimar(partes, 24000, wav)


def _locale(idioma: str) -> str:
    return "-".join(config.VOZ_PADRAO.get(idioma, config.VOZ_PADRAO["pt"]).split("-")[:2])  # "pt" -> "pt-BR"


def _chirp(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    """Google Cloud Text-to-Speech, vozes Chirp 3 HD. A chave vai no cabeçalho, nunca na URL (que pode ir para log)."""
    if not config.GOOGLE_TTS_API_KEY:
        raise SystemExit("motor chirp exige GOOGLE_TTS_API_KEY (Estúdio > Chaves)")
    lingua = "-".join(voz.split("-")[:2])
    partes = []
    for frase in _frases(texto):
        r = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize",
                          headers={"X-Goog-Api-Key": config.GOOGLE_TTS_API_KEY},
                          json={"input": {"text": frase}, "voice": {"languageCode": lingua, "name": voz},
                                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000,
                                                "speakingRate": _fator(velocidade)}},
                          timeout=120)
        r.raise_for_status()
        with wave.open(io.BytesIO(base64.b64decode(r.json()["audioContent"]))) as w:
            partes.append((frase, w.readframes(w.getnframes())))
    wav = base.with_suffix(".wav")
    return wav, _estimar(partes, 24000, wav)


def _gemini(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    """Gemini TTS: voz dirigida por instrução (GEMINI_TTS_ESTILO). Um pedido por cena, porque a cota grátis é pequena."""
    if not config.GEMINI_API_KEY:
        raise SystemExit("motor gemini exige GEMINI_API_KEY (Estúdio > Chaves)")
    fator = _fator(velocidade)
    ritmo = " Fale um pouco mais rápido." if fator > 1 else " Fale um pouco mais devagar." if fator < 1 else ""
    import time
    for _ in range(8):
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_TTS_MODELO}:generateContent",
            headers={"x-goog-api-key": config.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": f"{config.GEMINI_TTS_ESTILO}.{ritmo}\n\n{texto}"}]}],
                  "generationConfig": {"responseModalities": ["AUDIO"],
                                       "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}},
            timeout=300)
        if r.status_code not in (429, 500, 503):
            break
        # cota grátis: poucos pedidos por minuto; espera o tempo que o Google pede (ou 25 s) e tenta de novo
        if r.status_code == 429 and "PerDay" in r.text:
            raise SystemExit("Gemini TTS: a cota grátis do dia acabou; tente amanhã ou use outro motor")
        espera = re.search(r'"retryDelay":\s*"(\d+)', r.text)
        time.sleep(min(int(espera.group(1)) + 2, 70) if espera else 25)
    r.raise_for_status()
    pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    wav = base.with_suffix(".wav")
    return wav, _estimar([(texto, pcm)], 24000, wav)  # PCM 16 bits, 24 kHz, mono


def _ambiente_chatterbox(idioma: str) -> tuple[Path, str]:
    """(python, pasta do código): em português, o ajuste fino oficial em pt-BR (sem sotaque de Portugal); nas outras
    línguas, o Chatterbox Multilingual de dados/apps/vozes."""
    from .sistema import WINDOWS
    pasta_bin = ("Scripts", "python.exe") if WINDOWS else ("bin", "python")
    ptbr = config.CHATTERBOX_PTBR.joinpath("venv", *pasta_bin)
    if idioma == "pt" and ptbr.exists():
        return ptbr, str(config.CHATTERBOX_PTBR / "chatterbox" / "src")
    python = config.VOZES_LOCAIS.joinpath(*pasta_bin)
    if not python.exists():
        raise SystemExit("motor chatterbox exige o ambiente dados/apps/vozes (instale o Chatterbox)")
    return python, ""


def tem_chatterbox(idioma: str = "pt") -> bool:
    try:
        _ambiente_chatterbox(idioma)
        return True
    except SystemExit:
        return False


def _acelerar(pcm: bytes, taxa: int, fator: float) -> bytes:
    """Muda o ritmo sem mudar o tom (atempo do ffmpeg), para o Chatterbox seguir a velocidade do canal."""
    if abs(fator - 1) < .01:
        return pcm
    import subprocess
    import imageio_ffmpeg
    proc = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-f", "s16le",
                           "-ar", str(taxa), "-ac", "1", "-i", "pipe:0", "-filter:a", f"atempo={fator:.3f}",
                           "-f", "s16le", "pipe:1"], input=pcm, capture_output=True, check=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc.stdout


def _chatterbox(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    """Chatterbox no próprio PC (MIT). voz = "idioma", "idioma|minha-voz" (a gravação do dono, config.MINHA_VOZ)
    ou "idioma|WAV de referência" para clonar uma voz própria."""
    import subprocess
    import tempfile
    idioma, _, referencia = voz.partition("|")
    idioma = idioma or "pt"
    python, codigo = _ambiente_chatterbox(idioma)
    if referencia == "minha-voz":
        if not config.MINHA_VOZ.is_file():
            raise SystemExit("falta a gravação da sua voz (Ajustes > Voz do narrador > Sua própria voz)")
        referencia = str(config.MINHA_VOZ)
    frases = _frases(texto)
    with tempfile.TemporaryDirectory() as pasta:
        proc = subprocess.run([str(python), str(Path(__file__).with_name("chatterbox_ponte.py"))],
                              input=json.dumps({"frases": frases, "idioma": idioma, "codigo": codigo,
                                                "voz": referencia if referencia and Path(referencia).is_file() else "",
                                                "pasta": pasta}),
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode != 0:
            raise SystemExit(f"Chatterbox falhou: {proc.stderr.strip()[-400:]}")
        taxa = json.loads(proc.stdout.strip().splitlines()[-1])["taxa"]
        numero = re.search(r"-?\d+", velocidade or "")
        fator = min(max(1 + (int(numero.group()) if numero else 0) / 100, .7), 1.5)  # "+15%" -> 1,15
        partes = []
        for i, frase in enumerate(frases):
            with wave.open(str(Path(pasta) / f"frase-{i}.wav")) as w:
                partes.append((frase, _acelerar(w.readframes(w.getnframes()), taxa, fator)))
    wav = base.with_suffix(".wav")
    return wav, _estimar(partes, taxa, wav)


def _kokoro(texto: str, voz: str, velocidade: str, base: Path) -> tuple[Path, list[dict]]:
    """Kokoro no próprio PC (Apache 2.0, grátis, sem chave), pelo ambiente separado de voz_local."""
    import tempfile
    from . import voz_local
    numero = re.search(r"-?\d+", velocidade or "")
    fator = min(max(1 + (int(numero.group()) if numero else 0) / 100, .7), 1.5)  # "+15%" -> 1,15
    frases = _frases(texto)
    with tempfile.TemporaryDirectory() as pasta:
        taxa = voz_local.falar(frases, voz, fator, Path(pasta))
        partes = []
        for i, frase in enumerate(frases):
            with wave.open(str(Path(pasta) / f"frase-{i}.wav")) as w:
                partes.append((frase, w.readframes(w.getnframes())))
    wav = base.with_suffix(".wav")
    return wav, _estimar(partes, taxa, wav)


MOTORES = {"edge": _edge, "piper": _piper, "elevenlabs": _elevenlabs, "azure": _azure, "chirp": _chirp,
           "gemini": _gemini, "chatterbox": _chatterbox, "kokoro": _kokoro}
# motores sem garantia para vídeo monetizado: continuam funcionando para quem escolheu, com aviso na tela e no
# diagnóstico (decisão do dono em 2026-11-18); o motor auto nunca cai mais neles
SEM_USO_COMERCIAL = {
    "edge": "o edge-tts usa o serviço de leitura do navegador Edge, sem contrato de uso comercial",
    "piper": "a voz Piper pt_BR-faber tem gravações CC BY na cadeia de treino (e a base lessac nas cópias antigas)",
}



def aviso_uso_comercial(motor: str | None) -> str:
    """Aviso para o canal que escolheu de propósito um motor sem garantia de uso comercial ('' = nenhum)."""
    motivo = SEM_USO_COMERCIAL.get(str(motor or ""))
    if not motivo:
        return ""
    return (f"Atenção: {motivo}. Continua funcionando, mas para vídeo monetizado troque por uma voz do Azure (com a "
            "chave grátis) ou pelo Kokoro, no seu PC.")

def _genero(voz: str | None, cod: str) -> str:
    """'F', 'M' ou '' da voz do canal (Azure ou Kokoro), para a reserva manter o gênero."""
    v = str(voz or "")
    if len(v) > 2 and v[2] == "_" and v[1] in "fm":  # Kokoro: pf_dora, pm_alex
        return v[1].upper()
    from . import vozes
    for item in vozes.azure(cod):
        if item["voz"] == v:
            return item["genero"]
    return ""


def reserva(voz: str | None, idioma: str) -> tuple[str, str]:
    """(motor, voz) que entra no lugar da voz do canal quando falta a chave do Azure ou ele sai do ar: o Kokoro
    (Apache 2.0, no PC), no mesmo gênero da voz do canal quando a língua tem as duas."""
    from . import voz_local
    if voz_local.tem_voz() and idioma[:2] in voz_local.VOZ_PADRAO:
        if voz and _serve("kokoro", voz):
            return "kokoro", voz
        genero = _genero(voz, _locale(idioma[:2])).lower()
        mesmo = [v for v in voz_local.VOZES_PT if v[1] == genero] if idioma[:2] == "pt" and genero else []
        return "kokoro", (mesmo[0] if mesmo else voz_local.VOZ_PADRAO[idioma[:2]])
    raise SystemExit(f"sem a chave do Azure, a língua '{idioma}' não tem voz de reserva: cole a chave do Azure "
                     "(Conexões > Voz), rode `python -m darkops instalar-voz-local` ou escolha outro motor nos Ajustes")


def voz_padrao(motor: str, idioma: str) -> str:
    if motor == "piper":
        return VOZES_PIPER.get(idioma, VOZES_PIPER["pt"])
    if motor == "elevenlabs":
        if not config.ELEVENLABS_VOZ:
            raise SystemExit("defina 'voz' no roteiro ou ELEVENLABS_VOZ no .env com o voice_id")
        return config.ELEVENLABS_VOZ
    if motor == "chirp":
        return f"{_locale(idioma)}-Chirp3-HD-{config.GOOGLE_TTS_VOZ}"
    if motor == "gemini":
        return config.GEMINI_TTS_VOZ
    if motor == "chatterbox":
        return idioma
    if motor == "kokoro":
        from .voz_local import VOZ_PADRAO
        return VOZ_PADRAO.get(idioma[:2], VOZ_PADRAO["pt"])
    return config.VOZ_PADRAO.get(idioma, config.VOZ_PADRAO["pt"])  # edge e azure usam os mesmos nomes


def _serve(motor: str, voz: str) -> bool:
    """A voz pedida é do formato desse motor? (nomes do Azure/Edge têm 'Neural'; Chirp tem 'Chirp'.)"""
    if motor in ("edge", "azure"):
        return "Neural" in voz
    if motor == "chirp":
        return "Chirp" in voz
    if motor == "gemini":
        return voz.isalpha()
    if motor == "chatterbox":
        return len(voz.partition("|")[0]) == 2
    if motor == "kokoro":
        return bool(re.fullmatch(r"[abefhijpz][fm]_[a-z]+", voz))
    return True


# ---------- pronúncia ----------
# "pronuncia" no roteiro ({"texto como está": "como a voz fala"}, no roteiro inteiro e por cena) muda só o que a voz
# lê; a legenda, a camada e a Prancha continuam com o texto original. Ex.: {"1839": "mil oitocentos e trinta e
# nove", "NASA": "Nasa", "km/h": "quilômetros por hora"}. Ideia vista num concorrente (máquina de reels, 2026-11-23).

PRONUNCIA_MAX = 120  # caracteres por trecho e por leitura: é para uma palavra ou expressão, não para uma frase


def pronuncia_da_cena(roteiro: dict, cena: dict) -> dict[str, str]:
    """Trocas que valem na cena: as do roteiro inteiro e, por cima, as da própria cena."""
    trocas: dict[str, str] = {}
    for fonte in (roteiro.get("pronuncia"), cena.get("pronuncia")):
        if isinstance(fonte, dict):
            trocas.update({str(k).strip()[:PRONUNCIA_MAX]: " ".join(str(v).split())[:PRONUNCIA_MAX]
                           for k, v in fonte.items() if str(k).strip() and str(v).strip()})
    return trocas


def falado(texto: str, pronuncia: dict[str, str] | None) -> tuple[str, list[tuple[int, int, int, int]]]:
    """O texto que a voz lê e os trechos trocados (início e fim no texto da legenda, início e fim no falado).

    Só troca o trecho inteiro (não pega "1839" dentro de "18390"), com maiúsculas iguais; a chave mais longa ganha."""
    trocas = pronuncia or {}
    achados: list[tuple[int, int, str]] = []
    for chave in sorted(trocas, key=len, reverse=True):
        for m in re.finditer(r"(?<!\w)" + re.escape(chave) + r"(?!\w)", texto):
            if all(m.end() <= a or m.start() >= b for a, b, _ in achados):
                achados.append((m.start(), m.end(), trocas[chave]))
    saida, mapa, pos = "", [], 0
    for a, b, fala in sorted(achados):
        saida += texto[pos:a]
        mapa.append((a, b, len(saida), len(saida) + len(fala)))
        saida += fala
        pos = b
    return saida + texto[pos:], mapa


def _no_falado(x: int, mapa: list[tuple[int, int, int, int]]) -> int:
    """Posição de um caractere do texto da legenda no texto falado (dentro de um trecho trocado, proporcional)."""
    desloc = 0
    for a, b, fa, fb in mapa:
        if x <= a:
            break
        if x < b:
            return fa + round((x - a) * (fb - fa) / (b - a))
        desloc = fb - b
    return x + desloc


def _voltar(palavras: list[dict], texto: str, fala: str, mapa: list[tuple[int, int, int, int]]) -> list[dict]:
    """Os tempos medidos no texto falado passam para as palavras do texto da legenda.

    Cada palavra falada é achada no texto falado, em ordem; cada palavra da legenda fica do início da primeira à
    fim da última palavra falada que cai no trecho dela. "1839" falado em 6 palavras vira uma palavra só, com o
    tempo das 6. Palavra que não achou par fica entre as vizinhas."""
    baixo, cursor, faladas = fala.lower(), 0, []
    for p in palavras:
        alvo = str(p.get("texto", "")).strip().lower()
        k = baixo.find(alvo, cursor) if alvo else -1
        if k >= 0:
            cursor = k + len(alvo)
            faladas.append((k, cursor, float(p["inicio"]), float(p["fim"])))
    saida: list[dict] = []
    for m in re.finditer(r"\S+", texto):
        a, b = _no_falado(m.start(), mapa), _no_falado(m.end(), mapa)
        dentro = [f for f in faladas if f[0] < b and f[1] > a]
        saida.append({"texto": m.group(), "inicio": min(f[2] for f in dentro) if dentro else None,
                      "fim": max(f[3] for f in dentro) if dentro else None})
    comeco = float(palavras[0]["inicio"]) if palavras else 0.0
    final = float(palavras[-1]["fim"]) if palavras else 0.0
    i = 0
    while i < len(saida):  # palavras sem par: dividem o espaço entre a vizinha de antes e a de depois
        if saida[i]["inicio"] is not None:
            i += 1
            continue
        j = i
        while j < len(saida) and saida[j]["inicio"] is None:
            j += 1
        de = saida[i - 1]["fim"] if i else comeco
        ate = saida[j]["inicio"] if j < len(saida) else max(final, de)
        passo = max(ate - de, 0.0) / (j - i)
        for k in range(i, j):
            saida[k]["inicio"], saida[k]["fim"] = de + passo * (k - i), de + passo * (k - i + 1)
        i = j
    for anterior, atual in zip(saida, saida[1:]):  # a ordem nunca volta para trás
        atual["inicio"] = max(atual["inicio"], anterior["inicio"])
        atual["fim"] = max(atual["fim"], atual["inicio"])
    return saida


def narrar(texto: str, motor: str, voz: str | None, velocidade: str, idioma: str,
           base: Path, pronuncia: dict[str, str] | None = None) -> tuple[Path, list[dict]]:
    """Gera o áudio da cena e os tempos de cada palavra. Reaproveita se nada mudou.

    motor 'auto' = Azure se houver chave no .env, senão o Kokoro no PC (do mesmo gênero da voz do canal); se o Azure
    falhar, também o Kokoro. O edge-tts e a voz Piper faber não entram na reserva.
    pronuncia = trocas de pronúncia da cena (pronuncia_da_cena): a voz lê o texto trocado e as palavras devolvidas
    são as do texto original, com o tempo medido na fala.
    """
    legenda_txt = texto
    texto, mapa = falado(texto, pronuncia)
    if motor == "auto":
        escolhido = "azure" if config.AZURE_SPEECH_KEY and config.AZURE_SPEECH_REGION else "reserva"
    else:
        escolhido = motor
    if motor == "auto" and escolhido == "reserva":
        escolhido, voz = reserva(voz, idioma)
    if escolhido == "chatterbox" and voz == "minha-voz":  # a voz do dono, na língua do roteiro
        voz = f"{idioma[:2]}|minha-voz"
    marcas = base.with_suffix(".json")
    assinatura = {"texto": legenda_txt, "motor": motor, "voz": voz, "velocidade": velocidade}
    if mapa:  # sem troca, a assinatura fica igual à de antes e o áudio já feito é reaproveitado
        assinatura["fala"] = texto
    if voz and voz.endswith("|minha-voz") and config.MINHA_VOZ.is_file():  # gravação nova refaz a narração
        assinatura["referencia"] = config.MINHA_VOZ.stat().st_mtime
    if marcas.exists():
        salvo = json.loads(marcas.read_text(encoding="utf-8"))
        audio = base.with_name(salvo.get("arquivo") or "_")
        # áudio feito pela reserva (Kokoro no lugar do Azure) é refeito quando o motor preferido voltar
        foi_reserva = salvo.get("motor_usado") != escolhido
        if salvo.get("assinatura") == assinatura and audio.is_file() and not foi_reserva:
            return audio, salvo["palavras"]

    if escolhido not in MOTORES:
        raise SystemExit(f"motor de voz '{motor}' inválido. Opções: auto, {', '.join(MOTORES)}")
    if voz and not _serve(escolhido, voz):  # o perfil guarda a voz do Azure; outro motor usa a voz padrão dele
        voz = None
    try:
        if escolhido == "azure":
            audio, palavras = _azure(texto, voz or voz_padrao(escolhido, idioma), velocidade, base, _locale(idioma))
        else:
            audio, palavras = MOTORES[escolhido](texto, voz or voz_padrao(escolhido, idioma), velocidade, base)
    except (ConnectionError, requests.RequestException) as erro:
        if motor != "auto" or escolhido != "azure":
            raise
        escolhido, voz_reserva = reserva(voz, idioma)
        print(f"  {str(erro)[:120]}\n  usando a voz {voz_reserva} no PC ({escolhido})")
        audio, palavras = MOTORES[escolhido](texto, voz_reserva, velocidade, base)
    if mapa:
        palavras = _voltar(palavras, legenda_txt, texto, mapa)
    marcas.write_text(json.dumps({"assinatura": assinatura, "arquivo": audio.name, "palavras": palavras,
                                  "motor_usado": escolhido},
                                 ensure_ascii=False), encoding="utf-8")
    return audio, palavras


def fala_da_cena(roteiro: dict, cena: dict, i: int, pasta_roteiro: Path, motor: str, voz: str | None,
                 velocidade: str, idioma: str, obra: Path) -> tuple[Path, list[dict]]:
    """O áudio e as palavras de uma cena: o trecho gravado (cenas[].audio, da narração pronta ou da narração gravada
    pelo dono, com cenas[].palavras já medidas) ou a voz do canal. Antes, a Prancha sempre chamava a voz sintética."""
    if cena.get("audio"):
        audio = (Path(pasta_roteiro) / cena["audio"]).resolve()
        if not audio.exists():
            raise SystemExit(f"Cena {i}: áudio não encontrado: {audio}")
        return audio, cena.get("palavras") or []
    return narrar(str(cena["texto"]).strip(), motor, voz, velocidade, idioma, obra / "audio" / f"{i:02d}",
                  pronuncia_da_cena(roteiro, cena))


async def _vozes(prefixo: str) -> list[str]:
    todas = await edge_tts.list_voices()
    return [f"{v['ShortName']} ({v['Gender']})" for v in todas if v["Locale"].startswith(prefixo)]


def listar_vozes(prefixo: str) -> list[str]:
    return asyncio.run(_vozes(prefixo))


# ---------- legendas ----------

def _tempo(s: float) -> str:
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _escapar(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")")


def _grupos(palavras: list[dict], max_palavras: int) -> list[list[dict]]:
    """Quebra por tamanho, pontuação ou pausa na fala (o edge-tts não devolve a pontuação)."""
    grupos, atual, cheio = [], [], []  # cheio[i]: grupo i fechou só por tamanho, sem fim de frase
    for i, p in enumerate(palavras):
        atual.append(p)
        pontuacao = p["texto"][-1:] in ".!?,;:"
        pausa = i + 1 < len(palavras) and palavras[i + 1]["inicio"] - p["fim"] > 0.2
        if pontuacao or pausa or i + 1 == len(palavras):
            # palavra solta no fim da frase volta para o grupo anterior ("...caem do" + "céu")
            if len(atual) == 1 and grupos and cheio[-1] and max_palavras > 1:
                grupos[-1].append(p)
                cheio[-1] = False
            else:
                grupos.append(atual)
                cheio.append(False)
            atual = []
        elif len(atual) >= max_palavras:
            grupos.append(atual)
            cheio.append(True)
            atual = []
    return grupos


def _cor_ass(hexa: str) -> str:
    """#RRGGBB vira &H00BBGGRR (o ASS guarda as cores ao contrário)."""
    hexa = hexa.lstrip("#")
    return f"&H00{hexa[4:6]}{hexa[2:4]}{hexa[0:2]}".upper()


def legenda_ass(palavras: list[dict], largura: int, altura: int, duracao: float, destino: Path,
               baixo: bool = False, destaque: tuple[str, float] | None = None, grande: bool = False,
               fonte: str = "Arial Black", escala: float = 1.0, cor: str = "#FFE500",
               palavra: bool = False, termo: tuple[str, float] | None = None,
               rotulos: list[tuple[str, float, float, float]] | None = None, grupo: bool = False,
               selo: tuple[str, str, float] | None = None,
               cabecalho: tuple[str, list[str]] | None = None) -> None:
    """Horizontal: frases curtas embaixo. Vertical: 1-3 palavras grandes no centro (ou embaixo, com
    baixo=True, para não cobrir uma animação), a palavra falada fica na cor de destaque (amarelo por padrão)
    e cada grupo entra com um pulo. fonte, escala e cor vêm do padrão do canal.

    Formato explicativo: palavra=True mostra uma palavra por vez, branca, abaixo do centro, e as palavras do
    termo saem na cor de destaque; termo=(texto, segundo) fixa o nome técnico no topo até o fim da cena;
    rotulos=[(texto, x, y, segundo)] são etiquetas presas ao objeto (x e y de 0 a 1 na tela).

    grupo=True (legenda_modo "grupo"): de 2 a 3 palavras no mesmo lugar do modo palavra; a palavra falada fica na
    cor de destaque, as já faladas em branco e as que vêm depois em cinza. selo=(texto, "ruim"|"bom", segundo) é
    o carimbo vermelho (problema) ou verde (solução) que bate na tela por 1,6 s.

    cabecalho=(etiqueta, linhas do título): edição dossiê. A etiqueta pequena em fonte de terminal fica no topo a
    cena inteira ("RECONSTITUIÇÃO ILUSTRATIVA"); o título (só na 1ª cena) fica acima dela, com a última linha
    na cor de destaque."""
    vertical = altura > largura or grande  # grande: estilo de Shorts mesmo numa janela horizontal
    if grupo and vertical:
        estilo = (f"Style: Base,{fonte},{int(largura * 0.075 * escala)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
                  f"-1,0,0,0,100,100,0,0,1,{int(largura * 0.009)},3,2,60,60,{int(altura * (0.22 if cabecalho else 0.3))},1")
        max_palavras = 3
    elif palavra and vertical:
        estilo = (f"Style: Base,{fonte},{int(largura * 0.085 * escala)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
                  f"-1,0,0,0,100,100,0,0,1,{int(largura * 0.009)},3,2,60,60,{int(altura * (0.22 if cabecalho else 0.3))},1")
        max_palavras = 1
    elif vertical:
        # \kf pinta da cor secundária (branco) para a primária (destaque) conforme a palavra é falada
        alinhamento, margem = (2, int(altura * (0.2 if altura > largura else 0.06))) if baixo else (5, 0)
        estilo = (f"Style: Base,{fonte},{int(largura * (0.08 if altura > largura else 0.07) * escala)},{_cor_ass(cor)},&H00FFFFFF,&H00000000,&H64000000,"
                  f"-1,0,0,0,100,100,0,0,1,{int(altura * 0.005)},2,{alinhamento},60,60,{margem},1")
        max_palavras = 3
    else:
        estilo = (f"Style: Base,{'Arial' if fonte == 'Arial Black' else fonte},{int(altura * 0.05 * escala)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,"
                  f"-1,0,0,0,100,100,0,0,1,{int(altura * 0.0035)},1,2,120,120,{int(altura * 0.07)},1")
        max_palavras = 7

    # etiqueta presa ao objeto: caixa branca; no dossiê, caixa azul-noite com texto claro
    texto_rotulo, caixa_rotulo = ("&H00FAF4F0", "&H001E100C") if cabecalho else ("&H00202020", "&H00FFFFFF")
    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}",
        "WrapStyle: 0", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        estilo,
        # palavra-herói: grande, amarela, contorno grosso, um pouco acima do centro
        (f"Style: Heroi,Arial Black,{int(largura * (0.133 if altura > largura else 0.11))},{_cor_ass(cor) if cabecalho else '&H0000D4FF'},"
         f"&H00FFFFFF,&H00101010,&H96000000,-1,0,0,0,100,100,2,0,1,{int(largura * 0.014)},4,5,40,40,0,1"),
        # termo técnico fixo no topo ("Esse é o tungstênio")
        (f"Style: Termo,Arial Black,{int(largura * 0.075)},{_cor_ass(cor)},&H00FFFFFF,&H00101010,&H96000000,"
         f"-1,0,0,0,100,100,1,0,1,{int(largura * 0.008)},3,8,40,40,{int(altura * (0.165 if cabecalho else 0.12))},1"),
        # etiqueta presa ao objeto: caixa branca (BorderStyle 3) com texto escuro
        (f"Style: Rotulo,Arial Black,{int(largura * 0.036)},{texto_rotulo},&H00FFFFFF,{caixa_rotulo},{caixa_rotulo},"
         f"-1,0,0,0,100,100,0,0,3,{int(largura * 0.012)},0,5,0,0,0,1"),
        # carimbo de problema ou solução: caixa colorida (a cor da caixa vem no \3c de cada evento)
        (f"Style: Selo,Arial Black,{int(largura * 0.07)},&H00FFFFFF,&H00FFFFFF,&H003C3CE6,&H00000000,"
         f"-1,0,0,0,100,100,2,0,3,{int(largura * 0.016)},0,5,0,0,0,1"),
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    grupos = _grupos(palavras, max_palavras)
    for i, g in enumerate(grupos):
        inicio = g[0]["inicio"]
        # segura a legenda até o próximo grupo para não piscar entre palavras
        fim = grupos[i + 1][0]["inicio"] if i + 1 < len(grupos) else min(g[-1]["fim"] + 0.5, duracao)
        if grupo and vertical:
            from .sincronia import _norm
            chaves = [_norm(t) for t in termo[0].split()] if termo else []
            for j, p in enumerate(g):  # um evento por palavra: muda só a cor de cada uma
                fim_j = g[j + 1]["inicio"] if j + 1 < len(g) else fim
                partes = []
                for k, q in enumerate(g):
                    cor_k = (_cor_ass(cor) if k == j or (k < j and _norm(q["texto"]) in chaves)
                             else "&H00FFFFFF" if k < j else "&H00A0A0A0")
                    limpo = _escapar(q["texto"].strip(".,;:!?\"'")).upper()
                    partes.append(f"{{\\c{cor_k}&}}{limpo}")
                pulo = "{\\fad(30,0)\\fscx85\\fscy85\\t(0,90,\\fscx104\\fscy104)\\t(90,160,\\fscx100\\fscy100)}"
                linhas.append(f"Dialogue: 0,{_tempo(p['inicio'] if j else inicio)},{_tempo(fim_j)},Base,,0,0,0,,"
                              f"{pulo if j == 0 else ''}{' '.join(partes)}")
            continue
        if palavra and vertical:
            p = g[0]
            from .sincronia import _norm
            no_termo = termo and _norm(p["texto"]) in [_norm(t) for t in termo[0].split()]
            cor_palavra = f"{{\\c{_cor_ass(cor)}&}}" if no_termo else ""
            texto = ("{\\fad(30,0)\\fscx80\\fscy80\\t(0,90,\\fscx106\\fscy106)\\t(90,160,\\fscx100\\fscy100)}"
                     + cor_palavra + _escapar(p["texto"].strip(".,;:!?\"'")).capitalize())
        elif vertical:
            partes = []
            for j, p in enumerate(g):
                prox = g[j + 1]["inicio"] if j + 1 < len(g) else p["fim"]
                partes.append(f"{{\\kf{max(int((prox - p['inicio']) * 100), 1)}}}{_escapar(p['texto']).upper()}")
            # pulo: o grupo entra a 75%, passa de 100% e assenta
            texto = ("{\\fad(40,0)\\fscx75\\fscy75\\t(0,110,\\fscx108\\fscy108)\\t(110,190,\\fscx100\\fscy100)}"
                     + " ".join(partes))
        else:
            texto = _escapar(" ".join(p["texto"] for p in g))
        linhas.append(f"Dialogue: 0,{_tempo(inicio)},{_tempo(fim)},Base,,0,0,0,,{texto}")
    if destaque and vertical:
        texto, inicio = destaque
        fim = min(inicio + 1.3, duracao)
        y = int(altura * (0.27 if altura > largura else 0.24))
        efeito = (f"{{\\pos({largura // 2},{y})\\fad(60,220)\\frz-4\\fscx30\\fscy30"
                  f"\\t(0,150,\\fscx118\\fscy118)\\t(150,260,\\fscx100\\fscy100)}}")
        linhas.append(f"Dialogue: 1,{_tempo(inicio)},{_tempo(fim)},Heroi,,0,0,0,,{efeito}{_escapar(texto.upper())}")
    if termo:
        texto, inicio = termo
        efeito = "{\\fad(60,0)\\fscx40\\fscy40\\t(0,140,\\fscx112\\fscy112)\\t(140,240,\\fscx100\\fscy100)}"
        linhas.append(f"Dialogue: 2,{_tempo(inicio)},{_tempo(duracao)},Termo,,0,0,0,,{efeito}{_escapar(texto.upper())}")
    if selo and vertical:
        texto, tipo, inicio = selo
        caixa = "&H0050C850&" if tipo == "bom" else "&H003C3CE6&"  # verde ou vermelho (BGR)
        efeito = (f"{{\\pos({largura // 2},{int(altura * 0.22)})\\3c{caixa}\\frz{4 if tipo == 'bom' else -6}"
                  f"\\fad(0,200)\\fscx170\\fscy170\\t(0,120,\\fscx95\\fscy95)\\t(120,200,\\fscx100\\fscy100)}}")
        linhas.append(f"Dialogue: 4,{_tempo(inicio)},{_tempo(min(inicio + 1.6, duracao))},Selo,,0,0,0,,"
                      f"{efeito}{_escapar(texto.upper())}")
    if cabecalho and vertical:
        etiqueta, titulo = cabecalho
        tam = int(largura * 0.074)
        y = int(altura * 0.135)  # área segura: o Reels cobre ~250 px do topo
        for k, linha in enumerate(titulo[:2]):
            cor_linha = _cor_ass(cor) if k == len(titulo[:2]) - 1 and len(titulo[:2]) > 1 else "&H00FFFFFF"
            linhas.append(f"Dialogue: 5,{_tempo(0)},{_tempo(duracao)},Base,,0,0,0,,"
                          f"{{\\an8\\pos({largura // 2},{y})\\fnArial Black\\fs{tam}\\bord{max(int(largura * 0.004), 2)}"
                          f"\\shad3\\c{cor_linha}&}}{_escapar(linha.upper())}")
            y += int(tam * 1.12)
        if etiqueta:
            y += int(altura * 0.004) if titulo else 0
            linhas.append(f"Dialogue: 5,{_tempo(0)},{_tempo(duracao)},Base,,0,0,0,,"
                          f"{{\\an8\\pos({largura // 2},{y})\\fnConsolas\\fs{int(largura * 0.021)}\\b0\\fsp4"
                          f"\\bord0\\shad1\\c&H00C8BEB4&\\alpha&H20&}}{_escapar(etiqueta.upper())}")
    for k, (texto, x, y, inicio) in enumerate(rotulos or []):
        bolinha = _cor_ass(("#FF5A7D", "#28C8FF", "#6EE68C", "#FFCE28")[k % 4])
        efeito = (f"{{\\pos({int(largura * x)},{int(altura * y)})\\fad(50,0)\\fscx30\\fscy30"
                  f"\\t(0,120,\\fscx110\\fscy110)\\t(120,200,\\fscx100\\fscy100)}}")
        linhas.append(f"Dialogue: 3,{_tempo(inicio)},{_tempo(duracao)},Rotulo,,0,0,0,,"
                      f"{efeito}{{\\c{bolinha}&}}●{{\\c{texto_rotulo}&}} {_escapar(texto.upper())}")
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
