# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Auxiliares dos testes do motor de bonecos: dados mínimos da página e fotos de quadros pelo Chromium do projeto."""
import hashlib
import json

from darkops import bonecos, config

DADOS = config.RAIZ / "tests" / "dados" / "bonecos"
ELENCO = json.loads((DADOS / "elenco.json").read_text(encoding="utf-8"))
LARGURA, ALTURA = 540, 960  # metade do vertical: o mesmo desenho, mais rápido no SwiftShader


def dados_minimos(duracao: float = 2.0, cenario: str = "sala") -> dict:
    """Dois personagens do elenco de teste, uma fala curta, um plano e um gesto."""
    lia, beto = ELENCO["personagens"][:2]
    palavras = [{"palavra": w, "inicio": round(.3 + i * .32, 3), "fim": round(.3 + i * .32 + .26, 3)}
                for i, w in enumerate("Olha só que coisa".split())]
    return {
        "largura": LARGURA, "altura": ALTURA, "fps": 30, "duracao": duracao, "titulo": "Teste do motor", "semente": 7,
        "qualidade": {"escala": 1, "sombra": 1024, "bloom": True},
        "aparencia": {"cor_marca": "#3f8fd2", "legenda_cor": "#ffd84a"},
        "personagens": {p["id"]: {"nome": p["nome"], "aparencia": p["aparencia"]} for p in (lia, beto)},
        "cores": {lia["id"]: "#ffd84a", beto["id"]: "#7fe0ff", "narrador": "#ffffff"},
        "cenas": [{"ini": 0.0, "dur": duracao, "quem": lia["id"], "texto": "Olha só que coisa", "palavras": palavras}],
        "planos": [{"cena": 0, "ini": 0.0, "fim": duracao, "cenario": cenario,
                    "camera": {"tipo": "aproxima", "alvo": lia["id"]}, "presentes": [lia["id"], beto["id"]]}],
        "acoes": [{"t": .3, "plano": 0, "cena": 0, "quem": lia["id"], "gesto": "fala"}],
        "efeito": None,
    }


def _abrir(pg, d: dict) -> None:
    pg.evaluate("d => window.__bonecos.iniciar(d)", d)


def foto(d: dict, tempos: list[float]) -> list[str]:
    """SHA-1 do PNG de cada instante, pedidos nessa ordem na mesma página."""
    saida = []
    with bonecos.pagina(d["largura"], d["altura"]) as (pg, _):
        _abrir(pg, d)
        for t in tempos:
            pg.evaluate("t => window.__bonecos.quadro(t)", t)
            saida.append(hashlib.sha1(pg.screenshot(type="png")).hexdigest())
    return saida


def erros(d: dict) -> list[str]:
    """Erros de JavaScript ao iniciar e desenhar o começo, o meio e o fim."""
    with bonecos.pagina(d["largura"], d["altura"]) as (pg, erros_pagina):
        _abrir(pg, d)
        for t in (0, d["duracao"] / 2, d["duracao"]):
            pg.evaluate("t => window.__bonecos.quadro(t)", t)
        return erros_pagina + pg.evaluate("() => window.__bonecos.info.erros")


def catalogo() -> dict:
    with bonecos.pagina(LARGURA, ALTURA) as (pg, _):
        return pg.evaluate("() => window.__bonecos.catalogo()")
