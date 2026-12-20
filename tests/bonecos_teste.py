# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Auxiliares dos testes do motor de bonecos: dados mínimos da página e fotos de quadros pelo Chromium do projeto."""
import hashlib
import json

from darkops import bonecos, config

DADOS = config.RAIZ / "tests" / "dados" / "bonecos"
ELENCO = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
LARGURA, ALTURA = 540, 960  # metade do vertical: o mesmo desenho, mais rápido no SwiftShader


def dados_minimos(duracao: float = 2.0, cenario: str = "sala") -> dict:
    """Dois personagens do elenco de teste, uma fala curta, um plano e um gesto."""
    lia, beto = ELENCO["personagens"][:2]
    palavras = [{"palavra": w, "inicio": round(.3 + i * .32, 3), "fim": round(.3 + i * .32 + .26, 3)}
                for i, w in enumerate("Olha só que coisa".split())]
    return {
        "largura": LARGURA, "altura": ALTURA, "fps": 30, "duracao": duracao, "titulo": "Teste do motor", "semente": 7,
        "qualidade": {"escala": 1, "sombra": 1024, "bloom": True},
        "aparencia": {"cor_marca": "#3f8fd2", "legenda_cor": "#ffd84a"},
        "personagens": {p["id"]: {"nome": p["nome"], "aparencia": p["aparencia"]} for p in (lia, beto)},
        "cores": {lia["id"]: "#ffd84a", beto["id"]: "#7fe0ff", "narrador": "#ffffff"},
        "cenas": [{"ini": 0.0, "dur": duracao, "quem": lia["id"], "texto": "Olha só que coisa", "palavras": palavras}],
        "planos": [{"cena": 0, "ini": 0.0, "fim": duracao, "cenario": cenario,
                    "camera": {"tipo": "aproxima", "alvo": lia["id"]}, "presentes": [lia["id"], beto["id"]]}],
        "acoes": [{"t": .3, "plano": 0, "cena": 0, "quem": lia["id"], "gesto": "fala"}],
        "efeito": None,
    }


def _abrir(pg, d: dict) -> None:
    pg.evaluate("d => window.__bonecos.iniciar(d)", d)


def foto(d: dict, tempos: list[float]) -> list[str]:
    """SHA-1 do PNG de cada instante, pedidos nessa ordem na mesma página."""
    saida = []
    with bonecos.pagina(d["largura"], d["altura"]) as (pg, _):
        _abrir(pg, d)
        for t in tempos:
            pg.evaluate("t => window.__bonecos.quadro(t)", t)
            saida.append(hashlib.sha1(pg.screenshot(type="png")).hexdigest())
    return saida


def erros(d: dict) -> list[str]:
    """Erros de JavaScript ao iniciar e desenhar o começo, o meio e o fim."""
    with bonecos.pagina(d["largura"], d["altura"]) as (pg, erros_pagina):
        _abrir(pg, d)
        for t in (0, d["duracao"] / 2, d["duracao"]):
            pg.evaluate("t => window.__bonecos.quadro(t)", t)
        return erros_pagina + pg.evaluate("() => window.__bonecos.info.erros")


def catalogo() -> dict:
    with bonecos.pagina(LARGURA, ALTURA) as (pg, _):
        return pg.evaluate("() => window.__bonecos.catalogo()")


def falas_sinteticas(textos: list[str], dur: float) -> list[tuple[list[dict], float]]:
    """(palavras dentro da fala, duração do trecho) de cada cena, com as palavras espalhadas por igual."""
    falas = []
    for texto in textos:
        ws = texto.split()
        passo = max(.05, (dur - .3) / max(1, len(ws)))   # as palavras cabem na fala
        falas.append(([{"palavra": w, "inicio": round(.2 + i * passo, 3), "fim": round(.2 + i * passo + passo * .8, 3)}
                       for i, w in enumerate(ws)], dur))
    return falas


def dados_reais(duracao: float = 2.0, cenas: int = 1) -> tuple[dict, float]:
    """bonecos.dados de um roteiro curto do elenco de teste, com falas sintéticas e a coreografia simples."""
    ids = [p["id"] for p in ELENCO["personagens"]]
    textos = ["Olha só que coisa", "E agora vem a parte boa", "Ninguém esperava isso", "Pois é"][:cenas]
    roteiro = {"titulo": "Teste do motor", "slug": "teste-motor",
               "cenas": [{"texto": t, "quem": ids[i % 2]} for i, t in enumerate(textos)]}
    coreo = bonecos.simples(roteiro, ELENCO)
    falas = falas_sinteticas(textos, duracao / cenas)
    return bonecos.dados(roteiro, coreo, ELENCO, falas, {"cor_marca": "#3f8fd2", "legenda_cor": "#ffd84a"})


def ffprobe(video) -> dict:
    """Largura, altura e duração de um vídeo, lidas pelo ffmpeg do projeto."""
    import re
    import subprocess

    from darkops.render import FFMPEG
    saida = subprocess.run([FFMPEG, "-hide_banner", "-i", str(video)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stderr
    w, h = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", saida).groups()
    hh, mm, ss = re.search(r"Duration: (\d+):(\d+):([\d.]+)", saida).groups()
    return {"width": int(w), "height": int(h), "duracao": int(hh) * 3600 + int(mm) * 60 + float(ss)}


from pathlib import Path  # noqa: E402

_TMP = None


def _tmp():
    global _TMP
    import tempfile
    if _TMP is None:
        _TMP = Path(tempfile.mkdtemp(prefix="bonecos-teste-"))
    return _TMP


def wav_mudo(duracao: float) -> Path:
    """WAV mudo de `duracao` segundos (48 kHz, mono)."""
    import wave
    arq = _tmp() / f"mudo-{duracao:.2f}.wav"
    if not arq.exists():
        with wave.open(str(arq), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
            w.writeframes(b"\0\0" * int(48000 * duracao))
    return arq


def palavras(texto: str, duracao: float) -> list[dict]:
    """Tempos das palavras dentro da fala, espalhadas por igual."""
    return falas_sinteticas([texto], duracao)[0][0]


def render_falso(pasta, mudo, total, largura: int = 1080, altura: int = 1920) -> None:
    """No lugar de bonecos.renderizar: vídeo preto pequeno com a duração certa (o resto da produção roda de verdade)."""
    import subprocess

    from darkops.render import FFMPEG
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=black:s=108x192:r=30:d={total:.3f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mudo)], check=True)
