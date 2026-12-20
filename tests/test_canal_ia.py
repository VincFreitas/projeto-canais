# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Ajuste do canal pela IA: a proposta não estraga as diretrizes já aprovadas."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from darkops import canal_ia  # noqa: E402

# diretriz aprovada pela análise das estatísticas, que grava sem limite de tamanho (a Pulga tem duas assim)
LONGA = ("Priorizar objetos e aparelhos que o espectador opera com as próprias mãos em casa ou no dia a dia, com "
         "preferência por eletricidade doméstica e cozinha (tomada, chuveiro elétrico, geladeira, liquidificador, "
         "interruptor, fogão), antes de temas de segurança ou emergência.")


class PerfilFalso:
    def __init__(self, pasta: Path, dados: dict):
        self.id = "teste"
        self.dados = dados
        self.controle = pasta / "controle"

    def salvar(self, novos):
        self.dados.update(novos)


class TestDiretrizes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.perfil = PerfilFalso(Path(self.tmp.name), {"formato": "vertical", "diretrizes": [LONGA]})

    def tearDown(self):
        self.tmp.cleanup()

    def test_aprovada_longa_passa_inteira(self):
        self.assertGreater(len(LONGA), 200)
        nova = "Tratar o aparelho do vídeo como personagem, sem inventar fato."
        lista = canal_ia._diretrizes(self.perfil, [LONGA, nova])
        self.assertEqual(lista, [LONGA, nova])

    def test_nova_longa_e_cortada_na_palavra(self):
        nova = " ".join(["palavra"] * 80)  # 639 caracteres
        corte = (canal_ia._diretrizes(self.perfil, [nova]) or [""])[0]
        self.assertLessEqual(len(corte), canal_ia.DIRETRIZ_CHARS + 1)
        self.assertTrue(corte.endswith("palavra…"))

    def test_vazias_repetidas_e_teto(self):
        itens = ["", "  ", "a", "a"] + [f"diretriz {i}" for i in range(30)]
        lista = canal_ia._diretrizes(self.perfil, itens) or []
        self.assertEqual(lista[0], "a")
        self.assertEqual(len(lista), canal_ia.DIRETRIZES_MAX)
        self.assertIsNone(canal_ia._diretrizes(self.perfil, ["", " "]))

    def test_propor_e_aplicar_acrescenta_sem_cortar(self):
        nova = "Tratar o aparelho do vídeo como personagem, sem inventar fato."
        resposta = {"resumo": "ok", "mudancas": {"diretrizes": [LONGA, nova], "velocidade": "+10%"}}
        with mock.patch.object(canal_ia, "_pedir_ia", return_value=resposta):
            proposta = canal_ia.propor(self.perfil, "acrescente uma diretriz")
        depois = {m["campo"]: m["depois"] for m in proposta["mudancas"]}
        self.assertEqual(depois["diretrizes"], [LONGA, nova])
        self.assertEqual(canal_ia.decidir(self.perfil, aplicar=True), 2)
        self.assertEqual(self.perfil.dados["diretrizes"], [LONGA, nova])
        self.assertEqual(self.perfil.dados["velocidade"], "+10%")

    def test_prancha_em_duas_velocidades_entra_e_sai(self):
        self.assertEqual(canal_ia._validar(self.perfil, "prancha_passos", "12", "vertical"), 12)
        self.assertEqual(canal_ia._validar(self.perfil, "prancha_passos", 0, "vertical"), 0)  # 0 = volta ao liso
        self.assertEqual(canal_ia._validar(self.perfil, "prancha_passos", 99, "vertical"), 24)
        self.assertIsNone(canal_ia._validar(self.perfil, "prancha_passos", None, "vertical"))
        resposta = {"resumo": "ok", "mudancas": {"prancha_passos": 12}}
        with mock.patch.object(canal_ia, "_pedir_ia", return_value=resposta):
            canal_ia.propor(self.perfil, "peças em degraus")
        self.assertEqual(canal_ia.decidir(self.perfil, aplicar=True), 1)
        self.assertEqual(self.perfil.dados["prancha_passos"], 12)


if __name__ == "__main__":
    unittest.main()
