# Roadmap — bot_bolt

> **Versão:** 0.5.1 · **Última atualização:** 14/12/2026 · commit **`d12b1f5`**
> **Repositório:** <https://github.com/leandro-abilio/bot_bolt>

Roadmap de desenvolvimento do projeto: o que o produto faz hoje, os marcos já
entregues, o que está planejado para as próximas versões e a dívida técnica
conhecida. Para instalar e usar, veja o [README](README.md); para regras de
segurança, o [SECURITY.md](SECURITY.md).

---

## 1. Visão do produto

Automatizar o lançamento de **CONTEUDO PREVISTO** e **CONTEUDO REALIZADO** das
aulas no portal Meu SESI SENAI, sem planilha de pendências e sem clicar na
tela: o bot descobre o que está pendente no próprio sistema, resolve o texto e
grava, conferindo depois.

Princípios que guiam as decisões de produto:

1. **Descobrir, não perguntar** — as pendências vêm da API, não de uma lista
   mantida à mão.
2. **Nunca destruir conteúdo** — só preenche campo vazio; sobrescrever é
   explícito.
3. **Conferir depois de gravar** — sucesso só existe se a releitura confirmar.
4. **Simples de operar** — CLI para automação, GUI para o dia a dia.

---

## 2. Estado atual (v0.5.1)

| Capacidade | Estado |
|---|---|
| Login e sessão via API | ✅ disponível |
| Leitura do plano de aula por contexto | ✅ disponível |
| Descoberta de pendências na janela de lançamento | ✅ disponível |
| Casamento com `conteudos.xlsx` (com/sem turno) | ✅ disponível |
| Fallback híbrido (planilha → conteúdo do app) | ✅ disponível |
| Gravação + releitura de conferência | ✅ disponível |
| Relatório CSV com status e origem | ✅ disponível |
| Espelho de conteúdos (`conteudos_espelho.xlsx`) | ✅ disponível |
| CLI: `dry-run`, `assistido`, `automatico`, filtros | ✅ disponível |
| GUI: busca, seleção, gravação, temas, credenciais | ✅ disponível |
| Redação por IA | 🧪 experimental (desligada) |
| Testes automatizados | ⬜ não iniciado |
| Distribuição para máquinas sem Python | ⬜ não iniciado |

**Em números:** 36 contextos ativos consultados por execução (~20 s), 24 aulas
reais gravadas e verificadas em 14/12/2026, janela de lançamento de 1–15 ou
16–fim do mês.

---

## 3. Arquitetura

```
.env ──► POST /loginprofessor ──► token + contextos
                                      │
                                      ▼
                 GET /planoaula/{codcoligada}/{idturmadisc}
                                      │
                    filtra janela de lançamento + campos vazios
                                      │
                                      ▼
             casamento com conteudos.xlsx (completa → sem turno → curta)
                                      │
             planilha → conteúdo do app → IA (opt-in) → SEM CONTEUDO
                                      │
                     bloqueia se mudaria texto existente
                                      │
                                      ▼
                        POST /planoaula (item completo)
                                      │
                                      ▼
                    GET /planoaula → confere e fecha o status
                                      │
                                      ▼
                        saida/relatorio_<modo>.csv
                        saida/conteudos_espelho.xlsx
```

| Módulo | Papel |
|---|---|
| `src/api.py` | cliente HTTP, headers de navegador, login, plano, gravação |
| `src/descoberta.py` | janela de lançamento, parsing de datas, descoberta |
| `src/planilhas.py` | leitura do Excel, chaves de casamento, `pendente()` |
| `src/bot.py` | `planejar`, `executar`, `salvar_relatorio`, CLI |
| `src/ia.py` | redação opcional (OpenAI-compatível), experimental |
| `src/util.py` | log e normalização de texto |
| `src/gui.py` | interface CustomTkinter |

---

## 4. Marcos entregues

### M1 — Núcleo de lançamento via API ✅
`8e9e1ff`, `f050c67`, `bcea4dd`

- Mapeamento da API interna a partir do bundle Flutter do portal.
- Login, leitura de plano de aula e gravação.
- Comparação exata de conteúdo e proteção `--sobrescrever`.
- Modos `dry-run`, `assistido` e `automatico`.

### M2 — Descoberta automática de pendências ✅
`9223487`

- Consulta de todos os contextos ativos na janela de lançamento.
- Casamento sem turno (a API não devolve turno).
- Fallback híbrido: texto da planilha ou conteúdo previsto já cadastrado no app.
- Relatórios com `ORIGEM` e `FONTE`.

### M3 — Interface gráfica ✅
`b9cf8e2`, `0b65260`, `082977d`

- Busca de pendências, seleção múltipla e gravação com confirmação.
- Credenciais carregadas do `.env`, com máscara e gravação de volta.
- Reescrita em CustomTkinter: painel lateral, tema Sistema/Claro/Escuro,
  layout responsivo e execução em segundo plano.

### M3.5 — Espelho para conteúdos ✅
`84dace9`

- Todo relatório também gera `saida/conteudos_espelho.xlsx` no mesmo formato da
  `dados/conteudos.xlsx`, com as chaves da aula e os textos já resolvidos.
- Células amarelas marcam o que falta preencher; aba `STATUS` documenta o plano.
- Botão **Abrir espelho** na GUI e gravação atômica (arquivo anterior preservado
  se o Excel estiver aberto).
- O espelho pode ser usado direto em `--conteudos`, sem remontar colunas.
- Botão **Usar espelho editado** aponta a planilha de conteúdos para o espelho;
  se a planilha mudar depois da busca, **Gravar selecionadas** refaz a busca e
  mantém a seleção.
- Corrigido: o espelho gravava previsto/realizado nas colunas trocadas.
- O espelho **preserva textos preenchidos à mão** quando é regerado; busca sem
  pendências mantém o arquivo anterior em vez de apagá-lo.

---

## 5. Próximos marcos

### M4 — Qualidade e confiança  🔜 (próximo)
**Objetivo:** permitir evoluir o núcleo sem medo de regressão.

- [ ] Suíte `pytest` para as funções puras: `periodo_padrao`, `ler_data`,
  `IndiceConteudos.casar` (3 chaves), `resolver_textos`, `conteudo_igual`,
  `transformar`.
- [ ] `planejar` com cliente falso cobrindo `PRONTO`, `JA OK`, `BLOQUEADO`,
  `SEM CONTEUDO`, `SEM CONTEXTO` e `AULA NAO ENCONTRADA`.
- [ ] `descoberta.descobrir` com `ClienteApi` falso (janela, deduplicação,
  contexto com falha).
- [ ] `ruff` + `python -m compileall` e workflow de CI no GitHub Actions.

**Pronto quando:** `pytest` roda verde sem rede e o CI falha em regressão.

### M5 — IA de redação  🧪
**Objetivo:** preencher aulas que não têm texto nem na planilha nem no app.

- [ ] Corrigir `fonte` no relatório: texto gerado deve sair como `ia`, não
  `planilha`.
- [ ] Enriquecer o contexto: a descoberta não traz turno; incluir ementa por
  disciplina (`dados/plano_de_aula.md` não existe hoje).
- [ ] Definir modelo, custo e limites; validar em `dry-run` antes de qualquer
  gravação.
- [ ] Expor a opção na GUI com aviso de que o texto é gerado.

**Pronto quando:** um lote de teste sai com `fonte=ia`, revisado manualmente.

### M6 — Distribuição  ⬜
**Objetivo:** rodar em máquina sem Python instalado.

- [ ] Empacotar a GUI com PyInstaller (incluindo CustomTkinter e ícone).
- [ ] Instalador/atalho e checagem de `.env`/`config.yaml` na primeira execução.
- [ ] Persistir preferências locais (tema, planilha, período).

**Pronto quando:** um `.exe` abre, busca e grava numa máquina limpa.

### M7 — Desempenho e usabilidade  ⬜
- [ ] Cache de plano de aula por `idturmadisc` durante a sessão.
- [ ] Consulta de contextos em paralelo com limite (hoje 36 sequenciais).
- [ ] Filtros na GUI por status e busca textual na tabela.
- [ ] Mensagens de erro acionáveis para 401, 500 e timeout.
- [ ] Relatório resumido (HTML/Markdown) por turma, além do CSV.

### M8 — Evolução funcional  💡
- [ ] `--limite`/`--aula` também na GUI (hoje só CLI).
- [ ] Sobrescrita assistida na GUI, com confirmação dupla.
- [ ] Múltiplos perfis de instrutor.
- [ ] Agendamento opcional (rodar na janela de lançamento e avisar).

---

## 6. Dívida técnica conhecida

| Item | Impacto | Onde |
|---|---|---|
| Nenhum teste automatizado | refatorações são arriscadas | projeto todo |
| `fonte` da IA sai como `planilha` | relatório enganoso | `bot.planejar` |
| IA sem ementa e com turno vazio | texto genérico | `ia.redigir` |
| GUI não expõe `--usar-ia` nem `--sobrescrever` | recursos só na CLI | `gui.py` |
| Preferências da GUI não persistem | retrabalho a cada abertura | `gui.py` |
| Descoberta sequencial | ~20 s por execução | `descoberta.descobrir` |
| Erros de API crus na tela | diagnóstico difícil | `api.py`, `gui.py` |
| Sem empacotamento | exige Python + venv | `scripts/` |

---

## 7. Contexto de uso (estado dos dados)

Em 14/12/2026 o bot já gravou 24 aulas reais (`saida/relatorio_automatico.csv`,
todas `OK`): AIB-ELM-12 (133–136), QGR-INFAE-02 (81–88), HTI-DDS-1-04
(10–12, 16–18, 22–27, 28–30, 31–33) e HTI-ELT-1-3 (22–27).

Continuam sem texto no portal — e por isso aparecem como `SEM CONTEUDO` quando
a janela de lançamento chegar nelas:

| Turma | Disciplina | Data | Aulas |
|---|---|---|---|
| HTI-ELT-1-3 | INTRODUÇÃO A QUALIDADE E PRODUTIVIDADE | 15/06/2026 | 9 |
| HTI-ELT-1-3 | SAÚDE E SEGURANÇA NO TRABALHO | 03/08/2026 | 6 |
| AIB-ELM-11 | LEITURA E INTERPRETAÇÃO DE DESENHO TÉCNICO | 05/08/2026 | 75–78 |

AIT-ELT-16 tem 68 aulas em 2027; elas entram naturalmente quando a janela
chegar. O comportamento do bot (reportar `SEM CONTEUDO` sem gravar) é o
esperado — é isso que o M5 pretende resolver.

---

## 8. Como validar o projeto

```powershell
# não grava nada
powershell -File scripts\rodar.ps1 --modo dry-run

# período específico
powershell -File scripts\rodar.ps1 --modo dry-run --de 01/08/2026 --ate 31/08/2026

# uma aula, com confirmação
powershell -File scripts\rodar.ps1 --modo assistido --aula 133

# GUI: monta a janela, faz uma busca real e fecha
.venv\Scripts\python.exe -m src.gui --self-test
```

Saídas para inspecionar: `saida/execucao.log`, `saida/relatorio_dry-run.csv`,
`saida/pendencias.csv` (GUI, a cada busca), `saida/relatorio_gui.csv` (GUI,
a cada gravação) e `saida/conteudos_espelho.xlsx` (formato da planilha de
conteúdos, pronto para completar).

Critério de sucesso de gravação: `STATUS = OK` **após a releitura**, não apenas
HTTP 200.

---

## 9. Conhecimento do domínio

1. **Flutter Web.** A interface é canvas; automação por seletor foi descartada.
   A API é o caminho estável.
2. **Headers obrigatórios.** `Origin`/`Referer` de `meusesisenai.findes.org.br`
   e User-Agent de navegador; sem isso a API recusa.
3. **Sem turno na API.** Os itens de `planoaula` não trazem turno — daí a
   chave intermediária de casamento.
4. **Datas em ISO** (`2026-12-04T00:00:00.000`); use `descoberta.ler_data`.
5. **Comparação exata** (só `strip`): maiúsculas, pontuação e acentos importam.
6. **`POST /planoaula` espera o item completo**, inclusive `urlaulaonline`;
   `ClienteApi.salvar_plano` reenvia o item lido.
7. **Bloqueios de digitação** do portal não são burlados; viram erro no
   relatório.
8. **`pythonw` não tem stdout** — `configurar_log(console=False)` na GUI.
9. **Contextos duplicados** possíveis; a descoberta deduplica por
   `idplanoaula`.

---

## 10. Decisões de arquitetura

| Decisão | Alternativa descartada | Motivo |
|---|---|---|
| API interna | Playwright/Selenium no canvas | site Flutter sem HTML útil |
| Descoberta no sistema | planilha de pendências mantida à mão | elimina trabalho e erro humano |
| Comparação exata | normalizar texto antes de comparar | o portal mostra o texto como foi gravado |
| Bloqueio por padrão | sobrescrever automaticamente | risco de apagar conteúdo do instrutor |
| CustomTkinter | PyQt/PySide | visual moderno com dependência leve |
| `dry-run` como padrão | gravar por padrão | segurança no primeiro uso |

---

## 11. Histórico de versões

| Versão | Commit | Entrega |
|---|---|---|
| 0.1 | `8e9e1ff` | lançamento via API |
| 0.2 | `bcea4dd` | comparação exata + `--sobrescrever` |
| 0.3 | `9223487` | descoberta de pendências + fallback do app |
| 0.4 | `082977d` | GUI CustomTkinter, temas e credenciais na janela |
| 0.5 | `84dace9` | espelho de conteúdos gerado junto do relatório |
| 0.5.1 | `78aeafd`, `d12b1f5` | usa o espelho editado, preserva edições, rebusca ao gravar e corrige colunas invertidas do espelho |

---

## 12. Como contribuir

1. `scripts\instalar.ps1` cria o `.venv`; copie `config.example.yaml` e
   `.env.example` para os nomes reais.
2. Rode `dry-run` antes de qualquer mudança no fluxo de gravação.
3. Mudou regra de casamento ou de janela? Adicione teste (M4) e atualize este
   roadmap.
4. Mudou a API ou o portal? Documente o novo endpoint aqui e em `README.md`.
5. Nunca commite `.env`, `config.yaml`, planilhas ou `saida/`.
