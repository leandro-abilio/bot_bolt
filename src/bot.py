from __future__ import annotations

import argparse
import csv
import os
import time
from pathlib import Path

import yaml
from dotenv import load_dotenv

from . import descoberta, ia, planilhas
from .api import ClienteApi, ErroApi
from .util import configurar_log, normalizar

RAIZ = Path(__file__).resolve().parent.parent
STATUS_OK = {"OK", "JA OK", "PULADA"}


def carregar_config(caminho: Path) -> dict:
    with open(caminho, encoding="utf-8") as arquivo:
        return yaml.safe_load(arquivo)


def achar_contexto(pend: dict, contextos: list[dict]) -> dict | None:
    perlet = normalizar(pend.get("CODPERLET"))
    turma = normalizar(pend.get("CODTURMA"))
    disciplina = normalizar(pend.get("DISCIPLINA"))

    candidatos = [
        ctx for ctx in contextos
        if normalizar(ctx.get("codperlet")) == perlet and normalizar(ctx.get("codturma")) == turma
    ]
    exatos = [ctx for ctx in candidatos if normalizar(ctx.get("disciplina")) == disciplina]
    lista = exatos or candidatos
    if not lista:
        return None
    ativos = [ctx for ctx in lista if normalizar(ctx.get("situacao")) == "ATIVO"]
    return (ativos or lista)[0]


def achar_aula(pend: dict, itens: list[dict]) -> dict | None:
    numero = normalizar(pend.get("AULA"))
    data = normalizar(pend.get("DATA"))

    for item in itens:
        if normalizar(item.get("aula")) == numero and normalizar(item.get("data")) == data:
            return item
    for item in itens:
        if normalizar(item.get("aula")) == numero:
            return item
    return None


def valores_conteudo(conteudo: dict | None) -> tuple[str, str]:
    if not conteudo:
        return "", ""
    previsto = str(conteudo.get("CONTEUDO PREVISTO") or "").strip()
    realizado = str(conteudo.get("CONTEUDO REALIZADO") or "").strip()
    return previsto, realizado


def conteudo_igual(a, b) -> bool:
    """Compara o texto exatamente como será gravado (só ignora espaços nas pontas)."""
    return str(a or "").strip() == str(b or "").strip()


def resolver_textos(conteudo: dict | None, item: dict) -> tuple[str, str, str]:
    """Prioridade: planilha de conteúdos -> texto já existente no app -> nada."""
    previsto_planilha, realizado_planilha = valores_conteudo(conteudo)
    if previsto_planilha or realizado_planilha:
        return (
            previsto_planilha or realizado_planilha,
            realizado_planilha or previsto_planilha,
            "planilha",
        )

    atual_previsto = str(item.get("conteudoprevisto") or "").strip()
    atual_realizado = str(item.get("conteudorealizado") or "").strip()
    base = atual_previsto or atual_realizado
    if base:
        return (atual_previsto or base, atual_realizado or base, "app")

    return "", "", ""


def planejar(cliente: ClienteApi, pendencias: list[dict], indice: planilhas.IndiceConteudos,
             usar_ia: bool, cfg: dict, sobrescrever: bool, log) -> list[dict]:
    cache_planos: dict[tuple, list[dict]] = {}
    acoes = []

    for pend in pendencias:
        acao = {
            "pend": pend, "contexto": pend.get("_CONTEXTO"), "item": pend.get("_ITEM"),
            "previsto": "", "realizado": "", "fonte": "", "status": "", "observacao": "",
            "origem": pend.get("ORIGEM") or "planilha",
        }
        acoes.append(acao)

        if acao["item"] is None:
            contexto = achar_contexto(pend, cliente.contextos)
            if not contexto:
                acao["status"] = "SEM CONTEXTO"
                acao["observacao"] = "turma/disciplina não encontrada nos contextos do professor"
                continue
            acao["contexto"] = contexto

            chave = (contexto["codcoligada"], contexto["idturmadisc"])
            if chave not in cache_planos:
                cache_planos[chave] = cliente.plano_aula(*chave)
            item = achar_aula(pend, cache_planos[chave])
            if not item:
                acao["status"] = "AULA NAO ENCONTRADA"
                acao["observacao"] = f"contexto {contexto.get('codturma')} sem a aula {pend.get('AULA')}"
                continue
            acao["item"] = item

        item = acao["item"]

        conteudo = indice.casar(pend)
        previsto, realizado, fonte = resolver_textos(conteudo, item)
        if not previsto and usar_ia:
            conteudo = ia.redigir(pend, cfg, log)
            previsto, realizado, fonte = resolver_textos(conteudo, item)

        if not previsto or not realizado:
            acao["status"] = "SEM CONTEUDO"
            acao["observacao"] = "sem texto na planilha e sem conteúdo previsto no app"
            continue

        acao["previsto"], acao["realizado"], acao["fonte"] = previsto, realizado, fonte

        atual_previsto = str(item.get("conteudoprevisto") or "").strip()
        atual_realizado = str(item.get("conteudorealizado") or "").strip()

        if conteudo_igual(atual_previsto, previsto) and conteudo_igual(atual_realizado, realizado):
            acao["status"] = "JA OK"
            continue

        mudaria_existente = (
            (atual_previsto and not conteudo_igual(atual_previsto, previsto))
            or (atual_realizado and not conteudo_igual(atual_realizado, realizado))
        )
        if mudaria_existente and not sobrescrever:
            acao["status"] = "BLOQUEADO"
            acao["observacao"] = "já existe conteúdo diferente; use --sobrescrever"
            continue

        acao["status"] = "PRONTO"

    return acoes


def imprimir_plano(acoes: list[dict], log):
    total = len(acoes)
    prontos = sum(1 for a in acoes if a["status"] == "PRONTO")
    log.info("%d aulas | %d para gravar", total, prontos)
    for indice, acao in enumerate(acoes, 1):
        pend = acao["pend"]
        sufixo = " (texto do app)" if acao.get("fonte") == "app" else ""
        log.info(
            "[%02d/%02d] %s | %s | %s | aula %s -> %s%s",
            indice, total, pend.get("CODTURMA"), pend.get("DISCIPLINA"),
            pend.get("DATA"), pend.get("AULA"), acao["status"], sufixo,
        )
        if acao["status"] == "PRONTO":
            log.info("        previsto: %s", acao["previsto"][:100])
            log.info("        realizado: %s", acao["realizado"][:100])
        elif acao["observacao"]:
            log.info("        obs: %s", acao["observacao"])


def salvar_relatorio(acoes: list[dict], caminho: Path) -> Path:
    campos = [
        "CODPERLET", "CODTURMA", "DISCIPLINA", "DATA", "TURNO", "AULA",
        "INSTRUTOR", "EMAIL", "ORIGEM", "FONTE", "STATUS",
        "CONTEUDO PREVISTO", "CONTEUDO REALIZADO", "OBSERVACAO",
    ]
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        for acao in acoes:
            pend = acao["pend"]
            escritor.writerow({
                "CODPERLET": pend.get("CODPERLET", ""),
                "CODTURMA": pend.get("CODTURMA", ""),
                "DISCIPLINA": pend.get("DISCIPLINA", ""),
                "DATA": pend.get("DATA", ""),
                "TURNO": pend.get("TURNO", ""),
                "AULA": pend.get("AULA", ""),
                "INSTRUTOR": pend.get("INSTRUTOR", ""),
                "EMAIL": pend.get("EMAIL", ""),
                "ORIGEM": acao.get("origem", ""),
                "FONTE": acao.get("fonte", ""),
                "STATUS": acao["status"],
                "CONTEUDO PREVISTO": acao["previsto"],
                "CONTEUDO REALIZADO": acao["realizado"],
                "OBSERVACAO": acao["observacao"],
            })
    return caminho


def confirmar(acao: dict) -> bool:
    pend = acao["pend"]
    fonte = f" [{acao['fonte']}]" if acao.get("fonte") else ""
    resposta = input(
        f"\nAula {pend.get('AULA')} | {pend.get('DISCIPLINA')} | {pend.get('DATA')}{fonte}\n"
        f"  Previsto : {acao['previsto']}\n"
        f"  Realizado: {acao['realizado']}\n"
        "Gravar? [ENTER=sim / s=pular] "
    ).strip().lower()
    return resposta != "s"


def executar(cliente: ClienteApi, acoes: list[dict], modo: str, log, pausa: float) -> None:
    tocados: dict[tuple, list[dict]] = {}

    for acao in acoes:
        if acao["status"] != "PRONTO":
            continue
        if modo == "assistido" and not confirmar(acao):
            acao["status"] = "PULADA"
            continue

        item = acao["item"]
        try:
            status, corpo = cliente.salvar_plano(item, acao["previsto"], acao["realizado"])
            log.info("Aula %s gravada (HTTP %s): %s", acao["pend"].get("AULA"), status, str(corpo)[:120])
            item["conteudoprevisto"] = acao["previsto"]
            item["conteudorealizado"] = acao["realizado"]
            chave = (item["codcoligada"], item["idturmadisc"])
            tocados.setdefault(chave, []).append(acao)
            acao["status"] = "OK"
        except ErroApi as erro:
            log.error("Falha na aula %s: %s", acao["pend"].get("AULA"), erro)
            acao["status"] = "ERRO"
            acao["observacao"] = str(erro)[:300]

        time.sleep(pausa)

    # Verificação: relê cada contexto tocado e confere os valores
    for (codcoligada, idturmadisc), lista in tocados.items():
        try:
            atuais = {normalizar(i.get("aula")): i for i in cliente.plano_aula(codcoligada, idturmadisc)}
        except ErroApi as erro:
            log.error("Falha ao verificar contexto %s/%s: %s", codcoligada, idturmadisc, erro)
            for acao in lista:
                acao["status"] = "ERRO VERIFICACAO"
                acao["observacao"] = str(erro)[:300]
            continue

        for acao in lista:
            item = atuais.get(normalizar(acao["pend"].get("AULA")))
            if not item:
                acao["status"] = "DIVERGENCIA"
                acao["observacao"] = "aula não apareceu na releitura"
                continue
            ok = (
                conteudo_igual(item.get("conteudoprevisto"), acao["previsto"])
                and conteudo_igual(item.get("conteudorealizado"), acao["realizado"])
            )
            if not ok:
                acao["status"] = "DIVERGENCIA"
                acao["observacao"] = "servidor não retornou os valores enviados"
            else:
                log.info("Verificado: aula %s está com os conteúdos corretos.", acao["pend"].get("AULA"))


def transformar(registros: list[dict], de=None, ate=None, turma=None, disciplina=None,
                aula=None, limite=None) -> list[dict]:
    """Aplica os filtros de linha de comando a qualquer fonte de pendências."""
    saida = []
    for reg in registros:
        if aula and normalizar(reg.get("AULA")) != normalizar(aula):
            continue
        if turma and normalizar(reg.get("CODTURMA")) != normalizar(turma):
            continue
        if disciplina and normalizar(reg.get("DISCIPLINA")) != normalizar(disciplina):
            continue
        if de or ate:
            data = descoberta.ler_data(reg.get("DATA"))
            if not data or (de and data < de) or (ate and data > ate):
                continue
        saida.append(reg)
    saida.sort(key=descoberta.ordem)
    if limite:
        saida = saida[:limite]
    return saida


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Bot de lançamento de conteúdos (API Meu SESI SENAI)")
    parser.add_argument("--config", default=str(RAIZ / "config.yaml"))
    parser.add_argument("--pendencias", help="planilha opcional; sem ela o bot descobre as pendências na API")
    parser.add_argument("--conteudos", default=str(RAIZ / "dados" / "conteudos.xlsx"))
    parser.add_argument("--modo", choices=["dry-run", "assistido", "automatico"], default="dry-run")
    parser.add_argument("--de", help="data inicial da janela (dd/mm/aaaa)")
    parser.add_argument("--ate", help="data final da janela (dd/mm/aaaa)")
    parser.add_argument("--turma", help="processa só esta turma")
    parser.add_argument("--disciplina", help="processa só esta disciplina")
    parser.add_argument("--limite", type=int, help="processa só as N primeiras aulas")
    parser.add_argument("--aula", help="processa só a aula com este número")
    parser.add_argument("--usar-ia", action="store_true", help="redigir com IA conteúdos ausentes")
    parser.add_argument("--sobrescrever", action="store_true", help="grava por cima de conteúdo já existente")
    args = parser.parse_args(argv)

    load_dotenv(RAIZ / ".env")
    config_path = Path(args.config)
    if not config_path.exists():
        print("config.yaml não encontrado.")
        return 2

    cfg = carregar_config(config_path)
    saida = RAIZ / "saida"
    log = configurar_log(saida)

    sistema = cfg.get("sistema") or {}
    api_cfg = sistema.get("api") or {}
    sobrescrever = args.sobrescrever or bool(sistema.get("sobrescrever", False))

    de = descoberta.ler_data(args.de) if args.de else None
    ate = descoberta.ler_data(args.ate) if args.ate else None
    if bool(args.de) != bool(args.ate):
        log.error("Informe --de e --ate juntos.")
        return 2
    if args.de and (not de or not ate):
        log.error("Data inválida. Use dd/mm/aaaa.")
        return 2
    if de and ate and de > ate:
        log.error("--de não pode ser posterior a --ate.")
        return 2

    if not de and not args.pendencias:
        de, ate = descoberta.periodo_padrao()
        log.info("Janela de lançamento padrão: %s a %s",
                 de.strftime("%d/%m/%Y"), ate.strftime("%d/%m/%Y"))

    usuario = os.getenv("BOT_USUARIO", "").strip()
    senha = os.getenv("BOT_SENHA", "").strip()
    if not usuario or not senha:
        log.error("Preencha BOT_USUARIO e BOT_SENHA no .env")
        return 2

    try:
        conteudos = planilhas.ler_planilha(args.conteudos)
    except FileNotFoundError as erro:
        log.error("%s", erro)
        return 2

    cliente = ClienteApi(api_cfg.get("base_url"), int(api_cfg.get("timeout_seg", 60)))
    try:
        cliente.login(usuario, senha)
    except ErroApi as erro:
        log.error("Falha no login: %s", erro)
        return 1
    log.info("Login: %s (%d contextos)", cliente.professor.get("nome"), len(cliente.contextos))

    if args.pendencias:
        try:
            registros = [r for r in planilhas.ler_planilha(args.pendencias) if planilhas.pendente(r)]
        except FileNotFoundError as erro:
            log.error("%s", erro)
            return 2
        log.info("Planilha de pendências: %d linhas pendentes.", len(registros))
        pendentes = transformar(registros, de, ate, args.turma, args.disciplina, args.aula, args.limite)
    else:
        try:
            registros = descoberta.descobrir(cliente, de, ate, args.turma, args.disciplina, log)
        except ErroApi as erro:
            log.error("Falha ao descobrir pendências: %s", erro)
            return 1
        pendentes = transformar(registros, aula=args.aula, limite=args.limite)

    if not pendentes:
        caminho = salvar_relatorio([], saida / f"relatorio_{args.modo}.csv")
        log.info("Nada a fazer no período. Relatório vazio em %s", caminho)
        return 0

    indice = planilhas.IndiceConteudos(conteudos)
    try:
        acoes = planejar(cliente, pendentes, indice, args.usar_ia, cfg, sobrescrever, log)
    except ErroApi as erro:
        log.error("Falha ao consultar o plano de aula: %s", erro)
        return 1

    imprimir_plano(acoes, log)

    if args.modo != "dry-run":
        pausa = float((cfg.get("execucao") or {}).get("pausa_entre_aulas_seg", 1))
        executar(cliente, acoes, args.modo, log, pausa)
        imprimir_plano(acoes, log)

    caminho = salvar_relatorio(acoes, saida / f"relatorio_{args.modo}.csv")
    log.info("Relatório: %s", caminho)

    if args.modo == "dry-run":
        return 0

    ok = sum(1 for a in acoes if a["status"] in STATUS_OK)
    return 0 if ok == len(acoes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
