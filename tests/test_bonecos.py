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

from darkops import bonecos  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
