# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Reserva do motor auto: sem a chave do Azure ou com ele fora do ar, o Kokoro no PC, no mesmo gênero da voz do
canal; o edge-tts e a voz Piper faber nunca entram sozinhos."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from darkops import config, narracao, vozes  # noqa: E402


class Reserva(unittest.TestCase):
    def setUp(self):
        self.kokoro = mock.patch("darkops.voz_local.tem_voz", return_value=True)
        self.kokoro.start()

    def tearDown(self):
        self.kokoro.stop()

    def test_mantem_o_genero_da_voz_do_azure(self):
        self.assertEqual(narracao.reserva("pt-BR-ThalitaMultilingualNeural", "pt"), ("kokoro", "pf_dora"))
        self.assertEqual(narracao.reserva("pt-BR-AntonioNeural", "pt"), ("kokoro", "pm_alex"))
        self.assertEqual(narracao.reserva("pm_santa", "pt"), ("kokoro", "pm_santa"))
        self.assertEqual(narracao.reserva(None, "pt"), ("kokoro", "pf_dora"))

    def test_outra_lingua_usa_o_kokoro_dela_ou_explica(self):
        self.assertEqual(narracao.reserva("en-US-AvaMultilingualNeural", "en"), ("kokoro", "af_heart"))
        with mock.patch("darkops.voz_local.tem_voz", return_value=False):
            with self.assertRaises(SystemExit):
                narracao.reserva("en-US-AvaMultilingualNeural", "en")

    def _narrar(self, falha_azure: bool, com_chave: bool):
        chamados = []

        def falso(nome):
            def motor(texto, voz, velocidade, base, *resto):
                if nome == "azure" and falha_azure:
                    raise ConnectionError("fora do ar")
                chamados.append((nome, voz))
                base.with_suffix(".wav").write_bytes(b"x")
                return base.with_suffix(".wav"), [{"texto": "oi", "inicio": 0, "fim": 1}]
            return motor
        motores = {n: falso(n) for n in narracao.MOTORES}
        with tempfile.TemporaryDirectory() as pasta, \
                mock.patch.dict(narracao.MOTORES, motores), mock.patch.object(narracao, "_azure", falso("azure")), \
                mock.patch.object(config, "AZURE_SPEECH_KEY", "k" if com_chave else ""), \
                mock.patch.object(config, "AZURE_SPEECH_REGION", "r" if com_chave else ""):
            narracao.narrar("Oi.", "auto", "pt-BR-ThalitaMultilingualNeural", "+0%", "pt", Path(pasta) / "a")
        return chamados

    def test_auto_sem_chave_usa_o_kokoro_e_nunca_o_edge(self):
        self.assertEqual(self._narrar(falha_azure=False, com_chave=False), [("kokoro", "pf_dora")])

    def test_auto_com_azure_fora_do_ar_cai_no_kokoro(self):
        self.assertEqual(self._narrar(falha_azure=True, com_chave=True), [("kokoro", "pf_dora")])

    def test_auto_com_chave_usa_o_azure(self):
        self.assertEqual(self._narrar(falha_azure=False, com_chave=True),
                         [("azure", "pt-BR-ThalitaMultilingualNeural")])

    def test_motor_escolhido_de_proposito_avisa_mas_continua(self):
        self.assertIn("comercial", narracao.aviso_uso_comercial("edge"))
        self.assertIn("faber", narracao.aviso_uso_comercial("piper"))
        self.assertEqual(narracao.aviso_uso_comercial("auto"), "")
        self.assertEqual(narracao.aviso_uso_comercial("kokoro"), "")
        self.assertIn("edge", narracao.MOTORES)  # não quebra canal de quem escolheu o edge
        self.assertIn("piper", narracao.MOTORES)

    def test_motor_propria_nao_existe_mais(self):
        self.assertNotIn("propria", narracao.MOTORES)
        self.assertEqual(vozes.escolha("propria|pt_BR-grave-medium"), {})


if __name__ == "__main__":
    unittest.main()
