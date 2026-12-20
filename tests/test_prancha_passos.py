# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Prancha em duas velocidades: os elementos andam em degraus de 1/passos s e a câmera segue lisa."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from darkops import camada, prancha, renderizador  # noqa: E402

PALAVRAS = [{"texto": f"p{i}", "inicio": i * 0.5, "fim": i * 0.5 + 0.4} for i in range(8)]
ROTEIRO = {"titulo": "Teste", "cenas": [{"texto": " ".join(p["texto"] for p in PALAVRAS)}]}


def _prancha(passos):
    pr = {"cenas": [{"itens": [{"c": "Contador", "de": 0, "ate": 900, "x": 480, "y": 400, "em": 0.5, "dur": 2.0}]}]}
    if passos is not None:
        pr["passos"] = passos
    return pr


class Campo(unittest.TestCase):
    def test_passos_validos(self):
        self.assertEqual([prancha._passos(v) for v in (None, 0, "12", 12, 3, 60, "x", -4)], [0, 0, 12, 12, 6, 24, 0, 0])

    def test_dados_levam_os_passos_da_prancha_ou_do_roteiro(self):
        self.assertEqual(prancha.dados(ROTEIRO, _prancha(12), [(PALAVRAS, 5.0)])[0]["passos"], 12)
        self.assertEqual(prancha.dados(ROTEIRO, _prancha(None), [(PALAVRAS, 5.0)])[0]["passos"], 0)
        self.assertEqual(prancha.dados({**ROTEIRO, "prancha_passos": 12}, _prancha(None), [(PALAVRAS, 5.0)])[0]["passos"], 12)


@unittest.skipUnless(renderizador.pronto() and (camada.GSAP / "gsap.min.js").exists(),
                     "sem o Chromium do projeto ou sem o GSAP em web/")
class NaPagina(unittest.TestCase):
    JS = """() => {
      const tl = window.__prancha.tl, r = {};
      for (const tw of tl.getChildren(true, true, false)) {
        const alvo = tw.targets()[0];
        const nome = alvo instanceof Element ? (alvo.closest('.cena') && 'svgOrigin' in tw.vars ? 'camera' : null) : 'contador';
        if (!nome) continue;
        const vistos = new Set(), ini = tw.startTime();
        for (let q = 0; q < 30; q++) { tl.seek(ini + q / 30, false); vistos.add(tw.ratio.toFixed(5)); }
        r[nome] = vistos.size;  // posições diferentes no 1º segundo do tween
      }
      return r;
    }"""

    def _medir(self, passos):
        from playwright.sync_api import sync_playwright

        from darkops.apps import env_playwright
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", env_playwright()["PLAYWRIGHT_BROWSERS_PATH"])
        d, total = prancha.dados(ROTEIRO, _prancha(passos), [(PALAVRAS, 5.0)])
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            pasta = prancha.montar(Path(tmp) / "p", d, total)
            nav = p.chromium.launch(args=["--disable-gpu"])
            pg = nav.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=.25)
            pg.goto((pasta / "index.html").as_uri())
            pg.wait_for_function("window.__prancha !== undefined")
            r = pg.evaluate(self.JS)
            nav.close()
        return r

    def test_elemento_em_degraus_camera_lisa(self):
        liso, degraus = self._medir(0), self._medir(12)
        self.assertEqual(liso["contador"], 30)
        self.assertLessEqual(degraus["contador"], 13)
        self.assertEqual(degraus["camera"], 30)


if __name__ == "__main__":
    unittest.main()
