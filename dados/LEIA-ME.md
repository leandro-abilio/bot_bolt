# Planilhas de entrada

## conteudos.xlsx (obrigatória)

Uma linha por aula, com os textos a lançar:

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
| CONTEUDO REALIZADO | Grandezas elétricas... |
| CONTEUDO PREVISTO | Conceitos básicos... |

O texto é gravado exatamente como está na célula.

O casamento com a aula descoberta na API tenta, nesta ordem:

1. `CODPERLET + CODTURMA + DISCIPLINA + DATA + TURNO + AULA`
2. `CODPERLET + CODTURMA + DISCIPLINA + DATA + AULA` (a API não traz turno)
3. `CODTURMA + DATA + AULA`

Acentos e maiúsculas/minúsculas não importam na chave, mas importam no texto
gravado.

## pendencias.xlsx (opcional)

Mesmas colunas, com `CONTEUDO REALIZADO` e `CONTEUDO PREVISTO` vazios ou
"VAZIO". Só é usada quando você passa `--pendencias`; no fluxo normal o bot
descobre as pendências consultando o próprio sistema.

Data pode ser data do Excel (04/12/2026) ou texto.
