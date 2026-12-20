# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""O que derrubou o alcance do Enigma em 2026-11-15:
- a capa preta (o primeiro quadro vazio);
- o roteiro longo demais para a duração do canal;
- o horário perdido com o PC desligado;
- o n8n que só postava no primeiro canal da lista (no PC, trocado pelo agendador próprio em 2026-11-18)."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from darkops import auditoria, conferir, leva, nuvem, prancha  # noqa: E402

ENIGMA = {"nicho": "misterios", "formato": "vertical", "duracao_s": 60, "velocidade": "+0%"}
PULGA = {"nicho": "como funciona", "formato": "vertical", "duracao_s": 90, "velocidade": "+0%"}


def _video(destino: Path, com_assunto: bool) -> Path:
    desenho = ",drawbox=x=20:y=60:w=70:h=40:color=white:t=fill" if com_assunto else ""
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=0x0B0F14:s=108x192:d=1:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-vf", "format=yuv420p" + desenho, "-shortest", "-c:v", "libx264", "-c:a", "aac", str(destino)],
                   check=True)
    return destino


class TestCapa(unittest.TestCase):
    def test_primeiro_quadro_vazio_e_erro(self):
        with tempfile.TemporaryDirectory() as pasta:
            vazio = conferir.conferir(_video(Path(pasta) / "vazio.mp4", False))
            cheio = conferir.conferir(_video(Path(pasta) / "cheio.mp4", True))
        capa = lambda r: [a for a in r["achados"] if "primeiro quadro" in a["texto"]]  # noqa: E731
        self.assertEqual(capa(vazio)[0]["nivel"], "erro")
        self.assertEqual(capa(cheio), [])

    def test_texto_da_capa(self):
        self.assertEqual(prancha.capa({"titulo": "Moai: como andaram sem roda #shorts"}, {}),
                         "Moai: como andaram sem roda")
        self.assertEqual(prancha.capa({"titulo": "x"}, {"capa": "Outro texto"}), "Outro texto")


class TestTamanho(unittest.TestCase):
    def _roteiro(self, palavras: int, **extra) -> dict:
        fala = " ".join(["palavra"] * (palavras - 1))
        return {"cenas": [{"texto": "Por que ninguém sabe?"}, {"texto": fala}], "fontes": ["x"], **extra}

    def test_fala_longa_para_o_canal_trava(self):
        erros = [p for p in auditoria.auditar(self._roteiro(310), ENIGMA) if p["parte"] == "tamanho"]
        self.assertEqual(erros[0]["nivel"], "erro")
        self.assertEqual([p for p in auditoria.auditar(self._roteiro(170), ENIGMA) if p["parte"] == "tamanho"], [])
        # o roteiro diz a duração pedida no Novo vídeo; corte de live não conta
        self.assertEqual([p for p in auditoria.auditar(self._roteiro(310, duracao_alvo_s=110), ENIGMA)
                          if p["parte"] == "tamanho"], [])
        self.assertEqual([p for p in auditoria.auditar(self._roteiro(310, tipo="corte"), ENIGMA)
                          if p["parte"] == "tamanho"], [])

    def test_explicativo_so_no_como_funciona(self):
        self.assertFalse(leva.explicativo(ENIGMA))
        self.assertTrue(leva.explicativo(PULGA))
        pedido = leva._formato_e_tamanho(ENIGMA)
        minimo, maximo = auditoria.palavras_alvo(60, "+0%")
        self.assertIn("não o explicativo", pedido)
        self.assertIn(f"de {minimo} a {maximo} palavras", pedido)
        self.assertNotIn("não o explicativo", leva._formato_e_tamanho(PULGA))
        self.assertGreater(auditoria.palavras_por_segundo("+15%"), auditoria.palavras_por_segundo("+0%"))


class PerfilFalso:
    def __init__(self, pasta: Path, horarios: list[str]):
        self.dados = {"horarios": horarios, "mercado": "pt-BR"}
        self.controle = pasta


class TestHorarioPerdido(unittest.TestCase):
    def test_pc_ligado_depois_ainda_posta_uma_vez(self):
        brasilia = datetime.now(nuvem.BRASILIA)
        duas_horas_antes = (brasilia - timedelta(hours=2)).strftime("%H:%M")
        with tempfile.TemporaryDirectory() as pasta:
            perfil = PerfilFalso(Path(pasta), [duas_horas_antes])
            slot = nuvem.slot_pendente(perfil)
            self.assertIsNotNone(slot)  # 2 h depois do horário ainda conta
            self.assertTrue(nuvem.reservar_slot(perfil))
            self.assertFalse(nuvem.reservar_slot(perfil))  # a rodada seguinte não posta de novo
            reserva = Path(pasta) / "slot-reservado.json"
            antiga = (datetime.now(timezone.utc) - timedelta(minutes=nuvem.RESERVA_MIN + 1)).isoformat()
            reserva.write_text(json.dumps({"slot": slot, "em": antiga}), encoding="utf-8")
            self.assertTrue(nuvem.reservar_slot(perfil))  # a postagem caiu: tenta de novo
            nuvem.registrar_slot(perfil, "x")
            self.assertIsNone(nuvem.slot_pendente(perfil))  # já postado


class TestTodosOsCanais(unittest.TestCase):
    def test_agendador_posta_em_cada_canal(self):
        """No n8n 2.x o Execute Command vinha com "Execute Once" ligado: só o 1º canal postava (Pulga parada de 12 a
        15/11). No PC quem posta agora é o agendador próprio: todo canal ativo com horário pendente passa, um por vez."""
        from unittest import mock
        from darkops import agendador, perfis
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(perfis, "PERFIS", Path(tmp) / "perfis"),                 mock.patch.object(agendador, "PASTA", Path(tmp) / "agendador"),                 mock.patch.object(agendador, "REGISTRO", Path(tmp) / "agendador" / "r.log"),                 mock.patch.object(agendador, "n8n_cuida", return_value=False),                 mock.patch.object(nuvem, "slot_pendente", return_value="2026-11-18 12:00"):
            for pid in ("enigma", "pulga", "terceiro"):
                perfis.Perfil(pid).salvar({"ativo": True, "horarios": ["12:00", "19:00"]})
            vistos = []

            def cli(pid, *args):
                if args[0] == "fila-proximo":
                    vistos.append(pid)
                    return True, "", {"vazia": False, "roteiro": str(agendador.config.RAIZ / "perfis" / pid / "fila" / "a.json")}
                return True, "", {}
            with mock.patch.object(agendador, "_cli", side_effect=cli):
                agendador.rodar("postagem", forcar=True)
        self.assertEqual(sorted(vistos), ["enigma", "pulga", "terceiro"])

    def test_nuvem_roda_o_comando_para_cada_canal(self):
        """A nuvem (GitHub Actions) continua no n8n: lá o "Execute Once" tem de seguir desligado em todo nó por canal."""
        w = json.loads(nuvem.workflow_n8n_nuvem())
        por_canal = [n for n in w["nodes"] if n["type"].endswith("executeCommand")
                     and "Separar perfis" in n["parameters"].get("command", "")]
        self.assertTrue(por_canal)
        for n in por_canal:
            self.assertIs(n["parameters"].get("executeOnce"), False, n["name"])


if __name__ == "__main__":
    unittest.main()
