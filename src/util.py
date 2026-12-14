from __future__ import annotations

import datetime as dt
import logging
import re
import sys
import unicodedata
from pathlib import Path


def normalizar(valor) -> str:
    """Deixa o texto comparável: sem acento, maiúsculo, espaços normalizados."""
    if valor is None:
        return ""
    if isinstance(valor, dt.datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, dt.date):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip().upper()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto)


def vazio(valor) -> bool:
    return normalizar(valor) in {"", "VAZIO", "VAZIA", "NAN", "NONE", "-"}


def configurar_log(saida: Path, console: bool = True) -> logging.Logger:
    if console:
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    saida.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("bot_bolt")
    log.setLevel(logging.INFO)
    log.handlers.clear()

    formato = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S")

    arquivo = logging.FileHandler(saida / "execucao.log", encoding="utf-8")
    arquivo.setFormatter(formato)
    log.addHandler(arquivo)

    if console:
        tela = logging.StreamHandler(sys.stdout)
        tela.setFormatter(formato)
        log.addHandler(tela)
    return log
