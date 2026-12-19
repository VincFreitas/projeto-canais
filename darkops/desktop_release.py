# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""O latest.json que o updater do app instalável (desktop/) lê no release do GitHub. Só biblioteca padrão: o job de
publicar do .github/workflows/desktop.yml carrega este arquivo sozinho, sem instalar o resto do app."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

REPO = "VincFreitas/projeto-canais"

PLATAFORMAS = {  # chave do updater do Tauri → como o arquivo do updater termina
    "windows-x86_64": "-setup.exe", "darwin-aarch64": ".app.tar.gz", "darwin-x86_64": ".app.tar.gz",
    "linux-x86_64": ".AppImage",
}


def latest_json(pasta: Path, versao: str, notas: str = "", repo: str = REPO) -> dict:
    """O latest.json que o updater lê, a partir dos arquivos do release (cada um com o seu .sig)."""
    tag = f"v{versao}"
    plataformas = {}
    for chave, final in PLATAFORMAS.items():
        for arquivo in sorted(pasta.rglob(f"*{final}")):
            assinatura = arquivo.with_name(arquivo.name + ".sig")
            if not assinatura.exists():
                continue
            if chave.startswith("darwin") and (("aarch64" in arquivo.name) != chave.endswith("aarch64")):
                continue
            nome = arquivo.name.replace(" ", ".")  # o workflow já troca espaço por hífen; o GitHub trocaria por ponto
            plataformas[chave] = {"signature": assinatura.read_text(encoding="utf-8").strip(),
                                  "url": f"https://github.com/{repo}/releases/download/{tag}/{nome}"}
            break
    if not plataformas:
        raise SystemExit("nenhum arquivo assinado do updater no release")
    return {"version": versao, "notes": notas or f"Projeto Canais {versao}",
            "pub_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "platforms": plataformas}
