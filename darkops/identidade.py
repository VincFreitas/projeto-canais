# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Identidade visual das contas de um perfil: foto de perfil, capa do YouTube, marca d'água e textos.

Tudo fica em perfis/<id>/marca/. O fluxo é: gerar, a pessoa que testa revisa e aprova no Estúdio
(ou no chat), e só então a skill /identidade-visual aplica nas contas pelo navegador. Nenhuma API
oficial troca foto de perfil ou bio, por isso a aplicação é feita na própria página, logada pelo usuário.
"""
import base64
import hashlib
import json
import os
import subprocess
import zlib
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import config
from .autoria import metadados_png
from .perfis import Perfil

AMARELO, LARANJA, ESCURO = (255, 205, 40), (235, 140, 20), (40, 24, 14)
CAPA = (2560, 1440)           # banner do YouTube
SEGURA = (1546, 423)          # área que aparece em todos os aparelhos
GRADE = 4                     # a capa é montada em 640x360 e ampliada 4x sem suavizar
BIO_MAX = 150                 # limite da bio do Instagram


def pasta(p: Perfil) -> Path:
    return p.pasta / "marca"


def estado(p: Perfil) -> dict:
    return p.dados.get("identidade") or {}


def _salvar_estado(p: Perfil, **mudancas) -> dict:
    novo = {**estado(p), **mudancas}
    p.salvar({"identidade": novo})
    return novo


def nicho_legivel(d: dict) -> str:
    """O nicho escrito para gente ler: o preset de config/nichos.json por extenso, ou o que o dono digitou."""
    nicho = (d.get("nicho") or "").strip()
    try:
        preset = json.loads((config.RAIZ / "config" / "nichos.json").read_text(encoding="utf-8")).get(nicho) or {}
    except (OSError, ValueError):
        preset = {}
    texto = (preset.get("descricao") or nicho or "curiosidades").strip().rstrip(".")
    if ", " in texto:
        from . import mercados
        inicio, fim = texto.rsplit(", ", 1)
        texto = inicio + str(mercados.texto(d, "e")) + fim
    return texto[:1].lower() + texto[1:] if texto[1:2].islower() else texto


def textos_padrao(p: Perfil) -> dict:
    d = p.dados
    nome, arroba = d.get("nome", ""), d.get("arroba", "").lstrip("@")
    # o @ de cada plataforma pode ser diferente do @ do vídeo (atualizar_contas.arrobas lê das APIs)
    arroba_yt = (d.get("arroba_youtube") or arroba).lstrip("@")
    arroba_ig = (d.get("arroba_instagram") or arroba).lstrip("@")
    from . import mercados
    pt = mercados.de(d)["idioma"] == "pt"  # a frase da pulga só existe em português
    frase = lambda chave, **c: str(mercados.texto(d, chave, **c))  # noqa: E731
    horarios = mercados.horarios_legiveis(d)
    gancho = (d.get("descricao") or frase("gancho", nicho=nicho_legivel(d))).rstrip(".")
    bio = "\n".join(linha for linha in [
        "🧠 Uma pulga atrás da orelha por dia" if d.get("narrador") and pt else f"🧠 {gancho}",
        frase("bio_checadas") if d.get("narrador") else "",
        frase("bio_reels", horarios=horarios),
        f"▶️ YouTube: @{arroba_yt}" if d.get("youtube", True) else "",
    ] if linha)
    descricao = (f"{gancho}.\n"
                 + frase("desc_canal", nome=nome, nicho=nicho_legivel(d)) + "\n"
                 + frase("desc_shorts", horarios=horarios) + "\n" +
                 (f"📸 Instagram: @{arroba_ig}" if d.get("instagram", True) else ""))
    return {"bio_instagram": bio[:BIO_MAX], "descricao_youtube": descricao.strip(),
            "titulo_capa": nome.upper(), "subtitulo_capa": f"{gancho.split('.')[0]} · {horarios}"}


def _mascote(p: Perfil, lado: int, pixel: int) -> Image.Image:
    """Foto do perfil (a enviada ou o emblema do tema); a pulga em pixel art só no Pulga do Saber."""
    from .aparencia import garantir
    if garantir(p):
        foto = ImageOps.fit(Image.open(p.avatar).convert("RGBA"), (lado, lado))
        return foto.resize((lado // pixel, lado // pixel), Image.BOX).resize((lado, lado), Image.NEAREST)
    from .narrador import _desenhar, _pixelar
    return _pixelar(_desenhar(0.4, 0.15, lado), pixel)


def _texto_pixel(texto: str, altura_px: int, cor, contorno) -> Image.Image:
    """Escreve pequeno, sem meia transparência: ampliado com NEAREST fica com cara de videogame."""
    fonte = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", altura_px)
    caixa = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), texto, font=fonte)
    w, h = caixa[2] - caixa[0] + 6, caixa[3] - caixa[1] + 6
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            d.text((3 - caixa[0] + dx, 3 - caixa[1] + dy), texto, font=fonte, fill=contorno)
    d.text((3 - caixa[0], 3 - caixa[1]), texto, font=fonte, fill=cor)
    img.putalpha(img.getchannel("A").point(lambda v: 255 if v > 100 else 0))
    return img


def _caber(texto: str, altura: int, largura_max: int, cor, contorno) -> Image.Image:
    while altura > 8:
        img = _texto_pixel(texto, altura, cor, contorno)
        if img.width <= largura_max:
            return img
        altura -= 1
    return _texto_pixel(texto, 8, cor, contorno)


def _fundo_capa(p: Perfil, destino: Path) -> Image.Image:
    """Fundo da capa: panorama do tema desenhado pelo motor de ilustração próprio (ilustrador.py), no traço do canal
    (pixel na Pulga). O Z-Image fica como opção desligada ("imagem_motor": "zimage"); sem desenho, um céu pixel."""
    from . import ilustrador
    from .visuais import motor_imagem
    zimage = motor_imagem(ilustrador.traco(p.dados, None, 0, p.id)) == "zimage"
    if not zimage:
        feito = ilustrador.fundo_capa(p, destino.with_name("fundo-capa-proprio.png"))
        if feito is not None:
            return ImageOps.fit(Image.open(feito).convert("RGB"), (320, 180), Image.Resampling.BOX)
    sd = config.MODELOS / "sd" / ("sd-cli.exe" if os.name == "nt" else "sd-cli")
    pesos = [config.MODELOS / n for n in ("z_image_turbo-Q4_K.gguf", "ae.safetensors",
                                          "Qwen3-4B-Instruct-2507-Q4_K_M.gguf")]
    if zimage and sd.exists() and all(x.exists() for x in pesos):
        if not destino.exists():
            nicho = p.dados.get("nicho") or "curiosities"
            from .aparencia import PULGA, cores
            if p.id == PULGA:  # o mundo em pixel art colorido é a cara da Pulga
                prompt = ("16-bit pixel art, retro SNES video game style, crisp square pixels, limited palette, wide "
                          f"panoramic banner. A whimsical colorful world about {nicho}: several small cute scenes side "
                          "by side, cheerful, calm empty sky band across the middle. No text, no letters, no watermark.")
            else:  # cena do próprio tema, na paleta do canal
                cor, fundo = cores(p.dados)
                prompt = (f"Wide cinematic panoramic banner about {nicho}. Atmospheric digital illustration, mood "
                          f"and palette built around the colors rgb{cor} and rgb{fundo}, calm empty band across the "
                          "middle for a title. No text, no letters, no logos, no characters from existing brands.")
            print("desenhando o fundo da capa no PC (cerca de 3 min)")
            from .visuais import _vez_na_placa
            with _vez_na_placa():
                subprocess.run([str(sd), "--diffusion-model", str(pesos[0]), "--vae", str(pesos[1]), "--llm", str(pesos[2]),
                                "-p", prompt, "--cfg-scale", "1.0", "--steps", "8", "--offload-to-cpu",
                                "--flash-attn", "off,diffusion=on", "--vae-tiling", "-W", "1280", "-H", "720",
                                "--seed", str(zlib.crc32(p.id.encode()) % 100000), "-o", str(destino)],
                               capture_output=True, text=True, errors="replace")
        if destino.exists():
            return ImageOps.fit(Image.open(destino).convert("RGB"), (320, 180), Image.BOX)
    # sem o gerador local: degradê em faixas com estrelas, já na grade de pixels
    img = Image.new("RGB", (320, 180))
    d = ImageDraw.Draw(img)
    from .aparencia import PULGA, cores
    cor, fundo = ((90, 130, 220), (30, 40, 120)) if p.id == PULGA else cores(p.dados)
    for y in range(0, 180, 6):
        t = y / 180
        d.rectangle([0, y, 320, y + 6], fill=tuple(int(fundo[k] + (cor[k] - fundo[k]) * 0.6 * t) for k in range(3)))
    semente = zlib.crc32(p.id.encode())
    for i in range(60):
        x, y = (semente * (i + 3) * 7919) % 320, (semente * (i + 5) * 104729) % 120
        d.point((x, y), fill=(255, 255, 220))
    return img


def gerar(p: Perfil, textos: dict | None = None) -> dict:
    """Gera as artes e os textos. Volta a pedir aprovação, porque algo mudou."""
    m = pasta(p)
    m.mkdir(parents=True, exist_ok=True)
    tx = {**textos_padrao(p), **(json.loads((m / "textos.json").read_text(encoding="utf-8"))
                                if (m / "textos.json").exists() else {}), **(textos or {})}
    tx["bio_instagram"] = tx["bio_instagram"][:BIO_MAX]
    (m / "textos.json").write_text(json.dumps(tx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if p.dados.get("motor_cena") == "prancha":  # a mesma cara dos vídeos: traço verde-água sobre grafite
        from . import identidade_prancha
        identidade_prancha.gerar(p, tx, m)
        novo = _salvar_estado(p, gerada=date.today().isoformat(), aprovada=False, aprovada_por="", aplicada={},
                              estilo="prancha")
        return {"pasta": str(m), "textos": tx, "estado": novo}

    # foto de perfil 800x800 (as redes recortam em círculo) e marca d'água 150x150
    from .aparencia import PULGA, cores
    # cada canal nas próprias cores; o amarelo e o laranja são da Pulga
    principal, fundo_marca = (AMARELO, LARANJA) if p.id == PULGA else cores(p.dados)
    foto = Image.new("RGBA", (160, 160), (fundo_marca if p.id != PULGA else AMARELO) + (255,))
    ImageDraw.Draw(foto).ellipse([0, 0, 159, 159], outline=(principal if p.id != PULGA else LARANJA) + (255,), width=6)
    foto = foto.resize((800, 800), Image.NEAREST)
    foto.alpha_composite(_mascote(p, 620, 10), (90, 110))
    foto = foto.convert("RGB")
    foto.save(m / "foto-perfil.png", pnginfo=metadados_png())
    foto.resize((150, 150), Image.NEAREST).save(m / "marca-dagua.png", pnginfo=metadados_png())

    # capa: montada em 640x360 (grade de 4 px) e ampliada para 2560x1440
    capa = montar_capa(p, _fundo_capa(p, m / "fundo-capa.png"), tx, principal)
    capa.resize(CAPA, Image.NEAREST).convert("RGB").save(m / "capa-youtube.png", pnginfo=metadados_png())

    # versões leves (PNG com paleta) que a skill leva para a página das contas
    capa.convert("RGB").quantize(64, method=Image.Quantize.MEDIANCUT).save(m / "capa-pequena.png", optimize=True, pnginfo=metadados_png())
    for nome in ("foto-perfil", "marca-dagua"):
        Image.open(m / f"{nome}.png").quantize(64, method=Image.Quantize.MEDIANCUT) \
            .save(m / f"{nome}-pequena.png", optimize=True, pnginfo=metadados_png())
    novo = _salvar_estado(p, gerada=date.today().isoformat(), aprovada=False, aprovada_por="", aplicada={}, estilo="pixel")
    return {"pasta": str(m), "textos": tx, "estado": novo}


def montar_capa(p: Perfil, fundo: Image.Image, tx: dict, principal: tuple) -> Image.Image:
    """A capa em 640x360 (grade de 4 px): fundo, faixa da área segura, mascote ou foto do canal e os textos."""
    capa = fundo.quantize(32, method=Image.Quantize.MEDIANCUT).convert("RGBA").resize((640, 360), Image.NEAREST)
    sw, sh = SEGURA[0] // GRADE, SEGURA[1] // GRADE
    sx, sy = (640 - sw) // 2, (360 - sh) // 2
    capa.alpha_composite(Image.new("RGBA", (sw, sh), (20, 20, 50, 150)), (sx, sy))
    capa.alpha_composite(_mascote(p, 90, 2), (sx + 10, (360 - 90) // 2))
    tx_x = sx + 108
    titulo = _caber(tx["titulo_capa"], 28, sx + sw - tx_x - 8, principal + (255,), ESCURO + (255,))
    sub = _caber(tx["subtitulo_capa"], 10, sx + sw - tx_x - 8, (255, 255, 255, 255), ESCURO + (255,))
    capa.alpha_composite(titulo, (tx_x, 180 - titulo.height + 2))
    capa.alpha_composite(sub, (tx_x, 190))
    return capa


def aprovar(p: Perfil, quem: str = "") -> dict:
    if not (pasta(p) / "textos.json").exists():
        raise SystemExit("Gere a identidade antes de aprovar: python -m darkops identidade gerar")
    return _salvar_estado(p, aprovada=True, aprovada_por=quem, aprovada_em=date.today().isoformat())


def marcar_aplicada(p: Perfil, plataforma: str) -> dict:
    aplicada = {**estado(p).get("aplicada", {}), plataforma: date.today().isoformat()}
    return _salvar_estado(p, aplicada=aplicada)


def pacote(p: Perfil, bloco: int = 6000) -> dict:
    """Base64 das versões leves, em blocos com hash, para a skill montar os arquivos dentro da página
    (o navegador interno não envia arquivo do disco e a página logada não lê o localhost)."""
    if not estado(p).get("aprovada"):
        raise SystemExit("A identidade ainda não foi aprovada. Revise em Estúdio > Identidade e aprove.")
    m = pasta(p)
    arquivos = {}
    prancha = estado(p).get("estilo") == "prancha"
    # na Prancha vão os SVG (poucos KB), desenhados em PNG dentro da página; no pixel, os PNG leves
    nomes = ((("foto", "foto-perfil.svg"), ("marca", "marca-dagua.svg"), ("capa", "capa-youtube.svg")) if prancha else
             (("foto", "foto-perfil-pequena.png"), ("marca", "marca-dagua-pequena.png"), ("capa", "capa-pequena.png")))
    for chave, nome in nomes:
        b64 = base64.b64encode((m / nome).read_bytes()).decode()
        arquivos[chave] = {"arquivo": nome, "tamanho": len(b64), "sha12": _sha(b64)[:12],
                           "blocos": [{"i": i, "sha8": _sha(b64[i:i + bloco])[:8], "dados": b64[i:i + bloco]}
                                      for i in range(0, len(b64), bloco)]}
    destino = m / "pacote.json"
    destino.write_text(json.dumps({"textos": json.loads((m / "textos.json").read_text(encoding="utf-8")),
                                   "arquivos": arquivos, "formato": "svg" if prancha else "png",
                                   # a capa pixel vai em 640x360 e é ampliada 4x sem suavizar; o SVG desenha no tamanho
                                   "capa_ampliar": 1 if prancha else GRADE,
                                   "tamanhos": {"foto": [800, 800], "marca": [150, 150], "capa": [2560, 1440]}},
                                  ensure_ascii=False),
                       encoding="utf-8")
    return {"pacote": str(destino), "formato": "svg" if prancha else "png",
            **{k: {"tamanho": v["tamanho"], "sha12": v["sha12"], "blocos": len(v["blocos"])}
                                       for k, v in arquivos.items()}}


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()
