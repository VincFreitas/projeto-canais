# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Catálogo de conectores do Estúdio, agrupados por função.

Cada conector diz para que serve, onde se consegue o acesso, se vale para um perfil ou para todos,
e como está agora. Os "em breve" aparecem para mostrar o que existe no mercado, sem fingir que funciona.
"""
import shutil
from dataclasses import dataclass, field

from .. import config

OK, FALTA, OPCIONAL, SEMPRE, EM_BREVE = "ok", "falta", "opcional", "sempre", "em-breve"


@dataclass
class Conector:
    id: str
    nome: str
    funcao: str                      # legenda: o que este conector faz no pipeline
    tipo: str                        # oauth | token | chave | embutido | servico | em_breve
    escopo: str = "todos"            # "perfil" (cada canal conecta o seu) ou "todos"
    chaves: list[tuple[str, str, bool]] = field(default_factory=list)  # (variável, rótulo, é segredo)
    link: str = ""                   # onde conseguir o acesso
    passos: list[str] = field(default_factory=list)
    custo: str = ""


@dataclass
class Grupo:
    id: str
    nome: str
    legenda: str
    conectores: list[Conector]


GRUPOS = [
    Grupo("publicacao", "Publicação",
          "Para onde os vídeos vão. Cada perfil conecta as contas do próprio canal.", [
              Conector("youtube", "YouTube Shorts", "Envia o vídeo aprovado ao canal, com título, descrição, "
                       "fontes e crédito da música.", "oauth", "perfil",
                       link="https://console.cloud.google.com/apis/library/youtube.googleapis.com",
                       passos=["Clique em Conectar: o login do Google abre no navegador.",
                               "Escolha a conta do Google deste canal.",
                               "Em “app não verificado”, vá em Avançado e depois em Acessar, e permita."],
                       custo="Grátis (cota de cerca de 6 envios por dia)"),
              Conector("instagram", "Instagram Reels", "Publica o mesmo vídeo como Reel, com legenda e hashtags.",
                       "token", "perfil", link="https://developers.facebook.com/apps/",
                       passos=["A conta precisa ser Profissional (Criador ou Empresa).",
                               "No app da Meta: Instagram, Configuração da API, Adicionar conta e Gerar token.",
                               "Cole o token abaixo. Ele dura 60 dias."],
                       custo="Grátis"),
              Conector("tiktok", "TikTok", "Postagem direta pela Content Posting API do TikTok.", "em_breve",
                       "perfil", link="https://developers.tiktok.com/products/content-posting-api/",
                       passos=["Exige que o TikTok aprove o app antes de postar em contas públicas."]),
              Conector("facebook", "Facebook Reels", "Publicar também na Página do Facebook ligada ao Instagram.",
                       "em_breve", "perfil", link="https://developers.facebook.com/docs/video-api/guides/reels-publishing"),
          ]),
    Grupo("voz", "Voz (narração)",
          "Transforma o texto do roteiro em fala, com o tempo de cada palavra para a legenda e as animações. "
          "Ordem automática: Azure (com a chave grátis); sem ela ou com ele fora do ar, o Kokoro no seu PC "
          "(instalar-voz-local).", [
              Conector("azure", "Azure Speech", "Voz neural oficial da Microsoft. É a principal.", "chave",
                       chaves=[("AZURE_SPEECH_KEY", "Chave", True), ("AZURE_SPEECH_REGION", "Região (ex.: brazilsouth)", False)],
                       link="https://portal.azure.com/#create/Microsoft.CognitiveServicesSpeechServices",
                       passos=["Crie um recurso “Serviço de Fala” no nível Free F0.",
                               "Em Chaves e Ponto de Extremidade, copie a CHAVE 1 e a região."],
                       custo="Grátis até 500 mil caracteres por mês (F0)"),
              Conector("edge", "Microsoft Edge (edge-tts)", "As mesmas vozes do Azure, sem chave. Serviço não "
                       "oficial e sem contrato de uso comercial: só se você escolher de propósito.", "embutido",
                       custo="Grátis, sem cadastro"),
              Conector("piper", "Piper faber (offline)", "Voz que roda no próprio PC. Sem garantia para canal "
                       "monetizado: só se você escolher de propósito.", "embutido", custo="Grátis, sem internet"),
              Conector("elevenlabs", "ElevenLabs", "Vozes mais naturais e expressivas (opcional).", "chave",
                       chaves=[("ELEVENLABS_API_KEY", "Chave", True), ("ELEVENLABS_VOZ", "ID da voz", False)],
                       link="https://elevenlabs.io/app/settings/api-keys",
                       custo="10 mil créditos grátis por mês; uso comercial a partir de US$ 6"),
              Conector("chirp", "Google Chirp 3 HD", "Vozes novas do Google, muito naturais, com pt-BR.", "chave",
                       chaves=[("GOOGLE_TTS_API_KEY", "Chave da API", True), ("GOOGLE_TTS_VOZ", "Voz (ex.: Charon, Kore)", False)],
                       link="https://console.cloud.google.com/apis/library/texttospeech.googleapis.com",
                       passos=["Abra console.cloud.google.com com a sua conta Google. Pode usar o mesmo projeto do "
                               "YouTube (seletor de projeto no topo) ou criar um novo.",
                               "Ligue o faturamento: menu ☰ > Faturamento > Vincular uma conta de faturamento. Atenção: no "
                               "Brasil o Google costuma cobrar um valor na ativação, no Pix (R$ 200) e também no cartão "
                               "(já vimos R$ 125). Esse valor vira crédito na conta e só volta se você encerrar a conta de "
                               "faturamento; o cartão precisa ter esse limite livre. Depois disso, dentro de 1 milhão de "
                               "caracteres por mês nada é cobrado (um vídeo de 60 s usa cerca de 900). Crie um alerta de "
                               "R$ 1 em Faturamento > Orçamentos e alertas. Sem querer adiantar dinheiro? Use o Gemini TTS, "
                               "que não pede faturamento.",
                               "Clique em “1. Abrir a página da chave” abaixo: é a página da Cloud Text-to-Speech API. "
                               "Clique em Ativar.",
                               "Menu ☰ > APIs e serviços > Credenciais > Criar credenciais > Chave de API.",
                               "Na chave criada, clique em Editar chave > Restrições de API > Restringir chave > marque "
                               "só “Cloud Text-to-Speech API” > Salvar. Assim, se a chave vazar, ela não serve para "
                               "mais nada.",
                               "Copie a chave e cole no campo abaixo: o Estúdio testa e salva sozinho.",
                               "Voz (opcional): Charon é grave e informativa (padrão), Kore é feminina firme, Fenrir é "
                               "animada, Algenib é rouca, Enceladus é sussurrada. Escreva só o nome.",
                               "Por último, em Ajustes > Motor da voz, escolha “Google Chirp 3 HD”. Para ouvir antes, "
                               "rode .\\dark.ps1 comparar-vozes e abra saida\\vozes-teste."],
                       custo="1 milhão de caracteres grátis por mês; depois US$ 30 por milhão"),
              Conector("gemini", "Gemini TTS", "Voz dirigida por instrução (tom, emoção, ritmo). Boa para testar.",
                       "chave", chaves=[("GEMINI_API_KEY", "Chave", True), ("GEMINI_TTS_VOZ", "Voz (ex.: Charon, Kore)", False),
                                        ("GEMINI_TTS_ESTILO", "Estilo da narração (ex.: documentário de mistério, voz grave)", False)],
                       link="https://aistudio.google.com/apikey",
                       passos=["Clique em “1. Abrir a página da chave” abaixo e entre com a sua conta Google "
                               "(é o Google AI Studio). Aceite os termos se for a primeira vez.",
                               "Clique em Criar chave de API e escolha um projeto (ou deixe o AI Studio criar um). "
                               "Não ligue faturamento: assim fica no plano grátis.",
                               "Copie a chave e cole no campo abaixo: o Estúdio testa e salva sozinho.",
                               "Voz (opcional): os mesmos nomes do Chirp (Charon, Kore, Fenrir...).",
                               "Estilo (opcional): escreva como a voz deve narrar, por exemplo “documentário de "
                               "mistério, voz grave, ritmo envolvente”. O Gemini segue a instrução.",
                               "Em Ajustes > Motor da voz, escolha “Gemini TTS”. A cota grátis é pequena (há relatos "
                               "de 10 pedidos por dia, e cada cena é um pedido): use para testar o tom e prefira o "
                               "Chirp para a leva diária.",
                               "No plano grátis o Google pode usar o texto enviado para melhorar o produto. Os "
                               "roteiros não têm dado pessoal, mas fica o aviso."],
                       custo="Cota grátis pequena (há relatos de 10 pedidos por dia)"),
              Conector("chatterbox", "Chatterbox (no seu PC)", "Voz aberta (licença MIT) que roda na placa de vídeo, "
                       "sem chave nem cota. Pode clonar a sua própria voz.", "embutido",
                       custo="Grátis; mais lento que os serviços"),
          ]),
    Grupo("midia", "Imagens e vídeos",
          "Busca clipes e fotos de licença livre para cada cena. Mídia gerada por IA, desenho e 3D são filtrados.", [
              Conector("pixabay", "Pixabay", "Clipes e fotos grátis, sem crédito obrigatório.", "chave",
                       chaves=[("PIXABAY_API_KEY", "Chave", True)], link="https://pixabay.com/api/docs/",
                       passos=["Crie a conta e copie a chave que aparece na página da API."],
                       custo="Grátis"),
              Conector("pexels", "Pexels", "Outro banco grátis; é consultado antes do Pixabay quando tem chave.",
                       "chave", chaves=[("PEXELS_API_KEY", "Chave", True)], link="https://www.pexels.com/api/",
                       custo="Grátis (novas chaves podem estar pausadas)"),
              Conector("proprios", "Arquivos próprios", "Imagem ou vídeo seu numa cena (campo “arquivo” do roteiro). "
                       "Tem prioridade sobre os bancos.", "embutido", custo="Grátis"),
          ]),
    Grupo("musica", "Música",
          "Trilha de fundo. Só entra música com licença livre registrada; nada de faixa comercial.", [
              Conector("trilhas", "Trilhas geradas", "Trilha animada ou de suspense criada pelo código, com tom e "
                       "andamento diferentes em cada vídeo.", "embutido", custo="Grátis, sem direitos autorais"),
              Conector("biblioteca", "Biblioteca própria", "Músicas em assets/musica/<tema>, liberadas em "
                       "licencas.csv (CC0, CC BY com crédito, YouTube Audio Library).", "embutido",
                       link="https://studio.youtube.com/channel/UC/music", custo="Grátis"),
              Conector("freesound", "Freesound", "Buscar trilhas CC0 por clima automaticamente.", "em_breve",
                       link="https://freesound.org/apiv2/apply"),
          ]),
    Grupo("roteiro", "Roteiros e pesquisa",
          "De onde vêm as ideias e os roteiros com fatos checados.", [
              Conector("claude", "Claude Code", "Pesquisa o nicho, acha os vídeos que bombaram e escreve roteiros com "
                       "fontes (/pesquisar-nicho, /escrever-roteiro, /titulo-thumb).", "servico",
                       link="https://claude.com/claude-code", custo="Conforme o seu plano do Claude"),
              Conector("ytdlp", "Pesquisa no YouTube (yt-dlp)", "Demanda, outliers e transcrições, sem chave.",
                       "embutido", custo="Grátis"),
          ]),
    Grupo("automacao", "Automação",
          "Quem dispara a postagem nos horários, com o PC ligado.", [
              Conector("agendador", "Agendador do Projeto Canais",
                       "Às 12h e às 19h (no fuso do público de cada canal), posta o próximo vídeo aprovado de cada "
                       "canal, um de cada vez, mesmo com o Estúdio fechado. Também lê os comentários a cada 3 horas, "
                       "aprende com o que funcionou às 20h e roda as rotinas de madrugada.",
                       "embutido",
                       passos=["O Estúdio liga sozinho ao abrir (uma tarefa do sistema, sem janela).",
                               "À mão: python -m darkops agendador --instalar"],
                       custo="Grátis (roda no seu PC)"),
          ]),
]


def _env() -> dict:
    valores = {}
    arquivo = config.RAIZ / ".env"
    if arquivo.exists():
        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                if v.strip():
                    valores[k.strip()] = v.strip()
    return valores


def _liberadas() -> int:
    try:
        from ..musica import _liberadas
        return len(_liberadas())
    except Exception:
        return 0


def estado(c: Conector, perfil, conexoes: dict, automacao: dict | None = None) -> tuple[str, str]:
    """(situação, texto curto) de um conector para este perfil."""
    env = _env()
    if c.tipo == "em_breve":
        return EM_BREVE, "em breve"
    if c.id == "youtube":
        teste = conexoes.get("youtube")
        if teste:
            return (OK, f"conectado: {teste['texto']}") if teste["ok"] else (FALTA, "erro: reconecte")
        return (OK, "conectado (não testado)") if perfil.token_youtube.exists() else (FALTA, "não conectado")
    if c.id == "instagram":
        teste = conexoes.get("instagram")
        if teste:
            return (OK, "conectado") if teste["ok"] else (FALTA, "erro: token vencido?")
        return (OK, "token salvo (não testado)") if perfil.token_instagram.exists() else (FALTA, "não conectado")
    if c.tipo == "chave":
        if all(env.get(k) for k, _, _ in c.chaves[:1]):
            return OK, "configurada"
        return (OPCIONAL, "opcional") if c.id in ("elevenlabs", "pexels") else (FALTA, "falta a chave")
    if c.id == "piper":
        modelos = list((config.RAIZ / "assets" / "vozes").glob("*.onnx"))
        return (OPCIONAL, "instalada (sem garantia comercial)") if modelos else (OPCIONAL, "opcional")
    if c.id == "edge":
        return OPCIONAL, "opcional (sem contrato comercial)"
    if c.id == "biblioteca":
        n = _liberadas()
        return (OK, f"{n} faixa{'s' if n != 1 else ''} liberada{'s' if n != 1 else ''}") if n else (OPCIONAL, "vazia")
    if c.id == "claude":
        return (OK, "instalado") if shutil.which("claude") else (OPCIONAL, "não encontrado")
    if c.id == "agendador":  # automacao = agendador.situacao()
        automacao = automacao or {}
        if automacao.get("n8n"):
            return OPCIONAL, "o n8n antigo ainda posta: troque pelo agendador"
        if automacao.get("tarefa"):
            return OK, "ligado, com o Estúdio aberto ou fechado"
        return OPCIONAL, "só com o Estúdio aberto: ligue a tarefa do sistema"
    return SEMPRE, "sempre disponível"


def resumo(perfil, conexoes: dict, automacao: dict | None = None) -> list[dict]:
    """Por grupo: quantos estão prontos e se falta algo essencial (para o card do Início)."""
    saida = []
    for g in GRUPOS:
        estados = [estado(c, perfil, conexoes, automacao) for c in g.conectores if c.tipo != "em_breve"]
        prontos = sum(1 for s, _ in estados if s in (OK, SEMPRE))
        essencial = {"publicacao": ("youtube", "instagram"), "voz": ("azure",),
                     "midia": ("pixabay", "pexels"), "automacao": ("agendador",)}.get(g.id)
        if essencial:
            situacoes = {c.id: estado(c, perfil, conexoes, automacao)[0] for c in g.conectores}
            # o agendador só com o Estúdio aberto (ou o n8n antigo postando) não é falta: a postagem sai
            aceitos = (OK, SEMPRE, OPCIONAL) if g.id == "automacao" else (OK, SEMPRE)
            alguma = any(situacoes.get(x) in aceitos for x in essencial)
            todas = all(situacoes.get(x) in (OK, SEMPRE) for x in essencial)
            nivel = OK if (todas if g.id == "publicacao" else alguma) else FALTA
        else:
            nivel = OK
        saida.append({"grupo": g, "prontos": prontos, "total": len(estados), "nivel": nivel})
    return saida
