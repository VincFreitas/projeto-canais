# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Campo "pronuncia" do roteiro: a voz lê o texto trocado e a legenda fica com o texto original, no tempo certo."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from darkops import auditoria, narracao  # noqa: E402

ANO = "mil oitocentos e trinta e nove"


def _cronometro(texto: str, separar=str.split) -> list[dict]:
    """Palavras faladas com 1 s cada, como um motor devolveria."""
    return [{"texto": p, "inicio": float(i), "fim": i + 1.0} for i, p in enumerate(separar(texto))]


class Falado(unittest.TestCase):
    def test_troca_so_o_trecho_inteiro(self):
        fala, mapa = narracao.falado("Em 1839, a NASA não existia; 18390 é outro número.",
                                     {"1839": ANO, "NASA": "Nasa"})
        self.assertEqual(fala, f"Em {ANO}, a Nasa não existia; 18390 é outro número.")
        self.assertEqual(len(mapa), 2)

    def test_chave_mais_longa_ganha_e_maiuscula_conta(self):
        fala, _ = narracao.falado("Passa de 300 km/h, e a nasa não sabe.",
                                  {"km": "quilômetros", "km/h": "quilômetros por hora", "NASA": "Nasa"})
        self.assertEqual(fala, "Passa de 300 quilômetros por hora, e a nasa não sabe.")

    def test_sem_troca_fica_igual(self):
        self.assertEqual(narracao.falado("Nada muda aqui.", None), ("Nada muda aqui.", []))
        self.assertEqual(narracao.falado("Nada muda aqui.", {"Marte": "Marte"})[1], [])

    def test_roteiro_e_cena_somam_e_a_cena_ganha(self):
        roteiro = {"pronuncia": {"NASA": "Nasa", "km/h": "quilômetros por hora"}}
        cena = {"pronuncia": {"NASA": "N A S A", " ": "x", "1839": ANO}}
        self.assertEqual(narracao.pronuncia_da_cena(roteiro, cena),
                         {"NASA": "N A S A", "km/h": "quilômetros por hora", "1839": ANO})
        self.assertEqual(narracao.pronuncia_da_cena({"pronuncia": "errado"}, {}), {})


class Voltar(unittest.TestCase):
    TEXTO = "Em 1839, a NASA não existia."
    TROCAS = {"1839": ANO, "NASA": "Nasa"}

    def _voltar(self, separar=str.split):
        fala, mapa = narracao.falado(self.TEXTO, self.TROCAS)
        return narracao._voltar(_cronometro(fala, separar), self.TEXTO, fala, mapa)

    def test_palavras_da_legenda_com_o_tempo_da_fala(self):
        saida = self._voltar()
        self.assertEqual([p["texto"] for p in saida], self.TEXTO.split())
        ano = saida[1]  # "1839," = "mil" (1 s) até "nove," (6 s)
        self.assertEqual((ano["inicio"], ano["fim"]), (1.0, 7.0))
        self.assertEqual((saida[3]["texto"], saida[3]["inicio"], saida[3]["fim"]), ("NASA", 8.0, 9.0))

    def test_motor_que_tira_a_pontuacao(self):  # o edge-tts devolve as palavras sem vírgula nem ponto
        saida = self._voltar(lambda t: t.replace(",", "").replace(".", "").split())
        self.assertEqual([p["texto"] for p in saida], self.TEXTO.split())
        self.assertEqual((saida[1]["inicio"], saida[1]["fim"]), (1.0, 7.0))

    def test_palavra_sem_par_fica_entre_as_vizinhas_e_nada_volta_no_tempo(self):
        fala, mapa = narracao.falado(self.TEXTO, self.TROCAS)
        palavras = [p for p in _cronometro(fala) if p["texto"] != "a"]  # o motor "comeu" uma palavra
        saida = narracao._voltar(palavras, self.TEXTO, fala, mapa)
        self.assertEqual(saida[2]["texto"], "a")
        self.assertGreaterEqual(saida[2]["inicio"], saida[1]["fim"])
        self.assertLessEqual(saida[2]["fim"], saida[3]["inicio"])
        for antes, depois in zip(saida, saida[1:]):
            self.assertLessEqual(antes["inicio"], depois["inicio"])


class Narrar(unittest.TestCase):
    def test_voz_le_a_troca_legenda_fica_original_e_o_cache_separa(self):
        lidos = []

        def motor(texto, voz, velocidade, base):
            lidos.append(texto)
            audio = base.with_suffix(".wav")
            audio.write_bytes(b"x")
            return audio, _cronometro(texto)

        with tempfile.TemporaryDirectory() as pasta, mock.patch.dict(narracao.MOTORES, {"edge": motor}):
            base = Path(pasta) / "01"
            _, palavras = narracao.narrar("Em 1839 tudo mudou.", "edge", "v", "+0%", "pt", base, {"1839": ANO})
            self.assertEqual(lidos, [f"Em {ANO} tudo mudou."])
            self.assertEqual([p["texto"] for p in palavras], ["Em", "1839", "tudo", "mudou."])
            salvo = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(salvo["assinatura"]["fala"], lidos[0])
            narracao.narrar("Em 1839 tudo mudou.", "edge", "v", "+0%", "pt", base, {"1839": ANO})
            self.assertEqual(len(lidos), 1)  # reaproveitou
            narracao.narrar("Em 1839 tudo mudou.", "edge", "v", "+0%", "pt", base)
            self.assertEqual(lidos[-1], "Em 1839 tudo mudou.")  # sem a troca, refaz
            salvo = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertNotIn("fala", salvo["assinatura"])  # roteiro sem pronúncia: assinatura de sempre


class Auditoria(unittest.TestCase):
    def _cenas(self, *textos):
        return [{"texto": t} for t in textos]

    def test_avisa_troca_sem_uso(self):
        roteiro = {"pronuncia": {"NASA": "Nasa", "Nasa ": "Nasa"},
                   "cenas": [{"texto": "A NASA mediu.", "pronuncia": {"1839": ANO}}, {"texto": "Comenta MARTE."}]}
        avisos = [p["texto"] for p in auditoria.auditar(roteiro) if p["parte"] == "pronuncia"]
        self.assertEqual(len(avisos), 2)
        self.assertIn("Nasa", avisos[0])
        self.assertIn("cena 1", avisos[1])

    def test_tamanho_conta_o_que_a_voz_fala(self):
        frase = "Em 1839 " * 20
        roteiro = {"duracao_alvo_s": 20, "velocidade": "+0%", "cenas": self._cenas(frase, "Comenta MARTE.")}
        tamanho = [p for p in auditoria.auditar(roteiro) if p["parte"] == "tamanho"]
        self.assertEqual(tamanho, [])
        roteiro["pronuncia"] = {"1839": ANO}
        tamanho = [p for p in auditoria.auditar(roteiro) if p["parte"] == "tamanho"]
        self.assertEqual(len(tamanho), 1)


if __name__ == "__main__":
    unittest.main()
