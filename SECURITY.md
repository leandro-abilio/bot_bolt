# Segurança

Este projeto lida com credenciais de acesso e dados pessoais de instrutores.
Nada disso deve ir para o repositório.

## O que nunca é versionado

| Arquivo/pasta | Motivo |
|---|---|
| `.env` | usuário e senha do Meu SESI SENAI |
| `config.yaml` | configuração local (use `config.example.yaml`) |
| `dados/*.xlsx` | planilhas com nomes, e-mails e aulas |
| `saida/` | logs, relatórios e screenshots com dados pessoais |
| `sessao.json`, `*.har` | sessões e tráfego capturado |
| `.venv/` | ambiente local |

O `.gitignore` cobre esses casos. Antes de cada push, confira:

```powershell
git status --short
git ls-files | Select-String -Pattern '\.env$|config\.yaml|xlsx|saida/'
```

O segundo comando não deve retornar nada.

## Configuração local

1. Copie `.env.example` para `.env` e preencha.
2. Copie `config.example.yaml` para `config.yaml`.
3. Nunca cole o `.env` em issues, chats ou prints.

## Se um segredo vazar

1. Troque a senha do Meu SESI SENAI imediatamente.
2. Revogue qualquer token do GitHub exposto.
3. Remova o arquivo do histórico com `git filter-repo` (não basta apagar no
   commit seguinte).

## Dados pessoais

As planilhas contêm nome, e-mail e telefone de instrutores. Trate como dados
pessoais (LGPD): mantenha só na máquina local e não publique relatórios.
