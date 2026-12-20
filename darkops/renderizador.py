# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Renderizador próprio: uma composição HTML + GSAP vira MP4, quadro a quadro, no Chromium do projeto.

Entrou no lugar do HyperFrames (decisão do dono em 2026-11-18). A composição é a mesma: uma página com a timeline
GSAP pausada em window.__timelines["main"], elementos com data-start/data-duration que só aparecem no seu trecho e,
se houver, um <video> de fundo. Para cada quadro n o renderizador pula a timeline para n / FPS (tl.seek, com os
onUpdate rodando), acerta quem aparece, troca o quadro do vídeo de fundo, captura a tela em JPEG pelo DevTools e manda
a imagem ao ffmpeg por pipe. Nada depende de relógio: o mesmo quadro sai igual em qualquer ordem (conferir() prova).

Velocidade: o vídeo é dividido em trechos e cada trecho roda num Chromium próprio, com o seu ffmpeg (libx264, os
mesmos parâmetros de render.cena). No fim os trechos são emendados sem recodificar. O <video> de fundo vira, no HTML,
um <img> que mostra os quadros tirados pelo ffmpeg (o Chromium do Playwright não abre H.264). A página é desenhada pelo
processador (ARGS), para o mesmo quadro sair igual em qualquer PC.
"""
import asyncio
import base64
import html
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import unquote

import imageio_ffmpeg

from . import sistema

FPS = 30
JPEG = 92  # qualidade da captura (a 80 não ficou mais rápido: o que pesa é tirar a imagem da tela, não o JPEG)
X264 = ["-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-r", str(FPS)]  # mesmos parâmetros de render.cena

# Relógio da composição, injetado na página: só o que a composição usa (timeline, trechos e vídeo de fundo).
_RELOGIO = r"""
(() => {
  if (window.__renderizador) return;
  const FPS = __FPS__;
  const tl = () => (window.__timelines || {}).main;
  const trechos = [];   // elementos com data-start: só aparecem entre start e start + duration
  const videos = [];    // <img data-quadros>: o <video> de fundo, trocado no HTML antes de a página abrir
  const num = (e, a, p) => { const v = parseFloat(e.getAttribute(a)); return Number.isFinite(v) ? v : p; };
  window.__renderizador = {
    async preparar() {
      const erros = [];
      if (!tl()) erros.push("a página não registrou window.__timelines.main");
      await document.fonts.ready;
      await Promise.all([...document.fonts].map(f => f.load().catch(() => erros.push("fonte não carregou: " + f.family))));
      await Promise.all([...document.images].map(i => i.decode().catch(() => erros.push("imagem não abriu: " + i.src))));
      for (const e of document.querySelectorAll("[data-start]")) {
        if (/^(VIDEO|AUDIO|IMG)$/.test(e.tagName)) continue;
        const ini = num(e, "data-start", 0);
        trechos.push({ e, ini, fim: ini + num(e, "data-duration", 1e9) });
      }
      for (const img of document.querySelectorAll("img[data-quadros]"))
        videos.push({ img, ini: num(img, "data-start", 0), total: num(img, "data-total", 1), pasta: img.dataset.quadros, atual: 0 });
      if (document.querySelector("video")) erros.push("vídeo de fundo que o renderizador não trocou");
      return { erros, duracao: tl() ? tl().duration() : 0 };
    },
    async quadro(n) {
      const t = n / FPS;
      tl().seek(t, false);
      for (const c of trechos) c.e.style.visibility = (t >= c.ini && t < c.fim) ? "visible" : "hidden";
      const esperas = [];
      for (const d of videos) {
        d.img.style.visibility = t >= d.ini ? "visible" : "hidden";
        const k = Math.max(0, Math.min(d.total - 1, Math.round((t - d.ini) * FPS)));
        if (k !== d.atual) {
          d.atual = k;
          d.img.src = d.pasta + String(k).padStart(6, "0") + ".jpg";
          esperas.push(d.img.decode());
        }
      }
      await Promise.all(esperas);
    },
  };
})();
""".replace("__FPS__", str(FPS))

# Quem desenha a página: sempre o processador, pelo próprio Chromium (--disable-gpu). A composição é 2D (CSS e SVG),
# e na placa de vídeo a imagem de fundo nova às vezes entra pela metade na captura (a textura sobe em pedaços): o
# mesmo quadro saía diferente a cada vez. Pelo processador o quadro é sempre o mesmo, em qualquer PC, e a Prancha
# captura na mesma velocidade (medido em 2026-11-18: 8,1 quadros/s contra 7,9 na placa, uma aba).
ARGS = ["--disable-gpu", "--disable-checker-imaging", "--disable-image-animation-resync", "--disable-partial-raster",
        "--force-color-profile=srgb", "--font-render-hinting=none", "--disable-lcd-text"]


def ffmpeg() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def pronto() -> bool:
    """O renderizador só precisa do Chromium do projeto (o mesmo do palco 3D, da Prancha e do ilustrador)."""
    from .apps import PLAYWRIGHT
    return any(PLAYWRIGHT.glob("chromium*"))


def trabalhadores() -> int:
    """Quantos Chromiums renderizam uma composição ao mesmo tempo, cada um com um trecho: metade dos processadores
    lógicos, de 1 a 6 (DARKOPS_RENDER_ABAS fixa). Um Chromium por trecho escala melhor que várias abas num só
    (medido em 2026-11-18 com 12 processadores: 6 abas num Chromium, 17 quadros/s; 6 Chromiums, 26)."""
    fixo = os.getenv("DARKOPS_RENDER_ABAS", "").strip()
    return max(1, int(fixo)) if fixo.isdigit() else max(1, min(6, (os.cpu_count() or 2) // 2))


def _caminho(indice: Path, src: str) -> Path:
    """Vídeo de fundo: só arquivo dentro da pasta da composição (src relativo, como "base.mp4")."""
    alvo = (indice.parent / unquote(src)).resolve()
    if not src or ":" in src.split("/")[0] or not alvo.is_relative_to(indice.parent.resolve()) or not alvo.is_file():
        raise RuntimeError(f"vídeo de fundo fora da composição: {src[:80]}")
    return alvo


def _extrair(video: Path, destino: Path) -> int:
    """Quadros do vídeo de fundo em JPEG (000000.jpg, 000001.jpg...), no FPS da composição."""
    destino.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf", f"fps={FPS}",
                    "-q:v", "2", "-start_number", "0", str(destino / "%06d.jpg")], check=True, **sistema.sem_janela())
    return len(list(destino.glob("*.jpg")))


_VIDEO = re.compile(r"<video\b([^>]*?)/?>(?:\s*</video>)?", re.I)
_ATRIBUTO = re.compile(r"""([\w:-]+)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s>]+))?""")
_SEM = {"src", "muted", "playsinline", "autoplay", "loop", "controls", "preload"}


def _trocar_videos(indice: Path, pasta: Path) -> Path:
    """Cada <video> de fundo vira, no HTML, um <img> com os mesmos id, classes e estilo, que mostra os quadros tirados
    pelo ffmpeg. Tem de ser antes de a página abrir: a timeline guarda o elemento que anima (zoom e tremor de câmera
    no fundo), e um elemento trocado depois ficaria parado. Devolve o HTML que o Chromium abre."""
    contagem = [0]

    def trocar(m: re.Match) -> str:
        attrs = {a: (v or "").strip("\"'") for a, v in _ATRIBUTO.findall(m.group(1))}
        destino = pasta / f"video{contagem[0]}"
        contagem[0] += 1
        total = _extrair(_caminho(indice, attrs.get("src", "")), destino)
        resto = "".join(f' {a}="{html.escape(v)}"' for a, v in attrs.items() if a.lower() not in _SEM)
        base = destino.as_uri() + "/"
        return f'<img{resto} src="{base}000000.jpg" data-quadros="{base}" data-total="{total}">'

    novo = _VIDEO.sub(trocar, indice.read_text(encoding="utf-8"))
    if not contagem[0]:
        return indice
    alvo = indice.parent / "_renderizador.html"
    alvo.write_text(novo, encoding="utf-8")
    return alvo


async def _abrir(p):
    return await p.chromium.launch(args=ARGS)


async def _aba(nav, pagina: Path, largura: int, altura: int, erros: list):
    pg = await nav.new_page(viewport={"width": largura, "height": altura}, device_scale_factor=1)
    pg.on("pageerror", lambda e: erros.append(str(e)))
    await pg.add_init_script("window.__timelines = window.__timelines || {};")
    await pg.goto(pagina.as_uri())
    if erros:  # erro de JavaScript ao abrir: para na hora, sem esperar a timeline que não vai chegar
        raise RuntimeError("composição com erro: " + "; ".join(erros[:3]))
    try:
        await pg.wait_for_function("() => !!(window.__timelines && window.__timelines.main)", timeout=30000)
    except Exception as erro:  # noqa: BLE001
        raise RuntimeError("a composição não registrou window.__timelines.main: "
                           + "; ".join(erros[:3] or [str(erro)[:200]])) from None
    await pg.evaluate(_RELOGIO)
    info = await pg.evaluate("window.__renderizador.preparar()")
    erros += info["erros"]
    return pg, info


async def _capturar(pg, cdp, n: int, pedido: dict) -> bytes:
    """Pula para o quadro n e captura. Com muitos Chromiums na placa, uma captura às vezes falha ("Unable to
    capture screenshot"): refaz o quadro até 3 vezes."""
    for tentativa in range(4):
        await pg.evaluate("n => window.__renderizador.quadro(n)", n)
        try:
            return base64.b64decode((await cdp.send("Page.captureScreenshot", pedido))["data"])
        except Exception as erro:  # noqa: BLE001
            if tentativa == 3 or "capture screenshot" not in str(erro):
                raise
            await asyncio.sleep(.3 * (tentativa + 1))
    raise RuntimeError("captura falhou")


async def _trecho(pg, ini: int, fim: int, saida: Path, largura: int, altura: int, feitos: list) -> None:
    cdp = await pg.context.new_cdp_session(pg)
    proc = await asyncio.create_subprocess_exec(
        ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
        "-c:v", "mjpeg", "-i", "-", "-vf", "scale=in_range=pc:out_range=tv", *X264, str(saida),
        stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **sistema.sem_janela())
    pedido = {"format": "jpeg", "quality": JPEG, "fromSurface": True, "optimizeForSpeed": True,
              "clip": {"x": 0, "y": 0, "width": largura, "height": altura, "scale": 1}}
    entrada, avisos = proc.stdin, proc.stderr
    assert entrada is not None and avisos is not None
    try:
        for n in range(ini, fim):
            entrada.write(await _capturar(pg, cdp, n, pedido))
            await entrada.drain()
            feitos[0] += 1
    finally:
        entrada.close()
        erro = (await avisos.read()).decode("utf-8", "replace")
        await proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou no trecho {ini}-{fim}: {erro[-300:]}")


def _playwright():
    from playwright.async_api import async_playwright

    from .apps import env_playwright
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", env_playwright()["PLAYWRIGHT_BROWSERS_PATH"])
    return async_playwright()


async def _renderizar(indice: Path, saida: Path, duracao: float | None, largura: int, altura: int,
                      abas: int, progresso) -> dict:
    pasta = saida.parent / f".render-{saida.stem}"
    shutil.rmtree(pasta, ignore_errors=True)
    pasta.mkdir(parents=True)
    erros: list[str] = []
    inicio = time.perf_counter()
    pagina = indice
    try:
        async with _playwright() as p:
            # o ffmpeg tira os quadros do vídeo de fundo enquanto o 1º Chromium abre
            pagina, primeiro = await asyncio.gather(asyncio.to_thread(_trocar_videos, indice, pasta), _abrir(p))
            navs = [primeiro]
            try:
                pg, info = await _aba(navs[0], pagina, largura, altura, erros)
                if erros:
                    raise RuntimeError("composição com erro: " + "; ".join(erros[:3]))
                total = max(1, round((duracao if duracao is not None else info["duracao"]) * FPS))
                abas = max(1, min(abas, total // 30 or 1))  # trecho de pelo menos 1 s

                async def outra():
                    nav = await _abrir(p)
                    navs.append(nav)
                    return (await _aba(nav, pagina, largura, altura, erros))[0]

                paginas = [pg, *await asyncio.gather(*[outra() for _ in range(abas - 1)])]
                if erros:
                    raise RuntimeError("composição com erro: " + "; ".join(erros[:3]))
                cortes = [round(total * k / abas) for k in range(abas + 1)]
                segmentos = [pasta / f"trecho{k:02d}.mp4" for k in range(abas)]
                feitos = [0]

                async def vigiar():
                    while True:
                        await asyncio.sleep(5)
                        progresso(feitos[0], total)

                vigia = asyncio.create_task(vigiar()) if progresso else None
                try:
                    await asyncio.gather(*[_trecho(aba, cortes[k], cortes[k + 1], segmentos[k], largura, altura,
                                                   feitos) for k, aba in enumerate(paginas)])
                finally:
                    if vigia:
                        vigia.cancel()
            finally:
                await asyncio.gather(*[nav.close() for nav in navs], return_exceptions=True)
        if erros:
            raise RuntimeError("composição com erro: " + "; ".join(erros[:3]))
        lista = pasta / "lista.txt"
        lista.write_text("".join(f"file '{s.as_posix()}'\n" for s in segmentos), encoding="utf-8")
        subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                        str(lista), "-c", "copy", str(saida)], check=True, **sistema.sem_janela())
    finally:
        if pagina != indice:
            pagina.unlink(missing_ok=True)
        shutil.rmtree(pasta, ignore_errors=True)
    return {"quadros": total, "abas": abas, "segundos": round(time.perf_counter() - inicio, 1)}


def renderizar(indice: Path, saida: Path, largura: int, altura: int, duracao: float | None = None,
               abas: int | None = None, progresso=None) -> dict:
    """Renderiza a composição (index.html) em saida (MP4 sem som, H.264). Sem `duracao`, usa a da timeline.
    Devolve {quadros, abas, segundos}. Qualquer falha (erro de JavaScript na página, Chromium, ffmpeg) sai como
    RuntimeError, que a produção trata voltando a cena ao modo antigo."""
    try:
        return asyncio.run(_renderizar(Path(indice), Path(saida), duracao, largura, altura, abas or trabalhadores(),
                                       progresso))
    except RuntimeError:
        raise
    except Exception as erro:  # noqa: BLE001  (erro do Playwright ou do sistema)
        raise RuntimeError(f"renderizador: {str(erro)[:300]}") from erro


# ---------- conferência (no lugar do `hyperframes lint`)

_PROIBIDO_JS = [
    (re.compile(r"\bMath\.random\s*\("), "Math.random (use uma semente: o mesmo quadro tem de sair igual)"),
    (re.compile(r"\bDate\.now\s*\(|\bnew\s+Date\s*\(|\bperformance\.now\s*\("), "relógio (Date ou performance.now)"),
    (re.compile(r"\b(requestAnimationFrame|setTimeout|setInterval)\s*\("), "animação fora da timeline"),
    (re.compile(r"letterSpacing\s*:|[\"']letter-spacing[\"']\s*:"), "letterSpacing animado (o texto treme a cada quadro)"),
    (re.compile(r"\.play\s*\(\s*\)|\brepeat\s*:\s*-1"), "timeline tocando sozinha ou repetição infinita"),
]


def _scripts(indice: Path) -> list[tuple[str, str]]:
    """Os scripts da composição que são nossos: os de dentro do HTML e os arquivos locais que não são do GSAP."""
    texto = indice.read_text(encoding="utf-8")
    saida = [("index.html", m) for m in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", texto, re.S | re.I)]
    for src in re.findall(r"<script[^>]*\bsrc=[\"']([^\"']+)[\"']", texto, re.I):
        arq = (indice.parent / src).resolve()
        if arq.is_file() and arq.is_relative_to(indice.parent.resolve()) and not re.match(r"(gsap|[A-Z]\w*Plugin)", arq.name):
            saida.append((arq.name, arq.read_text(encoding="utf-8", errors="replace")))
    return saida


def conferir(indice: Path, largura: int, altura: int, duracao: float | None = None, amostras: int = 5) -> list[str]:
    """Conferência da composição, no lugar do `hyperframes lint`: nada de relógio, sorteio ou letterSpacing animado nos
    scripts nossos; a página abre sem erro de JavaScript e registra a timeline; e o mesmo quadro sai igual pulando
    direto para ele numa página nova e chegando nele depois de outros (é o que deixa renderizar em trechos)."""
    indice = Path(indice)
    problemas = [f"{nome}: {msg}" for nome, codigo in _scripts(indice) for rx, msg in _PROIBIDO_JS if rx.search(codigo)]
    try:
        problemas += asyncio.run(_conferir_quadros(indice, largura, altura, duracao, amostras))
    except Exception as erro:  # noqa: BLE001  (erro de JavaScript ao abrir, timeline que não registrou)
        problemas.append(f"a página não abriu: {str(erro)[:300]}")
    return problemas


def _diferentes(a: bytes, b: bytes, limite: int = 16) -> bool:
    """Dois PNG do mesmo quadro diferem de verdade: algum pixel muda mais que `limite` (de 255). Arredondamento de
    borda suavizada (1 ou 2 níveis) não conta."""
    import io

    from PIL import Image, ImageChops
    d = ImageChops.difference(Image.open(io.BytesIO(a)).convert("RGB"), Image.open(io.BytesIO(b)).convert("RGB"))
    return d.convert("L").point(lambda v: 255 if v > limite else 0).getbbox() is not None


async def _conferir_quadros(indice: Path, largura: int, altura: int, duracao: float | None, amostras: int) -> list:
    pasta = indice.parent / ".conferir"
    shutil.rmtree(pasta, ignore_errors=True)
    pasta.mkdir()
    erros: list[str] = []
    pagina = indice
    try:
        async with _playwright() as p:
            pagina, nav = await asyncio.gather(asyncio.to_thread(_trocar_videos, indice, pasta), _abrir(p))
            try:
                pedido = {"format": "png", "fromSurface": True,
                          "clip": {"x": 0, "y": 0, "width": largura, "height": altura, "scale": .25}}
                a, info = await _aba(nav, pagina, largura, altura, erros)
                if erros:
                    return [f"erro na página: {e[:200]}" for e in erros]
                total = max(2, round((duracao if duracao is not None else info["duracao"]) * FPS))
                pontos = sorted({min(total - 1, round(total * (k + .5) / amostras)) for k in range(amostras)})
                cdp_a = await a.context.new_cdp_session(a)
                seguidos = {}
                for n in range(0, pontos[-1] + 1, max(1, pontos[0] // 3 or 1)):  # anda pela timeline em ordem
                    if n in pontos:
                        seguidos[n] = await _capturar(a, cdp_a, n, pedido)
                    else:
                        await a.evaluate("n => window.__renderizador.quadro(n)", n)
                for n in pontos:
                    if n not in seguidos:
                        seguidos[n] = await _capturar(a, cdp_a, n, pedido)
                b, _ = await _aba(nav, pagina, largura, altura, erros)
                cdp_b = await b.context.new_cdp_session(b)
                problemas = []
                for n in reversed(pontos):  # página nova, de trás para a frente: cada quadro direto
                    if _diferentes(await _capturar(b, cdp_b, n, pedido), seguidos[n]):
                        problemas.append(f"quadro {n} ({n / FPS:.2f} s) muda conforme a ordem do render: "
                                         "a animação depende de algo fora da timeline")
                return problemas + [f"erro na página: {e[:200]}" for e in erros]
            finally:
                await nav.close()
    finally:
        if pagina != indice:
            pagina.unlink(missing_ok=True)
        shutil.rmtree(pasta, ignore_errors=True)
