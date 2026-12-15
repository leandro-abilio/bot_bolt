# bot_bolt — lançamento automático de conteúdos

Preenche **CONTEUDO PREVISTO** e **CONTEUDO REALIZADO** das aulas pendentes
no Meu SESI SENAI.

As pendências são **descobertas direto no sistema** — você não precisa exportar
nem editar planilha de pendências. A `conteudos.xlsx` continua sendo a fonte dos
textos a lançar.

O bot **não envia e-mails**: ele faz o lançamento que ficou pendente.

Para histórico, decisões tomadas, estado dos lançamentos e backlog, veja
[ROADMAP.md](ROADMAP.md).

## Por que API e não cliques na tela

O site (`meusesisenai.findes.org.br`) é um app **Flutter Web**: a interface é
desenhada em canvas e não existem campos HTML para o Playwright preencher.
Automação por seletor seria frágil.

O bot fala direto com a API que o próprio app usa:

1. `POST /loginprofessor` (usuário/senha, form-urlencoded) → token + contextos
2. `GET /planoaula/{codcoligada}/{idturmadisc}` → aulas da turma
3. escolhe as aulas da janela de lançamento com previsto ou realizado vazio
4. `POST /planoaula` → grava conteúdo previsto/realizado
5. relê o plano de aula e confere se os valores voltaram

## Janela de lançamento

Por padrão o bot usa a janela do mês corrente, que é a regra do portal:

| Hoje | Janela |
|---|---|
| dia 1 a 15 | dia 1 ao dia 15 do mês |
| dia 16 ao fim | dia 16 ao último dia do mês |

Aulas antigas e futuras ficam de fora. Para consultar outro intervalo use
`--de` e `--ate`.

## Fontes do texto (híbrido)

Nesta ordem:

1. `dados/conteudos.xlsx` — usado **exatamente** como está;
2. conteúdo **previsto já cadastrado no app** (copia para o realizado);
3. IA (`--usar-ia`, opcional e ainda desligada por padrão);
4. nada — a aula é reportada como `SEM CONTEUDO` e não é gravada.

## Estrutura

```
bot_bolt/
├─ bot_bolt.bat           # abre a interface gráfica
├─ config.yaml            # URL da API e comportamento
├─ .env                   # usuário/senha (não compartilhe)
├─ dados/
│  ├─ conteudos.xlsx      # textos a lançar (obrigatória)
│  └─ pendencias.xlsx     # opcional: execuções dirigidas
├─ src/
│  ├─ gui.py              # interface gráfica (CustomTkinter)
│  ├─ bot.py              # orquestrador (CLI)
│  ├─ descoberta.py       # janela de lançamento + pendências na API
│  ├─ api.py              # cliente da API (login, plano, gravação)
│  ├─ planilhas.py        # leitura e casamento das planilhas
│  ├─ ia.py               # redação opcional com IA
│  └─ util.py             # logs e normalização
├─ scripts/
│  ├─ instalar.ps1        # cria .venv e instala dependências
│  ├─ gui.ps1             # abre a interface
│  ├─ rodar.ps1           # atalho para o bot (CLI)
│  └─ exemplo_planilhas.py
└─ saida/                 # logs, relatórios e o espelho de conteúdos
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
- `sistema.sobrescrever` — `false` impede trocar conteúdo existente
- `execucao.pausa_entre_aulas_seg` — intervalo entre gravações

`.env`:

```
BOT_USUARIO=seu-usuario
BOT_SENHA=sua-senha
```

Na interface gráfica esses dois campos já aparecem preenchidos (a senha
mascarada) e o botão **Salvar no .env** grava o que estiver na tela.

## 3. Planilha de conteúdos

`dados/conteudos.xlsx` — uma linha por aula, com as colunas:

`UNIDADE, INSTRUTOR, EMAIL, CODPERLET, CODTURMA, DISCIPLINA, DATA, TURNO, AULA, FREQUENCIA LIBERADA, CONTEUDO REALIZADO, CONTEUDO PREVISTO`

O texto é gravado exatamente como está na célula.

O casamento tenta, nesta ordem:

1. `CODPERLET + CODTURMA + DISCIPLINA + DATA + TURNO + AULA`
2. `CODPERLET + CODTURMA + DISCIPLINA + DATA + AULA` (a API não traz turno)
3. `CODTURMA + DATA + AULA`

Acentos e maiúsculas/minúsculas não importam na chave, mas **importam no texto
gravado**.

`dados/pendencias.xlsx` (opcional) tem o mesmo formato, com `CONTEUDO REALIZADO`
e `CONTEUDO PREVISTO` vazios/"VAZIO". Serve para rodar uma lista fechada com
`--pendencias`.

Para gerar planilhas de exemplo: `python scripts\exemplo_planilhas.py`.

## 4. Interface gráfica

Duplo clique em `bot_bolt.bat` ou:

```powershell
powershell -File scripts\gui.ps1
```

A janela abre com a **janela de lançamento atual** preenchida. A tabela de
pendências fica à esquerda e os controles (acesso, consulta e planilha) à
direita. O visual usa **CustomTkinter** e acompanha o tema do Windows/macOS
por padrão; o seletor no canto superior direito alterna entre
**Sistema / Claro / Escuro** na hora.

| Controle | O que faz |
|---|---|
| **Sistema / Claro / Escuro** | troca o tema (por padrão segue o sistema) |
| **Usuário / Senha** | credenciais carregadas do `.env`; a senha fica mascarada |
| **Mostrar** | revela ou esconde a senha digitada |
| **Salvar no .env** | grava usuário e senha no `.env` local (com confirmação) |
| **De / Até / Janela atual** | período da consulta (datas `dd/mm/aaaa`) |
| **Turma / Disciplina** | filtros opcionais da consulta |
| **Planilha de conteúdos** | arquivo dos textos, com **Escolher…** |
| **Usar espelho editado** | aponta a planilha para o `conteudos_espelho.xlsx` da última busca |
| **Buscar Pendências** | consulta o sistema e lista as aulas do período com status |
| **Selecionar todas** | marca todas as linhas (Ctrl+A também funciona) |
| **Gravar selecionadas** | pede confirmação e grava só as linhas `PRONTO` |
| **Abrir relatório** | abre o CSV mais recente da pasta `saida` |
| **Abrir espelho** | abre o `conteudos_espelho.xlsx` montado a partir da busca |
| duplo clique na linha | abre os textos completos e a observação |

Cores das linhas: verde = gravada, amarelo = sem conteúdo/bloqueada,
vermelho = erro. A busca também salva `saida/pendencias.csv`. As mensagens
aparecem no rodapé e a janela não trava: rede e gravação rodam em segundo
plano.

Opções de linha de comando: `--de` e `--ate` (período inicial), `--conteudos`
(planilha já selecionada) e `--buscar` (faz a busca ao abrir). Exemplo:

```powershell
powershell -File scripts\gui.ps1 --de 01/08/2026 --ate 31/08/2026 --buscar
```

## 5. Uso (linha de comando)

```powershell
# Simulação da janela atual: login + descoberta + plano, sem gravar
powershell -File scripts\rodar.ps1 --modo dry-run

# Só uma turma
powershell -File scripts\rodar.ps1 --modo dry-run --turma AIB-ELM-12

# Outro período (para conferir meses anteriores)
powershell -File scripts\rodar.ps1 --modo dry-run --de 01/08/2026 --ate 31/08/2026

# Uma aula só, pedindo confirmação
powershell -File scripts\rodar.ps1 --modo assistido --aula 133

# Tudo, sem confirmação
powershell -File scripts\rodar.ps1 --modo automatico
```

Opções: `--de`, `--ate`, `--turma`, `--disciplina`, `--aula`, `--limite`,
`--pendencias`, `--sobrescrever`, `--usar-ia`.

Relatórios em `saida/relatorio_<modo>.csv`, log em `saida/execucao.log`.

### Status do relatório

| Status | Significado |
|---|---|
| `PRONTO` | vai gravar |
| `OK` | gravado e conferido |
| `JA OK` | já estava igual, nada a fazer |
| `SEM CONTEUDO` | sem texto na planilha e sem conteúdo previsto no app |
| `SEM CONTEXTO` | turma/disciplina não está nos contextos do professor |
| `AULA NAO ENCONTRADA` | a aula não existe no plano daquela turma |
| `BLOQUEADO` | existe conteúdo diferente e `sobrescrever` está desligado |
| `PULADA` | pulada no modo assistido |
| `ERRO` / `DIVERGENCIA` | falha na gravação ou na conferência |

O CSV traz `ORIGEM` (`descoberta` ou `planilha`) e `FONTE` do texto
(`planilha`, `app` ou vazio).

### Espelho para conteúdos

Toda busca/relatório também gera `saida/conteudos_espelho.xlsx`, já no **mesmo
formato da `dados/conteudos.xlsx`** (mesmas colunas, na mesma ordem). Ele vem
pré-montado com:

- as chaves da aula (`CODPERLET`, `CODTURMA`, `DISCIPLINA`, `DATA`, `TURNO`,
  `AULA`) e os dados de instrutor/unidade;
- os textos que o bot já resolveu (`CONTEUDO REALIZADO` / `CONTEUDO PREVISTO`);
- **células amarelas** no que ainda falta preencher.

Fluxo sugerido:

1. **Buscar Pendências** (ou rodar a CLI) para gerar o espelho.
2. **Abrir espelho**, completar as células amarelas no Excel e salvar.
3. Na GUI, clicar em **Usar espelho editado** e **Buscar Pendências** de novo —
   ou passar `--conteudos saida\conteudos_espelho.xlsx` na CLI. Também dá para
   copiar as linhas para a `dados/conteudos.xlsx`.

O espelho **preserva o que já foi preenchido à mão**: se ele for regerado por
uma busca, os textos existentes são mantidos e só as células ainda vazias são
atualizadas. Busca sem pendências não apaga o espelho: o arquivo anterior é
mantido. Se a planilha de conteúdos mudar depois de uma busca, o botão
**Gravar selecionadas** refaz a busca sozinho antes de pedir confirmação.

A aba `STATUS` é só referência do que foi planejado (`STATUS`, `FONTE`,
`ORIGEM`, `OBSERVACAO`) e não é usada na leitura. Se o espelho estiver aberto
no Excel na hora de gerar, o bot avisa e mantém o arquivo anterior intacto.

## 6. Segurança

- A senha fica só no `.env`; o token de login vive apenas em memória.
- O bot **só preenche campo vazio**: para trocar conteúdo existente é preciso
  `--sobrescrever` (ou `sobrescrever: true` no `config.yaml`).
- Sempre rode `dry-run` antes, e `--aula <primeira> --modo assistido` no
  primeiro uso.
- Relatórios contêm nomes/e-mails de instrutores: mantenha a pasta local.

Detalhes e procedimento em caso de vazamento: [SECURITY.md](SECURITY.md).

## 7. Limitações

- Se a API mudar, os endpoints podem parar. Eles foram extraídos do bundle
  `main.dart.js` do próprio app.
- Limites de digitação do sistema (`dtlimitedigitacao*`) não são burlados;
  se a aula estiver bloqueada, o bot reporta erro.
- A descoberta consulta todos os contextos ativos e pode levar alguns segundos.
- Disciplina/turma precisam bater com um contexto ativo do professor.
