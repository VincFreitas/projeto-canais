# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais
"""Muse da Meta como reserva do Claude (decisão do dono em 2026-12-06, modelo Muse Spark).

Quando o plano do Claude bate no limite, `leva.rodar_claude` repete a mesma chamada no mesmo Claude Code, apontado
para a Messages API da Meta, que fala o formato da Anthropic (guia oficial: dev.meta.ai/docs/coding-agents). O
pedido, as ferramentas, os NEGADOS e o ambiente sem segredos são os mesmos; só mudam o endereço, a chave (Bearer) e
os modelos. Se o Muse falhar, tudo segue como antes: a leva adia e volta sozinha.

- Chave: META_MODEL_API_KEY no .env (cifrada pelo cofre; Estúdio > Chaves). Sem chave, a reserva fica desligada;
  "reserva_muse": false no app.json também desliga.
- Só o modo Standard: o Contributor é mais barato, mas a Meta treina com o conteúdo (os comentários dos espectadores
  iriam junto).
- Teto do mês: MUSE_TETO_MES_USD (padrão US$ 20), somado de dados/custos.jsonl. Passou do teto, volta a adiar.
- Depois de um limite, as chamadas vão direto ao Muse até a hora em que o Claude libera (dados/claude-limite.json).
"""
from __future__ import annotations

import json
import os
import time

from . import config

CHAVE = "META_MODEL_API_KEY"
BASE = "https://api.meta.ai"  # o Claude Code acrescenta /v1/messages
PRINCIPAL = "muse-spark-1.3"
LEVE = "muse-ember-1.0"
# preço em dólar por milhão de tokens: entrada, entrada lida do cache, saída (dev.meta.ai/docs/pricing-rate-limits,
# 2026-12-06). O Ember cobra mais acima de 200 mil tokens de entrada, o que as tarefas do app não chegam a usar.
PRECO = {"muse-spark-1.3": (1.25, 0.15, 4.25), "muse-ember-1.0": (0.10, 0.004, 0.50),
         "muse-wonder-1.0": (4.00, 0.20, 20.00)}
BUSCA_POR_MIL = 2.50  # busca na web (web_search), além dos tokens
TETO_PADRAO = 20.0
ESPERA_PADRAO_S = 30 * 60      # o Claude não disse quando libera: tenta de novo em 30 min
ESPERA_MAX_S = 7 * 24 * 3600   # hora de volta absurda (ou limite semanal) nunca prende o app no Muse por mais que isso
ESTADO = config.RAIZ / "dados" / "claude-limite.json"


def _env_arquivo() -> dict:
    """O .env como está no disco (a chave salva pelo Estúdio depois que este processo abriu)."""
    from dotenv import dotenv_values
    return dict(dotenv_values(config.RAIZ / ".env"))


def chave() -> str:
    valor = (os.environ.get(CHAVE) or "").strip()
    if not valor:
        from .cofre import abrir_env
        try:
            valor = (abrir_env(_env_arquivo().get(CHAVE)) or "").strip()
        except Exception:  # noqa: BLE001 — chave que não abre conta como faltando
            valor = ""
    return valor


def teto() -> float:
    try:
        return float(os.environ.get("MUSE_TETO_MES_USD") or TETO_PADRAO)
    except ValueError:
        return TETO_PADRAO


def gasto_mes() -> float:
    """Quanto o Muse custou neste mês, pelas linhas de dados/custos.jsonl."""
    from .custos import ARQUIVO
    mes, total = time.strftime("%Y-%m"), 0.0
    try:
        linhas = ARQUIVO.read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0.0
    for texto in linhas:
        try:
            item = json.loads(texto)
        except ValueError:
            continue
        if item.get("provedor") == "muse" and str(item.get("data", "")).startswith(mes):
            total += float(item.get("custo_usd") or 0)
    return total


def no_teto() -> bool:
    return gasto_mes() >= teto()


def pronto() -> bool:
    """A reserva pode ser usada agora: tem chave, não foi desligada e o teto do mês não foi atingido."""
    from . import app as app_local
    return bool(chave()) and app_local.ler().get("reserva_muse", True) is not False and not no_teto()


def ambiente(env: dict) -> dict:
    """O ambiente do Claude Code apontado para a Meta. Todo apelido de modelo (padrão, opus, sonnet, haiku e
    subagente) fica fixado num modelo da Meta, senão algum caminho tentaria um modelo do Claude que ela não serve.
    Bearer (ANTHROPIC_AUTH_TOKEN), nunca ANTHROPIC_API_KEY (que vai como x-api-key)."""
    novo = {k: v for k, v in env.items() if k != "ANTHROPIC_API_KEY"}
    novo.update({"ANTHROPIC_BASE_URL": BASE, "ANTHROPIC_AUTH_TOKEN": chave(),
                 "ANTHROPIC_MODEL": PRINCIPAL, "ANTHROPIC_DEFAULT_OPUS_MODEL": PRINCIPAL,
                 "ANTHROPIC_DEFAULT_SONNET_MODEL": PRINCIPAL, "ANTHROPIC_DEFAULT_HAIKU_MODEL": LEVE,
                 "CLAUDE_CODE_SUBAGENT_MODEL": LEVE})
    return novo


def custo(dados: dict) -> float:
    """Custo da chamada no preço da Meta, a partir da resposta JSON do Claude Code (o total_cost_usd dele usa a
    tabela da Anthropic e não conhece os modelos da Meta)."""
    def preco(modelo, entrada, cache, saida, buscas):
        p_ent, p_cache, p_sai = PRECO.get(modelo, PRECO[PRINCIPAL])
        return (entrada * p_ent + cache * p_cache + saida * p_sai) / 1e6 + buscas * BUSCA_POR_MIL / 1000

    total = 0.0
    por_modelo = dados.get("modelUsage") or {}
    if por_modelo:
        for modelo, u in por_modelo.items():
            total += preco(modelo, int(u.get("inputTokens") or 0) + int(u.get("cacheCreationInputTokens") or 0),
                           int(u.get("cacheReadInputTokens") or 0), int(u.get("outputTokens") or 0),
                           int(u.get("webSearchRequests") or 0))
    else:
        u = dados.get("usage") or {}
        total = preco(PRINCIPAL, int(u.get("input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0),
                      int(u.get("cache_read_input_tokens") or 0), int(u.get("output_tokens") or 0),
                      int((u.get("server_tool_use") or {}).get("web_search_requests") or 0))
    return round(total, 6)


def marcar_limite(volta: float | None) -> None:
    agora = time.time()
    ate = volta if volta and volta > agora else agora + ESPERA_PADRAO_S
    try:
        ESTADO.parent.mkdir(parents=True, exist_ok=True)
        ESTADO.write_text(json.dumps({"ate": min(ate, agora + ESPERA_MAX_S)}), encoding="utf-8")
    except OSError:
        pass


def limpar_limite() -> None:
    try:
        ESTADO.unlink(missing_ok=True)
    except OSError:
        pass


def claude_no_limite() -> bool:
    try:
        return float(json.loads(ESTADO.read_text(encoding="utf-8")).get("ate") or 0) > time.time()
    except (OSError, ValueError, AttributeError):
        return False
