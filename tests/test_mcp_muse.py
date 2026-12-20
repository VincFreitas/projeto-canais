# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""mcp-configurar --usuario também liga o servidor no Muse Code da Meta (~/.config/muse/settings.json),
sem apagar o que a pessoa já tinha no arquivo."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from darkops import config, mcp_servidor


class MuseCode(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.raiz, self.casa = base / "projeto", base / "casa"
        self.raiz.mkdir()
        self.casa.mkdir()
        self.muse = self.casa / ".config" / "muse" / "settings.json"
        for alvo in (mock.patch.object(config, "RAIZ", self.raiz), mock.patch.object(Path, "home", return_value=self.casa)):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.addCleanup(self._tmp.cleanup)

    def test_sem_usuario_nao_toca_na_pasta_do_usuario(self):
        mcp_servidor.configurar(usuario=False)
        self.assertFalse(self.muse.exists())

    def test_grava_servidor_stdio_opcional(self):
        feitos = mcp_servidor.configurar(usuario=True)
        self.assertIn(str(self.muse), feitos)
        servidor = json.loads(self.muse.read_text(encoding="utf-8"))["mcp_servers"]["projeto-canais"]
        self.assertEqual(servidor["transport"], "stdio")
        self.assertEqual(servidor["args"], ["-m", "darkops", "mcp"])
        self.assertEqual(servidor["mode"], "optional")
        self.assertTrue(servidor["enabled"])
        self.assertEqual(servidor["env"]["PYTHONPATH"], str(self.raiz))

    def test_mantem_o_que_ja_existia(self):
        self.muse.parent.mkdir(parents=True)
        self.muse.write_text(json.dumps({"tui": {"terminal_background": "dark"},
                                         "mcp_servers": {"outro": {"transport": "stdio", "command": "x"}}}),
                             encoding="utf-8")
        mcp_servidor.configurar(usuario=True)
        dados = json.loads(self.muse.read_text(encoding="utf-8"))
        self.assertEqual(dados["tui"], {"terminal_background": "dark"})
        self.assertEqual(set(dados["mcp_servers"]), {"outro", "projeto-canais"})

    def test_arquivo_quebrado_nao_e_sobrescrito(self):
        self.muse.parent.mkdir(parents=True)
        self.muse.write_text("{ isto não é json", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as erro:
            feitos = mcp_servidor.configurar(usuario=True)
        self.assertEqual(self.muse.read_text(encoding="utf-8"), "{ isto não é json")
        self.assertNotIn(str(self.muse), feitos)
        self.assertIn("não mexi", erro.getvalue())


if __name__ == "__main__":
    unittest.main()
