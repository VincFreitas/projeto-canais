# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Abre as telas do Estúdio no Chromium, no Firefox e no WebKit (o motor do Safari) e confere: sem erro de script e
sem rolagem lateral em 320, 375, 768 e 1920 px e sem script bloqueado pela CSP. Motor que não estiver
instalado é pulado.

    python -m playwright install chromium firefox webkit   (no Linux: --with-deps)
    python tests/navegadores.py"""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TELAS = ["/", "/abertura", "/progresso", "/saude", "/configuracoes", "/sobre", "/perfis"]
# telas de um canal: abertas com um canal de demonstração numa pasta temporária (o elenco de teste dos bonecos)
TELAS_CANAL = ["/p/demonstracao/elenco"]
LARGURAS = [320, 375, 768, 1920]


def _canal_demonstracao(pasta: Path) -> None:
    import shutil

    from darkops import perfis
    with _pasta_perfis(pasta):
        p = perfis.Perfil("demonstracao")
        p.salvar({"nome": "Canal de Demonstração", "arroba": "@demonstracao", "motor_cena": "bonecos",
                  "mercado": "pt-BR", "plataformas": ["youtube"]})
        shutil.copyfile(Path(__file__).parent / "dados" / "bonecos" / "elenco.json", p.pasta / "elenco.json")


def _pasta_perfis(pasta: Path):
    from unittest import mock

    from darkops import perfis
    return mock.patch.object(perfis, "PERFIS", pasta)


def _nada():
    import contextlib
    return contextlib.nullcontext()


def main() -> int:
    import tempfile

    from playwright.sync_api import Error, sync_playwright
    from werkzeug.serving import make_server

    from darkops.estudio import app
    servidor = make_server("127.0.0.1", 0, app, threaded=True)
    porta = servidor.server_port
    import os
    os.environ["PORT"] = str(porta)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    falhas, testados = [], []
    temporaria = tempfile.TemporaryDirectory()
    demo = Path(temporaria.name) / "perfis"
    _canal_demonstracao(demo)
    with sync_playwright() as p:
        for nome in ("chromium", "firefox", "webkit"):
            try:
                nav = getattr(p, nome).launch()
            except Error as erro:
                print(f"{nome}: não instalado, pulado ({str(erro).splitlines()[0][:80]})")
                continue
            testados.append(nome)
            # os dois temas: sem escolha guardada o Estúdio segue o sistema (Automático)
            for largura, esquema in [(lg, es) for lg in LARGURAS for es in ("light", "dark")]:
                pg = nav.new_page(viewport={"width": largura, "height": 900}, color_scheme=esquema)
                rotulo = f"{nome} {largura}px {'escuro' if esquema == 'dark' else 'claro'}"
                erros = []
                pg.on("pageerror", lambda e, lista=erros: lista.append(str(e)))
                # script bloqueado pela CSP (onclick= esquecido, <script> sem nonce) aparece só no console
                pg.on("console", lambda m, lista=erros: lista.append(f"CSP: {m.text}") if m.type == "error" and (
                    "Content Security Policy" in m.text or "Content-Security-Policy" in m.text
                    or "Refused to" in m.text) else None)
                for tela in TELAS + TELAS_CANAL:
                    with _pasta_perfis(demo) if tela in TELAS_CANAL else _nada():
                        resposta = pg.goto(f"http://127.0.0.1:{porta}{tela}", wait_until="load")
                    if tela in TELAS_CANAL:   # com tudo aberto (a lista de vozes também tem de caber)
                        if not pg.evaluate("document.querySelectorAll('.elenco-pessoa').length"):
                            falhas.append(f"{rotulo} {tela}: a tela não mostrou o elenco")
                        pg.evaluate("document.querySelectorAll('details').forEach(d => { d.open = true; })")
                    if resposta and resposta.status >= 500:
                        falhas.append(f"{rotulo} {tela}: HTTP {resposta.status}")
                    lateral = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                    if lateral > 1:
                        falhas.append(f"{rotulo} {tela}: rolagem lateral de {lateral}px")
                    tema = pg.evaluate("document.documentElement.dataset.tema || ''")
                    if tela != "/abertura" and tema != ("escuro" if esquema == "dark" else "claro"):
                        falhas.append(f"{rotulo} {tela}: tema '{tema}' não segue o sistema")
                    if tela == "/abertura":  # ela entra sozinha no Início em 1,5 s e cortaria a próxima tela no meio
                        pg.goto("about:blank")
                falhas += [f"{rotulo}: erro de script: {e[:160]}" for e in erros]
                pg.close()
            nav.close()
    servidor.shutdown()
    temporaria.cleanup()
    print(f"motores testados: {', '.join(testados) or 'nenhum'}")
    print("\n".join(falhas) or "tudo certo")
    return 1 if falhas or not testados else 0


if __name__ == "__main__":
    sys.exit(main())
