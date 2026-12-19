#!/usr/bin/env python3
"""Projeto Noelle — chat local com memória e personalidade plugáveis.

Roda 100% no seu computador: lê personalidade + memória dos arquivos
Markdown deste repositório, busca os trechos da memória relevantes para
cada mensagem e conversa com um modelo aberto local servido pelo Ollama
(http://127.0.0.1:11434). Troque os arquivos de exemplo pelos seus.

Uso:
    python assistente.py              # conversa interativa no terminal
    python assistente.py --teste      # testa contexto/busca sem modelo real
    python assistente.py "mensagem"   # responde uma mensagem e sai

Configuração: programa/config.json (modelo, endereço do Ollama, temperatura).
Somente biblioteca padrão do Python — nada para instalar além do Ollama.
"""

import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONFIG_PADRAO = {
    "modelo": "qwen3:8b",
    "ollama_url": "http://127.0.0.1:11434",
    "temperatura": 0.7,
    "max_trechos_memoria": 6,
}

PALAVRAS_VAZIAS = {
    "a", "o", "e", "de", "do", "da", "dos", "das", "em", "no", "na", "nos",
    "nas", "um", "uma", "que", "para", "pra", "com", "sem", "por", "pelo",
    "pela", "se", "eu", "voce", "ele", "ela", "me", "te", "foi", "ser",
    "esta", "estao", "como", "quando", "onde", "qual", "quais", "isso",
    "esse", "essa", "este", "esta", "ao", "aos", "ou", "mas", "ja", "so",
}


def carregar_config() -> dict:
    config = dict(CONFIG_PADRAO)
    caminho = Path(__file__).resolve().parent / "config.json"
    if caminho.exists():
        config.update(json.loads(caminho.read_text(encoding="utf-8")))
    return config


def ler_texto(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8") if caminho.exists() else ""


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def palavras_chave(texto: str) -> set:
    palavras = re.findall(r"[a-z0-9]+", normalizar(texto))
    return {p for p in palavras if len(p) > 2 and p not in PALAVRAS_VAZIAS}


def trechos_da_memoria() -> list:
    """Divide memoria/ e skills/INDICE.md em trechos (parágrafos e itens)."""
    trechos = []
    arquivos = sorted((RAIZ / "memoria").glob("*.md"))
    indice = RAIZ / "skills" / "INDICE.md"
    if indice.exists():
        arquivos.append(indice)
    for arquivo in arquivos:
        texto = ler_texto(arquivo)
        # Itens de lista (com suas linhas de continuação) viram trechos próprios.
        for item in re.findall(r"(?m)^- .+(?:\n  .+)*", texto):
            item = " ".join(item.split())
            if len(item) >= 40:
                trechos.append(item)
        for bloco in re.split(r"\n\s*\n", texto):
            bloco = bloco.strip()
            if len(bloco) >= 40 and not bloco.startswith((">", "-", "#", "|")):
                trechos.append(bloco)
    return trechos


def buscar_trechos(mensagem: str, limite: int) -> list:
    """Busca simples por palavras-chave: trechos com mais palavras em comum."""
    chaves = palavras_chave(mensagem)
    if not chaves:
        return []
    pontuados = []
    for trecho in trechos_da_memoria():
        pontos = len(chaves & palavras_chave(trecho))
        if pontos:
            pontuados.append((pontos, trecho))
    pontuados.sort(key=lambda item: item[0], reverse=True)
    return [trecho for _, trecho in pontuados[:limite]]


def montar_contexto(mensagem: str, config: dict) -> str:
    personalidade = ler_texto(RAIZ / "personalidade" / "personalidade.md")
    trechos = buscar_trechos(mensagem, config["max_trechos_memoria"])
    partes = [personalidade]
    if trechos:
        partes.append(
            "## Memória relevante para esta conversa\n\n" + "\n\n".join(trechos)
        )
    partes.append(
        "Responda seguindo a personalidade definida acima, em português "
        "brasileiro, usando a memória acima quando ela for relevante. "
        "Se não souber algo, diga que não sabe em vez de inventar."
    )
    return "\n\n".join(partes)


def conversar_com_ollama(mensagem: str, historico: list, config: dict) -> str:
    corpo = {
        "model": config["modelo"],
        "stream": False,
        "options": {"temperature": config["temperatura"]},
        "messages": [
            {"role": "system", "content": montar_contexto(mensagem, config)},
            *historico,
            {"role": "user", "content": mensagem},
        ],
    }
    pedido = urllib.request.Request(
        config["ollama_url"].rstrip("/") + "/api/chat",
        data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=300) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except urllib.error.URLError as erro:
        raise SystemExit(
            "Não consegui falar com o Ollama em "
            f"{config['ollama_url']} ({erro}).\n"
            "Confira se o Ollama está aberto e se o modelo foi baixado:\n"
            f"    ollama pull {config['modelo']}"
        ) from erro
    return dados["message"]["content"].strip()


def teste() -> int:
    config = carregar_config()
    perguntas = [
        "O que você sabe sobre o meu projeto de horta?",
        "Qual é o meu hobby favorito nos fins de semana?",
        "Você pode agendar um lembrete pra mim sem eu pedir?",
    ]
    print("=== Teste do Projeto Noelle — versão pública (sem modelo real) ===")
    print(f"Modelo configurado: {config['modelo']} em {config['ollama_url']}")
    falhas = 0
    for pergunta in perguntas:
        trechos = buscar_trechos(pergunta, config["max_trechos_memoria"])
        contexto = montar_contexto(pergunta, config)
        ok = bool(trechos) and "Personalidade" in contexto
        falhas += 0 if ok else 1
        print(f"\nPergunta: {pergunta}")
        print(f"  Trechos de memória encontrados: {len(trechos)}")
        for trecho in trechos[:2]:
            print("   - " + trecho.replace("\n", " ")[:110] + "...")
        print(f"  Contexto montado: {len(contexto)} caracteres -> {'OK' if ok else 'FALHOU'}")
    print("\nResultado:", "TODOS OS TESTES PASSARAM" if not falhas else f"{falhas} FALHA(S)")
    return 1 if falhas else 0


def main() -> int:
    config = carregar_config()
    argumentos = [a for a in sys.argv[1:] if a]
    if argumentos and argumentos[0] == "--teste":
        return teste()
    if argumentos:
        print(conversar_com_ollama(" ".join(argumentos), [], config))
        return 0
    print("Assistente local (digite 'sair' para encerrar)")
    historico = []
    while True:
        try:
            mensagem = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if mensagem.lower() in {"sair", "exit", "quit"}:
            return 0
        if not mensagem:
            continue
        resposta = conversar_com_ollama(mensagem, historico, config)
        print(f"Assistente: {resposta}\n")
        historico.append({"role": "user", "content": mensagem})
        historico.append({"role": "assistant", "content": resposta})
        historico = historico[-20:]


if __name__ == "__main__":
    raise SystemExit(main())
