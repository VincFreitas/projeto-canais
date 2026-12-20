# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Roteiro JSON -> vídeo pronto + thumbnail + metadados por plataforma."""
import hashlib
import json
import random
import subprocess
from pathlib import Path

from . import camada, config, narracao, render, visuais
from .perfis import TAMANHOS_LEGENDA

PAUSA_PADRAO = 0.35
# quantas camadas animadas rodam ao mesmo tempo: uma a cada 4 processadores lógicos, de 1 a 3, para o PC
# fraco não travar (DARKOPS_CAMADA_PARALELO no .env fixa)
HF_PARALELO = camada.paralelo()
LIMITE_VERTICAL_S = 180  # Shorts aceita até 3 min; TikTok e Reels rendem melhor bem abaixo disso


def caminhos_inseguros(roteiro: dict, caminho: Path) -> list[str]:
    """O roteiro pode ter sido escrito pela IA (que lê páginas da internet) ou editado à mão: slug, palco e arquivos
    de mídia nunca apontam para fora do projeto. O palco precisa estar em cenas/ (ele é carregado como código)."""
    import re
    raiz = config.RAIZ.resolve()
    erros = []
    slug = roteiro.get("slug") or caminho.stem
    if not re.fullmatch(r"[\w-]{1,100}", str(slug)):
        erros.append(f"slug inválido: {slug!r} (só letras, números, _ e -)")
    if roteiro.get("palco") and not (raiz / str(roteiro["palco"])).resolve().is_relative_to(raiz / "cenas"):
        erros.append("o palco precisa estar em cenas/")
    arquivos = [c.get("arquivo") for c in roteiro.get("cenas") or [] if isinstance(c, dict)]
    arquivos.append((roteiro.get("thumb") or {}).get("arquivo") if isinstance(roteiro.get("thumb"), dict) else None)
    for nome in filter(None, arquivos):
        alvo = Path(str(nome))
        if not (alvo if alvo.is_absolute() else caminho.parent / alvo).resolve().is_relative_to(raiz):
            erros.append(f"arquivo fora do projeto: {nome}")
    return erros


def carregar(caminho: Path) -> dict:
    roteiro = json.loads(caminho.read_text(encoding="utf-8"))
    erros = []
    if roteiro.get("formato", "longo") not in config.FORMATOS:
        erros.append(f"formato deve ser um de {list(config.FORMATOS)}")
    cenas = roteiro.get("cenas") or []
    if not cenas:
        erros.append("roteiro sem cenas")
    for i, c in enumerate(cenas, 1):
        if not (c.get("texto") or "").strip():
            erros.append(f"cena {i} sem texto")
    erros += caminhos_inseguros(roteiro, caminho)
    if erros:
        raise SystemExit(f"Roteiro inválido ({caminho.name}):\n- " + "\n- ".join(erros))
    return roteiro


def _musica(roteiro: dict, pasta_roteiro: Path) -> Path | str | None:
    """null = sem música; 'ambiente' (suspense), 'animada' (alegre) ou 'chiptune' (8 bits) = trilha sintetizada;
    'auto' = sorteia de assets/musica; ou um caminho."""
    escolha = roteiro.get("musica")
    if not escolha or escolha in ("ambiente", "animada", "chiptune"):
        return escolha or None
    if escolha.startswith("tema:"):  # faixa liberada em licencas.csv, da pasta do tema
        from .musica import escolher
        faixa, _ = escolher(escolha[5:].strip(), roteiro.get("slug", ""))
        return faixa
    if escolha == "auto":
        opcoes = sorted(p for p in config.MUSICA.glob("*") if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg"})
        if not opcoes:
            print("  assets/musica está vazia; usando trilha ambiente sintetizada")
            return "ambiente"
        return random.choice(opcoes)
    caminho = Path(escolha)
    if not caminho.is_absolute():
        caminho = config.RAIZ / caminho if (config.RAIZ / caminho).exists() else pasta_roteiro / caminho
    if not caminho.exists():
        raise SystemExit(f"Música não encontrada: {caminho}")
    return caminho


def _capitulos(roteiro: dict, duracoes: list[float]) -> list[str]:
    """Capítulos do YouTube: precisam começar em 00:00, ter 3+ itens e 10 s+ cada."""
    linhas, t = [], 0.0
    for c, d in zip(roteiro["cenas"], duracoes):
        if c.get("capitulo"):
            linhas.append((t, c["capitulo"]))
        t += d
    if len(linhas) < 3 or linhas[0][0] > 0.5:
        return []
    return [f"{int(s // 60):02d}:{int(s % 60):02d} {nome}" for s, nome in linhas]


def _metadados(roteiro: dict, duracoes: list[float], destino: Path) -> None:
    meta = roteiro.get("metadados") or {}
    total = sum(duracoes)
    partes = [f"# {roteiro.get('titulo', destino.stem)}", "",
              f"Duração: {int(total // 60)}min{int(total % 60):02d}s · formato {roteiro.get('formato', 'longo')}", ""]
    capitulos = _capitulos(roteiro, duracoes)
    for plataforma, dados in meta.items():
        partes.append(f"## {plataforma}")
        for chave, valor in dados.items():
            if isinstance(valor, list):
                valor = (" ".join(valor) if chave == "hashtags" else ", ".join(valor))
            partes.append(f"**{chave}:**\n\n{valor}\n")
        if plataforma == "youtube" and capitulos:
            partes.append("**capítulos (colar na descrição):**\n\n" + "\n".join(capitulos) + "\n")
    if roteiro.get("creditos_imagens"):
        partes += ["## Créditos das imagens (colar na descrição)",
                   "\n".join(roteiro["creditos_imagens"]) + "\nA NASA não endossa este vídeo.", ""]
    if roteiro.get("estilo") in visuais.ESTILOS_SINTETICOS or roteiro.get("sintetico"):
        partes += ["## ATENÇÃO: conteúdo sintético",
                   "Este vídeo tem imagens realistas feitas por IA. No upload, marque 'conteúdo alterado ou sintético' "
                   "no YouTube Studio e o selo de IA no Instagram.", ""]
    partes += ["## Antes de publicar",
               "- Assista inteiro: a entrega cumpre o que o título e a thumbnail prometem?",
               "- Se houver imagem ou vídeo realista gerado por IA, marque 'conteúdo alterado ou sintético' no YouTube Studio.",
               "- Confirme a licença de todas as imagens, clipes e músicas."]
    destino.write_text("\n".join(partes) + "\n", encoding="utf-8")


def _aplicar_edicao(roteiro: dict) -> None:
    """Nível de edição do canal: 'simples' tira os elementos da tela (cards, palavra-herói, termo e etiquetas);
    'leve' deixa a palavra-herói e só os 2 primeiros cards; 'pro' (padrão) usa tudo que o roteiro trouxer."""
    edicao = roteiro.get("edicao", "pro")
    if edicao == "pro":
        return
    cards = 0
    for c in roteiro["cenas"]:
        if edicao == "simples":
            for campo in ("animacao", "destaque", "termo", "rotulos", "selo"):
                c.pop(campo, None)
        elif c.get("animacao"):
            cards += 1
            if cards > 2:
                c.pop("animacao")


def _plano_ia(roteiro: dict, pixel: int, post: bool) -> set[int]:
    """Edição dossiê com imagem de IA: quais cenas ganham desenho próprio. Até "max_imagens_ia" (padrão 4): as
    marcadas com "imagem": true e, se faltar, a primeira, a última e as do meio. As outras usam cena de código
    ("codigo") ou reaproveitam a imagem anterior. Fora do dossiê, devolve vazio (cada cena desenha a sua)."""
    if roteiro.get("tema_cards") != "dossie" or roteiro.get("estilo") not in visuais.ESTILOS_IA or pixel or post:
        return set()
    if str(roteiro.get("palco") or "").endswith(".3d.js"):  # o palco 3D anima todas as cenas: nada de foto parada
        return set()
    cenas = roteiro["cenas"]
    candidatas = [i for i, c in enumerate(cenas, 1) if c.get("ilustracao") and not c.get("codigo") and not c.get("arquivo")]
    if not candidatas:
        return set()
    limite = max(int(roteiro.get("max_imagens_ia", 4)), 1)
    escolhidas = [i for i in candidatas if cenas[i - 1].get("imagem")][:limite]
    if len(escolhidas) < limite:
        resto = [i for i in candidatas if i not in escolhidas]
        falta = min(limite - len(escolhidas), len(resto))
        # espalha: primeira, última e as do meio, para a imagem mudar ao longo do vídeo
        passo = (len(resto) - 1) / max(falta - 1, 1)
        escolhidas += [resto[round(k * passo)] for k in range(falta)]
    return set(escolhidas)


def _cabecalho(roteiro: dict, indice: int) -> tuple[str, list[str]] | None:
    """Edição dossiê: etiqueta no topo de toda cena e o título da tela na 1ª ("titulo_tela": "linha 1 | linha 2";
    sem ele, o texto da thumbnail). Imagem realista de IA sempre diz que é ilustração."""
    noticia = roteiro.get("noticia") if isinstance(roteiro.get("noticia"), dict) else None
    if roteiro.get("tema_cards") != "dossie" and not noticia:
        return None
    if noticia:  # notícia: a tela sempre avisa que a imagem é uma reconstituição, com a data do fato
        data = str(noticia.get("data") or "")
        etiqueta = roteiro.get("etiqueta_tela") or ("reconstituição animada" + (f" · {data[8:10]}/{data[5:7]}/{data[:4]}"
                                                                                 if len(data) == 10 else ""))
    else:
        etiqueta = roteiro.get("etiqueta_tela") or (
            "reconstituição ilustrativa · IA" if roteiro.get("estilo") in visuais.ESTILOS_SINTETICOS else "arquivo · caso real")
    titulo: list[str] = []
    if indice == 1:
        bruto = roteiro.get("titulo_tela") or (roteiro.get("thumbnail") or {}).get("texto") or ""
        titulo = [p.strip() for p in (bruto if isinstance(bruto, list) else str(bruto).split("|")) if p.strip()]
    return etiqueta, titulo


def _tipo_da_cena(roteiro: dict, indice: int) -> str:
    """'misto' alterna clipe e foto na proporção pedida (proporcao_video = % de cenas com clipe),
    sempre igual para o mesmo roteiro, para o cache das cenas continuar valendo."""
    tipo = roteiro.get("tipo_visual", "foto")
    if tipo != "misto":
        return tipo
    proporcao = int(roteiro.get("proporcao_video", 50))
    # espalha os clipes: a cena vira clipe quando a conta acumulada passa de mais um inteiro
    return "video" if (indice * proporcao) // 100 > ((indice - 1) * proporcao) // 100 else "foto"


def _em_loop(roteiro: dict, perfil) -> bool:
    """Fim em loop: o roteiro diz ("loop": true/false) ou vale o fim do vídeo escolhido no canal (palavra.GANCHOS)."""
    from .palavra import gancho
    return bool(roteiro.get("loop", gancho(perfil) == "loop")) and roteiro.get("formato", "vertical") == "vertical"


def produzir(caminho: Path, legenda: bool | None = None) -> Path:
    caminho = caminho.resolve()
    if json.loads(caminho.read_text(encoding="utf-8")).get("tipo") == "corte":  # corte de live: o vídeo já está pronto
        from .cortes import garantir_video
        return garantir_video(caminho)
    from .aparencia import PULGA, cores as cores_canal, garantir as garantir_foto
    from .perfis import carregar as carregar_perfil
    perfil = carregar_perfil()
    # o perfil dá o padrão do canal (nome, @, layout, voz, música); o roteiro pode sobrescrever
    padrao = {"layout": perfil.dados.get("layout"), "voz": perfil.dados.get("voz"),
              "musica": perfil.dados.get("musica"), "selo": perfil.dados.get("arroba"),
              "canal_nome": perfil.dados.get("nome"), "estilo": perfil.dados.get("estilo"),
              "narrador": perfil.dados.get("narrador"), "pixel": perfil.dados.get("pixel"),
              "motor_voz": perfil.dados.get("motor_voz") if perfil.dados.get("motor_voz") != "auto" else None,
              "tipo_visual": perfil.dados.get("tipo_visual"), "proporcao_video": perfil.dados.get("proporcao_video"),
              "legenda_fonte": perfil.dados.get("legenda_fonte"), "legenda_tamanho": perfil.dados.get("legenda_tamanho"),
              "legenda_cor": perfil.dados.get("legenda_cor"), "velocidade": perfil.dados.get("velocidade"),
              "tema_cards": perfil.dados.get("tema_cards"), "edicao": perfil.dados.get("edicao"),
              "visual_3d": perfil.dados.get("visual_3d"), "animacao_motor": perfil.dados.get("animacao_motor"),
              "motor_cena": perfil.dados.get("motor_cena")}
    roteiro = {**{k: v for k, v in padrao.items() if v}, **carregar(caminho)}
    _aplicar_edicao(roteiro)
    visuais.ACERVO_NASA = bool(roteiro.get("acervo_nasa", perfil.dados.get("acervo_nasa")))
    visuais.CREDITOS.clear()
    if "legenda" not in roteiro and perfil.arquivo.exists():
        roteiro["legenda"] = perfil.dados.get("legenda", True)
    formato = roteiro.get("formato", "longo")
    largura, altura = config.FORMATOS[formato]
    post = roteiro.get("layout") == "post"
    if post:  # cenas na janela; a moldura entra na junção
        largura, altura = config.JANELA_POST
    idioma = roteiro.get("idioma", "pt")
    motor = roteiro.get("motor_voz") or config.MOTOR_VOZ
    voz = roteiro.get("voz")
    velocidade = roteiro.get("velocidade", "+0%")
    usar_legenda = roteiro.get("legenda", True) if legenda is None else legenda
    slug = roteiro.get("slug") or caminho.stem
    estilo = roteiro.get("estilo")
    pixel = int(roteiro.get("pixel", 5)) if estilo == "pixel" else 0  # tamanho do pixel na tela
    # formato explicativo: "palavra" mostra uma palavra por vez; "grupo", de 2 a 3 com a falada em destaque
    palavra = roteiro.get("legenda_modo") in ("palavra", "grupo")
    grupo = roteiro.get("legenda_modo") == "grupo"

    obra = config.OBRA / slug / formato
    for sub in ("audio", "visuais", "cenas"):
        (obra / sub).mkdir(parents=True, exist_ok=True)

    def _mixar_e_fechar(cena: Path, duracoes: list[float], efeitos: list, cor_barra: str) -> Path:
        """Mixagem dos motores de vídeo inteiro (Prancha e bonecos): música, efeitos e metadados."""
        config.SAIDA.mkdir(parents=True, exist_ok=True)
        video = config.SAIDA / f"{slug}-{formato}.mp4"
        print("mixando áudio")
        faixa = _musica(roteiro, caminho.parent)
        from .sincronia import trilha_efeitos
        sfx = trilha_efeitos(efeitos, sum(duracoes), obra / "cenas" / "efeitos.wav", semente=slug) \
            if roteiro.get("efeitos", True) else None
        render.juntar([cena], faixa, video, float(roteiro.get("volume_musica", 0.12)), selo=None, efeitos=sfx,
                      mascote=False, cor_barra=cor_barra)
        if _em_loop(roteiro, perfil):
            render.emendar_loop(video)
        from .musica import _liberadas, salvar_credito
        licenca = _liberadas().get(faixa.relative_to(config.MUSICA).as_posix(), {}) \
            if isinstance(faixa, Path) and faixa.is_relative_to(config.MUSICA) else {}
        salvar_credito(video, faixa or "sem música", licenca)
        roteiro["creditos_imagens"] = []
        _metadados(roteiro, duracoes, config.SAIDA / f"{slug}-{formato}-metadados.md")
        print(f"pronto: {video} ({sum(duracoes):.0f}s)")
        return video

    # Bonecos: o vídeo inteiro é um desenho animado (personagens 2D em cenários 3D, câmera de chicote), coreografado em
    # cenas/<slug>.bonecos.json (ou a coreografia simples). Cada fala sai na voz de quem fala
    from . import bonecos
    if bonecos.usa(roteiro, slug) and not post:
        elenco = bonecos.elenco_do_video(roteiro, bonecos.elenco_ler(perfil))
        vozes_video = bonecos.vozes_do_video(roteiro, elenco, voz)

        def _narrar_boneco(i, c, v):
            m = motor if (c.get("quem") or bonecos.NARRADOR) == bonecos.NARRADOR else "auto"   # personagens: Azure/edge
            return narracao.narrar(c["texto"].strip(), m, v, velocidade, idioma, obra / "audio" / f"{i:02d}")
        from . import aparencia as _aparencia
        cena, duracoes, efeitos = bonecos.produzir(roteiro, slug, obra, _narrar_boneco, PAUSA_PADRAO, vozes_video,
                                                   elenco=elenco, aparencia=_aparencia.campos(perfil.dados))
        return _mixar_e_fechar(cena, duracoes, efeitos, roteiro.get("legenda_cor", "#ffd84a"))

    # Prancha de Campo: o vídeo inteiro é uma prancha técnica animada (cenas/<slug>.prancha.json), numa composição
    # só do renderizador próprio; sem 3D, sem foto e sem vídeo de fundo. A mixagem continua em render.juntar
    from . import prancha
    if prancha.usa(roteiro, slug) and not post:
        # duas velocidades (docs/movimento.md): a escolha do canal vale quando o roteiro não traz a dele
        if roteiro.get("prancha_passos") is None and perfil.dados.get("prancha_passos") is not None:
            roteiro["prancha_passos"] = perfil.dados["prancha_passos"]
        cena, duracoes, efeitos = prancha.produzir(
            roteiro, slug, obra, lambda i, c: narracao.fala_da_cena(roteiro, c, i, caminho.parent, motor, voz,
                                                                    velocidade, idioma, obra), PAUSA_PADRAO)
        return _mixar_e_fechar(cena, duracoes, efeitos, roteiro.get("legenda_cor", "#5CF2E0"))

    usados: set = set()
    # dossiê com imagem de IA: só as cenas de impacto são desenhadas, já em paralelo com a narração
    ia_cenas, ia_pedidos = _plano_ia(roteiro, pixel, post), {}
    # motor de ilustração próprio (ilustrador.py): traço do canal e, antes das cenas, a composição de todas as
    # imagens de uma vez (Claude sem ferramentas, ou a simples) e o desenho de todas numa abertura do Chromium
    from . import ilustrador
    traco = ilustrador.traco(perfil.dados, estilo, pixel, perfil.id)
    if estilo in visuais.ESTILOS_IA and visuais.motor_imagem(traco) != "zimage":
        palco_roteiro = roteiro.get("palco") and not post and (pixel or str(roteiro["palco"]).endswith(".3d.js"))
        pedidos_ilus: list[tuple[int, str]] = []
        for k, c in enumerate(roteiro["cenas"], 1):
            if c.get("arquivo") or not c.get("ilustracao") or (ia_cenas and k not in ia_cenas) \
                    or (not ia_cenas and palco_roteiro):
                continue
            pedidos_ilus += [(k, c["ilustracao"])] + ([(k, c["ilustracao_depois"])] if c.get("ilustracao_depois") and
                                                      not ia_cenas else [])
        try:
            ilustrador.preparar(roteiro, slug, pedidos_ilus, obra / "visuais", largura, altura, estilo, traco)
        except Exception as erro:  # noqa: BLE001  (limite do Claude ou falha: cada cena ainda desenha a sua)
            print(f"  preparo das ilustrações: {str(erro)[:200]}")
    if ia_cenas:
        from concurrent.futures import ThreadPoolExecutor
        desenhista = ThreadPoolExecutor(max_workers=1)  # a placa de vídeo só desenha um por vez
        for k in sorted(ia_cenas):
            ia_pedidos[k] = desenhista.submit(visuais.ilustracao_local, roteiro["cenas"][k - 1]["ilustracao"],
                                              roteiro.get("personagem", ""), k, obra / "visuais", largura, altura,
                                              estilo, slug, pixel, traco)
        desenhista.shutdown(wait=False)
    # dossiê: as cenas se fundem na junção (sem a entrada pelo preto de cada cena)
    dossie = roteiro.get("tema_cards") == "dossie" and not post
    arquivos_cena, duracoes, visuais_usados = [], [], []
    efeitos: list[tuple[float, str]] = []  # (segundo no vídeo, som)
    total = len(roteiro["cenas"])
    # a camada animada de cada cena roda ao fundo enquanto a cena seguinte é desenhada (as cenas não dependem
    # umas das outras e os Chromiums do renderizador se dividem entre elas). Enquanto isso a duração da
    # cena entra como estimativa (áudio + pausa, que bate com o arquivo em centésimos) e os efeitos sonoros são
    # realinhados no fim, com a duração real. Juntar todas as cenas numa abertura só foi medido e não ganhou tempo
    # (2026-11-09): a camada só começaria depois do último 3D e a captura de tela é o que pesa
    from concurrent.futures import Future, ThreadPoolExecutor
    camadas = ThreadPoolExecutor(max_workers=HF_PARALELO)
    pendentes: dict[int, Future] = {}
    marcas_efeitos: list[int] = []  # quantos efeitos já havia quando cada cena começou
    for i, c in enumerate(roteiro["cenas"], 1):
        print(f"cena {i}/{total}")
        marcas_efeitos.append(len(efeitos))
        # narração pronta ou gravada pelo dono: o trecho do áudio, com o tempo das palavras já medido; senão a voz
        audio, palavras = narracao.fala_da_cena(roteiro, c, i, caminho.parent, motor, voz, velocidade, idioma, obra)
        pausa = float(c.get("pausa", PAUSA_PADRAO))
        visual, depois_img = None, None
        # palco: a cena é programada em código (cenas/<slug>.py), sem desenho de IA nem busca de mídia
        # o palco 3D (.3d.js) vale em qualquer estilo (o Enigma é "realista" e tinha o 3D escrito, mas ignorado);
        # o palco 2D (.py) desenha na grade de pixels e só existe no pixel art
        palco = None
        if roteiro.get("palco") and not post and (pixel or str(roteiro["palco"]).endswith(".3d.js")):
            palco = config.RAIZ / roteiro["palco"]
        if ia_cenas:
            if not c.get("codigo") and not c.get("arquivo"):
                # cena sem imagem própria reaproveita a última imagem desenhada (outro enquadramento no render)
                fonte = max((k for k in ia_cenas if k <= i), default=min(ia_cenas))
                visual = ia_pedidos[fonte].result()
        elif palco is None and estilo in visuais.ESTILOS_IA and c.get("ilustracao") and not c.get("arquivo"):
            visual = visuais.ilustracao_local(c["ilustracao"], roteiro.get("personagem", ""), i, obra / "visuais",
                                              largura, altura, estilo, slug, pixel, traco)
            if visual is not None and c.get("ilustracao_depois"):  # o mesmo objeto depois da mudança
                depois_img = visuais.ilustracao_local(c["ilustracao_depois"], roteiro.get("personagem", ""), i,
                                                      obra / "visuais", largura, altura, estilo, slug, pixel, traco)
        # cena viva: câmera, partículas e etiquetas presas ao objeto (pixel art em tela cheia)
        viva = (visual is not None and pixel and not post and roteiro.get("cena_viva", True)
                and visual.suffix.lower() in visuais.EXT_IMAGEM)
        if visual is None and palco is None and not (c.get("codigo") and not post):
            visual = visuais.visual_da_cena(c, i, caminho.parent, obra / "visuais", largura, altura,
                                            _tipo_da_cena(roteiro, i), usados)
        dur_cena = render.duracao(audio) + pausa
        inicio_cena = sum(duracoes)
        if c.get("codigo") and not post and visual is None and palco is None:  # mapa, diagrama, escala ou ficha
            from .cenas_codigo import gerar as gerar_codigo
            visual = gerar_codigo(c["codigo"], dur_cena, largura, altura, obra / "visuais" / f"{i:02d}-codigo.mp4",
                                  roteiro.get("legenda_cor", "#5CF2E0"))
        if i > 1:
            efeitos.append((inicio_cena, "whoosh"))  # transição entre cenas
        card = None
        if c.get("animacao"):  # infográfico em card de vidro por cima do clipe, sincronizado com a fala
            from .animacoes import alvos_automaticos, eventos, gerar, posicao
            from .sincronia import momento
            tema = roteiro.get("tema_cards")
            if tema and tema != "padrao" and "tema" not in c["animacao"]:  # tema de edição do canal
                c["animacao"] = {**c["animacao"], "tema": tema}
            if c["animacao"].get("tema") == "dossie" and "destaque" not in c["animacao"]:  # cor do próprio canal
                c["animacao"] = {**c["animacao"], "destaque": roteiro.get("legenda_cor", "#5CF2E0")}
            alvos = c["animacao"].get("em") or alvos_automaticos(c["animacao"])
            gatilhos, depois = [], 0.0
            for alvo in alvos:  # cada elemento procura a sua palavra; sem achar, fica com o tempo padrão
                t = momento(palavras, alvo, depois)
                gatilhos.append(t)
                depois = t if t is not None else depois
            gatilhos = gatilhos if any(g is not None for g in gatilhos) else None
            card = (gerar(c["animacao"], dur_cena, largura, altura, obra / "visuais" / f"{i:02d}-animacao.mov",
                          gatilhos), *posicao(largura, altura, c["animacao"]), c["animacao"].get("tema") == "dossie")
            efeitos += [(inicio_cena + t, nome) for t, nome in eventos(c["animacao"], largura, altura,
                                                                      dur_cena, gatilhos)]
        destaque = None
        if c.get("destaque") and not c.get("animacao"):  # palavra-herói no segundo em que é falada
            from .sincronia import momento
            texto = c["destaque"]
            t = momento(palavras, c.get("destaque_em") or texto)
            if t is not None:
                destaque = (texto, t)
                # revelação: o riser cresce e termina no quadro exato em que a palavra-herói bate na tela
                efeitos += [(inicio_cena + t, "riser"), (inicio_cena + t, "impacto")]
        selo = None
        if c.get("selo"):  # carimbo de problema (vermelho) ou solução (verde) na palavra que o dispara
            from .sincronia import momento
            s = c["selo"]
            t = momento(palavras, s.get("em") or s["texto"])
            selo = (s["texto"], s.get("tipo", "ruim"), t if t is not None else 0.2)
            efeitos += [(inicio_cena + selo[2], "riser"), (inicio_cena + selo[2], "impacto")]
        termo, rotulos, rotulos_vivos = None, [], []
        if c.get("termo"):  # "Esse é o tungstênio": o nome técnico fica no topo até o fim da cena
            from .sincronia import momento
            t = momento(palavras, c.get("termo_em") or c["termo"])
            termo = (c["termo"], t if t is not None else 0.2)
            efeitos.append((inicio_cena + termo[1], "thud"))
        for r in c.get("rotulos", []):  # etiquetas presas ao objeto, cada uma na sua palavra
            from .sincronia import momento  # noqa: F811
            t = momento(palavras, r.get("em") or r["texto"])
            rotulos.append((r["texto"], float(r.get("x", 0.5)), float(r.get("y", 0.4)), t if t is not None else 0.3))
            rotulos_vivos.append((*rotulos[-1], r.get("alvo")))
            efeitos.append((inicio_cena + rotulos[-1][3], "pop"))
        narrador = None
        if roteiro.get("narrador") and perfil.id == PULGA:  # pulga que fala junto com a voz: só no Pulga do Saber
            from .narrador import gerar as gerar_narrador, reacoes_da_cena
            lado = int(largura * (0.19 if altura < largura else 0.26))
            # com a legenda de uma palavra, o meio de baixo fica livre e a pulga desce para o canto
            margem = 0.02 if altura < largura else 0.04 if palavra else 0.2
            y = altura - lado - int(altura * margem)
            # reage na palavra-herói, no carimbo e no fim das perguntas (susto, alegria, aflição, dúvida)
            narrador = (gerar_narrador(audio, dur_cena, lado, obra / "visuais" / f"{i:02d}-narrador.mov",
                                       pixel, c.get("expressao", "normal"),
                                       reacoes_da_cena(c, palavras, destaque, selo)),
                        int(largura * 0.01), y)
        visuais_usados.append(visual)
        if viva:
            from .cinema import gerar as gerar_cena_viva
            from .sincronia import momento
            t_depois = None
            if depois_img is not None:
                t_depois = momento(palavras, c.get("depois_em") or "") if c.get("depois_em") else None
                t_depois = t_depois if t_depois is not None else dur_cena * 0.5
                efeitos.append((inicio_cena + t_depois, "whoosh"))
            impactos = [t for t in (termo[1] if termo else None, destaque[1] if destaque else None) if t is not None]
            visual = gerar_cena_viva(visual, depois_img, t_depois, dur_cena, largura, altura, pixel, i, c, palavras,
                                     rotulos_vivos, impactos, obra / "visuais" / f"{i:02d}-viva.mp4")
            rotulos = []  # as etiquetas agora andam com a câmera, dentro da cena viva
        elif palco is not None:
            from .palco import gerar as gerar_palco
            if palco.suffix == ".js":
                from . import palco_web
                palco_web.VISUAL = roteiro.get("visual_3d") or "liso"
            if c.get("nova_peca"):
                from .sincronia import momento
                t = momento(palavras, c.get("nova_em") or c["nova_peca"])
                efeitos.append((inicio_cena + (t if t is not None else 0.4), "pop"))
            impactos = [t for t in (termo[1] if termo else None, destaque[1] if destaque else None) if t is not None]
            visual = gerar_palco(palco, roteiro["cenas"], i, dur_cena, palavras, largura, altura, pixel, inicio_cena,
                                 impactos, obra / "visuais" / f"{i:02d}-palco.mp4")
            rotulos = []  # o palco desenha as etiquetas presas às peças
            viva = True  # o palco traz a própria transição

        saida_cena = obra / "cenas" / f"cena{i:02d}.mp4"
        ass = None
        # camada animada: a legenda e os destaques saem por cima da cena-base sem legenda
        hf = camada.ligada(roteiro) and camada.disponivel()
        cabecalho = _cabecalho(roteiro, i)
        if hf:
            if cabecalho:
                hf_etiqueta, hf_titulo = cabecalho
            else:
                bruto = (roteiro.get("titulo_tela") or (roteiro.get("thumbnail") or {}).get("texto") or "") if i == 1 else ""
                hf_etiqueta = None
                hf_titulo = [x.strip() for x in (bruto if isinstance(bruto, list) else str(bruto).split("|")) if x.strip()]
            hf_dados = {"v": camada.VERSAO, "palavras": palavras, "destaque": destaque, "termo": termo, "selo": selo,
                        "rotulos": rotulos, "etiqueta": hf_etiqueta, "titulo": hf_titulo, "cor": roteiro.get("legenda_cor"),
                        "fonte": roteiro.get("legenda_fonte"), "modo": roteiro.get("legenda_modo"), "usar": usar_legenda}
        if usar_legenda and not hf:
            ass = obra / "cenas" / f"cena{i:02d}.ass"
            narracao.legenda_ass(palavras, largura, altura, dur_cena, ass,
                                 # no cartoon a legenda fica embaixo para não cobrir o personagem
                                 baixo=bool(c.get("animacao")) or estilo in ("cartoon", "pixel"),
                                 destaque=destaque, grande=post,
                                 fonte=roteiro.get("legenda_fonte", "Arial Black"),
                                 escala=TAMANHOS_LEGENDA.get(roteiro.get("legenda_tamanho", "media"), 1.0),
                                 cor=roteiro.get("legenda_cor", "#FFE500"),
                                 palavra=palavra, termo=termo, rotulos=rotulos, grupo=grupo, selo=selo,
                                 cabecalho=_cabecalho(roteiro, i))
        # a cena só é refeita se áudio, visual ou legenda mudarem
        assinatura = {"render": render.VERSAO, "transicao": not viva and not dossie, "card": [str(card[0]), card[0].stat().st_mtime] if card else None,
                      "narrador": [str(narrador[0]), narrador[0].stat().st_mtime] if narrador else None, "audio": audio.name, "audio_mtime": audio.stat().st_mtime, "visual": str(visual),
                      "visual_mtime": visual.stat().st_mtime, "pausa": pausa, "pixel": pixel,
                      "movimento": c.get("movimento"),
                      "legenda": hashlib.md5(ass.read_bytes()).hexdigest() if ass else None,
                      "hyperframes": hashlib.md5(json.dumps(hf_dados, ensure_ascii=False, default=str).encode()).hexdigest()
                      if hf else None}
        marca = saida_cena.with_suffix(".json")
        if saida_cena.exists() and marca.exists() and json.loads(marca.read_text(encoding="utf-8")) == assinatura:
            duracoes.append(render.duracao(saida_cena))
        elif hf:
            def camada_hf(i=i, c=c, visual=visual, audio=audio, pausa=pausa, card=card, narrador=narrador, viva=viva,
                          palavras=palavras, saida_cena=saida_cena, hf_etiqueta=hf_etiqueta, hf_titulo=hf_titulo,
                          destaque=destaque, termo=termo, selo=selo, rotulos=rotulos, dur_cena=dur_cena,
                          cabecalho=cabecalho, assinatura=assinatura, marca=marca) -> float:
                base = obra / "cenas" / f"base{i:02d}.mp4"
                dur_base = render.cena(visual, audio, None, base, largura, altura, i, pausa, card, narrador, pixel,
                                       c.get("movimento"), transicao=not viva and not dossie)
                try:
                    dur = camada.cena(
                        base, palavras if usar_legenda else [], dur_base, largura, altura, i, saida_cena,
                        cor=roteiro.get("legenda_cor", "#FFE500"), fonte=roteiro.get("legenda_fonte", "Arial Black"),
                        semente=slug, etiqueta=hf_etiqueta, titulo=hf_titulo, destaque=destaque, termo=termo, selo=selo,
                        rotulos=rotulos, maximo=1 if palavra and not grupo else 3,
                        baixo=bool(c.get("animacao")) or estilo in ("cartoon", "pixel"), pixel=pixel, entrada=False)
                except (RuntimeError, OSError, subprocess.SubprocessError) as erro:  # nunca trava o vídeo: volta ao antigo
                    print(f"  {str(erro)[:200]}\n  cena {i} sem a camada animada")
                    ass = None
                    if usar_legenda:
                        ass = obra / "cenas" / f"cena{i:02d}.ass"
                        narracao.legenda_ass(palavras, largura, altura, dur_cena, ass, destaque=destaque, grande=post,
                                             fonte=roteiro.get("legenda_fonte", "Arial Black"),
                                             cor=roteiro.get("legenda_cor", "#FFE500"), palavra=palavra, termo=termo,
                                             rotulos=rotulos, grupo=grupo, selo=selo, cabecalho=cabecalho)
                    dur = render.cena(visual, audio, ass, saida_cena, largura, altura, i, pausa, card,
                                      narrador, pixel, c.get("movimento"), transicao=not viva and not dossie)
                    assinatura["hyperframes"] = "falhou"
                marca.write_text(json.dumps(assinatura), encoding="utf-8")
                return dur

            pendentes[i] = camadas.submit(camada_hf)
            duracoes.append(dur_cena)  # estimativa; a duração real entra quando a camada terminar
        else:
            duracoes.append(render.cena(visual, audio, ass, saida_cena, largura, altura, i, pausa, card,
                                        narrador, pixel, c.get("movimento"), transicao=not viva and not dossie))
            marca.write_text(json.dumps(assinatura), encoding="utf-8")
        arquivos_cena.append(saida_cena)

    if pendentes:
        print(f"terminando a camada animada de {len(pendentes)} cena(s)")
    estimadas = list(duracoes)
    try:
        for k, futuro in pendentes.items():
            duracoes[k - 1] = futuro.result()
    finally:
        camadas.shutdown(wait=True, cancel_futures=True)
    if any(abs(a - b) > 0.001 for a, b in zip(estimadas, duracoes)):
        inicio_est, inicio_real, corrigidos = 0.0, 0.0, []
        for k, (a, b) in enumerate(zip(estimadas, duracoes)):
            fim = marcas_efeitos[k + 1] if k + 1 < len(marcas_efeitos) else len(efeitos)
            corrigidos += [(tempo + (inicio_real - inicio_est), nome) for tempo, nome in efeitos[marcas_efeitos[k]:fim]]
            inicio_est, inicio_real = inicio_est + a, inicio_real + b
        efeitos = corrigidos

    config.SAIDA.mkdir(parents=True, exist_ok=True)
    video = config.SAIDA / f"{slug}-{formato}.mp4"
    print("juntando cenas e mixando áudio")
    faixa = _musica(roteiro, caminho.parent)
    from .sincronia import trilha_efeitos
    sfx = trilha_efeitos(efeitos, sum(duracoes), obra / "cenas" / "efeitos.wav", semente=slug) \
        if roteiro.get("efeitos", True) else None
    render.juntar(arquivos_cena, faixa, video, float(roteiro.get("volume_musica", 0.12)),
                  # no palco, o nome do canal já vai na barra de peças, no lugar do selo
                  # no dossiê, o topo já tem a etiqueta e o título (o selo cairia por cima deles)
                  selo=None if roteiro.get("palco") or dossie else roteiro.get("selo"), efeitos=sfx,
                  # a pulga narradora já faz o papel do mascote do canto; a pulga é só do Pulga do Saber,
                  # os outros canais levam a própria foto (emblema do tema) no canto
                  mascote=(roteiro.get("mascote", not roteiro.get("narrador")) and
                           (True if perfil.id == PULGA else (garantir_foto(perfil) or False))),
                  post={"manchete": roteiro.get("manchete") or roteiro.get("titulo", slug),
                        "nome": roteiro.get("canal_nome", perfil.dados.get("nome")),
                        "arroba": roteiro.get("selo", perfil.dados.get("arroba")),
                        "avatar": garantir_foto(perfil), "pixel": pixel,
                        "cor": None if perfil.id == PULGA else cores_canal(perfil.dados)[0]} if post else None,
                  # a barra amarela é da pulga; os outros canais usam a cor de destaque da própria legenda
                  cor_barra="#FFD400" if perfil.id == PULGA else roteiro.get("legenda_cor", "#FFD400"),
                  dissolver=0.3 if dossie else 0.0)
    if _em_loop(roteiro, perfil):
        render.emendar_loop(video)
    from .musica import _liberadas, salvar_credito
    licenca = _liberadas().get(faixa.relative_to(config.MUSICA).as_posix(), {})         if isinstance(faixa, Path) and faixa.is_relative_to(config.MUSICA) else {}
    salvar_credito(video, faixa or "sem música", licenca)

    if sum(duracoes) > LIMITE_VERTICAL_S and formato == "vertical":
        print(f"  aviso: vertical com {sum(duracoes):.0f}s passa de {LIMITE_VERTICAL_S}s; encurte para Shorts/Reels")

    if formato == "longo":
        thumb = roteiro.get("thumbnail") or {}
        imagem = None
        if thumb.get("arquivo"):
            imagem = (caminho.parent / thumb["arquivo"]).resolve()
        else:
            imagem = next((v for v in visuais_usados if v.suffix.lower() in visuais.EXT_IMAGEM), None)
        texto = thumb.get("texto") or roteiro.get("titulo", slug)
        visuais.thumbnail(imagem, texto, config.SAIDA / f"{slug}-thumb.jpg")

    roteiro["creditos_imagens"] = sorted(visuais.CREDITOS)
    _metadados(roteiro, duracoes, config.SAIDA / f"{slug}-{formato}-metadados.md")
    print(f"pronto: {video} ({sum(duracoes):.0f}s)")
    return video
