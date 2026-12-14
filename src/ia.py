from __future__ import annotations

import json
import os
import urllib.request


def _post(url: str, payload: dict, chave: str, timeout: int = 60) -> dict:
    requisicao = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {chave}",
        },
        method="POST",
    )
    with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def redigir(pend: dict, cfg: dict, log) -> dict | None:
    """Usa a IA só para redigir conteúdos que faltam na planilha."""
    ia_cfg = cfg.get("ia") or {}
    if not ia_cfg.get("habilitado"):
        return None

    chave = os.getenv("BOT_IA_API_KEY", "").strip()
    if not chave:
        log.warning("IA habilitada, mas BOT_IA_API_KEY não definida no .env.")
        return None

    plano = ""
    caminho = ia_cfg.get("plano_de_aula")
    if caminho:
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                plano = arquivo.read()[:8000]
        except FileNotFoundError:
            log.warning("Arquivo de plano de aula não encontrado: %s", caminho)

    instrucoes = (
        "Você é instrutor do SENAI. Redija, em português do Brasil, dois textos curtos e objetivos "
        "para o registro de uma aula: o conteúdo realizado e o conteúdo previsto. "
        "Responda APENAS com um JSON válido no formato "
        '{"realizado": "...", "previsto": "..."}.'
    )
    contexto = (
        f"Disciplina: {pend.get('DISCIPLINA')}\n"
        f"Turma: {pend.get('CODTURMA')}\n"
        f"Data: {pend.get('DATA')}\n"
        f"Aula: {pend.get('AULA')}\n"
        f"Turno: {pend.get('TURNO')}\n"
    )
    if plano:
        contexto += f"\nPlano de aula / ementa:\n{plano}\n"

    payload = {
        "model": ia_cfg.get("modelo", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": instrucoes},
            {"role": "user", "content": contexto},
        ],
        "temperature": 0.3,
    }
    url = (ia_cfg.get("base_url") or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"

    try:
        resposta = _post(url, payload, chave)
        texto = resposta["choices"][0]["message"]["content"].strip()
        dados = json.loads(texto)
        return {
            "CONTEUDO REALIZADO": dados.get("realizado", ""),
            "CONTEUDO PREVISTO": dados.get("previsto", ""),
        }
    except Exception as erro:
        log.error("Falha ao redigir com IA: %s", erro)
        return None
