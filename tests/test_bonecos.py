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


if __name__ == "__main__":
    unittest.main()
