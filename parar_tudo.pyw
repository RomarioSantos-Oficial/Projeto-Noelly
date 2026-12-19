"""Desliga tudo de uma vez, sem janela: ponte + bot do Telegram.

Dois cliques neste arquivo pedem para os dois encerrarem sozinhos
(cria ponte/parar.flag e telegram/parar.flag). Nada abre na tela.
"""
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def main() -> None:
    for pasta in ("ponte", "telegram"):
        destino = RAIZ / pasta
        destino.mkdir(exist_ok=True)
        (destino / "parar.flag").write_text(
            datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n",
            encoding="utf-8")
    horario = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    (RAIZ / "status_tudo.txt").write_text(
        f"{horario} - Parada pedida: ponte e bot do Telegram encerrando.\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
