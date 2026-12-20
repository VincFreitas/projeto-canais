# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Renderizador próprio (darkops/renderizador.py): composição HTML + GSAP em MP4, no lugar do HyperFrames."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from darkops import camada, renderizador as R  # noqa: E402

GSAP = camada.GSAP / "gsap.min.js"


def _composicao(pasta: Path, script: str, extra: str = "", largura: int = 160, altura: int = 96) -> Path:
    shutil.copy(GSAP, pasta / "gsap.min.js")
    (pasta / "index.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"><script src="gsap.min.js"></script>
<style>html,body{{margin:0;width:{largura}px;height:{altura}px;background:#000;overflow:hidden}}
#caixa{{position:absolute;left:0;top:30px;width:40px;height:40px;background:#f00}}
#aviso{{position:absolute;right:0;top:0;width:40px;height:20px;background:#0f0}}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="1">{extra}<div id="caixa"></div>
<div id="aviso" class="clip" data-start="0.5" data-duration="0.5"></div></div>
<script>const tl = gsap.timeline({{paused: true}}); {script} window.__timelines["main"] = tl; tl.seek(0);</script>
</body></html>""", encoding="utf-8")
    return pasta / "index.html"


class Estatico(unittest.TestCase):
    def test_conferencia_acusa_relogio_sorteio_e_letter_spacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "gsap.min.js").write_text("Math.random(); Date.now()", encoding="utf-8")  # o GSAP não conta
            (pasta / "anim.js").write_text('tl.to("#a", {letterSpacing: 4}); setTimeout(f, 10);', encoding="utf-8")
            (pasta / "index.html").write_text('<script src="gsap.min.js"></script><script src="anim.js"></script>'
                                              "<script>const x = Math.random();</script>", encoding="utf-8")
            achados = [msg for nome, codigo in R._scripts(pasta / "index.html")
                       for rx, msg in R._PROIBIDO_JS if rx.search(codigo)]
        self.assertEqual(len(achados), 3)
        self.assertTrue(any("Math.random" in a for a in achados))
        self.assertTrue(any("letterSpacing" in a for a in achados))
        self.assertTrue(any("fora da timeline" in a for a in achados))

    def test_camada_da_cena_passa_na_conferencia_estatica(self):
        texto = camada._html("base.mp4", [{"texto": "um", "inicio": 0.1, "fim": 0.4}], 2.0, 1080, 1920, 1,
                                  cor="#FFE500", fonte="Arial Black", semente="x", etiqueta="DOSSIÊ", titulo=["TITULO"],
                                  destaque=("12 mil", 1.0), termo=("termo", 0.5), selo=("ok", "bom", 1.2),
                                  rotulos=[("peça", .5, .4, .8)], maximo=3, baixo=False, pixel=0, entrada=True)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "index.html").write_text(texto, encoding="utf-8")
            achados = [msg for _, codigo in R._scripts(Path(tmp) / "index.html") for rx, msg in R._PROIBIDO_JS
                       if rx.search(codigo)]
        self.assertEqual(achados, [])

    def test_runtime_da_prancha_passa_na_conferencia_estatica(self):
        codigo = (RAIZ / "web" / "prancha" / "prancha.js").read_text(encoding="utf-8")
        self.assertEqual([msg for rx, msg in R._PROIBIDO_JS if rx.search(codigo)], [])

    def test_video_de_fundo_vira_img_antes_de_abrir(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "base.mp4").write_bytes(b"x")
            (pasta / "index.html").write_text('<div id="camera"><video id="base" class="clip" src="base.mp4" '
                                              'data-start="0" data-duration="2" muted playsinline></video></div>',
                                              encoding="utf-8")
            with mock.patch.object(R, "_extrair", return_value=60):
                alvo = R._trocar_videos(pasta / "index.html", pasta / "quadros")
            html = alvo.read_text(encoding="utf-8")
        self.assertNotIn("<video", html)
        self.assertIn('id="base"', html)
        self.assertIn('class="clip"', html)
        self.assertIn('data-total="60"', html)
        self.assertIn("000000.jpg", html)
        self.assertNotIn("muted", html)

    def test_video_fora_da_composicao_e_recusado(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "comp"
            pasta.mkdir()
            (Path(tmp) / "fora.mp4").write_bytes(b"x")
            for src in ("../fora.mp4", "file:///C:/x.mp4", "https://exemplo.com/x.mp4", ""):
                with self.assertRaises(RuntimeError):
                    R._caminho(pasta / "index.html", src)

    def test_chromiums_por_processador_e_fixo_pelo_env(self):
        with mock.patch.dict(os.environ, {"DARKOPS_RENDER_ABAS": ""}), mock.patch("os.cpu_count", return_value=4):
            self.assertEqual(R.trabalhadores(), 2)
        with mock.patch.dict(os.environ, {"DARKOPS_RENDER_ABAS": ""}), mock.patch("os.cpu_count", return_value=32):
            self.assertEqual(R.trabalhadores(), 6)
        with mock.patch.dict(os.environ, {"DARKOPS_RENDER_ABAS": "3"}):
            self.assertEqual(R.trabalhadores(), 3)

    def test_desenha_sempre_pelo_processador(self):
        self.assertIn("--disable-gpu", R.ARGS)

    def test_perfil_liga_a_camada_pelo_nome_novo_e_pelo_antigo(self):
        self.assertTrue(camada.ligada({"animacao_motor": "camada"}))
        self.assertTrue(camada.ligada({"animacao_motor": "hyperframes"}))
        self.assertFalse(camada.ligada({}))

    def test_web_compara_o_instalado_com_o_package_lock(self):
        import json

        from darkops import apps
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            (web / "package-lock.json").write_text(json.dumps({"packages": {
                "node_modules/gsap": {"version": "3.15.1"}, "node_modules/three": {"version": "0.187.0"}}}), encoding="utf-8")
            (web / "node_modules" / "gsap").mkdir(parents=True)
            (web / "node_modules" / "gsap" / "package.json").write_text('{"version": "3.15.0"}', encoding="utf-8")
            with mock.patch.object(apps, "WEB", web):
                self.assertEqual(apps.web_versoes(), {"gsap": ("3.15.0", "3.15.1"), "three": (None, "0.187.0")})
                from darkops import terceiros
                itens = {i["nome"]: i for i in terceiros.animacao()}
        self.assertEqual(itens["gsap"]["nova"], "3.15.1")
        self.assertTrue(itens["three"]["aplicavel"])

    def test_hyperframes_saiu_do_app(self):
        for arquivo in ("darkops/terceiros.py", "darkops/integridade.py", "darkops/apps.py", "darkops/prancha.py"):
            texto = (RAIZ / arquivo).read_text(encoding="utf-8")
            self.assertNotIn("hyperframes-teste", texto, arquivo)
            self.assertNotIn("from .hyperframes", texto, arquivo)
        self.assertFalse((RAIZ / "darkops" / "hyperframes.py").exists())


@unittest.skipUnless(R.pronto() and GSAP.exists(), "sem o Chromium do projeto ou sem o GSAP em web/")
class Render(unittest.TestCase):
    def _quadro(self, video: Path, n: int):
        from PIL import Image
        bruto = subprocess.run([R.ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", str(video), "-vf",
                                f"select=eq(n\\,{n})", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True, check=True).stdout
        return Image.frombytes("RGB", (160, 96), bruto)

    def test_renderiza_em_trechos_com_timeline_e_trechos_visiveis(self):
        with tempfile.TemporaryDirectory() as tmp:
            indice = _composicao(Path(tmp), 'tl.to("#caixa", {x: 120, duration: 1, ease: "none"}, 0);')
            saida = Path(tmp) / "saida.mp4"
            info = R.renderizar(indice, saida, 160, 96, duracao=1.0, abas=2)
            self.assertEqual(info["quadros"], 30)
            self.assertEqual(info["abas"], 1)  # trecho mínimo de 1 s
            n = int(subprocess.run([R.ffmpeg(), "-i", str(saida), "-map", "0:v", "-c", "copy", "-f", "null", "-"],
                                   capture_output=True, text=True).stderr.split("frame=")[-1].split()[0])
            self.assertEqual(n, 30)
            inicio, fim = self._quadro(saida, 0), self._quadro(saida, 29)
            self.assertGreater(inicio.getpixel((20, 50))[0], 150)  # a caixa vermelha começa à esquerda
            self.assertLess(fim.getpixel((20, 50))[0], 80)         # e termina à direita
            self.assertLess(inicio.getpixel((150, 8))[1], 80)      # o trecho de 0,5 s ainda não apareceu
            self.assertGreater(fim.getpixel((150, 8))[1], 150)     # e aparece depois

    def test_conferencia_aprova_o_deterministico_e_recusa_o_sorteio(self):
        with tempfile.TemporaryDirectory() as tmp:
            bom = _composicao(Path(tmp), 'tl.to("#caixa", {x: 120, duration: 1}, 0);')
            self.assertEqual(R.conferir(bom, 160, 96, 1.0, amostras=3), [])
        with tempfile.TemporaryDirectory() as tmp:
            ruim = _composicao(Path(tmp), 'tl.to("#caixa", {x: () => Math.random() * 120, duration: 1}, 0);')
            achados = R.conferir(ruim, 160, 96, 1.0, amostras=3)
            self.assertTrue(any("Math.random" in a for a in achados))

    def test_erro_de_javascript_para_o_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            indice = _composicao(Path(tmp), "naoExiste();")
            with self.assertRaises(RuntimeError):
                R.renderizar(indice, Path(tmp) / "saida.mp4", 160, 96, duracao=1.0)


if __name__ == "__main__":
    unittest.main()
