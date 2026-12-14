# bot_bolt — lançamento automático de conteúdos

Preenche **CONTEUDO PREVISTO** e **CONTEUDO REALIZADO** das aulas pendentes
no Meu SESI SENAI, usando exatamente os textos da planilha de conteúdos.

O bot **não envia e-mails**: ele faz o lançamento que ficou pendente.

## Por que API e não cliques na tela

O site (`meusesisenai.findes.org.br`) é um app **Flutter Web**: a interface é
desenhada em canvas e não existem campos HTML para o Playwright preencher.
Automação por seletor seria frágil.

O bot fala direto com a API que o próprio app usa:

1. `POST /loginprofessor` (usuário/senha, form-urlencoded) → token + contextos
2. `GET /planoaula/{codcoligada}/{idturmadisc}` → aulas da turma
3. casa a aula por `CODPERLET + CODTURMA + DISCIPLINA + DATA + AULA`
4. `POST /planoaula` → grava conteúdo previsto/realizado
5. relê o plano de aula e confere se os valores voltaram

## Estrutura

```
bot_bolt/
├─ config.yaml            # URL da API e comportamento
├─ .env                   # usuário/senha (não compartilhe)
├─ dados/
│  ├─ pendencias.xlsx     # aulas com pendência
│  └─ conteudos.xlsx      # textos a lançar
├─ src/
│  ├─ bot.py              # orquestrador (CLI)
│  ├─ api.py              # cliente da API (login, plano, gravação)
│  ├─ planilhas.py        # leitura e casamento das planilhas
│  ├─ ia.py               # redação opcional com IA
│  └─ util.py             # logs e normalização
├─ scripts/
│  ├─ instalar.ps1        # cria .venv e instala dependências
│  ├─ rodar.ps1           # atalho para o bot
│  └─ exemplo_planilhas.py
└─ saida/                 # logs e relatórios
```

## 1. Instalação

Já instalado nesta máquina: Python 3.13.9 e `.venv`.

Em outra máquina:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\instalar.ps1
```

## 2. Configuração

O `config.yaml` é local e não é versionado — copie de `config.example.yaml`.

`config.yaml`:

- `sistema.api.base_url` — API do app (padrão já correto)
- `sistema.sobrescrever` — `false` impede sobrescrever conteúdo existente
- `execucao.pausa_entre_aulas_seg` — intervalo entre gravações

`.env`:

```
BOT_USUARIO=seu-usuario
BOT_SENHA=sua-senha
```

## 3. Planilhas

`dados/pendencias.xlsx` — uma linha por aula pendente, com as colunas:

`UNIDADE, INSTRUTOR, EMAIL, CODPERLET, CODTURMA, DISCIPLINA, DATA, TURNO, AULA, FREQUENCIA LIBERADA, CONTEUDO REALIZADO, CONTEUDO PREVISTO`

`dados/conteudos.xlsx` — as mesmas aulas com `CONTEUDO REALIZADO` e
`CONTEUDO PREVISTO` preenchidos. Os textos são usados **exatamente** como estão.

O casamento usa `CODPERLET + CODTURMA + DISCIPLINA + DATA + TURNO + AULA`;
se não achar, tenta `CODTURMA + DATA + AULA`. Acentos e maiúsculas não importam.

Para gerar planilhas de exemplo: `python scripts\exemplo_planilhas.py`.

## 4. Uso

```powershell
# Simulação: login + leitura + plano, sem gravar nada
powershell -File scripts\rodar.ps1 --modo dry-run

# Uma aula só, pedindo confirmação
powershell -File scripts\rodar.ps1 --modo assistido --aula 133

# Tudo, pedindo confirmação antes de cada gravação
powershell -File scripts\rodar.ps1 --modo assistido

# Tudo, sem confirmação
powershell -File scripts\rodar.ps1 --modo automatico
```

Opções: `--limite 5`, `--aula 133`, `--usar-ia`, `--sobrescrever`.

Relatórios em `saida/relatorio_<modo>.csv`, log em `saida/execucao.log`.

### Status do relatório

| Status | Significado |
|---|---|
| `PRONTO` | vai gravar |
| `OK` | gravado e conferido |
| `JA OK` | já estava igual, nada a fazer |
| `SEM CONTEUDO` | falta texto na planilha de conteúdos |
| `SEM CONTEXTO` | turma/disciplina não está nos contextos do professor |
| `AULA NAO ENCONTRADA` | a aula não existe no plano daquela turma |
| `BLOQUEADO` | já havia conteúdo e `sobrescrever` está desligado |
| `ERRO` / `DIVERGENCIA` | falha na gravação ou na conferência |

## 5. Segurança

- A senha fica só no `.env`; o token de login vive apenas em memória.
- `sobrescrever: false` por padrão: o bot nunca apaga conteúdo existente.
- Sempre rode `dry-run` antes, e `--aula 133 --modo assistido` no primeiro uso.
- Relatórios contêm nomes/e-mails de instrutores: mantenha a pasta local.

Detalhes e procedimento em caso de vazamento: [SECURITY.md](SECURITY.md).

## 6. Limitações

- Se a API mudar, os endpoints podem parar. Eles foram extraídos do bundle
  `main.dart.js` do próprio app.
- Limites de digitação do sistema (`dtlimitedigitacao*`) não são burlados;
  se a aula estiver bloqueada, o bot reporta erro.
- Disciplina/turma precisam bater com um contexto ativo do professor.

## 7. Próximos passos

1. Substitua `dados/pendencias.xlsx` e `dados/conteudos.xlsx` pelos arquivos reais.
2. Rode `--modo dry-run` e confira o relatório.
3. Rode `--modo assistido --aula <primeira>` para validar.
4. Depois, `--modo automatico`.
