from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

BASE_PADRAO = "https://appfindes.itvix.com.br/apiapp/apiprofessor"

CABECALHOS_BASE = {
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/160.0.0.0 Safari/537.36"
    ),
    "Origin": "https://meusesisenai.findes.org.br",
    "Referer": "https://meusesisenai.findes.org.br/",
}


class ErroApi(Exception):
    pass


class ClienteApi:
    """Cliente da API do app Meu SESI SENAI (professor)."""

    def __init__(self, base_url: str = BASE_PADRAO, timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token: str | None = None
        self.professor: dict = {}
        self.contextos: list[dict] = []

    def _requisicao(self, metodo: str, caminho: str, form: dict | None = None, autenticar: bool = True):
        cabecalhos = dict(CABECALHOS_BASE)
        dados = None
        if form is not None:
            dados = urllib.parse.urlencode(form).encode("utf-8")
            cabecalhos["Content-Type"] = "application/x-www-form-urlencoded; charset=utf-8"
        if autenticar and self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"

        requisicao = urllib.request.Request(
            self.base_url + caminho, data=dados, headers=cabecalhos, method=metodo
        )
        try:
            with urllib.request.urlopen(requisicao, timeout=self.timeout) as resposta:
                texto = resposta.read().decode("utf-8-sig", errors="replace")
                try:
                    return resposta.status, json.loads(texto)
                except json.JSONDecodeError:
                    return resposta.status, texto
        except urllib.error.HTTPError as erro:
            corpo = erro.read().decode("utf-8", errors="replace")
            raise ErroApi(f"HTTP {erro.code} em {metodo} {caminho}: {corpo[:300]}") from erro

    def login(self, usuario: str, senha: str) -> dict:
        _, dados = self._requisicao(
            "POST",
            "/loginprofessor",
            form={"username": usuario, "password": senha},
            autenticar=False,
        )
        if not isinstance(dados, dict) or not dados.get("token"):
            raise ErroApi(f"Login não retornou token: {str(dados)[:300]}")
        self.token = dados["token"]
        self.professor = dados.get("professor") or {}
        self.contextos = self.professor.get("contextos") or []
        return dados

    def plano_aula(self, codcoligada, idturmadisc) -> list[dict]:
        _, dados = self._requisicao("GET", f"/planoaula/{codcoligada}/{idturmadisc}")
        if not isinstance(dados, list):
            raise ErroApi(f"Resposta inesperada de plano de aula: {str(dados)[:300]}")
        return dados

    def salvar_plano(self, item: dict, conteudo_previsto: str, conteudo_realizado: str):
        form = {
            "codcoligada": item.get("codcoligada", ""),
            "idturmadisc": item.get("idturmadisc", ""),
            "idplanoaula": item.get("idplanoaula", ""),
            "conteudoprevisto": conteudo_previsto,
            "conteudorealizado": conteudo_realizado,
            "tipoaula": item.get("tipoaula") or "",
            "licaocasa": item.get("licaocasa") or "",
            "observacao": item.get("observacao") or "",
            "urlaulaonline": item.get("urlaulaonline") or "",
        }
        return self._requisicao("POST", "/planoaula", form=form)
