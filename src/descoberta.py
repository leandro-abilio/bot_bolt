"""Descoberta das aulas pendentes direto na API, sem planilha de pendências.

A regra de negócio do portal é a janela de lançamento: dias 1 a 15 ou
16 ao fim do mês, conforme a data de hoje. Só as aulas dessa janela são
consideradas, para não preencher aulas antigas nem futuras.
"""
from __future__ import annotations

import calendar
import datetime as dt

from . import planilhas
from .api import ClienteApi, ErroApi
from .util import normalizar

CAMPOS_DATA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y")


def ler_data(valor) -> dt.date | None:
    """Aceita data do Excel, ISO da API (2026-12-04T00:00:00.000) ou texto."""
    if isinstance(valor, dt.datetime):
        return valor.date()
    if isinstance(valor, dt.date):
        return valor

    texto = str(valor or "").strip()
    if not texto:
        return None
    if "T" in texto:
        texto = texto.split("T", 1)[0]

    for formato in CAMPOS_DATA:
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    return None


def periodo_padrao(hoje: dt.date | None = None) -> tuple[dt.date, dt.date]:
    """Janela de lançamento corrente (1–15 ou 16–fim do mês)."""
    hoje = hoje or dt.date.today()
    if hoje.day <= 15:
        return hoje.replace(day=1), hoje.replace(day=15)
    ultimo_dia = calendar.monthrange(hoje.year, hoje.month)[1]
    return hoje.replace(day=16), hoje.replace(day=ultimo_dia)


def _texto(item: dict, campo: str) -> str:
    return str(item.get(campo) or "").strip()


def _registro(ctx: dict, item: dict, data: dt.date, professor: dict) -> planilhas.Registro:
    reg = planilhas.Registro()
    reg["UNIDADE"] = ctx.get("unidade") or ""
    reg["INSTRUTOR"] = professor.get("nome") or ""
    reg["EMAIL"] = professor.get("email") or ""
    reg["CODPERLET"] = ctx.get("codperlet") or ""
    reg["CODTURMA"] = ctx.get("codturma") or ""
    reg["DISCIPLINA"] = ctx.get("disciplina") or ""
    reg["DATA"] = data.strftime("%d/%m/%Y")
    reg["TURNO"] = ""
    reg["AULA"] = _texto(item, "aula")
    reg["FREQUENCIA LIBERADA"] = ""
    reg["CONTEUDO PREVISTO"] = _texto(item, "conteudoprevisto")
    reg["CONTEUDO REALIZADO"] = _texto(item, "conteudorealizado")
    reg["ORIGEM"] = "descoberta"
    # Referências internas: evitam reler o plano de aula e recasar a aula.
    reg["_ITEM"] = item
    reg["_CONTEXTO"] = ctx
    return reg


def ordem(reg: planilhas.Registro) -> tuple:
    data = ler_data(reg.get("DATA")) or dt.date.max
    try:
        aula = int(normalizar(reg.get("AULA")) or 0)
    except ValueError:
        aula = 0
    return (data, normalizar(reg.get("CODTURMA")), aula)


def descobrir(
    cliente: ClienteApi,
    de: dt.date,
    ate: dt.date,
    turma: str | None = None,
    disciplina: str | None = None,
    log=None,
) -> list[planilhas.Registro]:
    """Consulta todos os contextos ativos e devolve as aulas da janela com campo vazio."""
    registros: list[planilhas.Registro] = []
    consultados = 0
    falhas = 0
    vistos: set[str] = set()

    for ctx in cliente.contextos:
        if normalizar(ctx.get("situacao")) != "ATIVO":
            continue
        if turma and normalizar(ctx.get("codturma")) != normalizar(turma):
            continue
        if disciplina and normalizar(ctx.get("disciplina")) != normalizar(disciplina):
            continue

        consultados += 1
        try:
            itens = cliente.plano_aula(ctx["codcoligada"], ctx["idturmadisc"])
        except ErroApi as erro:
            falhas += 1
            if log:
                log.warning(
                    "Contexto %s / %s ignorado: %s",
                    ctx.get("codturma"), ctx.get("disciplina"), str(erro)[:120],
                )
            continue

        for item in itens:
            data = ler_data(item.get("data"))
            if not data or data < de or data > ate:
                continue
            if _texto(item, "conteudoprevisto") and _texto(item, "conteudorealizado"):
                continue

            chave = str(item.get("idplanoaula") or f"{ctx['idturmadisc']}-{item.get('aula')}")
            if chave in vistos:
                continue
            vistos.add(chave)
            registros.append(_registro(ctx, item, data, cliente.professor))

    registros.sort(key=ordem)
    if log:
        log.info(
            "Descoberta: %d contextos consultados (%d com falha), %d aulas pendentes entre %s e %s.",
            consultados, falhas, len(registros),
            de.strftime("%d/%m/%Y"), ate.strftime("%d/%m/%Y"),
        )
    return registros
