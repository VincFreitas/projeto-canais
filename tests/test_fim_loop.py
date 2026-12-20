# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Fim em loop: a última frase emenda na primeira e o vídeo funde no primeiro quadro (render.emendar_loop)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from darkops import auditoria, palavra, producao, render  # noqa: E402


class Opcao(unittest.TestCase):
    def test_loop_e_um_fim_sem_chamada_falada(self):
        self.assertIn("loop", palavra.GANCHOS)
        self.assertIn("loop", palavra.SEM_CHAMADA)
        self.assertIn("LOOP", palavra.instrucao_roteiro({"gancho_final": "loop"}))
        self.assertIn("loop", palavra.instrucao_descricao({"gancho_final": "loop"}))

    def test_auditoria_pede_a_ultima_frase_sem_ponto(self):
        roteiro = {"fontes": ["x"], "ponto_de_vista": "x",
                   "cenas": [{"texto": "Esse pilar tem 1600 anos e não enferruja."},
                             {"texto": "Mas o ferro tem fósforo, então ele cria uma capa."},
                             {"texto": "E é por isso que"}]}
        cta = [p for p in auditoria.auditar(roteiro, {"gancho_final": "loop"}) if p["parte"] == "cta"]
        self.assertEqual(cta, [])
        roteiro["cenas"][-1]["texto"] = "E é por isso que ele dura."
        cta = [p for p in auditoria.auditar(roteiro, {"gancho_final": "loop"}) if p["parte"] == "cta"]
        self.assertEqual([p["nivel"] for p in cta], ["aviso"])

    def test_roteiro_manda_sobre_o_canal(self):
        class Perfil:
            dados = {"gancho_final": "loop"}
        self.assertTrue(producao._em_loop({}, Perfil()))
        self.assertFalse(producao._em_loop({"loop": False}, Perfil()))
        self.assertFalse(producao._em_loop({"formato": "longo"}, Perfil()))
        Perfil.dados = {}
        self.assertTrue(producao._em_loop({"loop": True}, Perfil()))


class Video(unittest.TestCase):
    def test_ultimo_quadro_volta_ao_primeiro(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Path(tmp) / "v.mp4"
            # 3 s: começa vermelho e termina azul, com som
            render.rodar(["-f", "lavfi", "-i", "color=c=red:s=108x192:d=1.5:r=30", "-f", "lavfi",
                          "-i", "color=c=blue:s=108x192:d=1.5:r=30", "-f", "lavfi", "-i", "sine=f=300:d=3",
                          "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(v)])
            render.emendar_loop(v)
            self.assertAlmostEqual(render.duracao(v), 3.0, delta=0.1)
            saida = subprocess.run([render.FFMPEG, "-hide_banner", "-loglevel", "error", "-sseof", "-0.04", "-i", str(v),
                                    "-frames:v", "1", "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                   capture_output=True, check=True).stdout
            r, g, b = saida[:3]
            self.assertGreater(r, 150)  # o fim voltou ao vermelho do começo
            self.assertLess(b, 100)


if __name__ == "__main__":
    unittest.main()
