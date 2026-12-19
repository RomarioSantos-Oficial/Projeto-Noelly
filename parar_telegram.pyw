"""Pede para o bot do Telegram parar, sem janela.

Todas as cópias veem o parar.flag em poucos segundos (polling curto)
e encerram. Espere ~10s antes de ligar de novo.
"""
from datetime import datetime
from pathlib import Path

pasta = Path(__file__).resolve().parent / "telegram"
pasta.mkdir(exist_ok=True)
(pasta / "parar.flag").write_text(
    datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n", encoding="utf-8")
