"""Interface gráfica moderna do bot_bolt (CustomTkinter).

Layout: tabela de pendências à esquerda e painel de acesso/consulta à direita.
O tema acompanha o Windows/macOS (Sistema) e pode ser trocado na hora.
"""
from __future__ import annotations

import argparse
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from customtkinter import AppearanceModeTracker
from dotenv import load_dotenv

from . import descoberta, planilhas
from .api import BASE_PADRAO, ClienteApi, ErroApi
from .bot import carregar_config, executar, planejar, salvar_espelho, salvar_relatorio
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
    "turma": 105,
    "disciplina": 300,
    "data": 85,
    "aula": 50,
    "status": 115,
    "fonte": 62,
}

COR_JANELA = ("#eef1f4", "#101112")
COR_CARTAO = ("#ffffff", "#1c1d1e")
COR_BORDA = ("#dde2e7", "#2b2d2e")
COR_TEXTO = ("#1a1d21", "#e9eaeb")
COR_SUAVE = ("#5c6672", "#9aa2aa")

FONTE = ("Segoe UI", 10)
FONTE_CABECALHO = ("Segoe UI", 10, "bold")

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


def _valor_env(valor: str) -> str:
    """Grava no .env citando apenas quando o valor precisa."""
    if any(c in valor for c in ' #"\t'):
        return '"' + valor.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return valor


class Aplicativo:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.fila: queue.Queue = queue.Queue()
        self.cliente: ClienteApi | None = None
        self.acoes: list[dict] = []
        self.acoes_por_iid: dict[str, dict] = {}
        self.iid_por_acao: dict[int, str] = {}
        self.assinatura_busca: tuple[str, int] | None = None
        self.selecao_pendente: list[tuple] | None = None
        self.ocupado = False
        self.usuario_logado = ""
        self.senha_visivel = False
        self.log = configurar_log(SAIDA, console=False)
        self.cfg = self._carregar_config()

        ctk.set_default_color_theme("blue")
        ctk.set_appearance_mode("system")
        self.tema_atual = ctk.get_appearance_mode()
        AppearanceModeTracker.add(self._tema_mudou)

        self._montar_janela()
        self._periodo_padrao()
        self._aplicar_estilo_tabela()
        self.root.after(80, self._processar_fila)

    # ------------------------------------------------------------------ setup

    def _carregar_config(self) -> dict:
        if CONFIG.exists():
            return carregar_config(CONFIG)
        return {"sistema": {"api": {}}, "execucao": {}}

    def _fonte(self, tamanho: int = 13, peso: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family="Segoe UI", size=tamanho, weight=peso)

    def _montar_janela(self) -> None:
        self.root.title("bot_bolt — lançamento de conteúdos")
        tela_l = self.root.winfo_screenwidth()
        tela_a = self.root.winfo_screenheight()
        largura = min(1240, tela_l - 60)
        altura = min(780, tela_a - 140)
        x = max(0, (tela_l - largura) // 2)
        y = max(0, (tela_a - altura) // 2 - 40)
        self.root.geometry(f"{largura}x{altura}+{x}+{y}")
        self.root.minsize(min(1060, largura), min(680, altura))
        self.root.configure(fg_color=COR_JANELA)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        fonte_titulo = self._fonte(22, "bold")
        fonte_sub = self._fonte(12)
        fonte_cartao = self._fonte(13, "bold")
        fonte_rotulo = self._fonte(11)
        fonte_texto = self._fonte(13)

        # ---------------------------------------------------------- cabeçalho
        topo = ctk.CTkFrame(self.root, fg_color=COR_JANELA)
        topo.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 10))
        topo.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(topo, text="bot_bolt", font=fonte_titulo, text_color=COR_TEXTO).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkLabel(
            topo,
            text="Lançamento de conteúdos · Meu SESI SENAI",
            font=fonte_sub,
            text_color=COR_SUAVE,
        ).grid(row=1, column=0, sticky="w")

        self.seletor_tema = ctk.CTkSegmentedButton(
            topo,
            values=["Sistema", "Claro", "Escuro"],
            command=self._mudar_tema,
            width=250,
            height=30,
            font=self._fonte(12),
        )
        self.seletor_tema.set("Sistema")
        self.seletor_tema.grid(row=0, column=1, rowspan=2, sticky="e")

        # -------------------------------------------------------------- corpo
        corpo = ctk.CTkFrame(self.root, fg_color=COR_JANELA)
        corpo.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))
        corpo.grid_columnconfigure(0, weight=1)
        corpo.grid_columnconfigure(1, minsize=346)
        corpo.grid_rowconfigure(0, weight=1)

        painel = ctk.CTkFrame(corpo, fg_color=COR_JANELA)
        painel.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(1, weight=1)

        # ------------------------------------------------------------ toolbar
        barra = ctk.CTkFrame(painel, fg_color=COR_JANELA)
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.btn_buscar = ctk.CTkButton(
            barra, text="Buscar Pendências", command=self._buscar,
            height=36, corner_radius=9, font=self._fonte(13, "bold"),
        )
        self.btn_buscar.pack(side="left")

        def secundario(texto: str, comando) -> ctk.CTkButton:
            return ctk.CTkButton(
                barra, text=texto, command=comando, height=36, corner_radius=9,
                fg_color="transparent", border_width=1, border_color=COR_BORDA,
                text_color=COR_TEXTO, hover_color=("#e3e7eb", "#2a2c2d"),
                font=self._fonte(12),
            )

        self.btn_todas = secundario("Selecionar todas", self._selecionar_todas)
        self.btn_todas.pack(side="left", padx=(8, 0))
        self.btn_gravar = ctk.CTkButton(
            barra, text="Gravar selecionadas", command=self._gravar,
            height=36, corner_radius=9, fg_color="#2f7d32", hover_color="#276a29",
            font=self._fonte(12, "bold"),
        )
        self.btn_gravar.pack(side="left", padx=(8, 0))
        self.btn_relatorio = secundario("Abrir relatório", self._abrir_relatorio)
        self.btn_relatorio.pack(side="left", padx=(8, 0))
        self.btn_espelho = secundario("Abrir espelho", self._abrir_espelho)
        self.btn_espelho.pack(side="left", padx=(8, 0))

        # -------------------------------------------------------------- tabela
        cartao_tabela = ctk.CTkFrame(
            painel, fg_color=COR_CARTAO, corner_radius=14,
            border_width=1, border_color=COR_BORDA,
        )
        cartao_tabela.grid(row=1, column=0, sticky="nsew")
        cartao_tabela.grid_columnconfigure(0, weight=1)
        cartao_tabela.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            cartao_tabela, columns=COLUNAS, show="headings", selectmode="extended"
        )
        for coluna in COLUNAS:
            self.tree.heading(coluna, text=TITULOS[coluna])
            self.tree.column(
                coluna,
                width=LARGURAS[coluna],
                minwidth=200 if coluna == "disciplina" else 45,
                anchor="w" if coluna == "disciplina" else "center",
                stretch=(coluna == "disciplina"),
            )
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=12)

        rolagem = ctk.CTkScrollbar(cartao_tabela, command=self.tree.yview)
        rolagem.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=12)
        self.tree.configure(yscrollcommand=rolagem.set)

        self.tree.bind("<Double-1>", self._detalhes)
        self.tree.bind("<Return>", self._detalhes)
        self.tree.bind("<Control-a>", self._selecionar_todas)

        # -------------------------------------------------------------- rodapé
        rodape = ctk.CTkFrame(painel, fg_color=COR_JANELA)
        rodape.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        rodape.grid_columnconfigure(0, weight=1)
        self.var_status = tk.StringVar(value="Pronto.")
        ctk.CTkLabel(
            rodape, textvariable=self.var_status, text_color=COR_SUAVE, font=self._fonte(12)
        ).grid(row=0, column=0, sticky="w")
        self.progresso = ctk.CTkProgressBar(rodape, mode="indeterminate", width=140, height=8)

        # ------------------------------------------------------------- lateral
        lateral = ctk.CTkScrollableFrame(corpo, fg_color=COR_JANELA, width=330)
        lateral.grid(row=0, column=1, sticky="nsew")
        self.lateral = lateral
        self._barra_lateral = True
        self._lateral_agendado = None
        for atraso in (250, 600, 1200):
            lateral.after(atraso, self._ajustar_lateral)
        self.root.bind("<Configure>", self._janela_mudou, add="+")

        def cartao(titulo: str) -> ctk.CTkFrame:
            caixa = ctk.CTkFrame(
                lateral, fg_color=COR_CARTAO, corner_radius=14,
                border_width=1, border_color=COR_BORDA,
            )
            caixa.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(caixa, text=titulo, font=fonte_cartao, text_color=COR_TEXTO).pack(
                anchor="w", padx=14, pady=(10, 0)
            )
            interno = ctk.CTkFrame(caixa, fg_color="transparent")
            interno.pack(fill="x", padx=14, pady=(0, 10))
            return interno

        def rotulo(pai, texto: str) -> None:
            ctk.CTkLabel(
                pai, text=texto, font=fonte_rotulo, text_color=COR_SUAVE
            ).pack(anchor="w", pady=(5, 1))

        # acesso
        acesso = cartao("Acesso")
        rotulo(acesso, "Usuário")
        self.var_usuario = tk.StringVar(value=os.getenv("BOT_USUARIO", ""))
        ctk.CTkEntry(
            acesso, textvariable=self.var_usuario, height=32, font=fonte_texto
        ).pack(fill="x")

        rotulo(acesso, "Senha")
        linha_senha = ctk.CTkFrame(acesso, fg_color="transparent")
        linha_senha.pack(fill="x")
        self.var_senha = tk.StringVar(value=os.getenv("BOT_SENHA", ""))
        self.entrada_senha = ctk.CTkEntry(
            linha_senha, textvariable=self.var_senha, height=32, show="•", font=fonte_texto
        )
        self.entrada_senha.pack(side="left", fill="x", expand=True)
        self.btn_ver = ctk.CTkButton(
            linha_senha, text="Mostrar", width=68, height=32, corner_radius=8,
            command=self._alternar_senha, fg_color="transparent", border_width=1,
            border_color=COR_BORDA, text_color=COR_TEXTO,
            hover_color=("#e3e7eb", "#2a2c2d"), font=self._fonte(11),
        )
        self.btn_ver.pack(side="left", padx=(6, 0))

        self.btn_salvar_env = ctk.CTkButton(
            acesso, text="Salvar no .env", height=32, corner_radius=8,
            command=self._salvar_env, fg_color="transparent", border_width=1,
            border_color=COR_BORDA, text_color=COR_TEXTO,
            hover_color=("#e3e7eb", "#2a2c2d"), font=self._fonte(12),
        )
        self.btn_salvar_env.pack(fill="x", pady=(10, 0))

        # consulta
        consulta = cartao("Consulta")
        linha_datas = ctk.CTkFrame(consulta, fg_color="transparent")
        linha_datas.pack(fill="x")
        coluna_de = ctk.CTkFrame(linha_datas, fg_color="transparent")
        coluna_de.pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkLabel(
            coluna_de, text="De", font=fonte_rotulo, text_color=COR_SUAVE
        ).pack(anchor="w")
        self.var_de = tk.StringVar()
        ctk.CTkEntry(coluna_de, textvariable=self.var_de, height=32, font=fonte_texto).pack(fill="x")

        coluna_ate = ctk.CTkFrame(linha_datas, fg_color="transparent")
        coluna_ate.pack(side="left", fill="x", expand=True, padx=(5, 0))
        ctk.CTkLabel(
            coluna_ate, text="Até", font=fonte_rotulo, text_color=COR_SUAVE
        ).pack(anchor="w")
        self.var_ate = tk.StringVar()
        ctk.CTkEntry(coluna_ate, textvariable=self.var_ate, height=32, font=fonte_texto).pack(fill="x")

        ctk.CTkButton(
            consulta, text="Janela atual", height=32, corner_radius=8,
            command=self._periodo_padrao, fg_color="transparent", border_width=1,
            border_color=COR_BORDA, text_color=COR_TEXTO,
            hover_color=("#e3e7eb", "#2a2c2d"), font=self._fonte(12),
        ).pack(fill="x", pady=(8, 2))

        rotulo(consulta, "Turma")
        self.var_turma = tk.StringVar()
        ctk.CTkEntry(consulta, textvariable=self.var_turma, height=32, font=fonte_texto).pack(fill="x")

        rotulo(consulta, "Disciplina")
        self.var_disciplina = tk.StringVar()
        ctk.CTkEntry(consulta, textvariable=self.var_disciplina, height=32, font=fonte_texto).pack(fill="x")

        # planilha de conteúdos (fonte dos textos)
        rotulo(consulta, "Planilha de conteúdos")
        linha_planilha = ctk.CTkFrame(consulta, fg_color="transparent")
        linha_planilha.pack(fill="x")
        self.var_conteudos = tk.StringVar(value=CONTEUDOS_PADRAO)
        ctk.CTkEntry(
            linha_planilha, textvariable=self.var_conteudos, height=32, font=fonte_texto
        ).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(
            linha_planilha, text="Escolher…", width=92, height=32, corner_radius=8,
            command=self._escolher_conteudos, fg_color="transparent", border_width=1,
            border_color=COR_BORDA, text_color=COR_TEXTO,
            hover_color=("#e3e7eb", "#2a2c2d"), font=self._fonte(12),
        ).pack(side="left", padx=(6, 0))

        ctk.CTkButton(
            consulta, text="Usar espelho editado", height=30, corner_radius=8,
            command=self._usar_espelho, fg_color="transparent", border_width=1,
            border_color=COR_BORDA, text_color=COR_TEXTO,
            hover_color=("#e3e7eb", "#2a2c2d"), font=self._fonte(12),
        ).pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(
            consulta,
            text="Editou o espelho? Clique acima e busque de novo.",
            text_color=COR_SUAVE, font=self._fonte(11), anchor="w", justify="left",
        ).pack(fill="x", pady=(4, 0))

        self.botoes = [
            self.btn_buscar, self.btn_todas, self.btn_gravar, self.btn_relatorio,
            self.btn_espelho, self.btn_salvar_env,
        ]
        self.root.protocol("WM_DELETE_WINDOW", self._sair)

    # ------------------------------------------------------------------ tema

    def _mudar_tema(self, escolha: str) -> None:
        ctk.set_appearance_mode({"Sistema": "system", "Claro": "light", "Escuro": "dark"}[escolha])
        self.tema_atual = ctk.get_appearance_mode()
        self._aplicar_estilo_tabela()

    def _tema_mudou(self, modo: str) -> None:
        self.tema_atual = modo
        try:
            self._aplicar_estilo_tabela()
        except tk.TclError:
            pass

    def _aplicar_estilo_tabela(self) -> None:
        escuro = self.tema_atual == "Dark"
        fundo = "#1a1b1c" if escuro else "#ffffff"
        cabecalho = "#232526" if escuro else "#f2f4f6"
        texto = "#e9eaeb" if escuro else "#1a1d21"
        selecao = "#1f538d" if escuro else "#cfe3f7"
        texto_selecao = "#ffffff" if escuro else "#0b1b2b"
        linha_ok = ("#173a26", "#c9f0d7") if escuro else ("#e6f4ea", "#14532d")
        linha_aviso = ("#3a3217", "#ffe8a3") if escuro else ("#fff4d6", "#6b4f00")
        linha_erro = ("#3d1c1c", "#ffc9c9") if escuro else ("#fde2e1", "#7f1d1d")

        estilo = ttk.Style(self.root)
        estilo.theme_use("clam")
        estilo.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        estilo.configure(
            "Treeview",
            background=fundo, fieldbackground=fundo, foreground=texto,
            borderwidth=0, relief="flat", rowheight=32, font=FONTE,
        )
        estilo.configure(
            "Treeview.Heading",
            background=cabecalho, foreground=texto,
            borderwidth=0, relief="flat", font=FONTE_CABECALHO,
        )
        estilo.map("Treeview", background=[("selected", selecao)], foreground=[("selected", texto_selecao)])
        estilo.map("Treeview.Heading", background=[("active", cabecalho)])

        self.tree.tag_configure("ok", background=linha_ok[0], foreground=linha_ok[1])
        self.tree.tag_configure("aviso", background=linha_aviso[0], foreground=linha_aviso[1])
        self.tree.tag_configure("erro", background=linha_erro[0], foreground=linha_erro[1])

    # -------------------------------------------------------------- utilidades

    def _janela_mudou(self, evento=None) -> None:
        """Reavalia a rolagem do painel direito depois de redimensionar a janela."""
        if evento is not None and evento.widget is not self.root:
            return
        try:
            if self._lateral_agendado is not None:
                self.root.after_cancel(self._lateral_agendado)
            self._lateral_agendado = self.root.after(150, self._ajustar_lateral)
        except tk.TclError:
            pass

    def _ajustar_lateral(self) -> None:
        """Mostra a rolagem do painel direito só quando o conteúdo não cabe."""
        self._lateral_agendado = None
        canvas = getattr(self.lateral, "_parent_canvas", None)
        barra = getattr(self.lateral, "_scrollbar", None)
        if canvas is None or barra is None:
            return
        try:
            area = canvas.bbox("all")
            if not area or canvas.winfo_height() < 10:
                return
            cabe = area[3] <= canvas.winfo_height() + 2
        except tk.TclError:
            return
        if cabe and self._barra_lateral:
            barra.grid_remove()
            self._barra_lateral = False
        elif not cabe and not self._barra_lateral:
            barra.grid()
            self._barra_lateral = True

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

    def _usar_espelho(self) -> None:
        caminho = SAIDA / "conteudos_espelho.xlsx"
        if not caminho.exists():
            messagebox.showinfo(
                "Usar espelho",
                "Ainda não existe espelho. Use “Buscar Pendências” primeiro.",
                parent=self.root,
            )
            return
        self.var_conteudos.set(str(caminho))
        self.var_status.set(
            "Planilha de conteúdos: espelho editado. "
            "Clique em “Buscar Pendências” para aplicar os textos."
        )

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

    # ---------------------------------------------------------------- tabela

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
            if (SAIDA / "conteudos_espelho.xlsx").exists():
                self.var_status.set(
                    "Nenhuma aula pendente no período. O espelho anterior foi mantido."
                )
            else:
                self.var_status.set("Nenhuma aula pendente no período.")
            return

        prontas = sum(1 for a in self.acoes if a["status"] == "PRONTO")
        gravadas = sum(1 for a in self.acoes if a["status"] in {"OK", "JA OK"})
        sem_texto = sum(1 for a in self.acoes if a["status"] == "SEM CONTEUDO")
        self.var_status.set(
            f"{total} aula(s): {prontas} pronta(s), {gravadas} já gravada(s), {sem_texto} sem conteúdo."
        )

    # --------------------------------------------------------------- estado

    def _ocupado(self, ocupado: bool, mensagem: str | None = None) -> None:
        self.ocupado = ocupado
        estado = "disabled" if ocupado else "normal"
        for botao in self.botoes:
            botao.configure(state=estado)

        if ocupado:
            self.progresso.grid(row=0, column=1, sticky="e")
            self.progresso.start()
            self.var_status.set(mensagem or "Trabalhando…")
            self.root.configure(cursor="watch")
        else:
            self.progresso.stop()
            self.progresso.grid_forget()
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
        self.selecao_pendente = None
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
            self.selecao_pendente = None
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
        try:
            salvar_espelho(acoes, SAIDA / "conteudos_espelho.xlsx")
        except RuntimeError as erro:
            self.log.warning("%s", erro)

        caminho = parametros["conteudos"]
        try:
            mtime = caminho.stat().st_mtime_ns
        except OSError:
            mtime = None
        self.assinatura_busca = (str(caminho), mtime)
        return acoes

    def _mostrar_busca(self, acoes: list[dict]) -> None:
        self._preencher(acoes)
        nome = (self.cliente.professor.get("nome") if self.cliente else "") or ""
        if nome:
            self.root.title(f"bot_bolt — {nome}")
        self.var_status.set(
            f"{self.var_status.get()} Período {self.var_de.get()} a {self.var_ate.get()}."
        )

        if self.selecao_pendente is not None:
            chaves = set(self.selecao_pendente)
            self.selecao_pendente = None
            alvos = []
            for acao in self.acoes:
                pend = acao["pend"]
                chave = (pend.get("CODTURMA"), pend.get("DATA"), pend.get("AULA"))
                iid = self.iid_por_acao.get(id(acao))
                if chave in chaves and iid:
                    alvos.append(iid)
            if alvos:
                self.tree.selection_set(alvos)
                self.root.after(150, self._gravar)
            else:
                self.var_status.set("As aulas selecionadas não estão mais pendentes.")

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

        if self.assinatura_busca:
            caminho, mtime = self.assinatura_busca
            try:
                atual = Path(caminho).stat().st_mtime_ns
            except OSError:
                atual = None
            if atual != mtime:
                self.selecao_pendente = [
                    (a["pend"].get("CODTURMA"), a["pend"].get("DATA"), a["pend"].get("AULA"))
                    for a in self._selecionadas()
                ]
                self.var_status.set("Planilha de conteúdos alterada — atualizando a busca…")
                self._buscar()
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
            dica = ""
            if any(a["status"] == "SEM CONTEUDO" for a in selecionadas):
                dica = (
                    "\n\nSe você preencheu o espelho no Excel, clique em "
                    "“Usar espelho editado” e faça a busca de novo."
                )
            messagebox.showwarning(
                "Gravar",
                "Nenhuma das aulas selecionadas está pronta para gravar "
                "(sem conteúdo, bloqueada ou já gravada)." + dica,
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
            try:
                salvar_espelho(todas, SAIDA / "conteudos_espelho.xlsx")
            except RuntimeError as erro:
                self.log.warning("%s", erro)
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

        janela = ctk.CTkToplevel(self.root)
        janela.title("Detalhes da aula")
        janela.geometry("620x500")
        janela.transient(self.root)
        janela.grab_set()
        ctk.CTkLabel(
            janela, text=f"Aula {pend.get('AULA')} · {pend.get('CODTURMA')}",
            font=self._fonte(15, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        caixa = ctk.CTkTextbox(janela, wrap="word", font=self._fonte(12))
        caixa.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        caixa.insert("1.0", texto)
        caixa.configure(state="disabled")
        ctk.CTkButton(janela, text="Fechar", command=janela.destroy, width=110).pack(pady=(0, 16))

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

    def _abrir_espelho(self) -> None:
        caminho = SAIDA / "conteudos_espelho.xlsx"
        if not caminho.exists():
            messagebox.showinfo(
                "Espelho de conteúdos",
                "Nenhum espelho ainda. Use “Buscar Pendências”.",
                parent=self.root,
            )
            return
        try:
            os.startfile(caminho)  # type: ignore[attr-defined]
        except OSError as erro:
            messagebox.showerror(
                "Espelho de conteúdos",
                f"Não foi possível abrir:\n{erro}",
                parent=self.root,
            )

    def _sair(self) -> None:
        if self.ocupado and not messagebox.askyesno(
            "Sair",
            "Há uma operação em andamento. Sair mesmo assim?",
            parent=self.root,
        ):
            return
        AppearanceModeTracker.remove(self._tema_mudou)
        self.root.destroy()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Interface gráfica do bot_bolt")
    parser.add_argument("--self-test", action="store_true", help="monta a janela, testa a busca e fecha")
    parser.add_argument("--de", help="data inicial já preenchida")
    parser.add_argument("--ate", help="data final já preenchida")
    parser.add_argument("--conteudos", help="planilha de conteúdos já selecionada")
    parser.add_argument("--buscar", action="store_true", help="faz a busca automaticamente ao abrir")
    args = parser.parse_args(argv)

    load_dotenv(RAIZ / ".env")

    root = ctk.CTk()
    app = Aplicativo(root)

    if args.de:
        app.var_de.set(args.de)
    if args.ate:
        app.var_ate.set(args.ate)
    if args.conteudos:
        app.var_conteudos.set(args.conteudos)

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
