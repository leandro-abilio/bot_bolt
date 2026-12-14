"""Interface gráfica simples do bot_bolt (Tkinter, sem dependências extras).

Fluxo: escolher o período -> "Buscar Pendências" -> selecionar as aulas ->
"Gravar selecionadas". Todo acesso à rede roda em segundo plano para a
janela não travar.
"""
from __future__ import annotations

import argparse
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from dotenv import load_dotenv

from . import descoberta, planilhas
from .api import BASE_PADRAO, ClienteApi, ErroApi
from .bot import carregar_config, executar, planejar, salvar_relatorio
from .util import configurar_log

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "saida"
CONFIG = RAIZ / "config.yaml"
CONTEUDOS_PADRAO = "dados/conteudos.xlsx"

COLUNAS = ("turma", "disciplina", "data", "aula", "status", "fonte")
TITULOS = {
    "turma": "Turma",
    "disciplina": "Disciplina",
    "data": "Data",
    "aula": "Aula",
    "status": "Status",
    "fonte": "Fonte",
}
LARGURAS = {
    "turma": 130,
    "disciplina": 420,
    "data": 95,
    "aula": 60,
    "status": 130,
    "fonte": 90,
}

def _valor_env(valor: str) -> str:
    """Grava no .env citando apenas quando o valor precisa."""
    if any(c in valor for c in ' #"\t'):
        return '"' + valor.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return valor


TAG_POR_STATUS = {
    "OK": "ok",
    "JA OK": "ok",
    "SEM CONTEUDO": "aviso",
    "BLOQUEADO": "aviso",
    "SEM CONTEXTO": "aviso",
    "AULA NAO ENCONTRADA": "aviso",
    "ERRO": "erro",
    "ERRO VERIFICACAO": "erro",
    "DIVERGENCIA": "erro",
}


class Aplicativo:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.fila: queue.Queue = queue.Queue()
        self.cliente: ClienteApi | None = None
        self.acoes: list[dict] = []
        self.acoes_por_iid: dict[str, dict] = {}
        self.iid_por_acao: dict[int, str] = {}
        self.ocupado = False
        self.usuario_logado = ""
        self.senha_visivel = False
        self.log = configurar_log(SAIDA, console=False)
        self.cfg = self._carregar_config()

        self._montar_janela()
        self._periodo_padrao()
        self.root.after(80, self._processar_fila)

    # ------------------------------------------------------------------ setup

    def _carregar_config(self) -> dict:
        if CONFIG.exists():
            return carregar_config(CONFIG)
        return {"sistema": {"api": {}}, "execucao": {}}

    def _montar_janela(self) -> None:
        self.root.title("bot_bolt — lançamento de conteúdos")
        self.root.geometry("1100x720")
        self.root.minsize(900, 580)
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        quadro = ttk.Frame(self.root, padding=12)
        quadro.grid(row=0, column=0, sticky="nsew")
        quadro.columnconfigure(0, weight=1)
        quadro.rowconfigure(5, weight=1)

        # período
        periodo = ttk.Frame(quadro)
        periodo.grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Label(periodo, text="Período:").pack(side="left")
        self.var_de = tk.StringVar()
        self.var_ate = tk.StringVar()
        ttk.Entry(periodo, textvariable=self.var_de, width=12).pack(side="left", padx=(4, 2))
        ttk.Label(periodo, text="até").pack(side="left")
        ttk.Entry(periodo, textvariable=self.var_ate, width=12).pack(side="left", padx=(4, 6))
        ttk.Button(periodo, text="Janela atual", command=self._periodo_padrao).pack(side="left")

        # filtros
        filtros = ttk.Frame(quadro)
        filtros.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(filtros, text="Turma:").pack(side="left")
        self.var_turma = tk.StringVar()
        ttk.Entry(filtros, textvariable=self.var_turma, width=20).pack(side="left", padx=(4, 12))
        ttk.Label(filtros, text="Disciplina:").pack(side="left")
        self.var_disciplina = tk.StringVar()
        ttk.Entry(filtros, textvariable=self.var_disciplina, width=48).pack(side="left", padx=(4, 0))

        # planilha de conteúdos
        conteudos = ttk.Frame(quadro)
        conteudos.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(conteudos, text="Planilha de conteúdos:").pack(side="left")
        self.var_conteudos = tk.StringVar(value=CONTEUDOS_PADRAO)
        ttk.Entry(conteudos, textvariable=self.var_conteudos, width=62).pack(side="left", padx=(4, 6))
        ttk.Button(conteudos, text="Escolher…", command=self._escolher_conteudos).pack(side="left")

        # credenciais (vêm do .env, podem ser salvas de volta)
        credenciais = ttk.Frame(quadro)
        credenciais.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(credenciais, text="Usuário:").pack(side="left")
        self.var_usuario = tk.StringVar(value=os.getenv("BOT_USUARIO", ""))
        ttk.Entry(credenciais, textvariable=self.var_usuario, width=24).pack(side="left", padx=(4, 10))
        ttk.Label(credenciais, text="Senha:").pack(side="left")
        self.var_senha = tk.StringVar(value=os.getenv("BOT_SENHA", ""))
        self.entrada_senha = ttk.Entry(credenciais, textvariable=self.var_senha, width=24, show="•")
        self.entrada_senha.pack(side="left", padx=(4, 6))
        self.btn_ver = ttk.Button(credenciais, text="Mostrar", width=9, command=self._alternar_senha)
        self.btn_ver.pack(side="left")
        ttk.Button(credenciais, text="Salvar no .env", command=self._salvar_env).pack(side="left", padx=(6, 0))

        # botões
        barra = ttk.Frame(quadro)
        barra.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        self.btn_buscar = ttk.Button(barra, text="Buscar Pendências", command=self._buscar)
        self.btn_buscar.pack(side="left")
        self.btn_todas = ttk.Button(barra, text="Selecionar todas", command=self._selecionar_todas)
        self.btn_todas.pack(side="left", padx=(6, 0))
        self.btn_gravar = ttk.Button(barra, text="Gravar selecionadas", command=self._gravar)
        self.btn_gravar.pack(side="left", padx=(6, 0))
        self.btn_relatorio = ttk.Button(barra, text="Abrir relatório", command=self._abrir_relatorio)
        self.btn_relatorio.pack(side="left", padx=(6, 0))
        self.btn_sair = ttk.Button(barra, text="Sair", command=self._sair)
        self.btn_sair.pack(side="right")
        self.botoes = [self.btn_buscar, self.btn_todas, self.btn_gravar, self.btn_relatorio, self.btn_sair]

        # lista
        moldura = ttk.Frame(quadro)
        moldura.grid(row=5, column=0, sticky="nsew")
        moldura.columnconfigure(0, weight=1)
        moldura.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(moldura, columns=COLUNAS, show="headings", selectmode="extended")
        for coluna in COLUNAS:
            self.tree.heading(coluna, text=TITULOS[coluna])
            self.tree.column(
                coluna,
                width=LARGURAS[coluna],
                anchor="w" if coluna == "disciplina" else "center",
                stretch=(coluna == "disciplina"),
            )
        self.tree.grid(row=0, column=0, sticky="nsew")
        rolagem = ttk.Scrollbar(moldura, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=rolagem.set)
        rolagem.grid(row=0, column=1, sticky="ns")

        self.tree.tag_configure("ok", background="#e6f4ea")
        self.tree.tag_configure("aviso", background="#fff4d6")
        self.tree.tag_configure("erro", background="#fde2e1")

        self.tree.bind("<Double-1>", self._detalhes)
        self.tree.bind("<Return>", self._detalhes)
        self.tree.bind("<Control-a>", self._selecionar_todas)

        # rodapé
        rodape = ttk.Frame(quadro)
        rodape.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        self.var_status = tk.StringVar(value="Pronto.")
        ttk.Label(rodape, textvariable=self.var_status).pack(side="left")
        self.progresso = ttk.Progressbar(rodape, mode="indeterminate", length=150)

        self.root.protocol("WM_DELETE_WINDOW", self._sair)

    # -------------------------------------------------------------- utilidades

    def _periodo_padrao(self) -> None:
        de, ate = descoberta.periodo_padrao()
        self.var_de.set(de.strftime("%d/%m/%Y"))
        self.var_ate.set(ate.strftime("%d/%m/%Y"))

    def _escolher_conteudos(self) -> None:
        caminho = filedialog.askopenfilename(
            parent=self.root,
            title="Planilha de conteúdos",
            filetypes=[("Planilhas Excel", "*.xlsx *.xls"), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self.var_conteudos.set(caminho)

    def _alternar_senha(self) -> None:
        self.senha_visivel = not self.senha_visivel
        self.entrada_senha.configure(show="" if self.senha_visivel else "•")
        self.btn_ver.configure(text="Ocultar" if self.senha_visivel else "Mostrar")

    def _salvar_env(self) -> None:
        usuario = self.var_usuario.get().strip()
        senha = self.var_senha.get()
        if not usuario or not senha:
            messagebox.showwarning(
                "Salvar no .env", "Preencha usuário e senha.", parent=self.root
            )
            return
        if not messagebox.askyesno(
            "Salvar no .env",
            "Gravar usuário e senha no arquivo .env?\n\n"
            "O arquivo fica apenas nesta máquina e não é enviado ao GitHub.",
            parent=self.root,
        ):
            return

        caminho = RAIZ / ".env"
        linhas: list[str] = []
        if caminho.exists():
            with open(caminho, encoding="utf-8") as arquivo:
                linhas = arquivo.read().splitlines()

        valores = {"BOT_USUARIO": usuario, "BOT_SENHA": senha}
        encontrados: set[str] = set()
        novas: list[str] = []
        for linha in linhas:
            chave = linha.split("=", 1)[0].strip() if "=" in linha else ""
            if chave in valores:
                novas.append(f"{chave}={_valor_env(valores[chave])}")
                encontrados.add(chave)
            else:
                novas.append(linha)
        for chave, valor in valores.items():
            if chave not in encontrados:
                novas.append(f"{chave}={_valor_env(valor)}")

        with open(caminho, "w", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write("\n".join(novas).rstrip("\n") + "\n")

        os.environ["BOT_USUARIO"] = usuario
        os.environ["BOT_SENHA"] = senha
        self.cliente = None
        self.usuario_logado = ""
        self.var_status.set("Credenciais salvas no .env.")
        messagebox.showinfo("Salvar no .env", "Credenciais salvas.", parent=self.root)

    def _parametros_busca(self) -> dict:
        de = descoberta.ler_data(self.var_de.get())
        ate = descoberta.ler_data(self.var_ate.get())
        if not de or not ate:
            raise ValueError("Informe as duas datas no formato dd/mm/aaaa.")
        if de > ate:
            raise ValueError("A data inicial não pode ser posterior à final.")

        caminho = Path(self.var_conteudos.get().strip()).expanduser()
        if not caminho.is_absolute():
            caminho = RAIZ / caminho
        if not caminho.exists():
            raise ValueError(f"Planilha de conteúdos não encontrada:\n{caminho}")

        return {
            "de": de,
            "ate": ate,
            "turma": self.var_turma.get().strip() or None,
            "disciplina": self.var_disciplina.get().strip() or None,
            "conteudos": caminho,
        }

    def _cliente(self) -> ClienteApi:
        usuario = self.var_usuario.get().strip()
        senha = self.var_senha.get()
        if not usuario or not senha:
            raise RuntimeError("Preencha usuário e senha na janela (ou salve no .env).")

        if self.cliente is not None and self.usuario_logado == usuario:
            return self.cliente

        api = (self.cfg.get("sistema") or {}).get("api") or {}
        cliente = ClienteApi(api.get("base_url") or BASE_PADRAO, int(api.get("timeout_seg", 60)))
        cliente.login(usuario, senha)
        self.cliente = cliente
        self.usuario_logado = usuario
        return cliente

    def _valores(self, acao: dict) -> tuple:
        pend = acao["pend"]
        return (
            pend.get("CODTURMA", ""),
            pend.get("DISCIPLINA", ""),
            pend.get("DATA", ""),
            pend.get("AULA", ""),
            acao["status"],
            acao.get("fonte") or "-",
        )

    def _tag(self, acao: dict) -> str:
        return TAG_POR_STATUS.get(acao["status"], "")

    def _preencher(self, acoes: list[dict]) -> None:
        self.acoes = acoes
        self.acoes_por_iid = {}
        self.iid_por_acao = {}
        self.tree.delete(*self.tree.get_children())

        for acao in acoes:
            iid = self.tree.insert("", "end", values=self._valores(acao), tags=(self._tag(acao),))
            self.acoes_por_iid[iid] = acao
            self.iid_por_acao[id(acao)] = iid

        self._atualizar_resumo()

    def _atualizar_linha(self, acao: dict) -> None:
        iid = self.iid_por_acao.get(id(acao))
        if iid:
            self.tree.item(iid, values=self._valores(acao), tags=(self._tag(acao),))

    def _atualizar_resumo(self) -> None:
        total = len(self.acoes)
        if not total:
            self.var_status.set("Nenhuma aula pendente no período.")
            return

        prontas = sum(1 for a in self.acoes if a["status"] == "PRONTO")
        gravadas = sum(1 for a in self.acoes if a["status"] in {"OK", "JA OK"})
        sem_texto = sum(1 for a in self.acoes if a["status"] == "SEM CONTEUDO")
        self.var_status.set(
            f"{total} aula(s): {prontas} pronta(s), {gravadas} já gravada(s), {sem_texto} sem conteúdo."
        )

    def _ocupado(self, ocupado: bool, mensagem: str | None = None) -> None:
        self.ocupado = ocupado
        estado = ["disabled"] if ocupado else ["!disabled"]
        for botao in self.botoes:
            botao.state(estado)

        if ocupado:
            self.progresso.pack(side="right")
            self.progresso.start(12)
            self.var_status.set(mensagem or "Trabalhando…")
            self.root.configure(cursor="watch")
        else:
            self.progresso.stop()
            self.progresso.pack_forget()
            self.root.configure(cursor="")

    def _em_thread(self, tarefa, ao_concluir, mensagem: str) -> None:
        if self.ocupado:
            return
        self._ocupado(True, mensagem)

        def trabalhador() -> None:
            try:
                resultado = tarefa()
            except ErroApi as erro:
                self.fila.put(lambda e=erro: self._falhou(f"Falha no sistema:\n{e}"))
            except Exception as erro:  # noqa: BLE001 - a GUI precisa mostrar tudo
                self.fila.put(lambda e=erro: self._falhou(str(e)))
            else:
                self.fila.put(lambda r=resultado: self._concluir(r, ao_concluir))

        threading.Thread(target=trabalhador, daemon=True).start()

    def _concluir(self, resultado, ao_concluir) -> None:
        self._ocupado(False)
        try:
            ao_concluir(resultado)
        except Exception as erro:  # noqa: BLE001
            self.log.exception("Erro ao atualizar a interface")
            messagebox.showerror("Erro", str(erro), parent=self.root)

    def _falhou(self, mensagem: str) -> None:
        self._ocupado(False)
        self.var_status.set("Falhou.")
        self.log.error("Falha na interface: %s", mensagem)
        messagebox.showerror("Erro", mensagem, parent=self.root)

    def _processar_fila(self) -> None:
        try:
            while True:
                tarefa = self.fila.get_nowait()
                try:
                    tarefa()
                except Exception as erro:  # noqa: BLE001
                    self.log.exception("Erro na fila da interface")
                    messagebox.showerror("Erro", str(erro), parent=self.root)
        except queue.Empty:
            pass

        try:
            self.root.after(80, self._processar_fila)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ ações

    def _buscar(self) -> None:
        try:
            parametros = self._parametros_busca()
        except ValueError as erro:
            messagebox.showwarning("Buscar Pendências", str(erro), parent=self.root)
            return

        self._em_thread(
            lambda: self._trabalho_busca(parametros),
            self._mostrar_busca,
            "Consultando o sistema…",
        )

    def _trabalho_busca(self, parametros: dict) -> list[dict]:
        cliente = self._cliente()
        registros = descoberta.descobrir(
            cliente, parametros["de"], parametros["ate"],
            parametros["turma"], parametros["disciplina"], self.log,
        )
        conteudos = planilhas.ler_planilha(parametros["conteudos"])
        indice = planilhas.IndiceConteudos(conteudos)
        sobrescrever = bool((self.cfg.get("sistema") or {}).get("sobrescrever", False))
        acoes = planejar(cliente, registros, indice, False, self.cfg, sobrescrever, self.log)
        salvar_relatorio(acoes, SAIDA / "pendencias.csv")
        return acoes

    def _mostrar_busca(self, acoes: list[dict]) -> None:
        self._preencher(acoes)
        nome = (self.cliente.professor.get("nome") if self.cliente else "") or ""
        if nome:
            self.root.title(f"bot_bolt — {nome}")
        self.var_status.set(
            f"{self.var_status.get()} Período {self.var_de.get()} a {self.var_ate.get()}."
        )

    def _selecionar_todas(self, _evento=None) -> str:
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _selecionadas(self) -> list[dict]:
        return [
            self.acoes_por_iid[iid]
            for iid in self.tree.selection()
            if iid in self.acoes_por_iid
        ]

    def _gravar(self) -> None:
        if not self.acoes:
            messagebox.showwarning("Gravar", "Faça uma busca primeiro.", parent=self.root)
            return

        selecionadas = self._selecionadas()
        if not selecionadas:
            messagebox.showwarning(
                "Gravar",
                "Selecione ao menos uma aula na lista.\n\nDica: use “Selecionar todas”.",
                parent=self.root,
            )
            return

        prontas = [a for a in selecionadas if a["status"] == "PRONTO"]
        if not prontas:
            messagebox.showwarning(
                "Gravar",
                "Nenhuma das aulas selecionadas está pronta para gravar "
                "(sem conteúdo, bloqueada ou já gravada).",
                parent=self.root,
            )
            return

        linhas = [
            f"• {a['pend'].get('CODTURMA')} — aula {a['pend'].get('AULA')} ({a['pend'].get('DATA')})"
            for a in prontas[:10]
        ]
        if len(prontas) > 10:
            linhas.append(f"… e mais {len(prontas) - 10}.")
        if not messagebox.askyesno(
            "Confirmar gravação",
            f"Gravar {len(prontas)} aula(s) agora?\n\n" + "\n".join(linhas),
            parent=self.root,
        ):
            return

        pausa = float((self.cfg.get("execucao") or {}).get("pausa_entre_aulas_seg", 1))
        todas = list(self.acoes)

        def trabalho() -> list[dict]:
            cliente = self._cliente()
            executar(cliente, prontas, "automatico", self.log, pausa)
            salvar_relatorio(todas, SAIDA / "relatorio_gui.csv")
            return prontas

        self._em_thread(trabalho, self._apos_gravar, "Gravando e conferindo…")

    def _apos_gravar(self, prontas: list[dict]) -> None:
        for acao in prontas:
            self._atualizar_linha(acao)
        self._atualizar_resumo()

        ok = sum(1 for a in prontas if a["status"] == "OK")
        problemas = [a for a in prontas if a["status"] != "OK"]
        mensagem = f"{ok} de {len(prontas)} aula(s) gravadas e conferidas."
        if problemas:
            detalhes = "\n".join(
                f"• aula {a['pend'].get('AULA')}: {a['status']}" for a in problemas
            )
            mensagem += f"\n\nCom problema:\n{detalhes}"
            self.var_status.set(f"{ok} gravada(s), {len(problemas)} com problema.")

        messagebox.showinfo("Gravação", mensagem, parent=self.root)

    def _detalhes(self, _evento=None) -> None:
        selecao = self.tree.selection()
        if not selecao:
            return
        acao = self.acoes_por_iid.get(selecao[0])
        if not acao:
            return

        pend = acao["pend"]
        texto = (
            f"Turma: {pend.get('CODTURMA')}\n"
            f"Disciplina: {pend.get('DISCIPLINA')}\n"
            f"Data: {pend.get('DATA')}    Aula: {pend.get('AULA')}\n"
            f"Status: {acao['status']}    Fonte: {acao.get('fonte') or '-'}\n"
            f"Origem: {acao.get('origem', '')}\n\n"
            f"Conteúdo previsto:\n{acao['previsto'] or '(vazio)'}\n\n"
            f"Conteúdo realizado:\n{acao['realizado'] or '(vazio)'}"
        )
        if acao.get("observacao"):
            texto += f"\n\nObservação: {acao['observacao']}"
        messagebox.showinfo("Detalhes da aula", texto, parent=self.root)

    def _abrir_relatorio(self) -> None:
        arquivos = sorted(
            SAIDA.glob("*.csv"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if SAIDA.exists() else []
        if not arquivos:
            messagebox.showinfo(
                "Relatório",
                "Nenhum relatório ainda. Use “Buscar Pendências”.",
                parent=self.root,
            )
            return
        try:
            os.startfile(arquivos[0])  # type: ignore[attr-defined]
        except OSError as erro:
            messagebox.showerror("Relatório", f"Não foi possível abrir:\n{erro}", parent=self.root)

    def _sair(self) -> None:
        if self.ocupado and not messagebox.askyesno(
            "Sair",
            "Há uma operação em andamento. Sair mesmo assim?",
            parent=self.root,
        ):
            return
        self.root.destroy()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Interface gráfica do bot_bolt")
    parser.add_argument("--self-test", action="store_true", help="monta a janela, testa a busca e fecha")
    parser.add_argument("--de", help="data inicial já preenchida")
    parser.add_argument("--ate", help="data final já preenchida")
    parser.add_argument("--buscar", action="store_true", help="faz a busca automaticamente ao abrir")
    args = parser.parse_args(argv)

    load_dotenv(RAIZ / ".env")

    root = tk.Tk()
    app = Aplicativo(root)

    if args.de:
        app.var_de.set(args.de)
    if args.ate:
        app.var_ate.set(args.ate)

    if args.self_test:
        try:
            acoes = app._trabalho_busca(app._parametros_busca())
            app._preencher(acoes)
            root.update()
            print(f"self-test ok: {len(acoes)} ação(ões), janela montada.")
        finally:
            root.destroy()
        return 0

    if args.buscar:
        root.after(300, app._buscar)

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
