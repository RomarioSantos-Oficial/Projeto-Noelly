# Ponte por arquivos com a IA local, sem janela (pythonw).
# Dois cliques neste arquivo ligam a ponte em segundo plano:
#   - a pergunta é escrita em ponte/pergunta.txt
#   - este script chama o Ollama local com memória + personalidade
#   - a resposta real do modelo cai em ponte/resposta.txt, com horário
# Para desligar: dois cliques em parar_ponte.pyw (ou parar_tudo.pyw).
import hashlib
import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PONTE = RAIZ / "ponte"
PERGUNTA = PONTE / "pergunta.txt"
RESPOSTA = PONTE / "resposta.txt"
STATUS = PONTE / "status.txt"
ESTADO = PONTE / "estado.json"
PARAR = PONTE / "parar.flag"

sys.path.insert(0, str(RAIZ / "programa"))
try:
    import noelle as nucleo
except ImportError:  # versão pública
    import assistente as nucleo


def agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def gravar_status(texto: str) -> None:
    STATUS.write_text(f"{agora()} - {texto}\n", encoding="utf-8")


def gravar_resposta(texto: str) -> None:
    temporario = PONTE / "resposta.tmp"
    temporario.write_text(texto, encoding="utf-8")
    temporario.replace(RESPOSTA)


def main() -> None:
    PONTE.mkdir(exist_ok=True)
    if PARAR.exists():
        PARAR.unlink()
    config = nucleo.carregar_config()
    ultimo_hash = ""
    if ESTADO.exists():
        try:
            ultimo_hash = json.loads(
                ESTADO.read_text(encoding="utf-8")).get("ultimo_hash", "")
        except Exception:
            ultimo_hash = ""
    gravar_status(f"ponte ligada, modelo {config['modelo']}, "
                  "aguardando pergunta")
    ultimo_status = time.time()
    while True:
        if PARAR.exists():
            PARAR.unlink()
            gravar_status("ponte desligada pelo parar_ponte.pyw")
            return
        try:
            pergunta = (PERGUNTA.read_text(encoding="utf-8").strip()
                        if PERGUNTA.exists() else "")
        except Exception:
            pergunta = ""
        hash_atual = (hashlib.sha256(pergunta.encode("utf-8")).hexdigest()
                      if pergunta else "")
        if pergunta and hash_atual != ultimo_hash:
            gravar_status("pergunta recebida, chamando o modelo local...")
            inicio = time.time()
            try:
                config = nucleo.carregar_config()
                resposta = nucleo.responder(
                    pergunta, nucleo.carregar_historico(config), config,
                    origem="ponte", registrar_historico=False)
                texto = (
                    "=== Resposta da IA local ===\n"
                    f"Horario: {agora()}\n"
                    f"Modelo: {config['modelo']} em {config['ollama_url']}\n"
                    f"Tempo: {time.time() - inicio:.1f} segundos\n\n"
                    f"Pergunta: {pergunta}\n\n"
                    f"Resposta:\n{resposta}\n"
                )
                gravar_status("resposta gravada em ponte/resposta.txt")
            except BaseException:
                texto = (
                    "=== Erro ao chamar a IA local ===\n"
                    f"Horario: {agora()}\n"
                    f"Tempo ate o erro: {time.time() - inicio:.1f} segundos\n\n"
                    f"Pergunta: {pergunta}\n\n"
                    + traceback.format_exc()
                )
                gravar_status("erro ao chamar o modelo, detalhe em "
                              "ponte/resposta.txt")
            gravar_resposta(texto)
            ultimo_hash = hash_atual
            ESTADO.write_text(json.dumps({"ultimo_hash": ultimo_hash}),
                              encoding="utf-8")
            ultimo_status = time.time()
        elif time.time() - ultimo_status > 30:
            gravar_status(f"ponte ligada, modelo {config['modelo']}, "
                          "aguardando pergunta")
            ultimo_status = time.time()
        time.sleep(2)


if __name__ == "__main__":
    main()
