# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Agendador próprio (agendador.py, no lugar do n8n desde 2026-11-18): horários das rodadas, travas, a postagem de
cada canal na ordem, o n8n antigo ainda ligado e a tarefa do sistema. Nada posta de verdade: os comandos da CLI são
trocados por um falso que só anota a chamada, e tudo grava numa pasta temporária."""
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from darkops import agendador, config, nuvem, perfis, sistema  # noqa: E402

BR = agendador.BRASILIA


class ComPasta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        for alvo, valor in ((agendador, {"PASTA": base / "agendador", "REGISTRO": base / "agendador" / "r.log"}),
                            (perfis, {"PERFIS": base / "perfis"})):
            for nome, caminho in valor.items():
                p = mock.patch.object(alvo, nome, caminho)
                p.start()
                self.addCleanup(p.stop)
        p = mock.patch.object(agendador, "n8n_cuida", return_value=False)
        p.start()
        self.addCleanup(p.stop)


class Horarios(unittest.TestCase):
    def test_marco_de_cada_rodada(self):
        agora = datetime(2026, 11, 18, 12, 7, tzinfo=BR)
        self.assertEqual(agendador.marco("postagem", agora), datetime(2026, 11, 18, 12, 0, tzinfo=BR))
        self.assertEqual(agendador.marco("comentarios", agora), datetime(2026, 11, 18, 9, 15, tzinfo=BR))  # 12h15 não chegou
        self.assertEqual(agendador.marco("aprender", agora), datetime(2026, 11, 17, 20, 0, tzinfo=BR))
        self.assertEqual(agendador.marco("rotinas", agora), datetime(2026, 11, 18, 3, 0, tzinfo=BR))

    def test_o_fuso_e_o_de_brasilia_e_nao_o_do_windows(self):
        # 02h30 em UTC-4 (o fuso do PC do dono) já são 03h30 em Brasília: as rotinas das 3h venceram
        from datetime import timezone
        agora = datetime(2026, 11, 18, 2, 30, tzinfo=timezone(timedelta(hours=-4)))
        self.assertEqual(agendador.marco("rotinas", agora), datetime(2026, 11, 18, 3, 0, tzinfo=BR))


class Vencidas(ComPasta):
    def test_ligado_agora_so_a_postagem_confere_ja(self):
        agora = datetime(2026, 11, 18, 12, 7, tzinfo=BR)
        self.assertEqual(agendador.vencidas(agora), ["postagem"])  # as outras esperam o próximo horário delas

    def test_horario_perdido_roda_uma_vez_na_passada_seguinte(self):
        agendador.vencidas(datetime(2026, 11, 18, 12, 7, tzinfo=BR))  # linha de base
        agendador._gravar("postagem", {"marco": datetime(2026, 11, 18, 12, 0, tzinfo=BR).isoformat()})
        # o PC dormiu das 12h10 às 23h: cada rodada perdida roda uma vez só
        depois = agendador.vencidas(datetime(2026, 11, 18, 23, 0, tzinfo=BR))
        self.assertEqual(depois, ["postagem", "comentarios", "aprender"])
        self.assertNotIn("whatsapp", depois)  # WhatsApp desligado

    def test_rodada_feita_nao_repete_no_mesmo_horario(self):
        with mock.patch.dict(agendador.EXECUTAR, {"postagem": lambda: ("feito", "ok")}):
            self.assertEqual(agendador.rodar("postagem")["resultado"], "feito")
            self.assertEqual(agendador.rodar("postagem")["resultado"], "em-dia")
        self.assertNotIn("postagem", agendador.vencidas())

    def test_duas_passadas_nunca_rodam_a_mesma_rodada(self):
        with sistema.trava_exclusiva(agendador.PASTA / "postagem.trava") as pegou:
            self.assertTrue(pegou)
            self.assertFalse(agendador.livre("postagem"))
            self.assertEqual(agendador.rodar("postagem", forcar=True)["resultado"], "ocupado")
        self.assertTrue(agendador.livre("postagem"))  # a trava some com quem a pegou

    def test_rotinas_perto_de_postar_ficam_para_depois(self):
        from darkops import rotinas
        anterior = datetime(2026, 11, 17, 3, 0, tzinfo=BR).isoformat()
        agendador._gravar("rotinas", {"marco": anterior})
        with mock.patch.object(rotinas, "_perto_de_postar", return_value=True), \
                mock.patch.object(agendador, "_cli") as cli:
            r = agendador.rodar("rotinas", forcar=True)
        cli.assert_not_called()
        self.assertEqual(r["resultado"], "adiado")
        self.assertEqual(agendador.estado("rotinas")["marco"], anterior)  # não conta como feita
        self.assertTrue(agendador._atendido("rotinas"))  # nos próximos 10 min não dispara de novo
        depois = datetime.fromisoformat(r["tentar_depois"]) + timedelta(minutes=1)
        self.assertFalse(agendador._atendido("rotinas", depois))  # e depois volta a tentar

    def test_erro_dentro_da_rodada_nao_derruba_quem_chamou(self):
        def explode():
            raise RuntimeError("caiu")
        with mock.patch.dict(agendador.EXECUTAR, {"aprender": explode}):
            r = agendador.rodar("aprender", forcar=True)
        self.assertEqual(r["resultado"], "erro")
        self.assertIn("caiu", r["texto"])


class Postagem(ComPasta):
    def setUp(self):
        super().setUp()
        for pid in ("aaa", "bbb", "pausado"):
            perfis.Perfil(pid).salvar({"ativo": pid != "pausado", "horarios": ["12:00", "19:00"]})
        self.chamadas = []
        self.falhar = set()

        def cli(pid, *args):
            self.chamadas.append((pid, *args))
            if (pid, args[0]) in self.falhar:
                return False, "Traceback\nSystemExit: deu \"ruim\" & $erro | <x>", {}
            if args[0] == "fila-proximo":
                roteiro = config.RAIZ / "perfis" / pid / "fila" / f"001-{pid}.json"
                return True, "", {"perfil": pid, "vazia": False, "roteiro": str(roteiro)}
            return True, "", {"ok": True}
        p = mock.patch.object(agendador, "_cli", side_effect=cli)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(nuvem, "slot_pendente", return_value="2026-11-18 12:00")
        p.start()
        self.addCleanup(p.stop)

    def comandos(self, pid):
        return [c[1] for c in self.chamadas if c[0] == pid]

    def test_cada_canal_posta_um_de_cada_vez_e_na_ordem(self):
        """O n8n 2.x só postava no primeiro canal da lista (Execute Once): aqui todo canal ativo passa."""
        r = agendador.rodar("postagem", forcar=True)
        self.assertEqual(r["resultado"], "feito")
        ordem = [p.id for p in perfis.listar() if p.dados.get("ativo")]
        caminho = ["fila-proximo", "fila-produzir", "publicar-youtube", "publicar-instagram", "fila-concluir", "leva"]
        for pid in ordem:
            self.assertEqual(self.comandos(pid), caminho, pid)
        # um canal termina antes do próximo começar
        self.assertEqual([c[0] for c in self.chamadas], [pid for pid in ordem for _ in caminho])
        self.assertEqual(self.comandos("pausado"), [])
        self.assertIn(("aaa", "leva", "--se-faltar", "--fundo"), self.chamadas)

    def test_falha_num_canal_registra_e_o_proximo_segue(self):
        self.falhar = {("aaa", "publicar-youtube")}
        r = agendador.rodar("postagem", forcar=True)
        self.assertEqual(r["resultado"], "erro")
        falha = next(c for c in self.chamadas if c[0] == "aaa" and c[1] == "registrar-falha")
        self.assertEqual(falha[2:4], ("--etapa", "Publicar no YouTube"))
        mensagem = falha[5]
        for c in "\"%&|<>^$`'!\r\n":
            self.assertNotIn(c, mensagem)
        self.assertNotIn("publicar-instagram", self.comandos("aaa"))  # parou no erro, como o n8n
        self.assertIn("fila-concluir", self.comandos("bbb"))

    def test_fila_vazia_ou_horario_ja_atendido_nao_produz(self):
        def vazia(pid, *args):
            self.chamadas.append((pid, *args))
            return True, "", {"perfil": pid, "vazia": True, "atendido_por": "nuvem"}
        agendador._cli.side_effect = vazia
        r = agendador.rodar("postagem", forcar=True)
        self.assertEqual(r["resultado"], "feito")
        self.assertEqual({c[1] for c in self.chamadas}, {"fila-proximo"})
        self.assertIn("nuvem", r["texto"])

    def test_roteiro_fora_da_pasta_de_perfis_e_recusado(self):
        def fora(pid, *args):
            self.chamadas.append((pid, *args))
            if args[0] == "fila-proximo":
                return True, "", {"vazia": False, "roteiro": str(Path(tempfile.gettempdir()) / "x.json")}
            return True, "", {}
        agendador._cli.side_effect = fora
        agendador.rodar("postagem", forcar=True)
        self.assertNotIn("fila-produzir", {c[1] for c in self.chamadas})

    def test_sem_canal_na_hora_nao_chama_nada(self):
        with mock.patch.object(nuvem, "slot_pendente", return_value=None):
            r = agendador.rodar("postagem", forcar=True)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(r["resultado"], "feito")

    def test_n8n_antigo_ligado_o_agendador_espera(self):
        """Migração sem post duplicado: com o n8n de pé e o workflow ligado, quem posta é ele."""
        with mock.patch.object(agendador, "n8n_cuida", return_value=True):
            r = agendador.rodar("postagem", forcar=True)
        self.assertEqual(r["resultado"], "n8n")
        self.assertEqual(self.chamadas, [])

    def test_na_nuvem_quem_agenda_e_o_actions(self):
        with mock.patch.dict("os.environ", {"DARKOPS_NUVEM": "1"}):
            self.assertEqual(agendador.rodar_vencidas(), [])
        self.assertEqual(self.chamadas, [])


class ReservaDoHorario(unittest.TestCase):
    def test_reserva_com_trava_nao_deixa_duas_rodadas_no_mesmo_segundo(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(perfis, "PERFIS", Path(tmp) / "perfis"), \
                mock.patch.object(config, "RAIZ", Path(tmp)):
            p = perfis.Perfil("t")
            p.salvar({"ativo": True, "horarios": ["12:00", "19:00"]})
            with mock.patch.object(nuvem, "slot_atual", return_value="2026-11-18 12:00"):
                with sistema.trava_exclusiva(nuvem.trava_do_slot(p)):
                    self.assertFalse(nuvem.reservar_slot(p, "a"))  # outra rodada está reservando agora
                self.assertTrue(nuvem.reservar_slot(p, "a"))
                self.assertFalse(nuvem.reservar_slot(p, "b"))  # a primeira segura o horário
                self.assertEqual(nuvem.postando_agora(p), "a")


class TarefaDoSistema(unittest.TestCase):
    def test_xml_do_agendador_de_tarefas(self):
        xml = sistema._xml_tarefa(Path("C:/Pasta com espaço/.venv/Scripts/pythonw.exe"),
                                  ["-m", "darkops", "agendador", "--rodar"], Path("C:/Pasta com espaço"), 5, "a & b")
        raiz = ET.fromstring(xml.split("?>", 1)[1])
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(raiz.find(".//t:Command", ns).text, "C:\\Pasta com espaço\\.venv\\Scripts\\pythonw.exe"
                         if sistema.WINDOWS else "C:/Pasta com espaço/.venv/Scripts/pythonw.exe")
        self.assertEqual(raiz.find(".//t:Arguments", ns).text, "-m darkops agendador --rodar")
        self.assertEqual(raiz.find(".//t:Interval", ns).text, "PT5M")
        self.assertEqual(raiz.find(".//t:StartWhenAvailable", ns).text, "true")  # PC ligado depois do horário
        self.assertEqual(raiz.find(".//t:DisallowStartIfOnBatteries", ns).text, "false")
        self.assertIsNotNone(raiz.find(".//t:WorkingDirectory", ns))

    def test_cron_e_launchd_sem_shell_solto(self):
        with mock.patch.object(sistema, "WINDOWS", False), mock.patch.object(sistema, "MACOS", False), \
                mock.patch.object(sistema.shutil, "which", return_value="/usr/bin/crontab"), \
                mock.patch.object(sistema, "_crontab", return_value="0 1 * * * outra coisa\n"), \
                mock.patch.object(sistema.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            sistema.tarefa_periodica_instalar("Projeto Canais - agendador", PurePosixPath("/home/x/p c/.venv/bin/python"),
                                              ["-m", "darkops", "agendador", "--rodar"], PurePosixPath("/home/x/p c"), 5)
        enviado = run.call_args.kwargs["input"]
        self.assertIn("0 1 * * * outra coisa", enviado)  # o que já estava no cron fica
        linha = enviado.strip().splitlines()[-1]
        self.assertTrue(linha.startswith("*/5 * * * * cd '/home/x/p c' && '/home/x/p c/.venv/bin/python' -m darkops"))
        self.assertTrue(linha.endswith("# projeto-canais:projeto-canais-agendador"))

    def test_garantir_nao_instala_nos_testes_do_github(self):
        with mock.patch.dict("os.environ", {"GITHUB_ACTIONS": "true"}), \
                mock.patch.object(agendador, "instalar") as instalar:
            self.assertEqual(agendador.garantir_tarefa(), "desligado")
        instalar.assert_not_called()


class Mensagem(unittest.TestCase):
    def test_mensagem_de_falha_sem_shell_e_curta(self):
        texto = agendador._mensagem("linha 1\n" + "x" * 500 + "\nC:\\pasta\\arquivo \"$TOKEN\" & del | <a>")
        self.assertLessEqual(len(texto), 300)
        for c in "\"%&|<>^$`'!\\":
            self.assertNotIn(c, texto)

    def test_resultado_lido_da_ultima_linha(self):
        saida = 'log\nRESULTADO {"vazia": true}\nmais log\nRESULTADO {"vazia": false, "roteiro": "a.json"}\n'
        self.assertEqual(agendador._resultado(saida), {"vazia": False, "roteiro": "a.json"})
        self.assertEqual(agendador._resultado("sem nada"), {})


if __name__ == "__main__":
    unittest.main()
