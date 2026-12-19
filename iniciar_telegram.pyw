"""Liga o bot do Telegram sem janela (pythonw). Não inicia com o Windows."""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
status = RAIZ / "telegram" / "status.txt"
if status.exists() and status.read_text(encoding="utf-8").strip() == "rodando":
    raise SystemExit(0)
pythonw = Path(sys.executable).with_name("pythonw.exe")
exe = str(pythonw) if pythonw.exists() else sys.executable
subprocess.Popen(
    [exe, str(RAIZ / "programa" / "telegram_bot.py")],
    cwd=str(RAIZ), creationflags=0x08000000 | 0x00000008)  # sem janela, destacado
