# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Aba Elenco do Estúdio (canal no motor de bonecos): mostra os personagens, aprova, troca a voz e cria pela IA."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from darkops import perfis  # noqa: E402

DADOS = RAIZ / "tests" / "dados" / "bonecos"
ORIGEM_LOCAL = {"Origin": "http://127.0.0.1:8765"}


class Elenco(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(perfis, "PERFIS", Path(tmp.name) / "perfis")
        patcher.start()
        self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {"PORT": "8765", "DARKOPS_MODO_GUIADO": "0"})
        env.start()
        self.addCleanup(env.stop)
        p = perfis.Perfil("teste-bonecos")
        p.salvar({"nome": "Canal de Teste", "arroba": "@teste", "motor_cena": "bonecos", "mercado": "pt-BR",
                  "plataformas": ["youtube"]})
        self.pid, self.pasta = p.id, p.pasta
        shutil.copyfile(DADOS / "elenco.json", self.pasta / "elenco.json")
        self.elenco = json.loads((self.pasta / "elenco.json").read_text(encoding="utf-8"))
        from darkops.estudio import app
        self.cliente = app.test_client()
        self.cliente.environ_base["HTTP_HOST"] = "127.0.0.1:8765"

    def _gravado(self) -> dict:
        return json.loads((self.pasta / "elenco.json").read_text(encoding="utf-8"))

    def test_mostra_o_elenco(self):
        r = self.cliente.get(f"/p/{self.pid}/elenco")
        self.assertEqual(r.status_code, 200)
        texto = r.get_data(as_text=True)
        for p in self.elenco["personagens"]:
            self.assertIn(p["nome"], texto)
        self.assertNotRegex(texto, r"<script(?![^>]*nonce=)")       # nada de script sem o nonce
        self.assertNotIn("onclick=", texto)

    def test_aba_so_no_canal_de_bonecos(self):
        self.assertIn(f"/p/{self.pid}/elenco", self.cliente.get(f"/p/{self.pid}/configurar").get_data(as_text=True))
        p = perfis.Perfil(self.pid)
        p.salvar({**p.dados, "motor_cena": "prancha"})
        self.assertNotIn(f"/p/{self.pid}/elenco", self.cliente.get(f"/p/{self.pid}/configurar").get_data(as_text=True))

    def test_post_sem_origem_recusado(self):
        self.assertIn(self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "aprovar"}).status_code, (400, 403))
        self.assertFalse(self._gravado()["aprovado"])

    def test_aprovar(self):
        self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "aprovar"}, headers=ORIGEM_LOCAL)
        self.assertTrue(self._gravado()["aprovado"])

    def test_trocar_voz(self):
        el = self.elenco
        el["aprovado"] = True
        (self.pasta / "elenco.json").write_text(json.dumps(el), encoding="utf-8")
        outra = el["personagens"][1]["voz"]
        # voz de outro personagem: recusada
        self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "voz", "id": "lia", "voz": outra}, headers=ORIGEM_LOCAL)
        self.assertEqual(self._gravado()["personagens"][0]["voz"], el["personagens"][0]["voz"])
        # voz fora do catálogo: recusada
        self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "voz", "id": "lia", "voz": "x-Inventada"}, headers=ORIGEM_LOCAL)
        self.assertEqual(self._gravado()["personagens"][0]["voz"], el["personagens"][0]["voz"])
        # voz livre do catálogo: troca e o grupo volta a esperar aprovação
        from darkops import vozes
        usadas = {p["voz"] for p in el["personagens"]}
        livre = next(v["voz"] for v in vozes.catalogo("pt-BR")["gratis"] if v["voz"] not in usadas and v["genero"] == "F")
        self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "voz", "id": "lia", "voz": livre}, headers=ORIGEM_LOCAL)
        g = self._gravado()
        self.assertEqual(g["personagens"][0]["voz"], livre)
        self.assertFalse(g["aprovado"])

    def test_criar_vira_tarefa(self):
        from darkops import estudio
        with mock.patch.object(estudio, "_iniciar_job", return_value="abc123") as job:
            r = self.cliente.post(f"/p/{self.pid}/elenco", data={"acao": "refazer"}, headers=ORIGEM_LOCAL)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(job.call_args.args[2], [["elenco", "--refazer"]])

    def test_ouvir_antes_de_escolher(self):
        """Cada voz que o personagem pode ter tem a amostra para ouvir e o botão para usar, sem trocar às cegas."""
        from darkops import bonecos
        texto = self.cliente.get(f"/p/{self.pid}/elenco").get_data(as_text=True)
        usadas = {x["voz"] for x in self.elenco["personagens"]}
        livre = next(v for v in bonecos.vozes_elenco("pt-BR") if v["voz"] not in usadas and v["genero"] == "F")
        self.assertIn(f'src="{livre["url"]}"', texto)
        self.assertIn(f'name="voz" value="{livre["voz"]}"', texto)

    def test_elenco_criado_sozinho_quando_o_canal_vira_bonecos(self):
        from darkops import estudio
        (self.pasta / "elenco.json").unlink()
        p = perfis.Perfil(self.pid)
        with mock.patch.object(estudio, "_iniciar_job", return_value="j1") as job:
            self.assertTrue(estudio._elenco_automatico(p))
            self.assertEqual(job.call_args.args[2], [["elenco", "--criar"]])
            self.assertFalse(estudio._elenco_automatico(p))          # tentou há pouco: espera antes de tentar de novo
        self.assertEqual(job.call_count, 1)
        p.salvar({**p.dados, "motor_cena": "prancha"})
        (p.controle / "elenco-tentativa.json").unlink(missing_ok=True)
        with mock.patch.object(estudio, "_iniciar_job", return_value="j2") as job:
            self.assertFalse(estudio._elenco_automatico(perfis.Perfil(self.pid)))
        job.assert_not_called()

    def test_retrato_com_id_invalido(self):
        self.assertEqual(self.cliente.get(f"/p/{self.pid}/elenco/..%2Fperfil.png").status_code, 404)
        self.assertEqual(self.cliente.get(f"/p/{self.pid}/elenco/zeca.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
