# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Reserva do Claude no Muse (decisão do dono em 2026-12-06): quando o plano do Claude bate no limite, a mesma
chamada roda no Claude Code apontado para a Messages API da Meta; se o Muse falhar, tudo segue como antes."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from darkops import app as app_local
from darkops import custos, leva, muse, seguranca

# montada em pedaços: inteira no arquivo, a conferência de "Chaves no código" acusaria a chave falsa
CHAVE_FALSA = "LLM_" + "1234567890123456" + "_abcdefghijklmnopqrstuvwxyz0123"


def _saida(texto="ok", erro=False, modelo="claude", entrada=1000, saida=500):
    return json.dumps({"type": "result", "is_error": erro, "result": texto, "total_cost_usd": 0.5,
                       "duration_ms": 1200, "usage": {"input_tokens": entrada, "output_tokens": saida},
                       "modelUsage": {modelo: {"inputTokens": entrada, "outputTokens": saida,
                                               "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}}})


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.custos = tmp / "custos.jsonl"
        for alvo in (mock.patch.object(custos, "ARQUIVO", self.custos),
                     mock.patch.object(muse, "ESTADO", tmp / "claude-limite.json"),
                     mock.patch.object(muse, "_env_arquivo", lambda: {}),
                     mock.patch.object(app_local, "ARQUIVO", tmp / "app.json"),
                     mock.patch.object(leva, "_claude", lambda: "claude"),
                     mock.patch.dict(os.environ, {muse.CHAVE: CHAVE_FALSA}),
                     mock.patch.dict(os.environ, {"MUSE_TETO_MES_USD": ""})):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.chamadas = []  # "claude" ou "muse", na ordem

    def falso(self, claude, muse_resp):
        """subprocess.run falso: responde conforme a chamada vai para a Meta (ANTHROPIC_BASE_URL) ou para o Claude."""
        def rodar(args, **kw):
            no_muse = (kw.get("env") or {}).get("ANTHROPIC_BASE_URL") == muse.BASE
            self.chamadas.append("muse" if no_muse else "claude")
            if no_muse:
                self.assertEqual(kw["env"]["ANTHROPIC_AUTH_TOKEN"], CHAVE_FALSA)
            codigo, texto = muse_resp if no_muse else claude
            return subprocess.CompletedProcess(args, codigo, texto, "")
        return mock.patch.object(subprocess, "run", side_effect=rodar)


class Ambiente(Base):
    def test_aponta_para_a_meta_com_bearer_e_todos_os_modelos(self):
        env = muse.ambiente({"PATH": "x", "ANTHROPIC_API_KEY": "sk-velha"})
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://api.meta.ai")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], CHAVE_FALSA)
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        for nome in ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL"):
            self.assertEqual(env[nome], "muse-spark-1.3")
        for nome in ("ANTHROPIC_DEFAULT_HAIKU_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL"):
            self.assertEqual(env[nome], "muse-ember-1.0")
        self.assertEqual(env["PATH"], "x")

    def test_custo_pelo_preco_da_meta(self):
        dados = {"modelUsage": {"muse-spark-1.3": {"inputTokens": 1_000_000, "outputTokens": 1_000_000,
                                                   "cacheReadInputTokens": 1_000_000, "webSearchRequests": 4},
                                "muse-ember-1.0": {"inputTokens": 1_000_000, "outputTokens": 0}}}
        # Spark 1,25 + 4,25 + 0,15 (cache), Ember 0,10, 4 buscas a US$ 2,50 por mil
        self.assertAlmostEqual(muse.custo(dados), 1.25 + 4.25 + 0.15 + 0.10 + 0.01, places=4)

    def test_sem_chave_ou_desligado_nao_fica_pronto(self):
        self.assertTrue(muse.pronto())
        app_local.ARQUIVO.write_text(json.dumps({"reserva_muse": False}), encoding="utf-8")
        self.assertFalse(muse.pronto())
        app_local.ARQUIVO.unlink()
        with mock.patch.dict(os.environ, {muse.CHAVE: ""}):
            self.assertFalse(muse.pronto())

    def test_ocultar_a_chave_da_meta(self):
        self.assertNotIn(CHAVE_FALSA, seguranca.ocultar(f"erro com {CHAVE_FALSA} no pedido"))


class Reserva(Base):
    LIMITE = (1, _saida("Claude AI usage limit reached|1999999999", erro=True))

    def test_limite_do_claude_continua_no_muse(self):
        with self.falso(self.LIMITE, (0, _saida("roteiro do muse", modelo="muse-spark-1.3"))):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertEqual(self.chamadas, ["claude", "muse"])
        self.assertEqual(proc.stdout, "roteiro do muse")
        self.assertIsNone(leva.bateu_limite(proc))
        linhas = [json.loads(l) for l in self.custos.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(linhas[-1]["provedor"], "muse")
        self.assertAlmostEqual(linhas[-1]["custo_usd"], (1000 * 1.25 + 500 * 4.25) / 1e6, places=4)

    def test_depois_do_limite_vai_direto_ao_muse(self):
        with self.falso(self.LIMITE, (0, _saida("a", modelo="muse-spark-1.3"))):
            leva.rodar_claude("pedido", tarefa="roteiro")
            leva.rodar_claude("outro", tarefa="descricao")
        self.assertEqual(self.chamadas, ["claude", "muse", "muse"])

    def test_sem_chave_devolve_o_limite_como_antes(self):
        with mock.patch.dict(os.environ, {muse.CHAVE: ""}), self.falso(self.LIMITE, (0, _saida("x"))):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertEqual(self.chamadas, ["claude"])
        self.assertIsNotNone(leva.bateu_limite(proc))

    def test_muse_falhando_devolve_o_limite_do_claude(self):
        with self.falso(self.LIMITE, (1, "connect ENOTFOUND api.meta.ai")):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertIsNotNone(leva.bateu_limite(proc))
        self.assertIn("reserva do Muse", proc.stderr)

    def test_limite_guardado_e_muse_falhando_tenta_o_claude(self):
        muse.marcar_limite(time.time() + 3600)
        with self.falso((0, _saida("claude voltou")), (1, "erro 500")):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertEqual(self.chamadas, ["muse", "claude"])
        self.assertEqual(proc.stdout, "claude voltou")

    def test_teto_do_mes_para_o_muse(self):
        self.custos.write_text(json.dumps({"data": time.strftime("%Y-%m-%d %H:%M"), "tarefa": "roteiro",
                                           "custo_usd": 25.0, "provedor": "muse"}) + "\n", encoding="utf-8")
        self.assertTrue(muse.no_teto())
        with self.falso(self.LIMITE, (0, _saida("x"))):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertEqual(self.chamadas, ["claude"])
        self.assertIsNotNone(leva.bateu_limite(proc))

    def test_texto_sobre_rate_limit_que_deu_certo_nao_aciona_o_muse(self):
        with self.falso((0, _saida("o rate limit da API do jogo")), (0, _saida("x"))):
            proc = leva.rodar_claude("pedido", tarefa="roteiro")
        self.assertEqual(self.chamadas, ["claude"])
        self.assertEqual(proc.stdout, "o rate limit da API do jogo")

    def test_media_por_video_ignora_o_muse(self):
        linhas = [{"tarefa": "roteiro", "custo_usd": 2.0, "segundos": 60},
                  {"tarefa": "roteiro", "custo_usd": 0.4, "segundos": 60, "provedor": "muse"}]
        self.custos.write_text("".join(json.dumps(l) + "\n" for l in linhas), encoding="utf-8")
        self.assertEqual(custos._medias()["roteiro"]["n"], 1)


class Chave(unittest.TestCase):
    def test_confere_a_chave_na_api_da_meta(self):
        from darkops import chaves
        with mock.patch.object(chaves, "_pedir", return_value=200) as pedir:
            ok, texto = chaves.validar(muse.CHAVE, CHAVE_FALSA, {})
        self.assertTrue(ok)
        url, cabecalhos = pedir.call_args.args[:2]
        self.assertEqual(url, "https://api.meta.ai/v1/models")
        self.assertEqual(cabecalhos["Authorization"], f"Bearer {CHAVE_FALSA}")


if __name__ == "__main__":
    unittest.main()
