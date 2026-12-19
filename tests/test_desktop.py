# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""App instalável (desktop/, Tauri 2): a casca não ganha permissão nenhuma, a página do Estúdio não fala com o IPC,
a versão acompanha a do app, nada de segredo vai no pacote e a rota /desktop.json só responde no PC."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
DESKTOP = RAIZ / "desktop"
TAURI = DESKTOP / "src-tauri"


def conf() -> dict:
    return json.loads((TAURI / "tauri.conf.json").read_text(encoding="utf-8"))


class AppInstalavel(unittest.TestCase):
    def test_versao_igual_ao_app(self):
        from darkops import __version__
        self.assertEqual(conf()["version"], __version__)
        cargo = (TAURI / "Cargo.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'(?m)^version = "([^"]+)"', cargo)[1], __version__)
        self.assertEqual(json.loads((DESKTOP / "package.json").read_text(encoding="utf-8"))["version"], __version__)

    def test_sem_permissao_e_sem_ipc_remoto(self):
        """Capabilities vazias, só para a janela principal, sem endereço remoto (o Estúdio não chama o Tauri) e sem
        o plugin shell em lugar nenhum."""
        pasta = TAURI / "capabilities"
        arquivos = list(pasta.glob("*.json"))
        self.assertEqual([a.name for a in arquivos], ["principal.json"])
        cap = json.loads(arquivos[0].read_text(encoding="utf-8"))
        self.assertEqual(cap["permissions"], [])
        self.assertEqual(cap["windows"], ["principal"])
        self.assertNotIn("remote", cap)
        c = conf()
        self.assertEqual(c["app"]["security"]["capabilities"], ["principal"])
        self.assertFalse(c["app"].get("withGlobalTauri"))
        self.assertNotIn("dangerousDisableAssetCspModification", c["app"]["security"])
        self.assertNotIn("'unsafe-inline'", c["app"]["security"]["csp"].split("script-src", 1)[1].split(";")[0])
        cargo = (TAURI / "Cargo.toml").read_text(encoding="utf-8")
        principal = (TAURI / "src" / "main.rs").read_text(encoding="utf-8")
        for texto in (cargo, principal, json.dumps(c)):
            self.assertNotIn("plugin-shell", texto)
            self.assertNotIn("tauri_plugin_shell", texto)
        self.assertNotIn("devtools", cargo)

    def test_janela_so_navega_no_estudio(self):
        """A janela só vai para 127.0.0.1 na porta do Estúdio e para a tela de abertura; o resto abre fora, e só
        http ou https (o Rust também testa isso em cargo test)."""
        principal = (TAURI / "src" / "main.rs").read_text(encoding="utf-8")
        self.assertIn(".on_navigation(", principal)
        self.assertIn(".on_new_window(", principal)
        self.assertIn('url.host_str() == Some("127.0.0.1") && url.port() == Some(porta)', principal)
        self.assertIn('matches!(url.scheme(), "http" | "https")', principal)
        self.assertIn('"--sem-navegador"', principal)

    def test_updater_pelos_releases(self):
        c = conf()
        atualizador = c["plugins"]["updater"]
        self.assertEqual(atualizador["endpoints"],
                         ["https://github.com/VincFreitas/projeto-canais/releases/latest/download/latest.json"])
        self.assertTrue(all(e.startswith("https://") for e in atualizador["endpoints"]))
        self.assertTrue(c["bundle"]["createUpdaterArtifacts"])
        self.assertTrue(c["bundle"]["useLocalToolsDir"], "as ferramentas do instalador não podem ir para o AppData")
        self.assertEqual(c["bundle"]["windows"]["nsis"]["installMode"], "currentUser")
        if atualizador.get("pubkey"):
            from darkops.desktop import chave_em_base64
            self.assertTrue(chave_em_base64(atualizador["pubkey"]))

    def test_nada_de_segredo_no_pacote(self):
        """O pacote leva só a tela de abertura e os ícones; a chave do updater fica em credenciais/ (fora do Git)."""
        c = conf()
        self.assertNotIn("resources", c["bundle"])
        self.assertNotIn("externalBin", c["bundle"])
        self.assertEqual(c["build"]["frontendDist"], "../carregando")
        nomes = sorted(p.name for p in (DESKTOP / "carregando").iterdir())
        self.assertEqual(nomes, ["carregando.css", "carregando.js", "index.html", "logo.svg"])
        ignorado = (RAIZ / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("credenciais/", ignorado)
        for regra in ("desktop/node_modules/", "desktop/src-tauri/target/", "desktop/src-tauri/gen/"):
            self.assertIn(regra, ignorado)
        from darkops import desktop
        self.assertEqual(desktop.CHAVE.parent.name, "credenciais")
        texto = json.dumps(c) + (TAURI / "src" / "main.rs").read_text(encoding="utf-8")
        self.assertNotRegex(texto, r"(?i)(private.?key|secret|senha|password)\s*[:=]")

    def test_tela_de_abertura_sem_script_inline(self):
        html = (DESKTOP / "carregando" / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)[^>]*>")
        self.assertNotRegex(html, r"\son\w+=")
        js = (DESKTOP / "carregando" / "carregando.js").read_text(encoding="utf-8")
        self.assertIn("textContent", js)
        self.assertNotIn("innerHTML", js)
        from darkops.app import logo_svg
        self.assertEqual((DESKTOP / "carregando" / "logo.svg").read_text(encoding="utf-8"), logo_svg())

    def test_icones_da_logo(self):
        for nome in conf()["bundle"]["icon"]:
            self.assertTrue((TAURI / nome).exists(), nome)

    def test_rota_desktop_so_no_pc(self):
        from darkops.estudio import app
        c = app.test_client()
        r = c.get("/desktop.json", headers={"Host": "127.0.0.1:8765"})
        self.assertEqual(r.status_code, 200)
        dados = r.get_json()
        self.assertEqual(set(dados), {"versao", "pasta", "agendador", "proxima", "canais"})
        self.assertEqual(r.headers.get("Cache-Control"), "no-store")
        self.assertNotIn("Access-Control-Allow-Origin", r.headers)
        for canal in dados["canais"]:
            self.assertEqual(set(canal), {"id", "nome", "ativo", "postados", "ultimo", "falha", "proximo"})
        self.assertEqual(c.get("/desktop.json", headers={"Host": "exemplo.invalid"}).status_code, 403)
        self.assertEqual(c.get("/desktop.json", headers={"Host": "127.0.0.1:8765"},
                               environ_base={"REMOTE_ADDR": "192.168.0.9"}).status_code, 403)

    def test_latest_json(self):
        from darkops.desktop_release import latest_json
        with tempfile.TemporaryDirectory() as pasta:
            p = Path(pasta)
            (p / "Projeto-Canais_0.1.0_x64-setup.exe").write_bytes(b"x")
            (p / "Projeto-Canais_0.1.0_x64-setup.exe.sig").write_text("assinatura-win", encoding="utf-8")
            (p / "Projeto-Canais_0.1.0_x64_pt-BR.msi").write_bytes(b"x")
            (p / "Projeto-Canais_aarch64.app.tar.gz").write_bytes(b"x")
            (p / "Projeto-Canais_aarch64.app.tar.gz.sig").write_text("assinatura-mac", encoding="utf-8")
            (p / "projeto-canais_0.1.0_amd64.AppImage").write_bytes(b"x")
            dados = latest_json(p, "0.1.0", repo="dono/repo")
        self.assertEqual(sorted(dados["platforms"]), ["darwin-aarch64", "windows-x86_64"])
        win = dados["platforms"]["windows-x86_64"]
        self.assertEqual(win["signature"], "assinatura-win")
        self.assertEqual(win["url"], "https://github.com/dono/repo/releases/download/v0.1.0/Projeto-Canais_0.1.0_x64-setup.exe")
        self.assertEqual(dados["version"], "0.1.0")

    def test_workflow_so_com_acoes_do_github(self):
        """O repositório só aceita ações do próprio GitHub: o release roda o CLI do Tauri, sem a tauri-action."""
        texto = (RAIZ / ".github" / "workflows" / "desktop.yml").read_text(encoding="utf-8")
        acoes = re.findall(r"uses:\s*([\w.-]+)/", texto)
        self.assertTrue(acoes)
        self.assertEqual(set(acoes), {"actions"})
        self.assertIn("secrets.TAURI_SIGNING_PRIVATE_KEY", texto)
        self.assertIn("contents: read", texto)
        # o release leva só os arquivos do app (no 0.74.0 foram junto as ferramentas linuxdeploy do bundle do Linux)
        self.assertIn('-type f -name "Projeto Canais*"', texto)


if __name__ == "__main__":
    unittest.main()
