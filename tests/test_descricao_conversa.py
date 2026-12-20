# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""A frase do assistente de IA dirigida a quem pediu o texto nunca vai ao ar (8ª leva de reels, 2026-12-18: uma
legenda saiu com "Se quiser, já começo o roteiro do episódio 2...")."""
import unittest

from darkops import descricao


class ConversaDoAssistente(unittest.TestCase):
    def test_tira_a_frase_do_assistente(self):
        texto = ("O portão do Inferno de Dante (Parte 1)\n\nHá 700 anos, um poeta exilado escreveu a viagem mais "
                 "famosa da literatura.\n\nSe quiser, já começo o roteiro do episódio 2, sobre Minos e Cérbero.")
        limpo = descricao.sem_conversa(texto)
        self.assertNotIn("Se quiser", limpo)
        self.assertIn("poeta exilado", limpo)
        self.assertFalse(limpo.endswith("\n"))

    def test_outras_frases_de_assistente(self):
        for frase in ("Aqui está a descrição pronta:", "Posso ajustar as hashtags se você preferir.",
                      "Quer que eu escreva outra versão do título?", "Espero que isso ajude!",
                      "Here is the caption for your video:", "Let me know if you want changes.",
                      "Caso queira, preparo uma versão mais curta."):
            with self.subTest(frase=frase):
                self.assertEqual(descricao.sem_conversa(f"Linha do vídeo\n{frase}"), "Linha do vídeo")

    def test_chamada_do_canal_fica(self):
        texto = ("Por que o céu é azul?\nSe quiser saber mais, comenta DARK que eu te mando.\n"
                 "Segue o canal para a parte 2.\nPosso apostar que você não sabia disso.")
        self.assertEqual(descricao.sem_conversa(texto), texto)

    def test_publicacao_e_conferencia(self):
        texto = "Gancho do vídeo\nResumo do que o vídeo ensina.\nSe quiser, faço mais 3 opções de título."
        self.assertNotIn("Se quiser", descricao.sem_fontes(texto))
        avisos = descricao.checar(texto, ["dante"], ["#historia"])
        self.assertTrue(any("assistente de IA" in a for a in avisos))
        self.assertEqual(descricao.checar("Gancho do vídeo\nResumo.", ["dante"], ["#historia"]), [])


if __name__ == "__main__":
    unittest.main()
