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
  A config é relida a cada mensagem: mudar o chat_id vale sem reiniciar.
- Instância única: telegram/bot.lock.json guarda PID + heartbeat.
  Segunda cópia encerra sozinha; parar.flag encerra todas.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))

try:
    import noelle as nucleo
except ImportError:  # versão pública
    import assistente as nucleo

API = "https://api.telegram.org/bot{token}/{metodo}"
PASTA = RAIZ / "telegram"
LOCK = PASTA / "bot.lock.json"
LOCK_MAX_IDADE = 90  # segundos sem heartbeat = processo morto


def agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def gravar_status(texto: str) -> None:
    """Status sempre com horário: heartbeat para detectar processo morto."""
    PASTA.mkdir(exist_ok=True)
    (PASTA / "status.txt").write_text(f"{agora()} - {texto}\n", encoding="utf-8")


def gravar_erro(texto: str) -> None:
    """Log de erro sem token: só horário + descrição segura do erro."""
    PASTA.mkdir(exist_ok=True)
    with (PASTA / "erro.txt").open("a", encoding="utf-8") as f:
        f.write(f"{agora()} - {texto}\n")


def descrever_erro(erro: Exception) -> str:
    """Descrição segura: código/descrição da API, nunca a URL (tem o token)."""
    if isinstance(erro, urllib.error.HTTPError):
        detalhe = ""
        try:
            corpo = json.loads(erro.read().decode("utf-8"))
            detalhe = f" {corpo.get('error_code', '')} {corpo.get('description', '')}".strip()
        except Exception:
            pass
        if erro.code in (401, 404):
            return (f"token inválido ou revogado (HTTP {erro.code} {detalhe}). "
                    "Gere um token novo no @BotFather e cole em "
                    "programa/telegram_token.txt.")
        if erro.code == 409:
            return (f"conflito: outra instância do bot já está lendo as "
                    f"mensagens (HTTP 409 {detalhe}).")
        return f"erro HTTP {erro.code} {detalhe}".strip()
    return f"{type(erro).__name__}: {erro}"


def _ler_lock(pasta: Path = None):
    pasta = pasta or PASTA
    try:
        return json.loads((pasta / "bot.lock.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def lock_fresco(pasta: Path = None, agora_ts: float = None) -> bool:
    """True se outra cópia viva segura o lock (heartbeat < 90s)."""
    dados = _ler_lock(pasta)
    if not dados:
        return False
    try:
        idade = (agora_ts or time.time()) - float(dados["heartbeat"])
    except Exception:
        return False
    return 0 <= idade < LOCK_MAX_IDADE


def adquirir_lock(pasta: Path = None) -> bool:
    """Trava de instância única. False = já há cópia viva; encerre."""
    pasta = pasta or PASTA
    pasta.mkdir(exist_ok=True)
    dados = _ler_lock(pasta)
    if dados and dados.get("pid") != os.getpid() and lock_fresco(pasta):
        return False
    _gravar_lock(pasta)
    return True


def _gravar_lock(pasta: Path = None) -> None:
    pasta = pasta or PASTA
    pasta.mkdir(exist_ok=True)
    (pasta / "bot.lock.json").write_text(json.dumps(
        {"pid": os.getpid(), "heartbeat": time.time(),
         "horario": agora()}), encoding="utf-8")


def ainda_dono_do_lock(pasta: Path = None) -> bool:
    dados = _ler_lock(pasta)
    return bool(dados) and dados.get("pid") == os.getpid()


def liberar_lock(pasta: Path = None) -> None:
    if ainda_dono_do_lock(pasta):
        ((pasta or PASTA) / "bot.lock.json").unlink(missing_ok=True)


def _limpar_token(texto: str) -> str:
    """Aceita espaços, quebra de linha e BOM do Bloco de Notas."""
    return texto.strip().strip("\ufeff").strip().strip(chr(34)).strip(chr(39))


def ler_token(arquivo: Path = None) -> str:
    """Token da variável de ambiente ou de programa/telegram_token.txt.

    O caminho é resolvido a partir da pasta deste script (nunca da
    pasta de trabalho atual), então funciona ligando pelo painel,
    por dois cliques ou de qualquer terminal.
    """
    token = _limpar_token(os.environ.get("TELEGRAM_BOT_TOKEN", ""))
    if token:
        return token
    arquivo = arquivo or (AQUI / "telegram_token.txt")
    if arquivo.exists():
        return _limpar_token(arquivo.read_text(encoding="utf-8-sig"))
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
                "telegram_chat_id no programa/config.json para liberar a "
                "conversa (vale sem reiniciar).")
    if str(chat_id) != str(autorizado):
        return ""
    if nucleo.normalizar(texto) in {"limpar historico", "esquecer conversa"}:
        nucleo.limpar_historico()
        historico.clear()
        return "Histórico apagado."
    if responder_fn is not None:
        return responder_fn(texto, historico, config)
    # Núcleo compartilhado: aprendizado detectado guarda a origem.
    return nucleo.responder(texto, historico, config, origem="telegram")


def parar_pedido() -> bool:
    return (RAIZ / "telegram" / "parar.flag").exists()


def main() -> int:
    PASTA.mkdir(exist_ok=True)
    if not adquirir_lock():
        gravar_erro("Outra cópia do bot já está rodando; esta encerrou "
                    "sozinha (instância única).")
        return 2
    try:
        return _rodar()
    finally:
        liberar_lock()


def _rodar() -> int:
    token = ler_token()
    if not token:
        gravar_status("parado: token vazio")
        gravar_erro("Token vazio/não encontrado. Esperado em: "
                    f"{AQUI / 'telegram_token.txt'} (arquivo local, fora "
                    "do Git). Confira se você ligou pelo painel/iniciador "
                    "da pasta certa do projeto — a cópia pública não tem "
                    "token. Ou defina a variável TELEGRAM_BOT_TOKEN.")
        return 1
    try:
        eu = chamar_api(token, "getMe", {}, timeout=15)
        username = (eu.get("result") or {}).get("username", "?")
    except Exception as erro:
        gravar_status("parado: token não validado")
        gravar_erro(f"Validação do token falhou: {descrever_erro(erro)}")
        return 1
    config = nucleo.carregar_config()
    historico = nucleo.carregar_historico(config)
    gravar_status(f"rodando (@{username})")
    offset = None
    try:
        while not parar_pedido() and ainda_dono_do_lock():
            _gravar_lock()  # heartbeat do lock
            gravar_status(f"rodando (@{username})")  # heartbeat
            try:
                dados = {"timeout": 5}  # curto: parar.flag é visto logo
                if offset is not None:
                    dados["offset"] = offset
                resultado = chamar_api(token, "getUpdates", dados, timeout=15)
                if not resultado.get("ok", True):
                    raise RuntimeError(
                        f"API recusou getUpdates: "
                        f"{resultado.get('error_code', '')} "
                        f"{resultado.get('description', '')}".strip())
            except Exception as erro:  # rede/token: registra, espera, tenta de novo
                gravar_status("erro ao ler mensagens (tentando de novo)")
                gravar_erro(descrever_erro(erro))
                for _ in range(5):
                    if parar_pedido():
                        break
                    time.sleep(1)
                continue
            if parar_pedido() or not ainda_dono_do_lock():
                break
            for update in resultado.get("result", []):
                if parar_pedido():
                    break
                offset = update["update_id"] + 1
                chat_id, texto = extrair_mensagem(update)
                if chat_id is None:
                    continue
                config = nucleo.carregar_config()  # relê a cada mensagem
                try:
                    resposta = decidir_resposta(chat_id, texto, config, historico)
                except Exception as erro:
                    gravar_erro(f"Erro ao responder: {descrever_erro(erro)}")
                    resposta = ("Deu um erro aqui no meu computador "
                                "(Ollama fechado?). Tenta de novo já já.")
                if resposta:
                    try:
                        enviar(token, chat_id, resposta)
                    except Exception as erro:
                        gravar_erro(f"Erro ao enviar: {descrever_erro(erro)}")
                        continue
                    historico = (historico + [
                        {"role": "user", "content": texto},
                        {"role": "assistant", "content": resposta},
                    ])[-config.get("historico_max_mensagens", 12):]
    finally:
        gravar_status("parado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
