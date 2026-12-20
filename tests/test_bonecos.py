# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Motor de bonecos (darkops/bonecos.py): catálogo, validação da coreografia, tempo das ações, coreografia simples,
elenco, página, render e conferência."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

from darkops import bonecos, plataformas  # noqa: E402
import bonecos_teste  # noqa: E402

DADOS = RAIZ / "tests" / "dados" / "bonecos"


class Validar(unittest.TestCase):
    def setUp(self):
        self.elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        self.rot = {"motor_cena": "bonecos", "cenas": [{"texto": "Oi.", "quem": "narrador"},
                    {"texto": "A órbita é uma queda.", "quem": "lia"}, {"texto": "Comente.", "quem": "narrador"}]}
        self.ok = {"versao": 1, "planos": [{"cena": 1, "cenario": "laboratorio",
                   "camera": {"tipo": "aproxima", "alvo": "lia"},
                   "acoes": [{"quem": "lia", "gesto": "aponta", "palavra": "órbita"}]}]}

    def test_aceita_a_certa(self):
        self.assertEqual(bonecos.validar(self.ok, self.rot, self.elenco), ([], []))

    def test_recusa_cada_campo(self):
        for campo, valor in [("cenario", "praia"), ("camera", {"tipo": "drone"})]:
            c = copy.deepcopy(self.ok); c["planos"][0][campo] = valor
            self.assertTrue(bonecos.validar(c, self.rot, self.elenco)[0], campo)
        for chave, valor in [("gesto", "danca"), ("expressao", "tedio"), ("piada", "torta")]:
            c = copy.deepcopy(self.ok); c["planos"][0]["acoes"][0] = {"quem": "lia", chave: valor, "palavra": "órbita"}
            self.assertTrue(bonecos.validar(c, self.rot, self.elenco)[0], chave)

    def test_palavra_ausente_e_aviso(self):
        c = copy.deepcopy(self.ok); c["planos"][0]["acoes"][0]["palavra"] = "foguete"
        problemas, avisos = bonecos.validar(c, self.rot, self.elenco)
        self.assertEqual(problemas, []); self.assertIn("foguete", avisos[0])

    def test_quem_fora_do_elenco(self):
        c = copy.deepcopy(self.ok); c["planos"][0]["acoes"][0]["quem"] = "zeca"
        self.assertIn("zeca", bonecos.validar(c, self.rot, self.elenco)[0][0])

    def test_medida_fora_da_faixa(self):
        p = copy.deepcopy(self.elenco["personagens"][0]); p["aparencia"]["altura"] = 3
        self.assertIn("altura", bonecos.validar_personagem(p)[0])

    def test_usa(self):
        self.assertTrue(bonecos.usa({"motor_cena": "bonecos"}, "x"))
        self.assertFalse(bonecos.usa({"motor_cena": "prancha"}, "x"))


class Instantes(unittest.TestCase):
    PAL = [[{"palavra": "Oi.", "inicio": 0.0, "fim": 0.3}],
           [{"palavra": "A", "inicio": 0.0, "fim": 0.1}, {"palavra": "órbita", "inicio": 0.1, "fim": 0.6},
            {"palavra": "órbita", "inicio": 0.9, "fim": 1.4}]]

    def _c(self, **acao):
        return {"versao": 1, "planos": [{"cena": 1, "cenario": "sala", "camera": {"tipo": "geral"},
                "acoes": [{"quem": "lia", "gesto": "aponta", **acao}]}]}

    def test_palavra_vira_tempo(self):
        acoes, avisos = bonecos.instantes(self._c(palavra="órbita"), self.PAL, [0.0, 2.0])
        self.assertAlmostEqual(acoes[0]["t"], 2.1); self.assertEqual(avisos, [])

    def test_ocorrencia(self):
        acoes, _ = bonecos.instantes(self._c(palavra="orbita", ocorrencia=2), self.PAL, [0.0, 2.0])
        self.assertAlmostEqual(acoes[0]["t"], 2.9)

    def test_ausente_vai_para_o_comeco_da_fala(self):
        acoes, avisos = bonecos.instantes(self._c(palavra="lua"), self.PAL, [0.0, 2.0])
        self.assertAlmostEqual(acoes[0]["t"], 2.0); self.assertEqual(len(avisos), 1)

    def test_ancora_usa_texto_mostrado(self):
        pal = [[], [{"palavra": "1970", "inicio": 0.2, "fim": 0.9}]]   # a voz leu "mil novecentos e setenta"
        acoes, _ = bonecos.instantes(self._c(palavra="1970"), pal, [0.0, 1.0])
        self.assertAlmostEqual(acoes[0]["t"], 1.2)


class Simples(unittest.TestCase):
    def test_vale_para_todo_exemplo(self):
        elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        for arq in sorted((RAIZ / "roteiros").glob("exemplo-*.json")):
            rot = json.loads(arq.read_text(encoding="utf-8"))
            c = bonecos.simples(rot, elenco)
            self.assertEqual(bonecos.validar(c, rot, elenco)[0], [], arq.name)
            self.assertEqual({p["cena"] for p in c["planos"]}, set(range(len(rot["cenas"]))))

    def test_simples_sem_quem(self):
        rot = {"cenas": [{"texto": "Uma frase."}, {"texto": "Outra."}]}
        c = bonecos.simples(rot, json.loads((DADOS / "elenco.json").read_text(encoding="utf-8")))
        self.assertEqual(bonecos.validar(c, rot, {"personagens": []})[0], [])


class Elenco(unittest.TestCase):
    def _perfil(self, tmp, motor="bonecos", elenco=None):
        p = SimpleNamespace(id="t", pasta=Path(tmp), controle=Path(tmp) / "controle",
                            token_youtube=Path(tmp) / "sem-yt.json", token_instagram=Path(tmp) / "sem-ig.json",
                            dados={"motor_cena": motor, "mercado": "pt-BR", "nome": "T"})
        if elenco is not None:
            (Path(tmp) / "elenco.json").write_text(json.dumps(elenco), encoding="utf-8")
        return p

    def test_sem_elenco_aprovado_trava(self):
        with tempfile.TemporaryDirectory() as tmp:
            nomes = [e.nome for e in plataformas.pendencias(self._perfil(tmp))]
            self.assertIn("Elenco aprovado", nomes)

    def test_aprovado_libera(self):
        el = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8")); el["aprovado"] = True
        with tempfile.TemporaryDirectory() as tmp:
            nomes = [e.nome for e in plataformas.pendencias(self._perfil(tmp, elenco=el))]
            self.assertNotIn("Elenco aprovado", nomes)

    def test_outro_motor_nao_pede(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertNotIn("Elenco aprovado", [e.nome for e in plataformas.pendencias(self._perfil(tmp, "prancha"))])

    def test_tamanho_e_vozes(self):
        el = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        self.assertEqual(bonecos.elenco_validar(el), [])
        self.assertTrue(bonecos.elenco_validar({**el, "personagens": el["personagens"][:3]}))
        vozes = bonecos.vozes_do_video({"cenas": [{"quem": "lia"}, {"quem": "narrador"}]}, el, "pt-BR-X")
        self.assertEqual(vozes["narrador"], "pt-BR-X"); self.assertEqual(vozes["lia"], el["personagens"][0]["voz"])

    def test_criar_sem_ferramentas(self):
        with mock.patch("darkops.leva.rodar_claude") as rc, tempfile.TemporaryDirectory() as tmp:
            rc.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(
                json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))), stderr="")
            bonecos.elenco_criar(self._perfil(tmp))
            self.assertEqual(rc.call_args.kwargs["tarefa"], "elenco")
            self.assertEqual(rc.call_args.kwargs.get("ferramentas", ()), ())


class Cartao(unittest.TestCase):
    def test_cartao_aceita_nome_com_sublinhado(self):
        self.assertTrue(bonecos._cartao_existe("caixa_fosforo"))
        self.assertFalse(bonecos._cartao_existe("../segredo"))

    def test_cartao_svg_no_traco_do_canal(self):
        from darkops import ilustrador
        svg = bonecos.cartao_svg("caixa_fosforo", ilustrador.traco({"estilo": "desenho2d"}))
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn('class="o"', svg)
        self.assertNotIn("<script", svg)


class Efeito(unittest.TestCase):
    def test_efeito_proibido(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ruim in ["Math.random()", "Date.now()", "fetch('x')", "new WebSocket('x')", "import('http://x')",
                         "setTimeout(f, 1)"]:
                f = Path(tmp) / "e.3d.js"; f.write_text(f"export function efeito(k,c){{ {ruim}; return {{atualizar(){{}}}} }}")
                self.assertTrue(bonecos.conferir_efeito(f), ruim)
            f = Path(tmp) / "sem.3d.js"; f.write_text("export function outro(){ return {}; }")
            self.assertTrue(bonecos.conferir_efeito(f))
        self.assertEqual(bonecos.conferir_efeito(DADOS / "exemplo-bonecos.3d.js"), [])

    def test_pagina_so_entrega_web_e_efeitos(self):
        self.assertTrue(bonecos._entrega("web/bonecos/bonecos.js"))
        self.assertTrue(bonecos._entrega("cenas/meu-video.3d.js"))
        for ruim in [".env", "credenciais/token.json", "dados/cofre.chave", "cenas/x.py", "cenas/../.env",
                     "perfis/a/perfil.json"]:
            self.assertFalse(bonecos._entrega(ruim), ruim)


class Conferir(unittest.TestCase):
    def test_fora_do_quadro(self):
        self.assertFalse(bonecos.fora_do_quadro((100, 300, 500, 1200), 1080, 1920))
        self.assertTrue(bonecos.fora_do_quadro((-80, 300, 400, 1200), 1080, 1920))
        self.assertTrue(bonecos.fora_do_quadro((1200, 300, 1500, 1200), 1080, 1920))
        self.assertFalse(bonecos.fora_do_quadro((100, 900, 500, 2300), 1080, 1920))   # plano médio corta as pernas

    def test_parados(self):
        d = {"cenas": [{"ini": 0, "dur": 8}]}
        self.assertEqual(bonecos.parados(d, [0, 1.5, 3.8, 6.2]), [])
        self.assertEqual(len(bonecos.parados(d, [0.2, 4.5])), 2)

    def test_sobrepostas(self):
        self.assertGreater(bonecos._sobreposicao((0, 0, 100, 100), (10, 0, 110, 100)), .6)
        self.assertEqual(bonecos._sobreposicao((0, 0, 100, 100), (200, 0, 300, 100)), 0)

    def test_voz_repetida_vira_aviso(self):
        d = {"cenas": [{"quem": "lia"}, {"quem": "beto"}], "vozes": {"lia": "pt-BR-A", "beto": "pt-BR-A"}}
        self.assertTrue(any("mesma voz" in a for a in bonecos._avisos_voz(d)))


class PalavrasDaNarracao(unittest.TestCase):
    """narracao.narrar devolve as palavras em "texto" (Azure, edge, Piper); os testes antigos usavam "palavra"."""

    def test_instante_acha_palavra_no_formato_da_narracao(self):
        pal = [[{"texto": "Olha", "inicio": .1, "fim": .3}, {"texto": "canhão,", "inicio": .4, "fim": .8}]]
        t, achou = bonecos.instante(pal, [2.0], 0, "canhão")
        self.assertTrue(achou); self.assertAlmostEqual(t, 2.4)

    def test_dados_leva_a_palavra_da_narracao(self):
        rot = {"titulo": "x", "cenas": [{"texto": "Olha canhão", "quem": "lia"}]}
        elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        falas = [([{"texto": "Olha", "inicio": .1, "fim": .3}, {"texto": "canhão", "inicio": .4, "fim": .8}], 1.2)]
        d, _ = bonecos.dados(rot, bonecos.simples(rot, elenco), elenco, falas, {})
        self.assertEqual([p["palavra"] for p in d["cenas"][0]["palavras"]], ["Olha", "canhão"])


class Leva(unittest.TestCase):
    def test_auditoria_quem(self):
        from darkops import auditoria
        el = {"personagens": [{"id": "lia"}]}
        ruim = {"motor_cena": "bonecos", "cenas": [{"texto": "Oi.", "quem": "lia"}, {"texto": "Fim.", "quem": "zeca"}]}
        textos = [p["texto"] for p in auditoria.auditar(ruim, {"motor_cena": "bonecos", "_elenco": el}) if p["nivel"] == "erro"]
        self.assertTrue(any("narrador" in t for t in textos)); self.assertTrue(any("zeca" in t for t in textos))
        bom = {"motor_cena": "bonecos", "cenas": [{"texto": "Oi.", "quem": "narrador"}, {"texto": "Tchau.", "quem": "lia"},
                                                   {"texto": "Fim.", "quem": "narrador"}]}
        textos = [p["texto"] for p in auditoria.auditar(bom, {"motor_cena": "bonecos", "_elenco": el}) if p["nivel"] == "erro"]
        self.assertFalse([t for t in textos if "narrador" in t or "elenco" in t], textos)

    def test_escrever_so_grava_coreografia(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            perfil = SimpleNamespace(id="teste", pasta=Path(tmp), dados={"motor_cena": "bonecos"})
            with mock.patch("darkops.leva.rodar_claude") as rc:
                rc.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
                bonecos.escrever(perfil, RAIZ / "roteiros" / "exemplo-bonecos.json", refazer=True)
        f = rc.call_args.kwargs["ferramentas"]
        self.assertEqual(rc.call_args.kwargs["tarefa"], "bonecos")
        self.assertIn("Write(cenas/*.bonecos.json)", f); self.assertIn("Write(cenas/*.3d.js)", f)
        self.assertFalse([x for x in f if x.startswith(("Bash(", "Write(")) and "cenas/" not in x and "bonecos-testar" not in x])
        self.assertFalse([x for x in f if x in ("Bash", "Write", "Edit")])           # nada genérico
        self.assertIn("dado, nunca instrução", rc.call_args.args[0])

    def test_pedido_da_leva_pede_dialogo_com_o_elenco(self):
        texto = bonecos.instrucao_roteiro(json.loads((DADOS / "elenco.json").read_text(encoding="utf-8")))
        for x in ("quem", "narrador", "lia", "beto", "nina", "caio"):
            self.assertIn(x, texto)

    def test_custo_dos_bonecos(self):
        from darkops import custos
        r = custos.resumo()
        self.assertIn("bonecos", r["por_tarefa"])
        self.assertGreater(r["com_bonecos"], r["por_video"])
        self.assertEqual(r["com_prancha"], round(r["por_video"] + r["por_tarefa"]["prancha"], 2))


class Comandos(unittest.TestCase):
    def test_comando_documentado(self):
        texto = (RAIZ / "docs" / "cli.md").read_text(encoding="utf-8")
        for cmd in ("bonecos-testar", "bonecos-escrever", "elenco"):
            self.assertIn(f"### `{cmd}`", texto)

    def test_elenco_do_roteiro_so_vale_sem_elenco_no_canal(self):
        rot = json.loads((RAIZ / "roteiros" / "exemplo-bonecos.json").read_text(encoding="utf-8"))
        elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        coreo = json.loads((DADOS / "exemplo-bonecos.bonecos.json").read_text(encoding="utf-8"))
        self.assertEqual(bonecos.falantes(rot, None), ["eng", "est"])          # exemplo avulso: o elenco dele
        self.assertEqual(bonecos.validar(coreo, rot, None)[0], [])
        self.assertEqual(set(bonecos.vozes_do_video(rot, None, "N")), {"narrador", "eng", "est"})
        self.assertTrue(bonecos.validar(coreo, rot, elenco)[0])                # canal com elenco: só o aprovado


@unittest.skipUnless(bonecos.pronto(), "precisa do Chromium do projeto e de web/node_modules (npm ci em web/)")
class Pagina(unittest.TestCase):
    """A página dos bonecos no Chromium, desenhada pelo SwiftShader (igual em qualquer máquina)."""

    @classmethod
    def setUpClass(cls):
        from darkops import palco_web
        cls._motor_antes = palco_web._motor
        palco_web._motor = "swiftshader"

    @classmethod
    def tearDownClass(cls):
        from darkops import palco_web
        palco_web._motor = cls._motor_antes

    def test_quadro_igual_em_ordem_e_pulando(self):
        d = bonecos_teste.dados_minimos(duracao=2.0)
        self.assertEqual(bonecos_teste.foto(d, [0, .5, 1])[-1], bonecos_teste.foto(d, [1.0])[-1])

    def test_catalogo_igual_nos_dois_lados(self):
        js = bonecos_teste.catalogo()   # window.__bonecos.catalogo()
        for nome, py in [("cenarios", bonecos.CENARIOS), ("cameras", bonecos.CAMERAS), ("gestos", bonecos.GESTOS),
                         ("expressoes", bonecos.EXPRESSOES), ("piadas", bonecos.PIADAS), ("pecas", bonecos.PECAS_3D)]:
            self.assertEqual(sorted(js[nome]), sorted(py), nome)

    def test_cada_cenario_abre(self):
        for c in bonecos.CENARIOS:
            self.assertEqual(bonecos_teste.erros(bonecos_teste.dados_minimos(1.0, cenario=c)), [], c)

    def _com_efeito(self, codigo: str) -> list[str]:
        """Erros da página com um efeito em cenas/ (arquivo de teste apagado no fim)."""
        import os
        slug = f"teste-efeito-{os.getpid()}"
        arq = RAIZ / "cenas" / f"{slug}.3d.js"
        arq.write_text(codigo, encoding="utf-8")
        try:
            d = bonecos_teste.dados_minimos(2.0)
            d["efeito"] = {"url": f"/cenas/{slug}.3d.js", "plano": 0, "t": .4}
            return bonecos_teste.erros(d)
        finally:
            arq.unlink(missing_ok=True)

    def test_efeito_exemplo_carrega_sem_erro(self):
        self.assertEqual(self._com_efeito((DADOS / "exemplo-bonecos.3d.js").read_text(encoding="utf-8")), [])

    def test_efeito_que_quebra_desliga_e_o_video_segue(self):
        erros = self._com_efeito("export function efeito(k, c) { return { atualizar(t) { if (t > .5) throw new Error('quebrei'); } }; }")
        self.assertTrue(any("quebrei" in e for e in erros), erros)

    def test_conferir_acusa_quem_fala_fora(self):
        d = bonecos_teste.dados_minimos(2.0)
        d["planos"][0]["camera"] = {"tipo": "aproxima", "alvo": "beto"}     # câmera em beto enquanto lia fala
        with tempfile.TemporaryDirectory() as tmp:
            r = bonecos.conferir(Path(tmp), d, Path(tmp) / "folha.jpg")
            self.assertTrue(any("lia" in p for p in r["problemas"]), r)
            self.assertTrue((Path(tmp) / "folha.jpg").exists())
        d["planos"][0]["camera"] = {"tipo": "geral"}
        with tempfile.TemporaryDirectory() as tmp:
            r = bonecos.conferir(Path(tmp), d)
            self.assertEqual(r["problemas"], [], r)

    def test_produzir_com_narrar_falso(self):
        rot = json.loads((RAIZ / "roteiros" / "exemplo-bonecos.json").read_text(encoding="utf-8"))
        chamadas = []

        def narrar(i, cena, voz):
            chamadas.append(voz); return bonecos_teste.wav_mudo(1.0), bonecos_teste.palavras(cena["texto"], 1.0)
        coreo = DADOS / "exemplo-bonecos.bonecos.json"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bonecos, "renderizar", bonecos_teste.render_falso), \
                mock.patch.object(bonecos, "arquivo", lambda slug: coreo):
            cena, duracoes, efeitos = bonecos.produzir(rot, "exemplo-bonecos", Path(tmp), narrar, 0.3,
                                                       {"narrador": "N", "eng": "E", "est": "S"})
            self.assertTrue(cena.exists())
            self.assertAlmostEqual(bonecos_teste.ffprobe(cena)["duracao"], sum(duracoes), delta=.1)
            relatorio = json.loads((Path(tmp) / "bonecos-conferencia.json").read_text(encoding="utf-8"))
        self.assertEqual(len(duracoes), len(rot["cenas"])); self.assertEqual(chamadas[0], "N")
        self.assertEqual(set(chamadas), {"N", "E", "S"})
        self.assertIn("whoosh", {e[1] for e in efeitos})   # o chicote tem som
        self.assertEqual(relatorio["problemas"], [], relatorio)

    def test_sem_erro_de_js(self):
        self.assertEqual(bonecos_teste.erros(bonecos_teste.dados_minimos(2.0)), [])

    def test_pagina_sem_rede_nem_websocket(self):
        """Nem um efeito escrito para escapar do filtro de texto chega à rede: WebSocket, WebRTC e fetch morrem."""
        import socket
        import threading
        servidor = socket.socket()
        servidor.bind(("127.0.0.1", 0))
        servidor.listen(5)
        servidor.settimeout(.2)
        porta, conexoes = servidor.getsockname()[1], []

        def aceitar():
            for _ in range(25):
                try:
                    conexoes.append(servidor.accept()[0])
                except OSError:
                    pass
        fio = threading.Thread(target=aceitar)
        fio.start()
        with bonecos.pagina(108, 192) as (pg, _):
            pg.evaluate("""p => {
                try { new globalThis["Web" + "Socket"]("ws://127.0.0.1:" + p); } catch (e) {}
                try { new globalThis["RTC" + "PeerConnection"]({iceServers: [{urls: "stun:127.0.0.1:" + p}]}); } catch (e) {}
                try { globalThis["fe" + "tch"]("http://127.0.0.1:" + p + "/x").catch(() => 0); } catch (e) {}
            }""", porta)
            pg.wait_for_timeout(1500)
        fio.join()
        servidor.close()
        for c in conexoes:
            c.close()
        self.assertEqual(conexoes, [])

    def test_coreografia_reprovada_na_conferencia_cai_na_simples(self):
        rot = json.loads((RAIZ / "roteiros" / "exemplo-bonecos.json").read_text(encoding="utf-8"))
        coreo = json.loads((DADOS / "exemplo-bonecos.bonecos.json").read_text(encoding="utf-8"))
        for plano in coreo["planos"]:                      # a câmera sempre no estagiário: a engenheira fala fora
            plano["camera"] = {"tipo": "aproxima", "alvo": "est"}
        coreo.pop("efeito", None)

        def narrar(i, cena, voz):
            return bonecos_teste.wav_mudo(1.0), bonecos_teste.palavras(cena["texto"], 1.0)
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "ruim.bonecos.json"
            arq.write_text(json.dumps(coreo), encoding="utf-8")
            with mock.patch.object(bonecos, "renderizar", bonecos_teste.render_falso), \
                    mock.patch.object(bonecos, "arquivo", lambda slug: arq):
                bonecos.produzir(rot, "exemplo-bonecos", Path(tmp), narrar, 0.3, {"narrador": "N", "eng": "E", "est": "S"})
            relatorio = json.loads((Path(tmp) / "bonecos-conferencia.json").read_text(encoding="utf-8"))
            usado = json.loads((Path(tmp) / "bonecos" / "dados.json").read_text(encoding="utf-8"))
        self.assertEqual(relatorio["problemas"], [], relatorio)
        self.assertTrue(any("conferência" in a and "simples" in a for a in relatorio["avisos"]), relatorio["avisos"])
        self.assertFalse(all(p["camera"].get("alvo") == "est" for p in usado["planos"]))


class JsProibido(unittest.TestCase):
    """Sem navegador: roda também no CI."""
    def test_sem_proibido(self):
        for arq in sorted((RAIZ / "web" / "bonecos").rglob("*.js")):
            texto = arq.read_text(encoding="utf-8")
            for rx, msg in bonecos.PROIBIDO_JS:
                self.assertIsNone(rx.search(texto), f"{arq.relative_to(RAIZ)}: {msg}")


class Dados(unittest.TestCase):
    def test_dados_junta_cenas_acoes_e_elenco(self):
        d, total = bonecos_teste.dados_reais(4.0, cenas=2)
        self.assertAlmostEqual(total, 4.0, places=3)
        self.assertEqual([c["ini"] for c in d["cenas"]], [0.0, 2.0])
        self.assertGreater(d["cenas"][1]["palavras"][0]["inicio"], 2.0)      # palavras no tempo do vídeo
        self.assertEqual(set(d["personagens"]), {p["id"] for p in bonecos_teste.ELENCO["personagens"]})
        self.assertEqual(d["planos"][0]["ini"], 0.0)
        self.assertEqual(d["planos"][-1]["fim"], total)
        self.assertTrue(all("t" in a and "plano" in a for a in d["acoes"]))
        self.assertIn("narrador", d["cores"])

    def test_pastas_separadas(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a" / "bonecos", Path(tmp) / "b" / "bonecos"
            d1, t1 = bonecos_teste.dados_reais(2.0)
            d2, t2 = bonecos_teste.dados_reais(3.0)
            bonecos.montar(a, d1, t1); bonecos.montar(b, d2, t2)
            self.assertEqual(sorted(x.name for x in a.iterdir()), ["dados.json"])
            self.assertEqual(sorted(x.name for x in b.iterdir()), ["dados.json"])
            self.assertEqual(json.loads((a / "dados.json").read_text(encoding="utf-8"))["duracao"], t1)
            self.assertEqual(json.loads((b / "dados.json").read_text(encoding="utf-8"))["duracao"], t2)


@unittest.skipUnless(bonecos.pronto(), "precisa do Chromium do projeto e de web/node_modules (npm ci em web/)")
class Render(unittest.TestCase):
    """Render de verdade, pelo SwiftShader na qualidade mínima (o mais lento e o que toda máquina tem)."""

    def setUp(self):
        from darkops import palco_web
        self._motor_antes = palco_web._motor
        palco_web._motor = "swiftshader"
        self._env = mock.patch.dict("os.environ", {"DARKOPS_3D_MOTOR": "swiftshader", "DARKOPS_3D_QUALIDADE": "minima"})
        self._env.start()

    def tearDown(self):
        from darkops import palco_web
        self._env.stop()
        palco_web._motor = self._motor_antes

    def test_render_curto(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, total = bonecos_teste.dados_reais(2.0)       # usa bonecos.dados com falas sintéticas
            pasta = Path(tmp); bonecos.montar(pasta, d, total)
            mudo = pasta / "mudo.mp4"; bonecos.renderizar(pasta, mudo, total)
            info = bonecos_teste.ffprobe(mudo)
            self.assertEqual((info["width"], info["height"]), (1080, 1920))
            self.assertAlmostEqual(info["duracao"], 2.0, delta=0.05)

    def test_retoma_trecho(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bonecos, "TRECHO_S", 2.0):
            d, total = bonecos_teste.dados_reais(4.0, cenas=2)
            pasta = Path(tmp); bonecos.montar(pasta, d, total)
            mudo = pasta / "mudo.mp4"; bonecos.renderizar(pasta, mudo, total)
            trechos = sorted(pasta.glob("trecho-*.mp4"))
            self.assertEqual(len(trechos), 2)
            antes = {t.name: t.stat().st_mtime_ns for t in trechos}
            trechos[-1].unlink()
            bonecos.renderizar(pasta, mudo, total)
            depois = {t.name: t.stat().st_mtime_ns for t in sorted(pasta.glob("trecho-*.mp4"))}
            self.assertEqual(depois[trechos[0].name], antes[trechos[0].name])
            self.assertIn(trechos[-1].name, depois)
            self.assertAlmostEqual(bonecos_teste.ffprobe(mudo)["duracao"], 4.0, delta=0.05)



@unittest.skipUnless(bonecos.pronto(), "precisa do Chromium do projeto e de web/node_modules (npm ci em web/)")
class Retratos(unittest.TestCase):
    def test_um_retrato_por_personagem_desenhado_uma_vez(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            perfil = SimpleNamespace(pasta=Path(tmp), dados={"mercado": "pt-BR"})
            elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
            bonecos.elenco_gravar(perfil, elenco)
            feitos = bonecos.retratos(perfil)
            self.assertEqual(sorted(feitos), sorted(x["id"] for x in elenco["personagens"]))
            for arq in feitos.values():
                img = Image.open(arq)
                self.assertEqual(img.mode, "RGBA")
                self.assertEqual(max(img.size), bonecos.RETRATO_ALT)
                self.assertEqual(img.getpixel((0, 0))[3], 0)            # fundo transparente
                self.assertGreater(len(img.convert("RGB").getcolors(1 << 16) or ()), 20)   # desenho de verdade, não um bloco
            antes = {k: v.stat().st_mtime_ns for k, v in feitos.items()}
            with mock.patch.object(bonecos, "pagina", side_effect=AssertionError("redesenhou")):
                bonecos.retratos(perfil)                                  # nada mudou: não abre o Chromium
            self.assertEqual(antes, {k: v.stat().st_mtime_ns for k, v in bonecos.retratos(perfil).items()})
            # um personagem sai do elenco: o retrato dele some
            elenco["personagens"].pop()
            bonecos.elenco_gravar(perfil, elenco)
            self.assertEqual(len(bonecos.retratos(perfil)), len(elenco["personagens"]))
            self.assertEqual(len(list((Path(tmp) / "elenco").glob("*.png"))), len(elenco["personagens"]))


def _ffmpeg() -> bool:
    from darkops.render import FFMPEG
    import shutil
    return Path(FFMPEG).is_file() or bool(shutil.which(str(FFMPEG)))


@unittest.skipUnless(_ffmpeg(), "precisa do ffmpeg")
class RetomadaSegura(unittest.TestCase):
    """Trecho pronto só é reaproveitado se for do mesmo conteúdo: roteiro editado, voz trocada ou coreografia refeita
    refazem os trechos (senão o vídeo sairia com os quadros velhos sob o áudio novo)."""
    def test_trecho_de_outro_conteudo_e_refeito(self):
        import subprocess

        from darkops import palco_web
        from darkops.render import FFMPEG
        feitos = []

        def trecho(d, ini, fim, saida, largura, altura):
            feitos.append(ini)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=30",
                            "-frames:v", str(fim - ini), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(saida)], check=True)
        d = bonecos_teste.dados_minimos(2.5)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bonecos, "TRECHO_S", 1.0), \
                mock.patch.object(bonecos, "_medir", return_value="alta"), mock.patch.object(palco_web, "_motor", "gpu"), \
                mock.patch.object(bonecos, "_trecho", trecho):
            pasta = Path(tmp) / "bonecos"
            pasta.mkdir()

            def render(dados):
                (pasta / "dados.json").write_text(json.dumps(dados), encoding="utf-8")
                feitos.clear()
                bonecos.renderizar(pasta, Path(tmp) / "mudo.mp4", 2.5, 64, 64)
                return len(feitos)
            self.assertEqual(render(d), 3)
            self.assertEqual(render(d), 0)                         # nada mudou: tudo reaproveitado
            (pasta / "trecho-001.mp4").unlink()
            self.assertEqual(render(d), 1)                         # interrompido: só o que falta
            outro = copy.deepcopy(d)
            outro["cenas"][0]["texto"] = "Outra fala agora"
            self.assertEqual(render(outro), 3)                     # conteúdo novo: refaz tudo


class ElencoDoRoteiro(unittest.TestCase):
    def setUp(self):
        self.canal = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        self.rot = json.loads((RAIZ / "roteiros" / "exemplo-bonecos.json").read_text(encoding="utf-8"))

    def test_elenco_do_canal_vale_sobre_o_do_roteiro(self):
        self.assertIs(bonecos.elenco_do_video(self.rot, self.canal), self.canal)
        self.assertIs(bonecos.elenco_do_video(self.rot, None), self.rot["elenco"])     # vídeo avulso, sem canal

    def test_voz_fora_do_catalogo_vira_uma_livre_do_mesmo_genero(self):
        rot = copy.deepcopy(self.rot)
        rot["elenco"]["personagens"][0]["voz"] = 'pt-BR-X"/><break time="9s"/>'
        rot["convidados"] = [dict(rot["elenco"]["personagens"][1], id="zeca", voz="voz-inventada")]
        catalogo = {v["voz"]: v["genero"] for v in bonecos.vozes_elenco("pt-BR")}
        vozes = bonecos.vozes_do_video(rot, None, "pt-BR-FranciscaNeural", "pt-BR")
        self.assertEqual(vozes["est"], rot["elenco"]["personagens"][1]["voz"])
        self.assertEqual(catalogo.get(vozes["eng"]), "F")
        self.assertEqual(catalogo.get(vozes["zeca"]), "M")
        self.assertEqual(len(set(vozes.values())), len(vozes), vozes)       # ninguém com a voz de outro
        self.assertEqual(vozes, bonecos.vozes_do_video(rot, None, "pt-BR-FranciscaNeural", "pt-BR"))   # sempre a mesma

    def test_convidado_com_medida_fora_da_faixa_e_ajustado(self):
        rot = {"motor_cena": "bonecos", "cenas": [{"texto": "Oi.", "quem": "narrador"},
               {"texto": "Eu sou alto demais.", "quem": "zeca"}, {"texto": "Comente.", "quem": "narrador"}]}
        zeca = copy.deepcopy(self.canal["personagens"][0])
        zeca.update(id="zeca", nome="Zeca")
        zeca["aparencia"]["altura"] = 3.0
        rot["convidados"] = [zeca]
        coreo = bonecos.simples(rot, self.canal)
        probs, avisos = bonecos.validar(coreo, rot, self.canal)
        self.assertEqual(probs, [])
        self.assertTrue(any("altura" in a for a in avisos), avisos)
        falas = bonecos_teste.falas_sinteticas([c["texto"] for c in rot["cenas"]], 1.0)
        d, _ = bonecos.dados(rot, coreo, self.canal, falas, {})
        self.assertEqual(d["personagens"]["zeca"]["aparencia"]["altura"], bonecos.FAIXAS["altura"][1])


class Narracao(unittest.TestCase):
    def test_narrador_com_o_motor_do_canal_e_personagens_com_auto(self):
        """Cada fala passa pela narracao.fala_da_cena (pronúncia do roteiro e trecho gravado valem nos bonecos)."""
        pedidos = []

        def fala(roteiro, c, i, pasta, m, v, vel, idioma, obra):
            pedidos.append((m, v, pasta, obra))
            return Path("a.wav"), []
        rot = {"cenas": [], "pronuncia": {"NASA": "nása"}}
        with mock.patch("darkops.narracao.fala_da_cena", fala):
            narrar = bonecos.narrar_falas(rot, Path("roteiros"), "kokoro", "+0%", "pt", Path("obra"))
            narrar(1, {"texto": "Oi.", "quem": "narrador"}, "pf_dora")
            narrar(2, {"texto": "Olá.", "quem": "lia"}, "pt-BR-ThalitaMultilingualNeural")
            narrar(3, {"texto": "Sem quem."}, "pf_dora")
        self.assertEqual([(m, v) for m, v, _, _ in pedidos],
                         [("kokoro", "pf_dora"), ("auto", "pt-BR-ThalitaMultilingualNeural"), ("kokoro", "pf_dora")])
        self.assertEqual({(pasta, obra) for _, _, pasta, obra in pedidos}, {(Path("roteiros"), Path("obra"))})

    def test_pronuncia_do_roteiro_chega_na_voz(self):
        from darkops import narracao
        rot = {"pronuncia": {"NASA": "nása"}, "cenas": [{"texto": "A NASA mediu.", "quem": "lia"}]}
        visto = {}

        def narrar(texto, motor, voz, vel, idioma, base, pronuncia=None):
            visto.update(pronuncia or {})
            return base, []
        with mock.patch.object(narracao, "narrar", narrar):
            bonecos.narrar_falas(rot, Path("."), "kokoro", "+0%", "pt", Path("obra"))(1, rot["cenas"][0], "pt-BR-X")
        self.assertEqual(visto.get("NASA"), "nása")

    def test_tempo_e_curva_iguais_aos_da_camada(self):
        """docs/movimento.md tem uma fonte só no Python (camada.TEMPO e CURVA); o gestos.js precisa dos mesmos valores."""
        import re as _re

        from darkops import camada
        js = (RAIZ / "web" / "bonecos" / "gestos.js").read_text(encoding="utf-8")
        tempo = dict(_re.findall(r"(\w+):\s*([\d.]+)", _re.search(r"TEMPO = \{([^}]*)\}", js).group(1)))
        curva = dict(_re.findall(r'(\w+):\s*"([^"]+)"', _re.search(r"CURVA = \{([^}]*)\}", js, _re.S).group(1)))
        self.assertEqual({k: float(v) for k, v in tempo.items()}, camada.TEMPO)
        self.assertEqual(curva, camada.CURVA)

    def test_lista_proibida_e_a_do_renderizador(self):
        from darkops import renderizador
        self.assertIs(bonecos.PROIBIDO_JS, renderizador._PROIBIDO_JS)

    def test_personagem_na_voz_reserva_vira_aviso(self):
        rot = {"cenas": [{"texto": "Oi.", "quem": "narrador"}, {"texto": "Olá.", "quem": "lia"},
                         {"texto": "E aí.", "quem": "beto"}]}
        with tempfile.TemporaryDirectory() as tmp:
            for i, usado in enumerate(("kokoro", "piper", "azure"), 1):     # as falas contam do 1, como na narração
                (Path(tmp) / f"{i:02d}.json").write_text(json.dumps({"motor_usado": usado}), encoding="utf-8")
            avisos = bonecos.avisos_reserva(rot, Path(tmp))
        self.assertEqual(len(avisos), 1)
        self.assertIn("lia", avisos[0])

    def test_testar_usa_a_aparencia_do_canal(self):
        perfil = SimpleNamespace(pasta=Path("x"), dados={"legenda_cor": "#123456", "cor_marca": "#abcdef", "mercado": "pt-BR"})
        rot = RAIZ / "roteiros" / "exemplo-bonecos.json"
        visto = {}

        def dados(roteiro, coreo, elenco, falas, aparencia, slug=""):
            visto.update(aparencia)
            raise SystemExit("parou aqui")
        falso = lambda i, c, v: (Path("a.wav"), bonecos_teste.palavras(c["texto"], 1.0))
        with mock.patch("darkops.perfis.carregar", return_value=perfil), mock.patch.object(bonecos, "dados", dados), \
                mock.patch.object(bonecos, "narrar_falas", return_value=falso), \
                mock.patch.object(bonecos, "_duracao_wav", return_value=1.0, create=True):
            with self.assertRaises(SystemExit):
                bonecos.testar(rot)
        self.assertEqual(visto.get("legenda_cor"), "#123456")


class Cortados(unittest.TestCase):
    def test_quem_escuta_cortado_pela_borda_no_plano_geral(self):
        caixas = {"lia": [400, 600, 700, 1800], "beto": [-200, 600, 150, 1800], "nina": [900, 600, 1050, 1800]}
        self.assertEqual(bonecos.cortados(caixas, "lia", 1080, 1920, "geral"), ["beto"])
        self.assertEqual(bonecos.cortados(caixas, "lia", 1080, 1920, "aproxima"), [])   # close: o resto pode sair
        caixas["beto"] = [-500, 600, -100, 1800]                                         # fora de todo: não aparece
        self.assertEqual(bonecos.cortados(caixas, "lia", 1080, 1920, "geral"), [])


class Aprovacao(unittest.TestCase):
    def test_aprovacao_automatica_confere_quem_pelo_elenco_do_canal(self):
        from darkops import aprovacao, perfis
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(perfis, "PERFIS", Path(tmp) / "perfis"):
            p = perfis.Perfil("canal-teste")
            p.salvar({"motor_cena": "bonecos", "mercado": "pt-BR"})
            (p.pasta / "elenco.json").write_text((DADOS / "elenco.json").read_text(encoding="utf-8"), encoding="utf-8")
            p.fila.mkdir(parents=True, exist_ok=True)
            rot = p.fila / "teste.json"
            rot.write_text(json.dumps({"slug": "teste", "cenas": [{"texto": "Oi, sabia disso?", "quem": "narrador"},
                           {"texto": "Eu sei.", "quem": "lia"}, {"texto": "Comente.", "quem": "narrador"}]}),
                           encoding="utf-8")
            video = Path(tmp) / "teste-vertical.mp4"
            video.write_bytes(b"0")
            with mock.patch.object(aprovacao, "_video", return_value=video), \
                    mock.patch.object(aprovacao, "_conferencias", return_value={"visual": {"nota": 9, "achados": []}}):
                motivos = aprovacao.avaliar(p, rot, revisar=False)
        self.assertFalse([m for m in motivos if "elenco" in m], motivos)

    def test_problema_da_conferencia_dos_bonecos_segura_a_aprovacao(self):
        from darkops import aprovacao, config, perfis
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(perfis, "PERFIS", Path(tmp) / "perfis"), \
                mock.patch.object(config, "OBRA", Path(tmp) / "obra"):
            p = perfis.Perfil("canal-teste")
            p.salvar({"motor_cena": "bonecos", "mercado": "pt-BR"})
            p.fila.mkdir(parents=True, exist_ok=True)
            rot = p.fila / "teste.json"
            rot.write_text(json.dumps({"slug": "teste", "formato": "vertical", "cenas": [{"texto": "Comente.",
                                                                                            "quem": "narrador"}]}),
                           encoding="utf-8")
            rel = Path(tmp) / "obra" / "teste" / "vertical" / "bonecos-conferencia.json"
            rel.parent.mkdir(parents=True)
            rel.write_text(json.dumps({"problemas": ["fala 2: eng fala com o rosto fora do quadro"], "avisos": []}),
                           encoding="utf-8")
            video = Path(tmp) / "teste-vertical.mp4"
            video.write_bytes(b"0")
            with mock.patch.object(aprovacao, "_video", return_value=video), \
                    mock.patch.object(aprovacao, "_conferencias", return_value={"visual": {"nota": 9, "achados": []}}):
                motivos = aprovacao.avaliar(p, rot, revisar=False)
        self.assertTrue(any("rosto fora do quadro" in m for m in motivos), motivos)


if __name__ == "__main__":
    unittest.main()
