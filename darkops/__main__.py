# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""CLI: python -m darkops <comando>  (ou .\\dark.ps1 <comando>)."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import config


def cmd_demanda(a):
    from .pesquisa import demanda, pasta_do_dia
    idioma = config.nicho(a.nicho)["idioma"] if a.nicho else a.idioma
    termos = a.termo or config.nicho(a.nicho)["buscas"]
    linhas = []
    for termo in termos:
        print(f"== {termo}")
        resultado = demanda(termo, idioma, expandir=not a.rapido)
        for sugestao, n in resultado[: a.top]:
            print(f"  {n:>3}  {sugestao}")
        linhas += [f"| {termo} | {s} | {n} |" for s, n in resultado[: a.top]]
    pasta = pasta_do_dia(a.nicho or "avulso")
    arquivo = pasta / "demanda.md"
    arquivo.write_text("| termo | sugestão do YouTube | recorrência |\n|---|---|---|\n" + "\n".join(linhas) + "\n",
                       encoding="utf-8")
    print(f"\nsalvo em {arquivo}")


def cmd_outliers(a):
    from .pesquisa import outliers
    if a.nicho:
        n = config.nicho(a.nicho)
        buscas, idioma, nome = a.busca or n["buscas"], n["idioma"], a.nicho
    elif a.busca:
        buscas, idioma, nome = a.busca, a.idioma, a.nome or "avulso"
    else:
        sys.exit("informe --nicho ou --busca")
    pasta = outliers(nome, buscas, idioma, por_busca=a.por_busca, min_views=a.min_views,
                     top=a.top, detalhar=a.detalhar)
    print((pasta / "outliers.md").read_text(encoding="utf-8"))
    print(f"salvo em {pasta}")


def cmd_transcrever(a):
    from .pesquisa import transcrever
    alvo = Path(a.alvo)
    if alvo.suffix == ".json" and alvo.exists():
        videos = json.loads(alvo.read_text(encoding="utf-8"))[: a.top]
        urls, destino = [v["url"] for v in videos], alvo.parent / "transcricoes"
    else:
        urls, destino = [a.alvo], config.PESQUISA / "avulso" / "transcricoes"
    for url in urls:
        arquivo = transcrever(url, destino, a.idioma)
        if arquivo:
            print(f"  ok: {arquivo}")


def cmd_produzir(a):
    from .producao import produzir
    legenda = False if a.sem_legenda else None
    for roteiro in a.roteiro:
        produzir(Path(roteiro), legenda=legenda)


def cmd_vozes(a):
    from .narracao import listar_vozes
    for v in listar_vozes(a.prefixo):
        print(v)


def cmd_comparar_vozes(a):
    from .comparar_vozes import TEXTO, comparar
    for r in comparar(a.texto or TEXTO):
        print(f"{r['motor']:<11} " + (f"{r['arquivo']} ({r['segundos_para_gerar']} s)" if "arquivo" in r
                                      else f"pulado: {r['pulado']}"))


def cmd_vozes_amostras(a):
    from . import vozes
    if getattr(a, "minha_voz", False):
        print(f"sua voz {a.mercado or 'pt-BR'}: {vozes.gerar_minha_amostra(a.mercado or 'pt-BR')['situacao']}")
        return
    if a.motor:
        r = vozes.gerar_paga(a.motor, a.mercado or "pt-BR")
        print(f"{a.motor} {a.mercado}: {r['situacao']}, {r['vozes']} amostras")
        for f in r["falhas"]:
            print(f"  {f}")
        return
    r = vozes.gerar_gratis([a.mercado] if a.mercado else None, a.refazer)
    print(f"{r['geradas']} amostras novas em {vozes.GRATIS.relative_to(vozes.config.RAIZ)}")
    for f in r["falhas"]:
        print(f"  falhou: {f}")


def cmd_autorizar_youtube(a):
    from .publicar import autorizar_youtube, canal
    arquivo = autorizar_youtube(analytics=getattr(a, "analytics", False), comentarios=getattr(a, "comentarios", False))
    print(f"token salvo em {arquivo}")
    from .perfis import carregar
    c = canal()
    print(f"canal autorizado: {c['nome']} ({c['id']})")
    if c["nome"].strip().lower() != str(carregar().dados.get("nome", "")).strip().lower():
        print(f"aviso: o canal se chama \"{c['nome']}\" e o perfil, \"{carregar().dados.get('nome')}\". Se não for o canal "
              "certo, conecte de novo e escolha o canal deste perfil.")


def _resultado(dados: dict) -> None:
    """Última linha da saída, lida pelo agendador (e pelo workflow do n8n da nuvem)."""
    print("RESULTADO " + json.dumps(dados, ensure_ascii=False), flush=True)


def _roteiro_e_video(arquivo: str, formato_exigido: str | None = None):
    from .producao import carregar
    caminho = Path(arquivo).resolve()
    roteiro = carregar(caminho)
    formato = roteiro.get("formato", "longo")
    if formato_exigido and formato != formato_exigido:
        sys.exit(f"precisa de roteiro {formato_exigido}, este é {formato}")
    slug = roteiro.get("slug") or caminho.stem
    video = config.SAIDA / f"{slug}-{formato}.mp4"
    if not video.exists():
        sys.exit(f"vídeo não encontrado: {video} (rode produzir antes)")
    return caminho, roteiro, slug, video


def _vai_para(roteiro: dict, plataforma: str) -> bool:
    """O vídeo escolheu as plataformas no Novo vídeo? Sem a lista (roteiros antigos), vale o perfil."""
    return plataforma in roteiro["plataformas"] if "plataformas" in roteiro else True


def cmd_publicar_youtube(a):
    from .fila import ja_publicado, marcar
    from .publicar import enviar_youtube, metadados_youtube
    _, roteiro, slug, video = _roteiro_e_video(a.roteiro)
    from .perfis import carregar
    if not carregar().dados.get("youtube", True) or not _vai_para(roteiro, "youtube"):
        print("youtube desligado neste perfil ou fora das plataformas deste vídeo: pulando")
        _resultado({"slug": slug, "youtube": None, "pulado": True})
        return
    video_id = ja_publicado(slug, "youtube")
    if video_id:
        print(f"já publicado antes: https://youtu.be/{video_id}")
    else:
        from .descricao import para_publicar
        meta = metadados_youtube(roteiro, video, para_publicar(carregar(), Path(a.roteiro).resolve()))
        if not a.privacidade:
            from .perfis import carregar
            a.privacidade = carregar().dados.get("privacidade_youtube", "private")
        from . import nuvem
        if nuvem.simulando():
            print(f"[simulação] publicaria no YouTube: '{meta['titulo']}' ({a.privacidade})")
            _resultado({"slug": slug, "youtube": None, "simulado": True})
            return
        # na nuvem, segunda trava: o PC pode ter postado sem conseguir avisar a fila
        video_id = nuvem.ja_no_youtube(meta["titulo"]) if nuvem.na_nuvem() else None
        if video_id:
            print(f"já está no canal (postado pelo PC): https://youtu.be/{video_id}")
        else:
            print(f"publicando '{meta['titulo']}' ({a.privacidade})")
            from .mercados import de as mercado_de
            # o roteiro escrito para um mercado vale mais que o perfil (o canal pode ter trocado de região depois)
            idioma = mercado_de({**carregar().dados, **{k: roteiro[k] for k in ("mercado",) if k in roteiro}})["youtube"]
            from .visuais import ESTILOS_SINTETICOS
            # imagem realista de IA (estilo do roteiro ou do canal) marca "conteúdo alterado ou sintético" sozinha
            estilo = roteiro.get("estilo") or carregar().dados.get("estilo")
            sintetico = bool(roteiro.get("sintetico")) or estilo in ESTILOS_SINTETICOS
            video_id = enviar_youtube(video, meta["titulo"], meta["descricao"], meta["tags"],
                                      a.privacidade, sintetico, idioma)
        marcar(slug, "youtube", video_id)
        print(f"pronto: https://youtu.be/{video_id}")
    _resultado({"slug": slug, "youtube": video_id, "url": f"https://youtu.be/{video_id}"})


def cmd_conta_instagram(_):
    from .instagram import conta
    c = conta()
    print(f"token válido: @{c['username']} ({c['user_id']})")


def cmd_publicar_instagram(a):
    from .fila import ja_publicado, marcar
    from .instagram import legenda_instagram, publicar_reel
    from .perfis import carregar
    from .producao import carregar as carregar_roteiro
    previo = carregar_roteiro(Path(a.roteiro).resolve())
    # vídeo longo ou sem o Instagram na lista: pula sem erro (antes de exigir o vertical)
    if not carregar().dados.get("instagram", True) or not _vai_para(previo, "instagram")             or previo.get("formato", "longo") != "vertical":
        print("instagram desligado, fora das plataformas deste vídeo ou vídeo longo: pulando")
        _resultado({"slug": previo.get("slug") or Path(a.roteiro).stem, "instagram": None, "pulado": True})
        return
    _, roteiro, slug, video = _roteiro_e_video(a.roteiro, "vertical")
    midia_id = ja_publicado(slug, "instagram")
    if midia_id:
        print(f"já publicado antes: mídia {midia_id}")
    else:
        from . import nuvem
        from .descricao import para_publicar
        legenda = legenda_instagram(roteiro, video, para_publicar(carregar(), Path(a.roteiro).resolve()))
        if nuvem.simulando():
            print(f"[simulação] publicaria o Reel {video.name}: {legenda.splitlines()[0] if legenda else ''}")
            _resultado({"slug": slug, "instagram": None, "simulado": True})
            return
        midia_id = nuvem.ja_no_instagram(legenda) if nuvem.na_nuvem() else None
        if midia_id:
            print(f"já está no perfil (postado pelo PC): mídia {midia_id}")
        else:
            print(f"publicando Reel de {video.name}")
            try:
                midia_id = publicar_reel(video, legenda, teste=carregar().dados.get("instagram_teste", ""))
            except (SystemExit, OSError, ValueError) as erro:
                # o Instagram não segura a fila: o vídeo segue no YouTube e o próximo horário recebe o próximo vídeo
                from .fila import registrar_falha
                from .seguranca import ocultar
                registrar_falha("Publicar no Instagram", ocultar(str(erro)))
                marcar(slug, "instagram", "erro")
                from . import whatsapp
                whatsapp.falhou(carregar(), "Publicar no Instagram", str(erro))
                print(f"o Instagram falhou ({ocultar(str(erro))}); registrado em falhas.log, a fila continua")
                _resultado({"slug": slug, "instagram": None, "erro": True})
                return
        marcar(slug, "instagram", midia_id)
        print(f"pronto: mídia {midia_id}")
    _resultado({"slug": slug, "instagram": midia_id})


def cmd_fila_proximo(_):
    from . import nuvem
    from .fila import proximo, restantes
    from .perfis import atual, carregar
    perfil = carregar()
    if nuvem.postando_agora(perfil):  # nem sincroniza: mexeria na fila da rodada que ainda está publicando
        print("outra rodada já está postando neste horário: nada a fazer agora")
        _resultado({"perfil": atual(), "vazia": True, "restantes": restantes(), "atendido_por": "postando"})
        return
    if nuvem.configurada() and not nuvem.na_nuvem():
        try:
            nuvem.sincronizar(perfil, enviar_videos=False)  # pega o que a nuvem postou enquanto o PC estava desligado
        except (SystemExit, OSError) as erro:
            print(f"aviso: sem contato com a nuvem agora ({erro}); seguindo só com o PC")
    quem = nuvem.slot_atendido(perfil)
    if quem:
        print(f"este horário já foi atendido ({quem}): nada a postar")
        _resultado({"perfil": atual(), "vazia": True, "restantes": restantes(), "atendido_por": quem})
        return
    caminho = proximo()
    if not caminho:
        _resultado({"perfil": atual(), "vazia": True, "restantes": 0})
        return
    from .fila import seguro_para_comando
    if not seguro_para_comando(caminho):
        sys.exit(f"nome de arquivo recusado na fila (use só letras, números, ponto e hífen): {caminho.name!r}")
    slug = json.loads(caminho.read_text(encoding="utf-8")).get("slug") or caminho.stem
    if not nuvem.reservar_slot(perfil, slug):
        print("outra rodada já está postando neste horário: nada a fazer agora")
        _resultado({"perfil": atual(), "vazia": True, "restantes": restantes(), "atendido_por": "postando"})
        return
    _resultado({"perfil": atual(), "vazia": False, "roteiro": str(caminho), "restantes": restantes()})


def cmd_perfis_ativos(a):
    """Perfis com postagem ligada. Com --na-hora (a agenda da nuvem; no PC, o agendador faz a mesma conta), só os
    que acabaram de chegar a um horário de postagem no fuso do seu mercado (12:00 em Nova York, 12:00 em Lisboa...)."""
    from .nuvem import slot_pendente
    from .perfis import listar
    na_hora = a.na_hora or os.environ.get("DARKOPS_NA_HORA") == "1"
    # a janela toda (nuvem.JANELA_SLOT_H), no PC e na nuvem: o PC ligado depois do horário posta o que perdeu e a
    # agenda atrasada do Actions ainda acha o horário; o que já tem post no slots.json fica de fora
    _resultado({"perfis": [p.id for p in listar() if p.dados.get("ativo") and (not na_hora or slot_pendente(p))]})


def cmd_cortes(a):
    from . import cortes
    from .perfis import carregar
    perfil = carregar()
    if a.fonte:
        f = cortes.registrar_fonte(perfil, url=a.fonte, como=a.como or "registrado pela linha de comando")
        print(f"autorização registrada: {f['nome']} ({', '.join(f['chaves'])})")
        return
    if a.vigiar:
        feitos = cortes.vigiar(perfil)
        print(f"{len(feitos)} corte(s) novo(s) na fila")
        return
    if not a.live:
        sys.exit("mande o link de uma live gravada, --vigiar ou --fonte <link do canal>")
    quantidade = a.quantidade or int(perfil.dados.get("cortes_por_live") or 3)
    feitos = cortes.cortar(perfil, a.live, max(1, min(quantidade, 10)), autorizar=a.autorizado, como=a.como)
    for f in feitos:
        print(f"na fila: {f.name}")
    _resultado({"cortes": [f.name for f in feitos]})


def cmd_mercados(_):
    from .mercados import MERCADOS
    for cod, m in MERCADOS.items():
        print(f"{cod:<7} {m['nome']:<36} voz {m['vozes'][0]:<34} horário de {m['cidade']}")


def cmd_revisar_visual(a):
    from pathlib import Path
    from . import config, revisao_visual
    from .perfis import carregar
    roteiro = Path(a.roteiro)
    dados = json.loads(roteiro.read_text(encoding="utf-8"))
    video = config.SAIDA / f"{dados.get('slug') or roteiro.stem}-{dados.get('formato', 'vertical')}.mp4"
    if not video.exists():
        raise SystemExit(f"gere a prévia antes: {video.name} não existe")
    r = revisao_visual.revisar(carregar(a.perfil), roteiro, video)
    print(f"nota {r['nota']}")
    for x in r["achados"]:
        print(f"  {x['nivel']}: {x['texto']}")


def cmd_carrossel(a):
    from pathlib import Path
    from . import carrossel
    from .perfis import carregar
    r = carrossel.gerar(carregar(a.perfil), Path(a.roteiro), refazer=True)
    print(f"{len(r['slides'])} slides em {carrossel.pasta(r['slug'])} (esperando aprovação no Estúdio)")
    for n, s in enumerate(r["slides"], 1):
        print(f"  {n}. {s['titulo']}")


def cmd_tendencias(args):
    from .perfis import carregar
    from .tendencias import em_alta
    for a in em_alta(carregar(args.perfil).dados if args.perfil else {"mercado": args.mercado}, args.quantidade):
        print(f"{a['assunto']} ({a['buscas']} buscas)")
        for m in a["materias"][:3]:
            print(f"   · {m['titulo'][:110]} ({m['veiculo']})")


def cmd_perfis(_):
    from .perfis import listar
    for p in listar():
        d = p.dados
        print(f"{p.id:<24} {d['nome']:<24} {d['arroba']:<20} {'ativo' if d.get('ativo') else 'pausado'}")


def cmd_diagnostico(a):
    from .autoria import versao_cli
    from .instalacao import diagnostico
    if a.json:  # para agentes de IA e scripts: só o JSON, sem texto em volta
        print(json.dumps([{"item": i, "pronto": ok, "como": fazer} for i, ok, fazer in diagnostico()], ensure_ascii=False))
        return
    print(versao_cli() + "\n")
    faltando = 0
    for item, pronto, fazer in diagnostico():
        print(f"{'OK ' if pronto else 'FALTA'}  {item}" + ("" if pronto else f"\n        -> {fazer}"))
        faltando += not pronto
    print(f"\n{'Tudo pronto.' if not faltando else f'{faltando} item(ns) para configurar.'}")


def cmd_progresso(a):
    from .autoria import versao_cli
    from .plataformas import base, calcular, pendencias
    if a.json:
        def etapa(e):
            return {"nome": e.nome, "feita": e.feita, "como": e.como, "link": e.link}
        print(json.dumps({"base": [etapa(e) for e in base()],
                          "plataformas": [{"id": r.id, "nome": r.nome, "situacao": r.situacao,
                                           "etapas": [etapa(e) for e in r.etapas]} for r in calcular()],
                          "pendencias_do_modo_guiado": [etapa(e) for e in pendencias()]}, ensure_ascii=False))
        return
    print(versao_cli() + "\n")

    def barra(feitas: int, total: int) -> str:
        cheio = round(10 * feitas / total) if total else 0
        return f"[{'#' * cheio}{'.' * (10 - cheio)}] {feitas}/{total}"

    def etapas(lista) -> None:
        for e in lista:
            print(f"    {'OK ' if e.feita else 'FALTA'}  {e.nome}" + ("" if e.feita or not e.como else f"\n           -> {e.como}"))

    comum = base()
    print(f"Base (todas as plataformas)  {barra(sum(e.feita for e in comum), len(comum))}")
    etapas(comum)
    for r in calcular():
        resumo = barra(r.feitas, len(r.etapas)) if r.automatica else "só postagem manual"
        print(f"\n{r.nome}  {resumo}  ({r.situacao})")
        etapas(r.etapas)


def cmd_referencia(a):
    from . import referencia
    from .perfis import carregar
    from .seguranca import link_publico, ocultar
    analises = []
    for url in a.url:
        print(f"analisando: {url}")
        if not link_publico(url):
            print("  recusado: use o link público do vídeo (http ou https de um site da internet)")
            continue
        try:
            r = referencia.analisar(url)
        except Exception as erro:  # um link quebrado não derruba os outros
            print(f"  falhou: {ocultar(str(erro))}")
            continue
        print(f"  {r['titulo']} ({r['canal']}): {r['duracao_s']:.0f}s, {r['formato']}, "
              f"{r['cortes_por_min']} cortes/min, {r['segundos_por_corte']} s por corte, "
              f"{r['palavras_por_min'] or '?'} palavras/min")
        analises.append(r)
    if not analises:
        sys.exit("nenhuma referência pôde ser analisada")
    destino = referencia.salvar(carregar(), analises)
    print(f"proposta: {referencia.proposta(analises)}\nsalvo em {destino}")


def cmd_leva(a):
    from . import leva
    from .perfis import carregar
    perfil = carregar()
    quantidade = leva.par(a.quantidade or perfil.dados.get("leva_quantidade", 4))
    grupo = None
    if a.serie or a.serie_id:  # série em partes: a quantidade é o número de partes (2 ou 4)
        from . import serie
        grupo = {"id": a.serie_id or serie.novo_id(), "total": serie.total_valido(a.serie or 2)}
        quantidade = grupo["total"]
    if a.se_faltar and not leva.precisa_reabastecer(perfil):
        print(f"fila com {len(list(perfil.fila.glob('*.json')))} vídeo(s); reabastecimento não necessário")
        return
    est = leva.estimar(perfil.dados, quantidade)
    print(f"leva de {quantidade} vídeo(s): {est['texto']}. {est['aviso']}")
    if a.fundo:
        faltam = leva.em_segundo_plano(perfil, quantidade, a.tema or "", grupo)
        print(f"produção pausada até terminar a configuração do canal (falta: {'; '.join(faltam)})" if faltam
              else "leva iniciada em segundo plano (log em controle/leva-ultima.log)")
        return
    leva.criar(perfil, quantidade, a.tema or "", a.formato or "", *((grupo["total"], grupo["id"]) if grupo else ()))


def cmd_descricao(a):
    from .descricao import checar, gerar
    from .perfis import carregar
    d = gerar(carregar(), Path(a.roteiro).resolve(), refazer=a.refazer)
    print(f"descrição ({d['descricao_modo']}, {d.get('gerado_por', 'manual')}):\n{d['descricao']}\n")
    print(f"tags ({d['tags_modo']}): {', '.join(d['tags'])}\nhashtags: {' '.join(d['hashtags'])}")
    for aviso in checar(d["descricao"], d["tags"], d["hashtags"]):
        print(f"  aviso: {aviso}")


def cmd_narracao_gravada(a):
    from .entrada import gravar_narracao, remover_narracao
    from .perfis import carregar
    roteiro = Path(a.roteiro).resolve()
    if a.remover:
        print(f"{remover_narracao(roteiro)} cenas voltaram para a voz do canal")
        return
    if not a.audio:
        raise SystemExit("informe a gravação (ou --remover)")
    r = gravar_narracao(roteiro, Path(a.audio).resolve(), carregar().dados.get("idioma", "pt"))
    print(f"narração gravada em {r['cenas']} cenas ({r['duracao_s']:.0f} s); {r['cobertura']:.0%} das palavras do roteiro "
          "foram achadas na gravação")
    for s in r["sobras"][:8]:
        print(f"  tirei um trecho que não está no roteiro, em {s['inicio']:.1f} s: {s['texto']}")
    if r["reaprovar"]:
        print("  o vídeo estava aprovado: gere a prévia e aprove de novo")


def cmd_abrir(_):
    from .app import abrir
    abrir()


def cmd_atalhos(a):
    from .app import atalhos
    for linha in atalhos(a.area_de_trabalho and not a.remover, a.menu_iniciar and not a.remover,
                         a.barra_de_tarefas and not a.remover):
        print(linha)


def cmd_desktop(a):
    from . import desktop
    if a.preparar:
        for linha in desktop.preparar():
            print(linha)
    if a.icones:
        print(f"ícones em {desktop.icones()}")
    if a.chave:
        print(desktop.gerar_chave())
    if a.enviar_chave:
        print(desktop.enviar_chave())
    if a.compilar:
        for arquivo in desktop.compilar(a.pacote or None):
            print(arquivo)
    if a.latest:
        pasta, versao = Path(a.latest[0]), a.latest[1]
        dados = desktop.latest_json(pasta, versao, a.notas or "")
        destino = pasta / "latest.json"
        destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        print(destino)
    if not any((a.preparar, a.icones, a.chave, a.enviar_chave, a.compilar, a.latest)):
        print(f"versão do app: {desktop.sincronizar_versao()}")
        print("chave do updater: " + ("em credenciais/" if desktop.CHAVE.exists() else "falta (--chave)"))
        for arquivo in desktop.instaladores():
            print(arquivo)


def cmd_atualizar(a):
    from .app import atualizar, verificar
    if a.verificar:
        r = verificar()
        if not r.get("ok"):
            sys.exit(r["motivo"])
        print("versão nova disponível:" if r["ha_novidade"] else "o Projeto Canais está atualizado")
        for m in r.get("novos", []):
            print(f"  - {m}")
        return
    r = atualizar()
    if r.get("atualizado"):
        n = r["novidade"]
        print(f"atualizado: v{n['de']} -> v{n['para']}")
        for m in n["mudancas"]:
            print(f"  - {m}")
        from . import whatsapp
        whatsapp.avisar_versao()
        print("se o Estúdio estiver aberto, ele reinicia sozinho")
    elif r.get("motivo"):
        sys.exit(r["motivo"])
    else:
        print("o Projeto Canais já está na versão mais nova")


def cmd_atualizar_dependencias(a):
    """Tudo o que é de terceiros, com a versão nova e o aviso de segurança. --aplicar atualiza (todos ou --itens)."""
    from . import integridade, terceiros
    _, falhas = integridade.falhas_python()
    itens = terceiros.verificar(falhas)
    if a.aplicar:
        feitos = {i["id"]: i for i in terceiros.aplicar(itens, a.itens or None)}
        itens = [feitos.get(i["id"], i) for i in itens]
    if a.json:
        print(json.dumps(itens, ensure_ascii=False, indent=2))
        return
    for i in itens:
        extra = i.get("resultado") or i.get("obs") or ""
        nova = f" -> {i['nova']}" if i.get("nova") else ""
        alerta = " [SEGURANÇA]" if i["seguranca"] else ""
        print(f"{i['tipo']:14} {i['nome']:24} {i['atual']}{nova}{alerta}  {extra}")
    if not a.aplicar and any(i["aplicavel"] for i in itens):
        print("\npara atualizar: python -m darkops atualizar-dependencias --aplicar [--itens py:yt-dlp node ...]")


def cmd_integridade(a):
    """Confere arquivos, segredos, programas, pacotes e falhas conhecidas. Sai com erro se houver problema."""
    from . import rotinas
    r = rotinas.rodar("integridade")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        for i in r.get("itens", []):
            print(f"{i['situacao'].upper():9} {i['titulo']}: {i['texto']}")
        print(f"\n{r['texto']}")
    sys.exit(1 if r.get("situacao") == "problema" else 0)


def cmd_rotinas(a):
    """Rotinas automáticas: integridade e atualizações (todo dia), ferramentas novas (toda semana) e vitrine."""
    from . import rotinas
    if a.rodar:
        feitas = [(a.rodar, rotinas.rodar(a.rodar))]
    elif a.vencidas:
        feitas = rotinas.rodar_vencidas()
    else:
        feitas = []
    for nome, r in feitas:
        print(f"{rotinas.ROTINAS[nome]['titulo']}: {r.get('situacao', '?')} · {r.get('texto', '')}")
    if not feitas:
        resumo = rotinas.resumo()["estados"]
        for nome, info in rotinas.ROTINAS.items():
            if not rotinas.aplicavel(nome):
                continue
            e = resumo[nome]
            print(f"{info['titulo']:28} a cada {info['a_cada_h']} h · última: {e.get('quando', 'nunca')} · "
                  f"{e.get('situacao', '-')} · {e.get('texto', '')}")
        if a.vencidas:
            print("nada vencido (ou rotinas desligadas, ou perto de um horário de postagem)")


def _imprimir_rotina(nome: str) -> None:
    from . import rotinas
    r = rotinas.rodar(nome)
    print(f"{rotinas.ROTINAS[nome]['titulo']}: {r.get('situacao', '?')} · {r.get('texto', '')}")
    if r.get("situacao") == "problema":
        sys.exit(1)


def cmd_estrela(_):
    """Easter egg: a estrela da logo em texto, os créditos e uma dica do dia (comando escondido da ajuda)."""
    import datetime
    from . import autoria
    dicas = ["/serie transforma um assunto grande em 2 ou 4 vídeos ligados.",
             "Saúde do app confere a segurança todo dia, sozinha.",
             "Qualquer IA com MCP comanda o app: python -m darkops mcp-configurar.",
             "Os tokens dos seus canais ficam cifrados no disco.",
             "No Estúdio, tente as setas ↑↑↓↓←→←→ e depois B A.",
             "Fato sem fonte não entra no roteiro: mistério não autoriza inventar."]
    print("\n".join([
        "            *",
        "           / \\",
        "      *---*   *---*",
        "           \\ /",
        "            *",
        "",
        f"  {autoria.ROTULO} · feito por {autoria.AUTOR}",
        f"  {autoria.REPOSITORIO}",
        f"  Dica do dia: {dicas[datetime.date.today().toordinal() % len(dicas)]}",
    ]))


def cmd_marcar_arquivos(_):
    """Marca d'água invisível: cabeçalho de autoria (SPDX) nos arquivos de código e documentação que ainda não têm."""
    from .autoria import marcar_arquivos
    feitos = marcar_arquivos()
    print("\n".join(f"marcado: {x}" for x in feitos) if feitos else "todos os arquivos já têm o cabeçalho")


def cmd_mcp(_):
    """Servidor MCP pela entrada e saída padrão (os agentes de IA chamam isto; não é para rodar à mão)."""
    from .mcp_servidor import servir
    servir()


def cmd_mcp_configurar(a):
    """Grava a configuração do servidor MCP para Claude Code, Cursor, VS Code/Copilot, Gemini CLI e Codex (e, com
    --usuario, também no ~/.codex e no Muse Code). --mostrar só imprime o bloco para colar em outro cliente."""
    from .mcp_servidor import configurar, trecho
    if a.mostrar:
        print(trecho())
        return
    for arquivo in configurar(usuario=a.usuario):
        print(f"configurado: {arquivo}")
    print("abra o agente nesta pasta e aprove o servidor 'projeto-canais' quando ele perguntar")


def cmd_cofre_proteger(_):
    """Cifra os segredos que ainda estão em claro (tokens, JSON do Google, chaves do .env)."""
    from . import cofre
    feitos = cofre.proteger()
    for x in feitos:
        print(f"cifrado: {x}")
    if not feitos:
        print("nada em claro: tudo já está cifrado")


def cmd_ferramentas_buscar(_):
    from . import rotinas
    r = rotinas.rodar("ferramentas")
    print(r["texto"])
    from .ferramentas import ler
    for s in [s for s in ler() if s["estado"] == "nova"][:10]:
        print(f"- {s['nome']} ({s['licenca']}, {s['custo']}): {s['o_que_melhora']}  {s['link']}")


def cmd_roteiro_auditar(a):
    """Confere gancho, estrutura (problema, solução, prova) e CTA do roteiro. A leva roda até sair sem erro."""
    from .auditoria import relatorio
    passou = True
    for nome in a.roteiros:
        ok, texto = relatorio(Path(nome))
        print(texto)
        passou = passou and ok
    sys.exit(0 if passou else 1)


def cmd_palco_testar(a):
    """Desenha alguns quadros de cada cena do palco, sem gravar vídeo: acusa erro no módulo antes da produção.
    É o único comando Python que a leva automática pode rodar (em vez de qualquer código)."""
    import numpy as np
    from .palco import Contexto, _carregar, _historia
    roteiro = json.loads(Path(a.roteiro).read_text(encoding="utf-8"))
    modulo = (config.RAIZ / roteiro["palco"]).resolve()
    if not modulo.is_relative_to((config.RAIZ / "cenas").resolve()):
        sys.exit("o palco precisa estar em cenas/")
    if modulo.suffix == ".js":  # palco 3D: desenha no Chromium e confere peças e âncoras
        from .palco_web import testar
        problemas = testar(modulo, roteiro["cenas"])
        print("\n".join(problemas) or f"{len(roteiro['cenas'])} cenas ok")
        sys.exit(1 if problemas else 0)
    mod = _carregar(modulo)
    mundo = tuple(getattr(mod, "MUNDO", (216, 384)))
    erros = 0
    for i, _ in enumerate(roteiro["cenas"], 1):
        antes, entradas, acoes = _historia(roteiro["cenas"], i, [], 4.0)
        try:
            for t in (0.0, 1.5, 3.5):
                mod.desenhar(Contexto(np.zeros((mundo[1], mundo[0], 3), np.float32), t, t, i, entradas, acoes, antes))
            print(f"cena {i}: ok")
        except Exception as erro:
            erros += 1
            print(f"cena {i}: ERRO {type(erro).__name__}: {erro}")
    sys.exit(1 if erros else 0)


def cmd_prancha_testar(a):
    from .prancha import testar
    sys.exit(testar(Path(a.roteiro)))


def cmd_prancha_escrever(a):
    from .perfis import carregar as carregar_perfil
    from .prancha import escrever
    perfil = carregar_perfil()
    ok = [escrever(perfil, Path(r), refazer=a.refazer) for r in a.roteiros]
    sys.exit(0 if all(ok) else 1)


def cmd_bonecos_testar(a):
    from .bonecos import testar
    sys.exit(testar(Path(a.roteiro), Path(a.coreografia) if a.coreografia else None))


def cmd_bonecos_escrever(a):
    from .bonecos import escrever
    from .perfis import carregar as carregar_perfil
    perfil = carregar_perfil(a.perfil)
    ok = [escrever(perfil, Path(r), refazer=a.refazer) for r in a.roteiros]
    sys.exit(0 if all(ok) else 1)


def cmd_elenco(a):
    """Elenco fixo do canal de bonecos: mostra, cria (pede ao Claude) ou refaz. Aprovar é na aba Elenco do Estúdio."""
    from . import bonecos
    from .perfis import carregar as carregar_perfil
    perfil = carregar_perfil(a.perfil)
    if a.criar or a.refazer:
        if bonecos.elenco_ler(perfil) and not a.refazer:
            print("o canal já tem elenco (use --refazer para trocar)")
        else:
            bonecos.elenco_criar(perfil, refazer=a.refazer)
    elenco = bonecos.elenco_ler(perfil)
    if not elenco:
        print("o canal ainda não tem elenco (rode: elenco --criar)")
        sys.exit(1)
    if a.criar or a.refazer or a.retratos:
        print(f"retratos: {len(bonecos.retratos(perfil, refazer=a.retratos))} em {bonecos.retratos_pasta(perfil)}")
    print(f"elenco de {perfil.dados.get('nome', perfil.id)}: {'aprovado' if elenco.get('aprovado') else 'esperando aprovação'}")
    for pessoa in elenco.get("personagens") or []:
        print(f"  {pessoa['id']}: {pessoa.get('nome', '')} ({pessoa.get('papel', '')}), voz {pessoa.get('voz', '')}")
    for problema in bonecos.elenco_validar(elenco, perfil.dados.get("mercado") or "pt-BR"):
        print(f"  PROBLEMA: {problema}")


def cmd_ilustrar(a):
    """Desenha as cenas com 'ilustracao' de um roteiro pelo motor próprio, para conferir antes de produzir."""
    from PIL import Image
    from . import ilustrador
    from .perfis import carregar as carregar_perfil
    perfil = carregar_perfil()
    roteiro = json.loads(Path(a.roteiro).read_text(encoding="utf-8"))
    slug = roteiro.get("slug") or Path(a.roteiro).stem
    estilo = roteiro.get("estilo") or perfil.dados.get("estilo") or "desenho2d"
    pixel = int(roteiro.get("pixel") or perfil.dados.get("pixel") or 5) if estilo == "pixel" else 0
    t = ilustrador.traco(perfil.dados, estilo, pixel, perfil.id)
    quais = {int(x) for x in a.cenas.split(",")} if a.cenas else None
    pedidos = [(i, c["ilustracao"]) for i, c in enumerate(roteiro["cenas"], 1)
               if c.get("ilustracao") and (quais is None or i in quais)]
    if not pedidos:
        sys.exit("O roteiro não tem cenas com 'ilustracao'.")
    largura, altura = (1920, 1080) if a.horizontal else (1080, 1920)
    comps = ilustrador.compor(slug, [d for _, d in pedidos], roteiro.get("personagem", ""), altura / largura, t,
                              refazer=a.refazer, claude=not a.simples)
    pasta = config.SAIDA / f"{slug}-ilustracoes"
    feitos = ilustrador.desenhar_varias([{"composicao": comps[d], "indice": i, "pasta": pasta, "largura": largura,
                                          "altura": altura, "estilo": estilo, "semente": slug} for i, d in pedidos], t)
    prontos = [f for f in feitos if f]
    if prontos:  # folha de contato para conferir de uma vez
        mini = [Image.open(f).convert("RGB").resize((216, 384) if altura > largura else (384, 216), Image.Resampling.NEAREST)
                for f in prontos]
        folha = Image.new("RGB", (min(len(mini), 6) * (mini[0].width + 8), -(-len(mini) // 6) * (mini[0].height + 8)), "black")
        for k, im in enumerate(mini):
            folha.paste(im, ((k % 6) * (im.width + 8), (k // 6) * (im.height + 8)))
        folha.save(pasta / "folha.jpg", quality=88)
        print(f"Folha de contato: {pasta / 'folha.jpg'}")
    sys.exit(0 if len(prontos) == len(pedidos) else 1)


def cmd_ilustracao(a):
    """Uma imagem a partir de uma descrição, no traço do canal (para testar o motor)."""
    from . import ilustrador
    from .perfis import carregar as carregar_perfil
    perfil = carregar_perfil()
    estilo = a.estilo or perfil.dados.get("estilo") or "desenho2d"
    t = ilustrador.traco(perfil.dados, estilo, int(perfil.dados.get("pixel") or 5) if estilo == "pixel" else 0, perfil.id)
    largura, altura = (1920, 1080) if a.horizontal else (1080, 1920)
    comp = ilustrador.compor("", [a.descricao], "", altura / largura, t, claude=not a.simples)[a.descricao]
    destino = Path(a.saida) if a.saida else config.SAIDA / "ilustracao-teste"
    feito = ilustrador.desenhar_varias([{"composicao": comp, "indice": 1, "pasta": destino if not a.saida else destino.parent,
                                         "largura": largura, "altura": altura, "estilo": estilo, "semente": "teste"}], t)[0]
    if feito and a.saida:
        feito.replace(destino)
        feito = destino
    print(feito or "o desenho falhou")
    sys.exit(0 if feito else 1)


def cmd_estatisticas(_):
    from .estatisticas import coletar, totais
    from .perfis import carregar
    r = coletar(carregar())
    for plataforma, t in totais(r).items():
        print(f"{plataforma}: {t.get('nome')} · seguidores {t.get('seguidores')} · {t['n_videos']} vídeos · "
              f"{t['visualizacoes_videos']} visualizações · {t['curtidas']} curtidas · {t['comentarios']} comentários")
    for d in r["plataformas"].values():
        for aviso in d["avisos"]:
            print(f"  aviso: {aviso}")


def cmd_comentarios(a):
    """Coleta e triagem dos comentários; com --todos, cada perfil ativo (o agendador roda a cada 3 horas)."""
    import os
    from . import comentarios
    from .perfis import carregar, listar
    perfis = [p for p in listar() if p.dados.get("ativo")] if a.todos else [carregar()]
    for p in perfis:
        os.environ["DARKOPS_PERFIL"] = p.id  # tokens e helpers do perfil certo
        r = comentarios.ciclo(p, ia=not a.sem_ia)
        print(f"{p.id}: {r['total']} comentário(s), {r['classificados']} classificado(s) agora, "
              f"{r['esperando']} esperando resposta, {r['respondidos_auto']} respondido(s) no automático")
        for aviso in r["avisos"]:
            print(f"  aviso: {aviso}")


def cmd_comentario_responder(a):
    from . import comentarios
    from .perfis import carregar
    c = comentarios.responder(carregar(), a.id, a.texto)
    print(f"ok: respondido no {c['plataforma']}: {c['resposta']}")


def cmd_analisar(_):
    from .analise import analisar
    from .perfis import carregar
    r = analisar(carregar())
    print(r.get("resumo", ""))
    for s in r.get("sugestoes", []):
        print(f"- [{s['estado']}] {s['titulo']}: {s['motivo']}")


def cmd_ajustar_canal(a):
    from .canal_ia import propor
    from .perfis import carregar
    proposta = propor(carregar(), a.pedido)
    print(proposta["resumo"])
    for m in proposta["mudancas"]:
        print(f"- {m['campo']}: {m['antes']!r} -> {m['depois']!r}")
    print("proposta pendente: aplique ou descarte no Estúdio (Ajustes)")


def cmd_conferir(a):
    from .conferir import conferir, salvar
    from .perfis import carregar
    perfil = carregar()
    resultado = conferir(Path(a.video), perfil.dados.get("duracao_s"))  # o botão do Estúdio usa a duração do vídeo
    print(f"{resultado['video']}: {resultado['duracao_s']} s, {resultado['resolucao']}")
    for x in resultado["achados"]:
        print(f"  {x['nivel'].upper():5} {x['texto']}")
    salvar(resultado, perfil)


def cmd_agendador(a):
    """O agendador próprio (agendador.py), no lugar do n8n."""
    from . import agendador
    if a.instalar:
        print(f"agendador instalado: {agendador.instalar()} (a cada {agendador.A_CADA_MIN} min, sem janela)")
    elif a.remover:
        print("tarefa do sistema removida" if agendador.remover() else "não havia tarefa do sistema")
    elif a.trocar_n8n:
        for feito in agendador.trocar_n8n(forcar_horario=a.forcar_horario):
            print(feito)
        print("pronto: o agendador do Projeto Canais posta neste PC no lugar do n8n")
    elif a.rodada:
        r = agendador.rodar(a.rodada, forcar=True)
        print(f"{a.rodada}: {r.get('resultado')} · {r.get('texto', '')}")
    elif a.rodar:
        for nome, r in agendador.rodar_vencidas():
            print(f"{nome}: {r.get('resultado')} · {r.get('texto', '')}")
    else:
        print(json.dumps(agendador.situacao(), ensure_ascii=False, indent=2))


def cmd_estudio(a):
    from .estudio import rodar
    rodar(porta=a.porta, abrir=not a.sem_navegador)


def cmd_fila_produzir(a):
    from .producao import produzir
    video = produzir(Path(a.roteiro))
    from .render import duracao
    _resultado({"video": str(video), "duracao_s": round(duracao(video), 1)})


def cmd_fila_concluir(a):
    from . import nuvem
    from .fila import concluir
    from .perfis import carregar
    from .render import duracao
    pedido = Path(a.roteiro).resolve()
    publicado = carregar().publicados / pedido.name
    if not pedido.exists() and publicado.exists():
        # outra rodada ou a sincronização já concluiu: ainda falta anotar o horário que este vídeo ocupou, senão a
        # próxima rodada posta outro vídeo no mesmo horário (Enigma, 2026-11-15)
        slug = json.loads(publicado.read_text(encoding="utf-8")).get("slug") or publicado.stem
        if not nuvem.simulando():
            nuvem.registrar_slot(carregar(), slug)
        print(f"{pedido.name} já tinha saído da fila: horário anotado")
        _resultado({"slug": slug, "ja_concluido": True})
        return
    caminho, roteiro, slug, video = _roteiro_e_video(a.roteiro)
    if nuvem.simulando():
        print(f"[simulação] {caminho.name} sairia da fila e ocuparia este horário")
        _resultado({"slug": slug, "simulado": True})
        return
    resultado = concluir(caminho, roteiro, duracao(video))
    perfil = carregar()
    nuvem.registrar_slot(perfil, slug)
    from . import whatsapp
    whatsapp.postado(perfil, roteiro, caminho, resultado["ids"], "GitHub (nuvem)" if nuvem.na_nuvem() else "PC")
    if nuvem.configurada() and not nuvem.na_nuvem():
        try:
            nuvem.sincronizar(perfil)  # avisa a nuvem já, para ela não repetir este horário
        except (SystemExit, OSError) as erro:
            print(f"aviso: não consegui avisar a nuvem agora ({erro}); ela confere na plataforma antes de postar")
    _resultado(resultado)


def cmd_nuvem(a):
    from . import nuvem
    from .perfis import carregar, listar
    if a.acao == "preparar":
        print("perfis prontos:", ", ".join(nuvem.preparar_actions(Path(a.fila).resolve())) or "nenhum")
        return
    if a.acao == "devolver":
        print("devolvidos:", ", ".join(nuvem.devolver_actions(Path(a.fila).resolve())) or "nenhum")
        return
    if not nuvem.configurada():
        sys.exit("a nuvem não está configurada: preencha NUVEM_REPO e NUVEM_TOKEN (Estúdio > Ajustes > Contas)")
    if a.acao == "configurar":
        r = nuvem.configurar([p for p in listar() if p.dados.get("ativo")] or [carregar()])
        print(f"nuvem pronta em {r['repo']}; segredos: {', '.join(r['segredos'])}")
        for pid, f in r["filas"].items():
            print(f"  {pid}: {len(f['enviados'])} vídeo(s) enviado(s), {len(f['concluidos_aqui'])} concluído(s) aqui")
    elif a.acao == "sincronizar":
        print(json.dumps(nuvem.sincronizar(carregar()), ensure_ascii=False))
    elif a.acao == "agenda":
        mudou = nuvem.atualizar_agenda([p for p in listar() if p.dados.get("ativo")] or [carregar()])
        print("agenda da nuvem " + ("atualizada" if mudou else "já estava certa"))
    elif a.acao == "segredos":
        print("segredos atualizados:", ", ".join(nuvem.enviar_segredos(listar())))
    elif a.acao == "instagram":
        # prova real sem postar: a Meta baixa o vídeo pelo link de passagem e processa, mas nada é publicado
        from .fila import proximo
        from .instagram import publicar_reel
        roteiro = proximo()
        if not roteiro:
            sys.exit("nenhum vídeo aprovado na fila para testar")
        _, _, _, video = _roteiro_e_video(str(roteiro), "vertical")
        conteiner = publicar_reel(video, "teste (não publicado)", publicar=False,
                                  teste=carregar().dados.get("instagram_teste", ""))
        print(f"ok: a Meta baixou e processou {video.name} pelo link de passagem (contêiner {conteiner}, não publicado)")
    elif a.acao == "testar":
        nuvem.disparar(simular=True)
        print("workflow da nuvem iniciado em simulação; veja em Actions no repositório de fila")
    else:
        print(json.dumps(nuvem.status(carregar()), ensure_ascii=False))


def cmd_registrar_falha(a):
    from . import whatsapp
    from .fila import registrar_falha
    from .perfis import carregar
    registrar_falha(a.etapa, a.mensagem)
    whatsapp.falhou(carregar(), a.etapa, a.mensagem)
    _resultado({"registrado": True})


def cmd_aprender(a):
    """O agendador roda todo dia às 20h: cada canal ativo com 14 vídeos novos no ar há 2 dias tem o ciclo analisado e ajustado."""
    from . import aprendizado
    from .perfis import carregar, listar
    perfis = [carregar()] if a.perfil_unico or a.forcar else [p for p in listar() if p.dados.get("ativo")]
    for p in perfis:
        r = aprendizado.rodar(p, forcar=a.forcar)
        if "esperando" in r:
            e = r["esperando"]
            print(f"{p.id}: {e['no_ar']}/{e['meta']} vídeos do ciclo no ar" +
                  (f"; análise em {e['pronto_em']}" if e["pronto_em"] else ""))
        else:
            print(f"{p.id}: ciclo {r['numero']} analisado ({r['com_dados']} vídeo(s) com números), "
                  f"{len(r['mudancas'])} mudança(s) aplicada(s)")
            print(r.get("resumo", ""))


def cmd_conectar_github(a):
    from . import contas
    contas.conectar_github(a.fila or contas.REPO_FILA, a.passagem or contas.REPO_PASSAGEM)


def cmd_contas_guia(a):
    """As contas do canal na ordem, com os nomes sugeridos, os links e o que já está pronto (para a skill
    /conectar-contas e outros agentes)."""
    from .contas import instagram_retorno
    from .contas_guia import passos
    from .perfis import carregar
    perfil = carregar(a.perfil)
    print(json.dumps({"perfil": perfil.id, "nome": perfil.dados.get("nome"), "instagram_retorno": instagram_retorno(),
                      "passos": [{"id": s["id"], "titulo": s["titulo"], "vale": s.get("vale", ""), "feito": s["feito"],
                                  "nomes": dict(s.get("nomes") or []), "links": dict(s.get("links") or [])}
                                 for s in passos(perfil.dados, perfil)]}, ensure_ascii=False, indent=2))


def cmd_pegar_app_google(_):
    from .contas import pegar_app_google
    r = pegar_app_google()
    print(r["texto"])
    if not r["ok"]:
        raise SystemExit(1)


def cmd_conectar_azure(_):
    from . import contas
    contas.conectar_azure()


def cmd_instalar_apps(a):
    from . import apps
    falhas = apps.instalar_tudo(claude=not a.sem_claude, agendador=not a.sem_agendador)
    if falhas:
        raise SystemExit(f"falhou: {', '.join(falhas)} (rode de novo: python -m darkops instalar-apps)")
    print("Programas prontos. Fica com você só o que é conta: o login do Claude Code (rode: claude) e as chaves e "
          "contas das plataformas, no Estúdio.")


def cmd_aprender_desfazer(_):
    from . import aprendizado
    from .perfis import carregar
    print(f"{aprendizado.desfazer(carregar())} mudança(s) desfeita(s)")


def cmd_whatsapp(a):
    from . import whatsapp
    if a.acao == "testar":
        print(f"ok: mensagem de teste enviada pelo número {whatsapp.testar()}")
    elif a.acao == "resumo":
        whatsapp.resumo_do_dia()
        print("resumo enviado (ou guardado até a próxima mensagem do dono)")
    elif a.acao == "versao":
        print("aviso da versão nova enviado" if whatsapp.avisar_versao() else
              "nenhuma versão nova para avisar (ou guardada até a próxima mensagem do dono)")
    else:
        estado = whatsapp.ler_estado()
        print(json.dumps({"situacao": whatsapp.situacao(), "recebe_comandos": whatsapp.recebe_comandos(),
                          "janela_aberta": whatsapp.janela_aberta(), "avisos_guardados": len(estado.get("pendentes", [])),
                          "tunel": estado.get("tunel", ""), "erro": estado.get("tunel_erro", "")}, ensure_ascii=False))


def cmd_whatsapp_receber(a):
    """Chamado pelo porteiro quando chega uma mensagem (ele já conferiu a assinatura da Meta)."""
    import re as _re
    from . import whatsapp
    if a.arquivo == "verificar":
        _resultado({"ok": True})
        return
    nome = _re.sub(r"[^\w.-]", "", a.arquivo)
    arquivo = whatsapp.ENTRADA / nome
    if not nome.endswith(".json") or not arquivo.exists():
        sys.exit("entrega do WhatsApp não encontrada")
    _resultado({"tratadas": whatsapp.receber(arquivo)})


def cmd_identidade(a):
    from . import identidade
    from .perfis import carregar
    perfil = carregar()
    if a.acao == "gerar":
        _resultado(identidade.gerar(perfil))
    elif a.acao == "aprovar":
        _resultado(identidade.aprovar(perfil, a.por or ""))
    elif a.acao == "pacote":
        _resultado(identidade.pacote(perfil))
    elif a.acao == "bloco":  # um pedaço do pacote, cru, para a skill colar na página
        pacote = json.loads((identidade.pasta(perfil) / "pacote.json").read_text(encoding="utf-8"))
        bloco = pacote["arquivos"][a.arquivo]["blocos"][a.numero]
        print(bloco["dados"])
        print(f"SHA8 {bloco['sha8']}", file=sys.stderr)
    elif a.acao == "aplicada":
        if a.plataforma not in ("youtube", "instagram"):
            raise SystemExit("use --plataforma youtube ou --plataforma instagram")
        _resultado(identidade.marcar_aplicada(perfil, a.plataforma))
    else:
        _resultado({"estado": identidade.estado(perfil), "pasta": str(identidade.pasta(perfil))})


def cmd_nichos(_):
    for nome, n in config.nichos().items():
        print(f"{nome:<22} [{n['idioma']}] {n['descricao']}")


def criar_parser() -> argparse.ArgumentParser:
    """Todos os comandos da CLI. Separado do main() para os testes e o docs/cli.md lerem a mesma lista."""
    from .autoria import ROTULO, VERSAO
    p = argparse.ArgumentParser(prog="dark", description=f"Pesquisa e produção de canais dark. {ROTULO}")
    p.add_argument("--version", action="version", version=f"%(prog)s {VERSAO}")
    p.add_argument("--perfil", help="id do perfil (pasta em perfis/); padrão: o primeiro canal criado")
    sub = p.add_subparsers(dest="comando", required=True)

    s = sub.add_parser("perfis", help="lista os perfis")
    s.set_defaults(fn=cmd_perfis)

    s = sub.add_parser("perfis-ativos", help="perfis com postagem ligada (saída JSON para a nuvem)")
    s.add_argument("--na-hora", action="store_true", help="só os que chegaram agora a um horário (fuso do mercado)")
    s.set_defaults(fn=cmd_perfis_ativos)

    s = sub.add_parser("revisar-visual", help="a IA olha 12 quadros do vídeo pronto e aponta problemas visuais")
    s.add_argument("roteiro", help="roteiro JSON (perfis/<id>/fila/...)")
    s.set_defaults(fn=cmd_revisar_visual)

    s = sub.add_parser("carrossel", help="carrossel do Instagram (7 a 10 slides) a partir do roteiro, para aprovar")
    s.add_argument("roteiro", help="roteiro JSON (perfis/<id>/fila/...)")
    s.set_defaults(fn=cmd_carrossel)

    s = sub.add_parser("tendencias", help="assuntos em alta agora no país do público (pauta dos canais de notícias)")
    s.add_argument("--mercado", default="pt-BR", help="público (pt-BR, en-US...; padrão: pt-BR)")
    s.add_argument("--quantidade", type=int, default=10, help="quantos assuntos (padrão: 10)")
    s.set_defaults(fn=cmd_tendencias)
    s = sub.add_parser("mercados", help="línguas e regiões de público disponíveis para os canais")
    s.set_defaults(fn=cmd_mercados)

    s = sub.add_parser("diagnostico", help="o que está pronto e o que falta configurar")
    s.add_argument("--json", action="store_true", help="saída em JSON (para agentes de IA e scripts)")
    s.set_defaults(fn=cmd_diagnostico)

    s = sub.add_parser("leva", help="cria vários vídeos de uma vez (roteiro pelo Claude Code + prévia)")
    s.add_argument("--quantidade", type=int, help="quantos vídeos (padrão: leva_quantidade do canal, ou 4)")
    s.add_argument("--se-faltar", action="store_true", help="só cria se a fila estiver no mínimo do perfil")
    s.add_argument("--fundo", action="store_true", help="roda num processo separado e volta na hora")
    s.add_argument("--tema", help="assunto do vídeo (sem ele, o Claude escolhe um tema forte)")
    s.add_argument("--formato", choices=["vertical", "longo"], help="curto (vertical) ou longo; sem ele, o do perfil")
    s.add_argument("--serie", type=int, choices=[2, 4], help="série em partes sobre o tema (2 ou 4 vídeos ligados)")
    s.add_argument("--serie-id", help="continua uma série já começada (o id fica em \"serie\" no roteiro)")
    s.set_defaults(fn=cmd_leva)

    s = sub.add_parser("descricao", help="cria pela IA a descrição e as tags do vídeo que estiverem no modo automático")
    s.add_argument("roteiro", help="roteiro JSON da fila")
    s.add_argument("--refazer", action="store_true", help="escreve de novo mesmo se já houver descrição")
    s.set_defaults(fn=cmd_descricao)

    s = sub.add_parser("narracao-gravada", help="usa a sua gravação lendo o roteiro como narração (faster-whisper no PC)")
    s.add_argument("roteiro", help="roteiro JSON da fila")
    s.add_argument("audio", nargs="?", help="a gravação do roteiro inteiro, lido na ordem (mp3, wav, m4a, webm...)")
    s.add_argument("--remover", action="store_true", help="volta o roteiro para a voz do canal")
    s.set_defaults(fn=cmd_narracao_gravada)

    s = sub.add_parser("conferir", help="confere o vídeo pronto: tela preta, silêncio, volume, duração e resolução")
    s.add_argument("video", help="arquivo MP4 pronto (saida/...)")
    s.set_defaults(fn=cmd_conferir)

    s = sub.add_parser("referencia", help="mede o estilo de vídeos de referência e propõe o padrão do perfil")
    s.add_argument("url", nargs="+", help="links dos vídeos de referência (até 5)")
    s.set_defaults(fn=cmd_referencia)

    s = sub.add_parser("progresso", help="progresso da configuração de cada plataforma (YouTube, Instagram...)")
    s.add_argument("--json", action="store_true", help="saída em JSON (para agentes de IA e scripts)")
    s.set_defaults(fn=cmd_progresso)

    s = sub.add_parser("agendador", help="agendador próprio: postagem 12h/19h, comentários, aprendizado e rotinas "
                                         "(sem opção: mostra a situação)")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--rodar", action="store_true", help="uma passada: roda o que venceu (tarefa do sistema e Estúdio)")
    g.add_argument("--rodada", choices=["postagem", "comentarios", "aprender", "rotinas", "whatsapp"],
                   help="roda uma rodada agora (teste da postagem: com DARKOPS_SIMULAR=1)")
    g.add_argument("--instalar", action="store_true", help="instala a tarefa do sistema (roda com o Estúdio fechado)")
    g.add_argument("--remover", action="store_true", help="tira a tarefa do sistema")
    g.add_argument("--trocar-n8n", action="store_true",
                   help="instala a tarefa, desliga o n8n antigo e tira o início automático dele (longe das 12h e 19h)")
    s.add_argument("--forcar-horario", action="store_true", help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_agendador)

    s = sub.add_parser("estudio", help="abre o Estúdio (painel local no navegador)")
    s.add_argument("--porta", type=int, default=8765, help="porta local (padrão: 8765)")
    s.add_argument("--sem-navegador", action="store_true", help="não abre o navegador")
    s.set_defaults(fn=cmd_estudio)

    s = sub.add_parser("identidade", help="foto, capa, marca d'água e bio das contas (gerar, aprovar, pacote, aplicada)")
    s.add_argument("acao", nargs="?", default="estado", choices=["estado", "gerar", "aprovar", "pacote", "bloco", "aplicada"], help="o que fazer (padrão: estado)")
    s.add_argument("--plataforma", help="com 'aplicada': youtube ou instagram")
    s.add_argument("--por", help="com 'aprovar': quem aprovou")
    s.add_argument("--arquivo", choices=["foto", "marca", "capa"], help="com 'bloco'")
    s.add_argument("--numero", type=int, default=0, help="com 'bloco': número do pedaço (0, 1, 2...)")
    s.set_defaults(fn=cmd_identidade)

    s = sub.add_parser("nichos", help="lista os nichos de config/nichos.json")
    s.set_defaults(fn=cmd_nichos)

    s = sub.add_parser("demanda", help="mapa de demanda pelo autocomplete do YouTube")
    s.add_argument("termo", nargs="*", help="termo de busca (ou use --nicho)")
    s.add_argument("--nicho", help="preset de config/nichos.json")
    s.add_argument("--idioma", default="pt", help="idioma das sugestões (padrão: pt)")
    s.add_argument("--top", type=int, default=25, help="quantos termos mostrar (padrão: 25)")
    s.add_argument("--rapido", action="store_true", help="sem expansões a-z")
    s.set_defaults(fn=cmd_demanda)

    s = sub.add_parser("outliers", help="vídeos muito acima da mediana do próprio canal")
    s.add_argument("--nicho", help="preset de config/nichos.json")
    s.add_argument("--busca", action="append", help="pode repetir; substitui as buscas do nicho")
    s.add_argument("--idioma", default="pt", help="idioma da busca (padrão: pt)")
    s.add_argument("--por-busca", type=int, default=30, help="vídeos lidos por busca (padrão: 30)")
    s.add_argument("--min-views", type=int, default=10_000, help="mínimo de visualizações (padrão: 10000)")
    s.add_argument("--top", type=int, default=30, help="quantos outliers guardar (padrão: 30)")
    s.add_argument("--detalhar", type=int, default=15, help="quantos buscam data e views/dia (lento)")
    s.add_argument("--nome", help="pasta em pesquisa/ para uma busca avulsa (padrão: avulso)")
    s.set_defaults(fn=cmd_outliers)

    s = sub.add_parser("transcrever", help="transcrição de um vídeo ou dos top de um outliers.json")
    s.add_argument("alvo", help="URL do vídeo ou caminho de outliers.json")
    s.add_argument("--top", type=int, default=5, help="quantos vídeos do outliers.json (padrão: 5)")
    s.add_argument("--idioma", default="pt", help="idioma da legenda (padrão: pt)")
    s.set_defaults(fn=cmd_transcrever)

    s = sub.add_parser("produzir", help="gera vídeo, thumbnail e metadados a partir de roteiro(s) JSON")
    s.add_argument("roteiro", nargs="+", help="um ou mais roteiros JSON")
    s.add_argument("--sem-legenda", action="store_true", help="vídeo sem legenda queimada")
    s.set_defaults(fn=cmd_produzir)

    s = sub.add_parser("vozes", help="lista vozes do edge-tts")
    s.add_argument("prefixo", nargs="?", default="pt-BR", help="começo do código da voz (padrão: pt-BR)")
    s.set_defaults(fn=cmd_vozes)

    s = sub.add_parser("comparar-vozes", help="gera o mesmo trecho em cada motor de voz para ouvir lado a lado")
    s.add_argument("--texto", help="trecho a narrar (padrão: um texto de exemplo)")
    s.set_defaults(fn=cmd_comparar_vozes)

    s = sub.add_parser("vozes-amostras", help="amostras das vozes para escolher a voz do canal (grátis ou, com a chave, pagas)")
    s.add_argument("--mercado", help="só um público, ex.: pt-BR")
    s.add_argument("--motor", choices=["gemini", "chirp", "elevenlabs"], help="opção paga (precisa da chave)")
    s.add_argument("--minha-voz", action="store_true", help="amostra da sua própria voz (gravação em dados/minha-voz)")
    s.add_argument("--refazer", action="store_true", help="gera de novo as amostras que já existem")
    s.set_defaults(fn=cmd_vozes_amostras)
    s = sub.add_parser("instalar-voz-local", help="voz Kokoro e transcrição faster-whisper no PC (grátis, sem chave)")
    s.set_defaults(fn=lambda a: __import__("darkops.voz_local", fromlist=["instalar"]).instalar())
    s = sub.add_parser("ouvir", help="transcreve um áudio ou vídeo no PC (faster-whisper)")
    s.add_argument("arquivo", help="áudio ou vídeo do PC")
    s.add_argument("--idioma", default="pt", help="idioma da fala (padrão: pt)")
    s.set_defaults(fn=lambda a: print(__import__("darkops.voz_local", fromlist=["transcrever"])
                                      .transcrever(Path(a.arquivo).resolve(), a.idioma)["texto"]))

    s = sub.add_parser("cortes", help="cortes verticais de uma live que já acabou (YouTube, Twitch ou Kick), na fila "
                                      "para aprovar; --vigiar corta as lives novas dos streamers autorizados")
    s.add_argument("live", nargs="?", help="link da live gravada")
    s.add_argument("--quantidade", type=int, default=0, help="quantos cortes tirar da live (padrão: o do canal, ou 3)")
    s.add_argument("--autorizado", action="store_true",
                   help="registra que você tem autorização do streamer (por escrito ou no programa de cortes dele)")
    s.add_argument("--como", default="", help="como foi a autorização (fica anotado no canal)")
    s.add_argument("--vigiar", action="store_true", help="procura lives novas dos streamers autorizados e corta")
    s.add_argument("--fonte", help="só registra o canal do streamer como autorizado (link do canal) e sai")
    s.set_defaults(fn=cmd_cortes)

    s = sub.add_parser("autorizar-youtube", help="autoriza o canal uma vez pelo navegador e salva o token")
    s.add_argument("--analytics", action="store_true", help="também libera minutos assistidos e retenção")
    s.add_argument("--comentarios", action="store_true", help="também libera responder comentários")
    s.set_defaults(fn=cmd_autorizar_youtube)

    s = sub.add_parser("comentarios", help="busca os comentários novos, classifica pela IA e rascunha respostas")
    s.add_argument("--todos", action="store_true", help="todos os perfis ativos (o que o agendador roda)")
    s.add_argument("--sem-ia", action="store_true", help="só busca, sem classificar nem responder")
    s.set_defaults(fn=cmd_comentarios)

    s = sub.add_parser("comentario-responder", help="publica a resposta de um comentário (o rascunho aprovado)")
    s.add_argument("id", help="id do comentário (tela Comentários)")
    s.add_argument("--texto", help="outra resposta no lugar do rascunho")
    s.set_defaults(fn=cmd_comentario_responder)

    s = sub.add_parser("abrir", help="abre o Estúdio (o que o atalho da Área de Trabalho roda)")
    s.set_defaults(fn=cmd_abrir)

    s = sub.add_parser("desktop", help="o app instalável (Tauri): prepara o Rust, compila o instalador e assina a versão")
    s.add_argument("--preparar", action="store_true", help="Rust e MinGW em dados/apps e o CLI do Tauri em desktop/")
    s.add_argument("--icones", action="store_true", help="refaz os ícones do app a partir da logo")
    s.add_argument("--chave", action="store_true", help="cria a chave que assina as versões novas (só uma vez)")
    s.add_argument("--enviar-chave", action="store_true", help="põe a chave no segredo do GitHub (pelo gh, sem mostrar)")
    s.add_argument("--compilar", action="store_true", help="compila o app e o instalador")
    s.add_argument("--pacote", action="append", help="formato do instalador (nsis, msi, app, dmg, deb, appimage)")
    s.add_argument("--latest", nargs=2, metavar=("PASTA", "VERSAO"), help="grava o latest.json do updater (release)")
    s.add_argument("--notas", help="texto da versão no latest.json")
    s.set_defaults(fn=cmd_desktop)

    s = sub.add_parser("atalhos", help="cria (ou remove) os atalhos do Projeto Canais no Windows")
    s.add_argument("--area-de-trabalho", action="store_true", help="atalho na Área de Trabalho")
    s.add_argument("--menu-iniciar", action="store_true", help="atalho no Menu Iniciar")
    s.add_argument("--barra-de-tarefas", action="store_true", help="cria no Menu Iniciar e explica como fixar")
    s.add_argument("--remover", action="store_true", help="apaga os atalhos criados")
    s.set_defaults(fn=cmd_atalhos)

    s = sub.add_parser("atualizar", help="busca a versão nova no GitHub e atualiza esta pasta")
    s.add_argument("--verificar", action="store_true", help="só mostra se há versão nova")
    s.set_defaults(fn=cmd_atualizar)

    s = sub.add_parser("atualizar-dependencias",
                       help="verifica (e atualiza) tudo de terceiros: Python, Node, GSAP, Claude Code...")
    s.add_argument("--aplicar", action="store_true", help="instala as versões novas (com conferência e volta)")
    s.add_argument("--itens", nargs="*", help="só estes ids (py:yt-dlp, node, npm:gsap, claude...)")
    s.add_argument("--json", action="store_true", help="saída em JSON")
    s.set_defaults(fn=cmd_atualizar_dependencias)

    s = sub.add_parser("integridade", help="confere arquivos, segredos, programas, pacotes e falhas conhecidas")
    s.add_argument("--json", action="store_true", help="saída em JSON")
    s.set_defaults(fn=cmd_integridade)

    s = sub.add_parser("rotinas", help="rotinas automáticas (integridade, atualizações, ferramentas novas)")
    s.add_argument("--rodar", choices=["integridade", "atualizacoes", "ferramentas", "vitrine"], help="roda uma rotina agora")
    s.add_argument("--vencidas", action="store_true", help="roda só as que passaram do prazo (o agendador usa)")
    s.set_defaults(fn=cmd_rotinas)

    s = sub.add_parser("vitrine", help="números reais do canal de teste do autor no README e no site, no GitHub")
    s.set_defaults(fn=lambda _: _imprimir_rotina("vitrine"))

    s = sub.add_parser("cofre-proteger", help="cifra os segredos que ainda estão em claro no disco")
    s.set_defaults(fn=cmd_cofre_proteger)

    s = sub.add_parser("estrela")  # easter egg: fica fora da ajuda de propósito
    s.set_defaults(fn=cmd_estrela)

    s = sub.add_parser("marcar-arquivos", help="põe o cabeçalho de autoria nos arquivos de código e docs que não têm")
    s.set_defaults(fn=cmd_marcar_arquivos)

    s = sub.add_parser("mcp", help="servidor MCP pela entrada padrão (para Claude, Codex, Gemini, Cursor, Copilot...)")
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("mcp-configurar", help="grava a configuração do servidor MCP para cada agente de IA")
    s.add_argument("--usuario", action="store_true", help="também no Codex e no Muse Code (pasta do usuário)")
    s.add_argument("--mostrar", action="store_true", help="só mostra o bloco para colar em outro cliente")
    s.set_defaults(fn=cmd_mcp_configurar)

    s = sub.add_parser("ferramentas-buscar", help="pesquisa ferramentas abertas novas que melhorariam o app (só sugere)")
    s.set_defaults(fn=cmd_ferramentas_buscar)

    s = sub.add_parser("roteiro-auditar", help="confere gancho, estrutura e CTA de roteiros (sai com erro se faltar algo)")
    s.add_argument("roteiros", nargs="+", help="um ou mais roteiros JSON")
    s.set_defaults(fn=cmd_roteiro_auditar)

    s = sub.add_parser("palco-testar", help="desenha alguns quadros de cada cena do palco de um roteiro (sem gravar)")
    s.add_argument("roteiro", help="roteiro JSON com palco 3D")
    s.set_defaults(fn=cmd_palco_testar)

    s = sub.add_parser("prancha-testar", help="monta e confere a Prancha de Campo de um roteiro e grava a folha de contato")
    s.add_argument("roteiro", help="roteiro JSON com cenas/<slug>.prancha.json")
    s.set_defaults(fn=cmd_prancha_testar)

    s = sub.add_parser("prancha-escrever", help="pede ao Claude a Prancha de Campo de roteiros já escritos")
    s.add_argument("roteiros", nargs="+", help="um ou mais roteiros JSON")
    s.add_argument("--refazer", action="store_true", help="reescreve mesmo se já existir")
    s.set_defaults(fn=cmd_prancha_escrever)

    s = sub.add_parser("bonecos-testar", help="monta e confere os bonecos de um roteiro e grava a folha de contato")
    s.add_argument("roteiro", help="roteiro JSON de canal com motor_cena bonecos")
    s.add_argument("--coreografia", help="coreografia JSON a testar no lugar de cenas/<slug>.bonecos.json")
    s.set_defaults(fn=cmd_bonecos_testar)

    s = sub.add_parser("bonecos-escrever", help="pede ao Claude a coreografia dos bonecos de roteiros já escritos")
    s.add_argument("roteiros", nargs="+", help="um ou mais roteiros JSON")
    s.add_argument("--refazer", action="store_true", help="reescreve mesmo se já existir")
    s.set_defaults(fn=cmd_bonecos_escrever)

    s = sub.add_parser("elenco", help="mostra, cria ou refaz o elenco fixo do canal de bonecos")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--criar", action="store_true", help="pede ao Claude o elenco (de 4 a 6 personagens) se não houver")
    g.add_argument("--refazer", action="store_true", help="pede ao Claude um elenco novo no lugar do atual")
    g.add_argument("--retratos", action="store_true", help="desenha de novo o retrato de cada personagem (aba Elenco)")
    g.add_argument("--mostrar", action="store_true", help="só mostra o elenco (o padrão)")
    s.set_defaults(fn=cmd_elenco)

    s = sub.add_parser("ilustrar", help="desenha as cenas de um roteiro pelo motor de ilustração próprio (para conferir)")
    s.add_argument("roteiro", help="roteiro JSON com 'ilustracao' nas cenas")
    s.add_argument("--cenas", help="só estas cenas, ex.: 1,5,9")
    s.add_argument("--refazer", action="store_true", help="pede ao Claude a composição de novo")
    s.add_argument("--simples", action="store_true", help="sem o Claude: composição pelas palavras da descrição")
    s.add_argument("--horizontal", action="store_true", help="16:9 em vez de vertical")
    s.set_defaults(fn=cmd_ilustrar)

    s = sub.add_parser("ilustracao", help="uma imagem a partir de uma descrição, no traço do canal")
    s.add_argument("descricao", help="a cena, de preferência em inglês, como o campo 'ilustracao' do roteiro")
    s.add_argument("--estilo", help="pixel, desenho2d, anime, 3d, pintura, foto_antiga, sombrio ou realista")
    s.add_argument("--saida", help="arquivo PNG de saída")
    s.add_argument("--simples", action="store_true", help="sem o Claude")
    s.add_argument("--horizontal", action="store_true", help="16:9 em vez de vertical")
    s.set_defaults(fn=cmd_ilustracao)

    s = sub.add_parser("estatisticas", help="busca nas plataformas os números do canal e de cada vídeo")
    s.set_defaults(fn=cmd_estatisticas)

    for acao, ajuda in [("configurar", "prepara o repositório privado de fila (workflow, segredos e vídeos)"),
                        ("sincronizar", "troca o estado com a nuvem e envia os vídeos aprovados"),
                        ("segredos", "reenvia os tokens do YouTube e do Instagram para a nuvem"),
                        ("status", "quantos vídeos a nuvem tem e quem postou por último"),
                        ("agenda", "acerta os horários da nuvem com o fuso do mercado de cada canal"),
                        ("testar", "roda o workflow da nuvem agora, em simulação (não publica)"),
                        ("instagram", "testa o link de passagem do Instagram sem publicar nada"),
                        ("preparar", "(usado no GitHub Actions) monta a fila, os vídeos e as credenciais"),
                        ("devolver", "(usado no GitHub Actions) devolve o estado para o repositório de fila")]:
        s = sub.add_parser(f"nuvem-{acao}", help=ajuda)
        s.add_argument("--fila", default=".", help="pasta do repositório de fila (só no Actions)")
        s.set_defaults(fn=cmd_nuvem, acao=acao)

    s = sub.add_parser("ajustar-canal", help="a IA transforma a descrição do canal em mudanças do perfil (pede aprovação)")
    s.add_argument("pedido", help="o pedido em texto livre (ex.: \"vídeos mais rápidos\")")
    s.set_defaults(fn=cmd_ajustar_canal)

    s = sub.add_parser("analisar", help="a IA analisa as estatísticas e sugere mudanças (cada uma pede aprovação)")
    s.set_defaults(fn=cmd_analisar)

    s = sub.add_parser("publicar-youtube", help="envia o vídeo produzido de um roteiro ao YouTube")
    s.add_argument("roteiro", help="roteiro JSON com o vídeo produzido")
    s.add_argument("--privacidade", default=None, choices=["private", "unlisted", "public"],
                   help="padrão: o configurado no perfil")
    s.set_defaults(fn=cmd_publicar_youtube)

    s = sub.add_parser("conta-instagram", help="confere o token do Instagram")
    s.set_defaults(fn=cmd_conta_instagram)

    s = sub.add_parser("publicar-instagram", help="publica o vídeo vertical de um roteiro como Reel")
    s.add_argument("roteiro", help="roteiro JSON com o vídeo vertical produzido")
    s.set_defaults(fn=cmd_publicar_instagram)

    s = sub.add_parser("fila-proximo", help="próximo roteiro aprovado da fila do perfil (saída JSON para o agendador)")
    s.set_defaults(fn=cmd_fila_proximo)

    s = sub.add_parser("fila-produzir", help="produz um roteiro e devolve o vídeo em JSON")
    s.add_argument("roteiro", help="roteiro JSON da fila")
    s.set_defaults(fn=cmd_fila_produzir)

    s = sub.add_parser("fila-concluir", help="move o roteiro publicado e anota no testes.csv do perfil")
    s.add_argument("roteiro", help="roteiro JSON publicado")
    s.set_defaults(fn=cmd_fila_concluir)

    s = sub.add_parser("aprender", help="analisa o que funcionou a cada 14 vídeos no ar e ajusta o canal sozinho")
    s.add_argument("--forcar", action="store_true", help="analisa agora, mesmo sem completar o ciclo")
    s.add_argument("--perfil-unico", action="store_true", help="só o perfil de --perfil (sem isso: todos os ativos)")
    s.set_defaults(fn=cmd_aprender)

    s = sub.add_parser("conectar-github", help="login no GitHub; cria os repositórios da nuvem e da passagem do Instagram")
    s.add_argument("--fila", default="", help="nome do repositório privado da fila (padrão projeto-canais-fila)")
    s.add_argument("--passagem", default="", help="nome do repositório público de passagem (padrão projeto-canais-videos)")
    s.set_defaults(fn=cmd_conectar_github)

    s = sub.add_parser("contas-guia", help="contas do canal em JSON: ordem, nomes sugeridos, links e o que já está pronto")
    s.set_defaults(fn=cmd_contas_guia)
    s = sub.add_parser("pegar-app-google", help="move o JSON do app do Google (client_secret_...json) de Downloads "
                                                "para credenciais/client_secret.json")
    s.set_defaults(fn=cmd_pegar_app_google)
    s = sub.add_parser("conectar-azure", help="login na Microsoft; cria o recurso de voz grátis (F0) e salva a chave")
    s.set_defaults(fn=cmd_conectar_azure)

    s = sub.add_parser("instalar-apps", help="instala sozinho o Node.js, o Claude Code e o agendador da postagem "
                                             "(na pasta do projeto)")
    s.add_argument("--sem-claude", action="store_true", help="não instala o Claude Code")
    s.add_argument("--sem-agendador", "--sem-logon", dest="sem_agendador", action="store_true",
                   help="não instala a tarefa do sistema do agendador (a postagem fica só com o Estúdio aberto)")
    s.add_argument("--sem-n8n", action="store_true", help=argparse.SUPPRESS)  # o n8n não é mais instalado (2026-11-18)
    s.set_defaults(fn=cmd_instalar_apps)

    s = sub.add_parser("aprender-desfazer", help="volta as mudanças da última análise automática")
    s.set_defaults(fn=cmd_aprender_desfazer)

    s = sub.add_parser("whatsapp", help="WhatsApp do dono: testar, status, resumo ou versao (avisa a versão nova)")
    s.add_argument("acao", choices=["testar", "status", "resumo", "versao"], nargs="?", default="status", help="o que fazer (padrão: status)")
    s.set_defaults(fn=cmd_whatsapp)

    s = sub.add_parser("whatsapp-receber", help="processa uma mensagem recebida do WhatsApp (chamado pelo porteiro)")
    s.add_argument("--arquivo", required=True, help="nome do arquivo em dados/whatsapp/entrada/")
    s.set_defaults(fn=cmd_whatsapp_receber)

    s = sub.add_parser("registrar-falha", help="anota um erro do workflow em controle/falhas.log")
    s.add_argument("--etapa", required=True, help="etapa da postagem que falhou (Produzir vídeo, Publicar no YouTube...)")
    s.add_argument("--mensagem", required=True, help="mensagem de erro (passa por ocultar)")
    s.set_defaults(fn=cmd_registrar_falha)
    return p


def main():
    from .janelas import esconder
    esconder()  # aberto pelo atalho (pythonw): nenhum comando chamado daqui pisca uma janela de prompt
    a = criar_parser().parse_args()
    if a.perfil:
        import os
        os.environ["DARKOPS_PERFIL"] = a.perfil
    a.fn(a)


if __name__ == "__main__":
    if sys.stdout is None or sys.stderr is None:  # pythonw (atalho, reinício): sem console, vai para um registro
        registro = config.RAIZ / "dados" / "estudio.log"
        registro.parent.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(registro, "a", encoding="utf-8", buffering=1)
    else:
        sys.stdout.reconfigure(encoding="utf-8")  # acentos no console do Windows
    main()
