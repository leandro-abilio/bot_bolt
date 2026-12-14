# Planilhas de entrada

## pendencias.xlsx

Uma linha por aula com pendência. Colunas:

| Coluna | Exemplo |
|---|---|
| UNIDADE | CENTRO DE EDUCAÇÃO PROFISSIONAL HÉLCIO REZENDE DIAS |
| INSTRUTOR | LEANDRO ABILIO SILVA |
| EMAIL | leandro.abilio@senai-es.org.br |
| CODPERLET | AIB2026 |
| CODTURMA | AIB-ELM-12 |
| DISCIPLINA | ELETRICIDADE GERAL |
| DATA | 04/12/2026 |
| TURNO | MATUTINO |
| AULA | 133 |
| FREQUENCIA LIBERADA | SIM |
| CONTEUDO REALIZADO | VAZIO |
| CONTEUDO PREVISTO | VAZIO |

O bot considera pendente a linha em que `CONTEUDO REALIZADO` ou
`CONTEUDO PREVISTO` esteja vazio (ou "VAZIO").

## conteudos.xlsx

As mesmas colunas, mas com os textos preenchidos:

| CODTURMA | DATA | AULA | CONTEUDO REALIZADO | CONTEUDO PREVISTO |
|---|---|---|---|---|
| AIB-ELM-12 | 04/12/2026 | 133 | Grandezas elétricas... | Conceitos básicos... |

O casamento é por `CODPERLET + CODTURMA + DISCIPLINA + DATA + TURNO + AULA`.
Se não bater, tenta `CODTURMA + DATA + AULA`.

Acentos e maiúsculas/minúsculas não importam na comparação.
