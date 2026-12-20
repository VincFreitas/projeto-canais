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

    def test_elenco_do_roteiro_vale_no_lugar_do_canal(self):
        rot = json.loads((RAIZ / "roteiros" / "exemplo-bonecos.json").read_text(encoding="utf-8"))
        elenco = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
        self.assertEqual(bonecos.falantes(rot, elenco), ["eng", "est"])
        coreo = json.loads((DADOS / "exemplo-bonecos.bonecos.json").read_text(encoding="utf-8"))
        self.assertEqual(bonecos.validar(coreo, rot, elenco)[0], [])
        self.assertEqual(set(bonecos.vozes_do_video(rot, elenco, "N")), {"narrador", "eng", "est"})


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

    def test_sem_erro_de_js_e_sem_proibido(self):
        self.assertEqual(bonecos_teste.erros(bonecos_teste.dados_minimos(2.0)), [])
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


if __name__ == "__main__":
    unittest.main()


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
