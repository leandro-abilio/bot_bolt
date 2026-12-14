from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from .util import normalizar, vazio

CHAVE_COMPLETA = ["CODPERLET", "CODTURMA", "DISCIPLINA", "DATA", "TURNO", "AULA"]
CHAVE_CURTA = ["CODTURMA", "DATA", "AULA"]


class Registro(dict):
    """Linha da planilha com acesso por nome de coluna normalizado."""

    def __getitem__(self, item):
        return super().__getitem__(normalizar(item))

    def get(self, item, default=None):
        return super().get(normalizar(item), default)


def ler_planilha(caminho: str | Path, aba: str | None = None) -> list[Registro]:
    caminho = Path(caminho)
    if not caminho.exists():
        raise FileNotFoundError(f"Planilha não encontrada: {caminho}")

    wb = load_workbook(caminho, data_only=True, read_only=True)
    try:
        ws = wb[aba] if aba else wb.active
        linhas = ws.iter_rows(values_only=True)
        cabecalho = next(linhas, None)
        if not cabecalho:
            return []

        nomes = [normalizar(coluna) for coluna in cabecalho]
        registros: list[Registro] = []
        for linha in linhas:
            if all(valor is None or str(valor).strip() == "" for valor in linha):
                continue
            registro = Registro()
            for nome, valor in zip(nomes, linha):
                if nome:
                    registro[nome] = valor
            registros.append(registro)
        return registros
    finally:
        wb.close()


def chave_completa(reg: Registro) -> tuple[str, ...]:
    return tuple(normalizar(reg.get(campo)) for campo in CHAVE_COMPLETA)


def chave_curta(reg: Registro) -> tuple[str, ...]:
    return tuple(normalizar(reg.get(campo)) for campo in CHAVE_CURTA)


def indexar_conteudos(conteudos: list[Registro]) -> tuple[dict, dict]:
    por_completa: dict[tuple, Registro] = {}
    por_curta: dict[tuple, Registro] = {}
    for reg in conteudos:
        por_completa.setdefault(chave_completa(reg), reg)
        por_curta.setdefault(chave_curta(reg), reg)
    return por_completa, por_curta


def casar_conteudo(pend: Registro, por_completa: dict, por_curta: dict) -> Registro | None:
    """Casa pela chave completa; se não achar, tenta turma + data + aula."""
    return por_completa.get(chave_completa(pend)) or por_curta.get(chave_curta(pend))


def pendente(reg: Registro) -> bool:
    return vazio(reg.get("CONTEUDO REALIZADO")) or vazio(reg.get("CONTEUDO PREVISTO"))
