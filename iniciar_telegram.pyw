"""Liga o bot do Telegram sem janela (pythonw). Não inicia com o Windows.

Só considera "já rodando" se o heartbeat em telegram/status.txt tiver
menos de 90 segundos. Status velho/sem horário = processo morto:
relança o bot.
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def telegram_rodando(raiz: Path = None) -> bool:
    raiz = raiz or RAIZ
    status = raiz / "telegram" / "status.txt"
    try:
        texto = status.read_text(encoding="utf-8").strip()
        horario = datetime.strptime(texto[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return False
    idade = (datetime.now() - horario).total_seconds()
    return 0 <= idade < 90 and "rodando" in texto


if __name__ == "__main__":
    if telegram_rodando():
        raise SystemExit(0)
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pythonw) if pythonw.exists() else sys.executable
    subprocess.Popen(
        [exe, str(RAIZ / "programa" / "telegram_bot.py")],
        cwd=str(RAIZ), creationflags=0x08000000 | 0x00000008)  # sem janela, destacado
