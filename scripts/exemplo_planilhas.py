"""Gera planilhas de exemplo para testar o bot sem dados reais."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"

CABECALHO = [
    "UNIDADE", "INSTRUTOR", "EMAIL", "CODPERLET", "CODTURMA", "DISCIPLINA",
    "DATA", "TURNO", "AULA", "FREQUENCIA LIBERADA", "CONTEUDO REALIZADO",
    "CONTEUDO PREVISTO",
]

UNIDADE = "CENTRO DE EDUCAÇÃO PROFISSIONAL HÉLCIO REZENDE DIAS"
INSTRUTOR = "LEANDRO ABILIO SILVA"
EMAIL = "leandro.abilio@senai-es.org.br"

PENDENCIAS = [
    [UNIDADE, INSTRUTOR, EMAIL, "AIB2026", "AIB-ELM-12", "ELETRICIDADE GERAL", "04/12/2026", "MATUTINO", 133, "SIM", "VAZIO", "VAZIO"],
    [UNIDADE, INSTRUTOR, EMAIL, "AIB2026", "AIB-ELM-12", "ELETRICIDADE GERAL", "04/12/2026", "MATUTINO", 134, "SIM", "VAZIO", "VAZIO"],
    [UNIDADE, INSTRUTOR, EMAIL, "AIB2026", "AIB-ELM-12", "ELETRICIDADE GERAL", "04/12/2026", "MATUTINO", 135, "SIM", "VAZIO", "VAZIO"],
    [UNIDADE, INSTRUTOR, EMAIL, "AIB2026", "AIB-ELM-12", "ELETRICIDADE GERAL", "04/12/2026", "MATUTINO", 136, "SIM", "VAZIO", "VAZIO"],
]

CONTEUDOS = [
    {**dict(zip(CABECALHO[:9], PENDENCIAS[0][:9])),
     "CONTEUDO REALIZADO": "Grandezas elétricas: tensão, corrente e resistência.",
     "CONTEUDO PREVISTO": "Conceitos básicos de eletricidade e unidades de medida."},
    {**dict(zip(CABECALHO[:9], PENDENCIAS[1][:9])),
     "CONTEUDO REALIZADO": "Lei de Ohm: cálculos de tensão, corrente e resistência.",
     "CONTEUDO PREVISTO": "Aplicações da Lei de Ohm em circuitos simples."},
    {**dict(zip(CABECALHO[:9], PENDENCIAS[2][:9])),
     "CONTEUDO REALIZADO": "Associação de resistores em série e em paralelo.",
     "CONTEUDO PREVISTO": "Cálculo de resistência equivalente."},
]


def salvar(caminho: Path, linhas: list[dict]):
    wb = Workbook()
    ws = wb.active
    ws.title = "Dados"
    ws.append(CABECALHO)
    for linha in linhas:
        ws.append([linha.get(coluna, "") for coluna in CABECALHO])
    wb.save(caminho)
    print(f"Gerado: {caminho}")


def main():
    DADOS.mkdir(parents=True, exist_ok=True)
    salvar(DADOS / "pendencias.xlsx", [dict(zip(CABECALHO, linha)) for linha in PENDENCIAS])
    salvar(DADOS / "conteudos.xlsx", CONTEUDOS)


if __name__ == "__main__":
    main()
