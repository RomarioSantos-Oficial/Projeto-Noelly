"""Bot do Telegram para conversar com a IA local (Ollama), só biblioteca padrão.

SEGURANÇA DO TOKEN
- O token NUNCA fica no código nem no Git. Ele é lido, nesta ordem:
  1. variável de ambiente TELEGRAM_BOT_TOKEN
  2. arquivo local programa/telegram_token.txt (ignorado pelo Git)
- Token colado em chat (qualquer chat) deve ser considerado exposto:
  revogue no @BotFather (/revoke) e gere um novo, colando o novo só
  no arquivo local acima, no seu próprio computador.
- Só o chat_id autorizado em config.json (telegram_chat_id) conversa.
  Sem chat_id configurado, o bot só informa o chat_id de quem chamou.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))

try:
    import noelle as nucleo
except ImportError:  # versão pública
    import assistente as nucleo

API = "https://api.telegram.org/bot{token}/{metodo}"


def ler_token() -> str:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if token:
        return token
    arquivo = AQUI / "telegram_token.txt"
    if arquivo.exists():
        return arquivo.read_text(encoding="utf-8").strip()
    return ""


def chamar_api(token: str, metodo: str, dados: dict, timeout: int = 40) -> dict:
    corpo = json.dumps(dados).encode("utf-8")
    pedido = urllib.request.Request(
        API.format(token=token, metodo=metodo), data=corpo,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def enviar(token: str, chat_id, texto: str) -> None:
    for i in range(0, len(texto), 4000):
        chamar_api(token, "sendMessage",
                   {"chat_id": chat_id, "text": texto[i:i + 4000]})


def extrair_mensagem(update: dict):
    """Retorna (chat_id, texto) ou (None, None) se não for mensagem de texto."""
    mensagem = update.get("message") or {}
    chat = mensagem.get("chat") or {}
    texto = (mensagem.get("text") or "").strip()
    if chat.get("id") is None or not texto:
        return None, None
    return chat["id"], texto


def decidir_resposta(chat_id, texto: str, config: dict, historico: list,
                     responder_fn=None) -> str:
    """Filtro de segurança + resposta. Retorna '' para ignorar em silêncio."""
    autorizado = config.get("telegram_chat_id")
    if autorizado in (None, "", 0):
        return (f"Seu chat_id é {chat_id}. Coloque esse número em "
                "telegram_chat_id no programa/config.json e reinicie o bot "
                "para liberar a conversa.")
    if str(chat_id) != str(autorizado):
        return ""
    if nucleo.normalizar(texto) in {"limpar historico", "esquecer conversa"}:
        nucleo.limpar_historico()
        historico.clear()
        return "Histórico apagado."
    responder_fn = responder_fn or nucleo.responder
    return responder_fn(texto, historico, config)


def parar_pedido() -> bool:
    return (RAIZ / "telegram" / "parar.flag").exists()


def main() -> int:
    token = ler_token()
    if not token:
        print("Token não encontrado. Cole o token do @BotFather em "
              "programa/telegram_token.txt (arquivo local, fora do Git) "
              "ou defina a variável TELEGRAM_BOT_TOKEN.")
        return 1
    config = nucleo.carregar_config()
    historico = nucleo.carregar_historico(config)
    pasta = RAIZ / "telegram"
    pasta.mkdir(exist_ok=True)
    (pasta / "parar.flag").unlink(missing_ok=True)
    (pasta / "status.txt").write_text("rodando\n", encoding="utf-8")
    offset = None
    try:
        while not parar_pedido():
            try:
                dados = {"timeout": 25}
                if offset is not None:
                    dados["offset"] = offset
                resultado = chamar_api(token, "getUpdates", dados, timeout=35)
            except Exception as erro:  # rede/token: espera e tenta de novo
                (pasta / "status.txt").write_text(
                    f"erro: {type(erro).__name__}\n", encoding="utf-8")
                time.sleep(5)
                continue
            for update in resultado.get("result", []):
                offset = update["update_id"] + 1
                chat_id, texto = extrair_mensagem(update)
                if chat_id is None:
                    continue
                try:
                    resposta = decidir_resposta(chat_id, texto, config, historico)
                except Exception:
                    resposta = ("Deu um erro aqui no meu computador "
                                "(Ollama fechado?). Tenta de novo já já.")
                if resposta:
                    enviar(token, chat_id, resposta)
                    historico = (historico + [
                        {"role": "user", "content": texto},
                        {"role": "assistant", "content": resposta},
                    ])[-config.get("historico_max_mensagens", 12):]
    finally:
        (pasta / "status.txt").write_text("parado\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
