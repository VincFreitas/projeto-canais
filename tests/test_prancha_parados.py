# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Conferência da Prancha: trecho de cena com mais de 3 s sem nada novo no desenho (prancha.parados)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from darkops import camada, prancha, renderizador  # noqa: E402


def _d(*cenas):
    """cenas = (início, duração) em segundos."""
    return {"cenas": [{"ini": ini, "dur": dur} for ini, dur in cenas]}


class Parados(unittest.TestCase):
    def test_cena_cheia_nao_acusa(self):
        self.assertEqual(prancha.parados(_d((0, 8)), [0, 1.5, 3.8, 6.2]), [])

    def test_acusa_o_meio_o_comeco_e_o_fim(self):
        achados = prancha.parados(_d((0, 6), (6, 10)), [0.2, 4.0, 6.0, 7.0, 7.5])
        self.assertEqual(len(achados), 2)
        self.assertIn("cena 0: 3.8 s", achados[0])  # de 0,2 a 4,0
        self.assertIn("cena 1: 8.5 s", achados[1])  # do último evento (7,5) ao fim (16)
        self.assertEqual(len(prancha.parados(_d((0, 6)), [3.5])), 1)  # 3,5 s até o 1º evento

    def test_folga_de_arredondamento_e_evento_de_outra_cena_nao_vale(self):
        self.assertEqual(prancha.parados(_d((0, 3.05)), []), [])
        self.assertEqual(len(prancha.parados(_d((0, 5), (5, 5)), [5.0, 6.0, 9.0])), 1)  # o 5,0 é da cena 1


@unittest.skipUnless(renderizador.pronto() and (camada.GSAP / "gsap.min.js").exists(),
                     "sem o Chromium do projeto ou sem o GSAP em web/")
class NaPagina(unittest.TestCase):
    def test_legenda_nao_conta_e_o_desenho_conta(self):
        palavras = [{"texto": f"p{i}", "inicio": i * 0.5, "fim": i * 0.5 + 0.4} for i in range(16)]
        roteiro = {"titulo": "Teste", "cenas": [{"texto": " ".join(p["texto"] for p in palavras)}]}
        # uma etiqueta logo no começo e nada mais: a legenda acende uma palavra a cada 0,5 s, mas não é desenho
        pr = {"cenas": [{"itens": [{"c": "Etiqueta", "texto": "A", "x": 300, "y": 300, "ponta": [400, 400], "em": 0.2}]}]}
        d, total = prancha.dados(roteiro, pr, [(palavras, 9.0)])
        os.environ.setdefault("DARKOPS_3D_GPU", "0")
        with tempfile.TemporaryDirectory() as tmp:
            rel = prancha.conferir(prancha.montar(Path(tmp) / "p", d, total), d)
        parados = [p for p in rel["problemas"] if "sem nada novo" in p]
        self.assertEqual(len(parados), 1, rel)
        self.assertIn("cena 0", parados[0])


if __name__ == "__main__":
    unittest.main()
