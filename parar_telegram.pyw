"""Pede para o bot do Telegram parar, sem janela."""
from pathlib import Path

pasta = Path(__file__).resolve().parent / "telegram"
pasta.mkdir(exist_ok=True)
(pasta / "parar.flag").write_text("parar\n", encoding="utf-8")
