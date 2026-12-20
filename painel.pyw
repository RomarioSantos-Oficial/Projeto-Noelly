"""Painel visual do projeto: veja o que está acontecendo, sem terminal.

Dois cliques neste arquivo abrem uma janela simples mostrando, com
bolinha verde/vermelha, se o Ollama, a ponte e o bot do Telegram
estão rodando, qual modelo está configurado e as últimas linhas de
registro. Botões grandes ligam/desligam tudo (reutilizando
iniciar_tudo.pyw/parar_tudo.pyw, sem duplicar instâncias) e testam
uma conversa com o núcleo local, sem passar pelo Telegram.

Aba "Aprendizados": lista o que ela detectou na conversa (correções,
ensinamentos, preferências repetidas) pendente de revisão, com
Aprovar/Descartar por item e "Revisar memória" (consolidação).
Nada vira memória sem aprovação aqui.

Fechar o painel NÃO desliga o bot nem a ponte. O painel não inicia
com o Windows: só abre quando você der dois cliques nele.
Só biblioteca padrão (tkinter).
"""
import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SEM_JANELA = 0x08000000 | 0x00000008  # CREATE_NO_WINDOW | DETACHED_PROCESS

ROSA = "#f7c8d8"
ROSA_FORTE = "#e75480"
PRETO = "#1a1a1a"
BRANCO = "#ffffff"
CINZA = "#555555"
VERDE = "#2e9e4f"
VERMELHO = "#d33a2c"


# ---------- leitura de estado (testável sem janela) ----------

def ler_config(raiz: Path = None) -> dict:
    raiz = raiz or RAIZ
    try:
        return json.loads(
            (raiz / "programa" / "config.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def _idade_segundos(texto: str):
    try:
        horario = datetime.strptime(texto[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None
    return (datetime.now() - horario).total_seconds()


def estado_ponte(raiz: Path = None) -> bool:
    raiz = raiz or RAIZ
    try:
        texto = (raiz / "ponte" / "status.txt").read_text(
            encoding="utf-8").strip()
    except Exception:
        return False
    idade = _idade_segundos(texto)
    return idade is not None and 0 <= idade < 45 and "desligada" not in texto


def estado_telegram(raiz: Path = None) -> dict:
    """{'rodando': bool, 'username': '@bot' ou ''} — nunca lê o token."""
    raiz = raiz or RAIZ
    username = ""
    rodando = False
    try:
        texto = (raiz / "telegram" / "status.txt").read_text(
            encoding="utf-8").strip()
    except Exception:
        texto = ""
    achado = re.search(r"@[\w]+", texto)
    if achado:
        username = achado.group(0)
    idade = _idade_segundos(texto)
    if idade is not None and 0 <= idade < 90 and "rodando" in texto:
        rodando = True
    if not rodando:
        try:
            lock = json.loads((raiz / "telegram" / "bot.lock.json")
                              .read_text(encoding="utf-8"))
            rodando = 0 <= time.time() - float(lock["heartbeat"]) < 90
        except Exception:
            pass
    return {"rodando": rodando, "username": username}


def estado_token(raiz: Path = None) -> bool:
    """True se programa/telegram_token.txt existe e não está vazio.

    Só confere existência/tamanho — nunca lê o conteúdo do token.
    Ajuda a perceber quando o painel foi aberto da pasta errada
    (ex.: a cópia pública, que não tem token).
    """
    raiz = raiz or RAIZ
    arquivo = raiz / "programa" / "telegram_token.txt"
    try:
        return arquivo.is_file() and arquivo.stat().st_size > 0
    except Exception:
        return False


def estado_ollama(raiz: Path = None, url: str = None) -> bool:
    if url is None:
        url = ler_config(raiz).get("ollama_url", "http://127.0.0.1:11434")
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags",
                                    timeout=2) as resposta:
            return resposta.status == 200
    except Exception:
        return False


def ultimas_linhas(caminho: Path, quantidade: int = 8) -> list:
    try:
        linhas = caminho.read_text(encoding="utf-8",
                                   errors="replace").splitlines()
    except Exception:
        return []
    return [linha for linha in linhas if linha.strip()][-quantidade:]


def montar_registro(raiz: Path = None) -> str:
    raiz = raiz or RAIZ
    partes = []
    status = ultimas_linhas(raiz / "status_tudo.txt")
    if status:
        partes.append("— Última ligação —\n" + "\n".join(status))
    erros = ultimas_linhas(raiz / "telegram" / "erro.txt", 5)
    if erros:
        partes.append("— Avisos do Telegram —\n" + "\n".join(erros))
    return "\n\n".join(partes) if partes else "Nenhum registro ainda."


def rodar_script(nome: str, raiz: Path = None) -> None:
    raiz = raiz or RAIZ
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw) if pythonw.exists() else sys.executable
    subprocess.Popen([exe, str(raiz / nome)], cwd=str(raiz),
                     creationflags=SEM_JANELA)


def testar_conversa(raiz: Path = None) -> str:
    """Pergunta de teste ao núcleo local, sem Telegram."""
    raiz = raiz or RAIZ
    programa = raiz / "programa"
    sys.path.insert(0, str(programa))
    try:
        if (programa / "noelle.py").exists():
            import noelle as nucleo
        else:
            import assistente as nucleo
        config = nucleo.carregar_config()
        return nucleo.responder("Oi, quem é você?", [], config)
    finally:
        sys.path.remove(str(programa))



# ---------- aprendizados (aba de revisão) ----------

def _modulo_aprendizado(raiz: Path = None):
    """Carrega programa/aprendizado.py da pasta do projeto."""
    import importlib.util
    raiz = raiz or RAIZ
    caminho = raiz / "programa" / "aprendizado.py"
    if not caminho.exists():
        caminho = RAIZ / "programa" / "aprendizado.py"
    spec = importlib.util.spec_from_file_location("aprendizado", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def listar_aprendizados(raiz: Path = None) -> list:
    raiz = raiz or RAIZ
    try:
        return _modulo_aprendizado(raiz).listar_pendentes(raiz)
    except Exception:
        return []


def aprovar_aprendizado(ident: str, raiz: Path = None):
    raiz = raiz or RAIZ
    return _modulo_aprendizado(raiz).aprovar(raiz, ident)


def descartar_aprendizado(ident: str, raiz: Path = None):
    raiz = raiz or RAIZ
    return _modulo_aprendizado(raiz).descartar(raiz, ident)


def revisar_memoria(raiz: Path = None) -> dict:
    raiz = raiz or RAIZ
    return _modulo_aprendizado(raiz).consolidar(raiz)


# ---------- janela ----------

def main() -> None:
    import tkinter as tk
    from tkinter import scrolledtext, ttk

    config = ler_config()
    nome = config.get("nome_assistente", "Noelle")

    janela = tk.Tk()
    janela.title(f"Projeto {nome}")
    janela.configure(bg=BRANCO)
    janela.geometry("560x720")
    janela.minsize(500, 620)

    tk.Label(janela, text=f"Projeto {nome} 💗", bg=ROSA, fg=PRETO,
             font=("Segoe UI", 20, "bold"), pady=14).pack(fill="x")
    abas = ttk.Notebook(janela)
    aba_status = tk.Frame(abas, bg=BRANCO)
    aba_aprend = tk.Frame(abas, bg=BRANCO)
    abas.add(aba_status, text="Status")
    abas.add(aba_aprend, text="Aprendizados")
    abas.pack(fill="both", expand=True)
    tk.Label(aba_status, text="Veja aqui se está tudo ligado. "
                          "Fechar esta janela não desliga nada.",
             bg=BRANCO, fg=CINZA, font=("Segoe UI", 10),
             pady=8).pack(fill="x")
    tk.Label(aba_status, text=f"Pasta do projeto: {RAIZ}",
             bg=BRANCO, fg=CINZA, font=("Segoe UI", 8),
             wraplength=480).pack(fill="x")

    linhas = {}
    quadro = tk.Frame(aba_status, bg=BRANCO)
    quadro.pack(fill="x", padx=24, pady=6)
    for chave, rotulo in [("ollama", "Ollama (o cérebro)"),
                          ("ponte", "Ponte (conversa comigo)"),
                          ("telegram", "Bot do Telegram"),
                          ("modelo", "Modelo configurado")]:
        linha = tk.Frame(quadro, bg=BRANCO)
        linha.pack(fill="x", pady=5)
        bolinha = tk.Label(linha, text="●", bg=BRANCO, fg=CINZA,
                           font=("Segoe UI", 16))
        bolinha.pack(side="left")
        tk.Label(linha, text=rotulo, bg=BRANCO, fg=PRETO,
                 font=("Segoe UI", 12, "bold"), width=24,
                 anchor="w").pack(side="left")
        estado = tk.Label(linha, text="conferindo…", bg=BRANCO,
                          fg=CINZA, font=("Segoe UI", 12))
        estado.pack(side="left")
        linhas[chave] = (bolinha, estado)

    botoes = tk.Frame(aba_status, bg=BRANCO)
    botoes.pack(fill="x", padx=24, pady=12)

    def botao(texto, comando, cor):
        return tk.Button(botoes, text=texto, command=comando, bg=cor,
                         fg=BRANCO, font=("Segoe UI", 13, "bold"),
                         relief="flat", pady=12, cursor="hand2")

    registro = scrolledtext.ScrolledText(
        aba_status, height=10, font=("Consolas", 9), bg="#fdf2f6",
        fg=PRETO, relief="flat", wrap="word")
    registro.pack(fill="both", expand=True, padx=24, pady=(0, 16))
    registro.configure(state="disabled")

    def mostrar(texto):
        registro.configure(state="normal")
        registro.delete("1.0", "end")
        registro.insert("end", texto)
        registro.configure(state="disabled")


    # ----- aba Aprendizados -----
    tk.Label(aba_aprend, text="O que ela aprendeu na conversa, "
                              "esperando sua aprovação.",
             bg=BRANCO, fg=CINZA, font=("Segoe UI", 10),
             pady=8).pack(fill="x")
    contagem = tk.Label(aba_aprend, text="Pendentes: …", bg=BRANCO,
                        fg=PRETO, font=("Segoe UI", 12, "bold"))
    contagem.pack(fill="x", padx=24, anchor="w")
    lista = tk.Listbox(aba_aprend, font=("Segoe UI", 11), height=12,
                       relief="flat", bg="#fdf2f6", fg=PRETO,
                       selectbackground=ROSA, selectforeground=PRETO)
    lista.pack(fill="both", expand=True, padx=24, pady=8)
    detalhe = tk.Label(aba_aprend, text="Selecione um item para ver "
                                        "os detalhes.", bg=BRANCO,
                       fg=CINZA, font=("Segoe UI", 10),
                       wraplength=500, justify="left")
    detalhe.pack(fill="x", padx=24)
    aviso = tk.Label(aba_aprend, text="", bg=BRANCO, fg=ROSA_FORTE,
                     font=("Segoe UI", 11, "bold"), wraplength=500)
    aviso.pack(fill="x", padx=24, pady=4)
    estado_aprend = {"itens": [], "ids": None}

    def selecionado():
        escolha = lista.curselection()
        if not escolha or escolha[0] >= len(estado_aprend["itens"]):
            return None
        return estado_aprend["itens"][escolha[0]]

    def ao_selecionar(_evento=None):
        item = selecionado()
        if item:
            detalhe.configure(
                text=f"[{item['data']}] categoria: {item['categoria']} · "
                     f"tipo: {item['tipo']} · via {item['origem']} · "
                     f"ocorrências: {item.get('ocorrencias', 1)}\n"
                     f"{item['texto']}", fg=PRETO)

    lista.bind("<<ListboxSelect>>", ao_selecionar)

    def mostrar_aprendizados(itens):
        ids = tuple(i["id"] for i in itens)
        contagem.configure(text=f"Pendentes: {len(itens)}")
        abas.tab(aba_aprend,
                 text=f"Aprendizados ({len(itens)})" if itens
                 else "Aprendizados")
        if ids == estado_aprend["ids"]:
            return  # não mexe na seleção a cada atualização
        estado_aprend.update(itens=itens, ids=ids)
        lista.delete(0, "end")
        for item in itens:
            lista.insert("end", f"[{item['categoria']}] {item['texto']}")
        if not itens:
            detalhe.configure(text="Nenhum aprendizado pendente. "
                                   "Quando ela detectar algo na "
                                   "conversa, aparece aqui.")

    def decidir(aprovar):
        item = selecionado()
        if not item:
            aviso.configure(text="Selecione um item primeiro.")
            return
        try:
            if aprovar:
                aprovar_aprendizado(item["id"])
                aviso.configure(text="Aprovado e gravado na memória. 💗")
            else:
                descartar_aprendizado(item["id"])
                aviso.configure(text="Descartado (registrado).")
        except Exception as erro:
            aviso.configure(text=f"Não consegui: {erro}")
        estado_aprend["ids"] = None
        mostrar_aprendizados(listar_aprendizados())

    def revisar():
        try:
            resultado = revisar_memoria()
            aviso.configure(
                text=f"Memória revisada: {resultado['mantidos']} "
                     f"aprendizados mantidos, {resultado['juntados']} "
                     "duplicados juntados (backup e log gravados).")
        except Exception as erro:
            aviso.configure(text=f"Não consegui revisar: {erro}")

    botoes_aprend = tk.Frame(aba_aprend, bg=BRANCO)
    botoes_aprend.pack(fill="x", padx=24, pady=12)
    for texto, comando, cor in [
            ("✔  Aprovar selecionado", lambda: decidir(True), VERDE),
            ("✖  Descartar selecionado", lambda: decidir(False), VERMELHO),
            ("🧹  Revisar memória (juntar duplicados)", revisar, CINZA)]:
        tk.Button(botoes_aprend, text=texto, command=comando, bg=cor,
                  fg=BRANCO, font=("Segoe UI", 12, "bold"),
                  relief="flat", pady=10, cursor="hand2").pack(
                      fill="x", pady=4)
    mostrar_aprendizados(listar_aprendizados())

    def atualizar():
        def trabalho():
            telegram = estado_telegram()
            dados = {
                "ollama": estado_ollama(),
                "ponte": estado_ponte(),
                "telegram": telegram,
                "token": estado_token(),
                "modelo": ler_config().get("modelo", "?"),
                "registro": montar_registro(),
                "aprendizados": listar_aprendizados(),
            }
            janela.after(0, aplicar, dados)
        threading.Thread(target=trabalho, daemon=True).start()
        janela.after(3000, atualizar)

    def aplicar(dados):
        def pintar(chave, ligado, texto):
            bolinha, estado = linhas[chave]
            bolinha.configure(fg=VERDE if ligado else VERMELHO)
            estado.configure(text=texto, fg=PRETO)
        pintar("ollama", dados["ollama"],
               "respondendo" if dados["ollama"] else "não respondeu")
        pintar("ponte", dados["ponte"],
               "ligada" if dados["ponte"] else "desligada")
        tele = dados["telegram"]
        texto = "ligado" if tele["rodando"] else "desligado"
        if tele["username"]:
            texto += f"  ({tele['username']})"
        if not dados.get("token", True):
            texto += "  — sem token nesta pasta!"
        pintar("telegram", tele["rodando"], texto)
        bolinha, estado = linhas["modelo"]
        bolinha.configure(fg=ROSA_FORTE)
        estado.configure(text=dados["modelo"], fg=PRETO)
        mostrar(dados["registro"])
        mostrar_aprendizados(dados.get("aprendizados", []))

    def ligar():
        rodar_script("iniciar_tudo.pyw")
        mostrar("Ligando tudo… aguarde alguns segundos.")

    def desligar():
        rodar_script("parar_tudo.pyw")
        mostrar("Desligando tudo… aguarde alguns segundos.")

    def testar():
        mostrar("Perguntando para ela aqui no PC…")

        def trabalho():
            try:
                resposta = testar_conversa()
                texto = f"Ela respondeu:\n\n{resposta}"
            except Exception as erro:
                texto = ("Não consegui testar. O Ollama está aberto?\n"
                         f"Detalhe: {erro}")
            janela.after(0, mostrar, texto)
        threading.Thread(target=trabalho, daemon=True).start()

    botao("▶  Ligar tudo", ligar, ROSA_FORTE).pack(fill="x", pady=4)
    botao("■  Desligar tudo", desligar, PRETO).pack(fill="x", pady=4)
    botao("💬  Testar conversa", testar, CINZA).pack(fill="x", pady=4)

    atualizar()
    janela.mainloop()


if __name__ == "__main__":
    main()
