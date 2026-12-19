"""Painel visual do projeto: veja o que está acontecendo, sem terminal.

Dois cliques neste arquivo abrem uma janela simples mostrando, com
bolinha verde/vermelha, se o Ollama, a ponte e o bot do Telegram
estão rodando, qual modelo está configurado e as últimas linhas de
registro. Botões grandes ligam/desligam tudo (reutilizando
iniciar_tudo.pyw/parar_tudo.pyw, sem duplicar instâncias) e testam
uma conversa com o núcleo local, sem passar pelo Telegram.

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


# ---------- janela ----------

def main() -> None:
    import tkinter as tk
    from tkinter import scrolledtext

    config = ler_config()
    nome = config.get("nome_assistente", "Noelle")

    janela = tk.Tk()
    janela.title(f"Projeto {nome}")
    janela.configure(bg=BRANCO)
    janela.geometry("520x640")
    janela.minsize(460, 560)

    tk.Label(janela, text=f"Projeto {nome} 💗", bg=ROSA, fg=PRETO,
             font=("Segoe UI", 20, "bold"), pady=14).pack(fill="x")
    tk.Label(janela, text="Veja aqui se está tudo ligado. "
                          "Fechar esta janela não desliga nada.",
             bg=BRANCO, fg=CINZA, font=("Segoe UI", 10),
             pady=8).pack(fill="x")
    tk.Label(janela, text=f"Pasta do projeto: {RAIZ}",
             bg=BRANCO, fg=CINZA, font=("Segoe UI", 8),
             wraplength=480).pack(fill="x")

    linhas = {}
    quadro = tk.Frame(janela, bg=BRANCO)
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

    botoes = tk.Frame(janela, bg=BRANCO)
    botoes.pack(fill="x", padx=24, pady=12)

    def botao(texto, comando, cor):
        return tk.Button(botoes, text=texto, command=comando, bg=cor,
                         fg=BRANCO, font=("Segoe UI", 13, "bold"),
                         relief="flat", pady=12, cursor="hand2")

    registro = scrolledtext.ScrolledText(
        janela, height=10, font=("Consolas", 9), bg="#fdf2f6",
        fg=PRETO, relief="flat", wrap="word")
    registro.pack(fill="both", expand=True, padx=24, pady=(0, 16))
    registro.configure(state="disabled")

    def mostrar(texto):
        registro.configure(state="normal")
        registro.delete("1.0", "end")
        registro.insert("end", texto)
        registro.configure(state="disabled")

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
