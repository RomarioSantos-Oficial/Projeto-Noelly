# Desliga a ponte por arquivos, sem janela (pythonw).
# Dois cliques neste arquivo: cria ponte/parar.flag e o iniciar_ponte.pyw
# encerra sozinho no próximo ciclo (até 2 segundos), gravando no status.
from pathlib import Path

PONTE = Path(__file__).resolve().parent / "ponte"
PONTE.mkdir(exist_ok=True)
(PONTE / "parar.flag").write_text("parar\n", encoding="utf-8")
