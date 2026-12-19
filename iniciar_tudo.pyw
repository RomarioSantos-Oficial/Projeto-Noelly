"""Liga tudo de uma vez, sem janela: ponte + bot do Telegram.

Dois cliques neste arquivo ligam os dois em segundo plano (pythonw,
sem janela e sem roubar foco). Se algum já estiver rodando, ele não
é duplicado. Não inicia com o Windows: só roda quando você ligar.
Para desligar os dois: dois cliques em parar_tudo.pyw.

Se o Ollama não estiver respondendo, o aviso fica registrado em
status_tudo.txt (nada abre na tela) e os dois sobem mesmo assim —
eles passam a responder quando o Ollama abrir.
"""
import json
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
STATUS = RAIZ / "status_tudo.txt"
SEM_JANELA = 0x08000000 | 0x00000008  # CREATE_NO_WINDOW | DETACHED_PROCESS


def agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def gravar_status(linhas: list) -> None:
    STATUS.write_text(
        "".join(f"{agora()} - {linha}\n" for linha in linhas),
        encoding="utf-8")


def ponte_rodando(raiz: Path = None) -> bool:
    """Ponte grava status com horário a cada ~30s; fresco = rodando."""
    raiz = raiz or RAIZ
    status = raiz / "ponte" / "status.txt"
    try:
        texto = status.read_text(encoding="utf-8-sig").strip()
        horario = datetime.strptime(texto[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return False
    idade = (datetime.now() - horario).total_seconds()
    return 0 <= idade < 45 and "desligada" not in texto


def telegram_rodando(raiz: Path = None) -> bool:
    """Heartbeat do bot a cada ciclo; fresco (<90s) = rodando.

    Status velho ou sem horário (formato antigo) = processo morto,
    então o bot é relançado em vez de ficar mudo para sempre.
    """
    raiz = raiz or RAIZ
    try:
        lock = json.loads(
            (raiz / "telegram" / "bot.lock.json").read_text(encoding="utf-8-sig"))
        if 0 <= time.time() - float(lock["heartbeat"]) < 90:
            return True
    except Exception:
        pass
    status = raiz / "telegram" / "status.txt"
    try:
        texto = status.read_text(encoding="utf-8-sig").strip()
        horario = datetime.strptime(texto[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return False
    idade = (datetime.now() - horario).total_seconds()
    return 0 <= idade < 90 and "rodando" in texto


def ollama_respondendo(raiz: Path = None) -> bool:
    raiz = raiz or RAIZ
    url = "http://127.0.0.1:11434"
    try:
        config = json.loads(
            (raiz / "programa" / "config.json").read_text(encoding="utf-8-sig"))
        url = config.get("ollama_url", url)
    except Exception:
        pass
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags",
                                    timeout=3) as resposta:
            return resposta.status == 200
    except Exception:
        return False


def ligar(script: str, raiz: Path = None) -> None:
    raiz = raiz or RAIZ
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw) if pythonw.exists() else sys.executable
    subprocess.Popen([exe, str(raiz / script)], cwd=str(raiz),
                     creationflags=SEM_JANELA)


def main() -> None:
    linhas = []
    if ollama_respondendo():
        linhas.append("Ollama respondendo.")
    else:
        linhas.append("AVISO: Ollama não respondeu. Abra o Ollama para a "
                      "IA local responder; ponte e Telegram sobem mesmo "
                      "assim e funcionam quando ele abrir.")
    if ponte_rodando():
        linhas.append("Ponte já estava rodando (não duplicada).")
    else:
        ligar("iniciar_ponte.pyw")
        linhas.append("Ponte ligada em segundo plano.")
    if telegram_rodando():
        linhas.append("Bot do Telegram já estava rodando (não duplicado).")
    else:
        (RAIZ / "telegram").mkdir(exist_ok=True)
        (RAIZ / "telegram" / "parar.flag").unlink(missing_ok=True)
        ligar("iniciar_telegram.pyw")
        linhas.append("Bot do Telegram ligado em segundo plano.")
    gravar_status(linhas)


if __name__ == "__main__":
    main()
