# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Narração gravada pelo dono (entrada.gravar_narracao): alinhar a gravação ao roteiro, cortar por cena e tirar o
que não está no roteiro (erro e regravação)."""
import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from darkops import entrada  # noqa: E402
# na suíte inteira outro teste já importou o voz_local (narracao.py importa); importar aqui deixa o estado
# igual em qualquer ordem, e o falso precisa valer mesmo assim
from darkops import voz_local  # noqa: E402,F401


def _ouvidas(texto: str, comeco: float = 0.5, passo: float = 0.4) -> list[dict]:
    return [{"texto": w, "inicio": comeco + i * passo, "fim": comeco + i * passo + passo * 0.8}
            for i, w in enumerate(texto.split())]


class Alinhar(unittest.TestCase):
    def test_casa_palavras_ignorando_acento_maiuscula_e_pontuacao(self):
        cenas, cobertura, sobras = entrada.alinhar(["Em 1839, a NASA", "não existia."],
                                                   _ouvidas("em 1839 a nasa nao existia"))
        self.assertEqual(cobertura, 1.0)
        self.assertEqual(sobras, [])
        self.assertEqual([p["texto"] for p in cenas[0]], ["Em", "1839,", "a", "NASA"])
        self.assertAlmostEqual(cenas[1][0]["inicio"], 0.5 + 4 * 0.4)

    def test_regravacao_vira_sobra_e_a_palavra_perdida_fica_entre_as_vizinhas(self):
        ouvidas = _ouvidas("o ferro não ops errei de novo o ferro não enferruja nunca")
        cenas, cobertura, sobras = entrada.alinhar(["O ferro não enferruja.", "Nunca mesmo."], ouvidas)
        self.assertEqual(len(sobras), 1)
        self.assertIn("ops", sobras[0]["texto"])
        self.assertAlmostEqual(cobertura, 5 / 6)
        mesmo = cenas[1][1]  # "mesmo" não foi dito: fica depois de "nunca"
        self.assertGreaterEqual(mesmo["inicio"], cenas[1][0]["fim"])

    def test_sem_sobras_e_tempo_no_corte(self):
        pedacos = entrada._sem_sobras(10.0, 20.0, [{"inicio": 12.0, "fim": 14.0}, {"inicio": 30, "fim": 31}], folga=0)
        self.assertEqual(pedacos, [(10.0, 12.0), (14.0, 20.0)])
        self.assertAlmostEqual(entrada._no_corte(11.0, pedacos), 1.0)
        self.assertAlmostEqual(entrada._no_corte(15.0, pedacos), 3.0)  # 2 s antes da sobra + 1 s depois


class Gravar(unittest.TestCase):
    TEXTOS = ["O pilar tem mil e seiscentos anos.", "E não enferruja.", "Comenta FERRO."]

    def _wav(self, destino: Path, segundos: float):
        with wave.open(str(destino), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 8)))
                                   for i in range(int(16000 * segundos))))

    def test_corta_por_cena_grava_no_roteiro_e_volta(self):
        fala = "o pilar tem mil e seiscentos anos ops errei de novo e não enferruja comenta ferro"
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            roteiro = pasta / "001-pilar.json"
            roteiro.write_text(json.dumps({"slug": "pilar", "aprovado": True,
                                           "cenas": [{"texto": t} for t in self.TEXTOS]}), encoding="utf-8")
            self._wav(pasta / "gravacao.wav", 9.0)
            falso = mock.Mock(tem_escuta=lambda: True,
                              transcrever=lambda *a, **k: {"palavras": _ouvidas(fala)})
            with mock.patch.dict(sys.modules, {"darkops.voz_local": falso}), \
                    mock.patch("darkops.voz_local", falso), \
                    mock.patch.object(entrada.config, "OBRA", pasta / "obra"):
                r = entrada.gravar_narracao(roteiro, pasta / "gravacao.wav", "pt")
            dados = json.loads(roteiro.read_text(encoding="utf-8"))
            self.assertTrue(r["reaprovar"])
            self.assertFalse(dados["aprovado"])
            self.assertEqual(len(r["sobras"]), 1)
            for c in dados["cenas"]:
                self.assertTrue((pasta / c["audio"]).exists())
                self.assertEqual(c["pausa"], 0)
                with wave.open(str(pasta / c["audio"])) as w:
                    duracao = w.getnframes() / w.getframerate()
                self.assertLessEqual(c["palavras"][-1]["fim"], duracao + 0.01)
            # a cena 2 começa logo antes de "E", sem o "ops errei de novo" que veio antes
            self.assertLess(dados["cenas"][1]["palavras"][0]["inicio"], 0.2)
            self.assertEqual(entrada.remover_narracao(roteiro), 3)
            dados = json.loads(roteiro.read_text(encoding="utf-8"))
            self.assertNotIn("audio", dados["cenas"][0])
            self.assertNotIn("narracao_gravada", dados)

    def test_gravacao_de_outro_texto_e_recusada(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            roteiro = pasta / "r.json"
            roteiro.write_text(json.dumps({"slug": "r", "cenas": [{"texto": t} for t in self.TEXTOS]}), encoding="utf-8")
            self._wav(pasta / "g.wav", 3.0)
            falso = mock.Mock(tem_escuta=lambda: True,
                              transcrever=lambda *a, **k: {"palavras": _ouvidas("receita de bolo de cenoura")})
            with mock.patch.dict(sys.modules, {"darkops.voz_local": falso}), \
                    mock.patch("darkops.voz_local", falso), \
                    mock.patch.object(entrada.config, "OBRA", pasta / "obra"), \
                    self.assertRaisesRegex(SystemExit, "não bate com o roteiro"):
                entrada.gravar_narracao(roteiro, pasta / "g.wav", "pt")


if __name__ == "__main__":
    unittest.main()
