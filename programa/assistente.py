#!/usr/bin/env python3
"""Projeto Noelle — chat local com memória, personalidade e aprendizado revisável.

Roda 100% no computador: lê personalidade + memória em Markdown, busca os
trechos relevantes (com sinônimos e resumo sempre presente), mantém o
histórico recente da conversa, registra aprendizados em
``aprendizado-pendente/`` para revisão (nunca vira memória sozinho) e conversa
com um modelo aberto local servido pelo Ollama. Voz local opcional em
``programa/voz.py`` (desligada por padrão; nada é baixado automaticamente).

Uso:
    python programa/<arquivo>.py              # conversa interativa
    python programa/<arquivo>.py --teste      # testa busca/contexto sem modelo
    python programa/<arquivo>.py "mensagem"   # responde uma mensagem e sai
    python programa/<arquivo>.py --falar "oi" # responde e fala (voz local)
    python programa/<arquivo>.py --ouvir arquivo.wav  # transcreve (opcional)

Na conversa: "lembra que ..." registra aprendizado pendente — e correções,
ensinamentos e preferências repetidas também são detectados sozinhos
(programa/aprendizado.py), sempre pendentes de aprovação no painel.
"limpar histórico" apaga o histórico salvo; "sair" encerra.
Somente biblioteca padrão do Python — nada para instalar além do Ollama.
"""

import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aprendizado

RAIZ = Path(__file__).resolve().parent.parent
CONFIG_PADRAO = {
    "modelo": "qwen3:8b",
    "ollama_url": "http://127.0.0.1:11434",
    "temperatura": 0.7,
    "max_trechos_memoria": 6,
    "nome_assistente": "Assistente",
    "nome_usuario": "Você",
    "historico_max_mensagens": 12,
    "usar_historico": True,
    "aprender_com_uso": True,
    "voz_ativada": False,
}

PALAVRAS_VAZIAS = {
    "a", "o", "e", "de", "do", "da", "dos", "das", "em", "no", "na", "nos",
    "nas", "um", "uma", "que", "para", "pra", "com", "sem", "por", "pelo",
    "pela", "se", "eu", "voce", "ele", "ela", "me", "te", "foi", "ser",
    "esta", "estao", "como", "quando", "onde", "qual", "quais", "isso",
    "esse", "essa", "este", "ao", "aos", "ou", "mas", "ja", "so", "meu",
    "minha", "meus", "minhas", "seu", "sua", "sobre", "tudo", "bem",
}

# Sinônimos: pergunta vaga ("meus projetos?") precisa achar os trechos certos.
SINONIMOS = {
    "projeto": {"projetos", "canal", "overlay", "programacao", "ia",
                "youtube", "video", "videos", "corrida", "jogo", "trabalho"},
    "projetos": {"projeto", "canal", "overlay", "programacao", "ia",
                 "youtube", "video", "videos", "corrida", "jogo", "trabalho"},
    "trabalho": {"projeto", "canal", "video", "youtube", "tutorial",
                 "aula", "aulas", "edicao"},
    "video": {"videos", "youtube", "canal", "shorts", "edicao", "tutorial"},
    "videos": {"video", "youtube", "canal", "shorts", "edicao", "tutorial"},
    "jogo": {"corrida", "overlay", "estrategia", "combustivel"},
    "corrida": {"jogo", "overlay", "estrategia", "combustivel", "energia"},
    "computador": {"pc", "placa", "ram", "disco", "discos", "monitor"},
    "pc": {"computador", "placa", "ram", "disco", "discos", "monitor"},
    "lembrete": {"lembretes", "agendar", "agenda"},
    "lembretes": {"lembrete", "agendar", "agenda"},
    "gosto": {"gosta", "prefere", "preferencia", "interesses"},
    "sabe": {"memoria", "quem"},
    "quem": {"nome", "sobre"},
}

# Intenções genéricas: reforçam seções inteiras da memória.
INTENCOES = [
    ({"projeto", "projetos", "trabalho", "faz", "fazendo"},
     {"interesses", "projetos", "exemplo"}),
    ({"quem", "sou", "sobre", "mim", "sabe"},
     {"quem", "sobre"}),
    ({"combinado", "combinados", "regra", "regras", "acordo"},
     {"combinados", "regras"}),
]


def carregar_config() -> dict:
    config = dict(CONFIG_PADRAO)
    caminho = Path(__file__).resolve().parent / "config.json"
    if caminho.exists():
        config.update(json.loads(caminho.read_text(encoding="utf-8-sig")))
    return config


def ler_texto(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8-sig") if caminho.exists() else ""


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def palavras_chave(texto: str) -> set:
    palavras = re.findall(r"[a-z0-9]+", normalizar(texto))
    return {p for p in palavras if len(p) > 2 and p not in PALAVRAS_VAZIAS}


def expandir(chaves: set) -> set:
    expandidas = set(chaves)
    for chave in chaves:
        expandidas |= SINONIMOS.get(chave, set())
        # Singular/plural simples.
        if chave.endswith("s"):
            expandidas.add(chave[:-1])
        else:
            expandidas.add(chave + "s")
    return expandidas


def trechos_da_memoria() -> list:
    """Trechos de memoria/ + skills/INDICE.md, com a seção de cada um."""
    trechos = []
    arquivos = sorted((RAIZ / "memoria").glob("*.md"))
    indice = RAIZ / "skills" / "INDICE.md"
    if indice.exists():
        arquivos.append(indice)
    for arquivo in arquivos:
        secao = ""
        bloco_atual = []
        for linha in ler_texto(arquivo).splitlines():
            if linha.startswith("## "):
                secao = linha[3:].strip()
            if linha.startswith("- "):
                if bloco_atual:
                    trechos.append((secao, " ".join(" ".join(bloco_atual).split())))
                bloco_atual = [linha[2:]]
            elif bloco_atual and linha.startswith("  "):
                bloco_atual.append(linha.strip())
            elif bloco_atual:
                trechos.append((secao, " ".join(" ".join(bloco_atual).split())))
                bloco_atual = []
        if bloco_atual:
            trechos.append((secao, " ".join(" ".join(bloco_atual).split())))
    return [(s, t) for s, t in trechos if len(t) >= 10]


def resumo_da_memoria() -> str:
    """Resumo curto sempre presente: memoria/resumo.md ou 1ª seção da memória."""
    resumo = ler_texto(RAIZ / "memoria" / "resumo.md").strip()
    if resumo:
        return resumo
    trechos = trechos_da_memoria()
    if not trechos:
        return ""
    primeira_secao = trechos[0][0]
    itens = [t for s, t in trechos if s == primeira_secao][:4]
    return "\n".join(f"- {item}" for item in itens)


def buscar_trechos(mensagem: str, limite: int) -> list:
    """Busca com sinônimos, reforço de seção e casamento por prefixo."""
    chaves = palavras_chave(mensagem)
    if not chaves:
        # Pergunta vaga sem palavra útil: devolve trechos de projetos/interesses.
        chaves = {"projetos"}
    expandidas = expandir(chaves)
    secoes_reforcadas = set()
    for gatilhos, secoes in INTENCOES:
        if chaves & gatilhos:
            secoes_reforcadas |= secoes
    pontuados = []
    for secao, trecho in trechos_da_memoria():
        palavras = palavras_chave(trecho)
        pontos = 3 * len(chaves & palavras) + len(expandidas & palavras)
        # Prefixo: "projet" casa "projetos" mesmo com grafia diferente.
        for chave in chaves:
            if len(chave) >= 5 and any(p.startswith(chave[:5]) for p in palavras):
                pontos += 1
        if secoes_reforcadas & palavras_chave(secao):
            pontos += 4
        if pontos:
            pontuados.append((pontos, trecho))
    if not pontuados:
        # Sem casamento: devolve os primeiros trechos (quem é a pessoa).
        return [trecho for _, trecho in trechos_da_memoria()[:limite]]
    pontuados.sort(key=lambda item: item[0], reverse=True)
    vistos, resultado = set(), []
    for _, trecho in pontuados:
        if trecho not in vistos:
            vistos.add(trecho)
            resultado.append(trecho)
        if len(resultado) >= limite:
            break
    return resultado


def arquivo_personalidade() -> Path:
    arquivos = sorted((RAIZ / "personalidade").glob("*.md"))
    return arquivos[0] if arquivos else RAIZ / "personalidade" / "personalidade.md"


def montar_contexto(mensagem: str, config: dict) -> str:
    partes = [ler_texto(arquivo_personalidade())]
    correcoes = aprendizado.correcoes_aprovadas(RAIZ)
    if correcoes:
        partes.append(
            "## Correções aprovadas (prioridade: não repita estes erros)\n\n"
            + "\n".join(f"- {c}" for c in correcoes))
    resumo = resumo_da_memoria()
    if resumo:
        partes.append("## Resumo de quem você acompanha (sempre presente)\n\n" + resumo)
    trechos = buscar_trechos(mensagem, config["max_trechos_memoria"])
    if trechos:
        partes.append(
            "## Memória relevante para esta conversa\n\n" + "\n\n".join(trechos)
        )
    partes.append(
        f"Responda como {config['nome_assistente']}, em português brasileiro, "
        "usando a memória acima quando ela for relevante — inclusive em "
        "perguntas vagas como \"meus projetos?\", responda com o que a memória "
        "mostra em vez de devolver a pergunta. Carinho com moderação: no "
        "máximo um emoji por resposta, nada de abraço/beijo virtual nem "
        "melosidade em toda frase; apelido carinhoso só de vez em quando. "
        "Se não souber algo, diga que não sabe em vez de inventar."
    )
    return "\n\n".join(p for p in partes if p)


# --- Histórico da conversa (persistido localmente, fora do Git) ---

def caminho_historico() -> Path:
    return RAIZ / "conversas" / "historico.jsonl"


def carregar_historico(config: dict) -> list:
    if not config.get("usar_historico"):
        return []
    caminho = caminho_historico()
    if not caminho.exists():
        return []
    mensagens = []
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        try:
            item = json.loads(linha)
            if item.get("role") in {"user", "assistant"} and item.get("content"):
                mensagens.append({"role": item["role"], "content": item["content"]})
        except json.JSONDecodeError:
            continue
    return mensagens[-config["historico_max_mensagens"]:]


def salvar_historico(mensagem: str, resposta: str, config: dict) -> None:
    if not config.get("usar_historico"):
        return
    caminho = caminho_historico()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    agora = datetime.now().isoformat(timespec="seconds")
    with caminho.open("a", encoding="utf-8") as arquivo:
        for role, content in (("user", mensagem), ("assistant", resposta)):
            arquivo.write(json.dumps(
                {"role": role, "content": content, "quando": agora},
                ensure_ascii=False) + "\n")


def limpar_historico() -> bool:
    caminho = caminho_historico()
    if caminho.exists():
        caminho.unlink()
        return True
    return False


# --- Aprender com o uso: pendente para revisão, nunca memória automática ---

def registrar_aprendizado(mensagem: str, config: dict,
                          historico: list = None, origem: str = "terminal"):
    """Detecção automática (correção/ensinamento/preferência repetida
    e o "lembra que" de sempre) -> pendente para revisão no painel.
    Segredo (senha/token/chave/código) nunca é registrado."""
    if not config.get("aprender_com_uso"):
        return None
    return aprendizado.detectar_e_registrar(
        mensagem, historico or [], RAIZ, origem=origem)


# --- Resposta: limpa excesso de emoji/melosidade do modelo ---

EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u2764\u2728]")


def limpar_resposta(texto: str) -> str:
    texto = re.sub(r"\b(um )?abraço virtual\b[.!]?\s*", "", texto, flags=re.I)
    texto = re.sub(r"\bbeijo (virtual|no rosto)\b[.!]?\s*", "", texto, flags=re.I)
    encontrados = list(EMOJI.finditer(texto))
    if len(encontrados) > 1:  # mantém só o primeiro emoji
        manter = encontrados[0].start()
        texto = "".join(
            c for i, c in enumerate(texto)
            if not EMOJI.match(c) or i == manter)
    return re.sub(r"[ \t]{2,}", " ", texto).strip()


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
    return limpar_resposta(dados["message"]["content"].strip())


def responder(mensagem: str, historico: list, config: dict,
              origem: str = "terminal",
              registrar_historico: bool = True) -> str:
    """Resposta completa: aprendizado pendente + modelo + histórico salvo.

    ``origem``: "terminal", "ponte" ou "telegram" — o aprendizado
    detectado guarda de onde veio. A ponte não salva histórico.
    """
    fato = registrar_aprendizado(mensagem, config, historico, origem)
    resposta = conversar_com_ollama(mensagem, historico, config)
    if fato:
        resposta += ("\n\n(Anotei isso como aprendizado pendente; "
                     "só vira memória depois da sua aprovação no painel, "
                     "aba Aprendizados.)")
    if registrar_historico:
        salvar_historico(mensagem, resposta, config)
    return resposta


def teste() -> int:
    config = carregar_config()
    perguntas = [
        "meus projetos?",
        "o que você sabe sobre mim?",
        "Você pode agendar um lembrete pra mim sem eu pedir?",
    ]
    print("=== Teste do Projeto Noelle (sem modelo real) ===")
    print(f"Modelo configurado: {config['modelo']} em {config['ollama_url']}")
    falhas = 0
    for pergunta in perguntas:
        trechos = buscar_trechos(pergunta, config["max_trechos_memoria"])
        contexto = montar_contexto(pergunta, config)
        ok = bool(trechos) and "Resumo de quem" in contexto
        falhas += 0 if ok else 1
        print(f"\nPergunta: {pergunta}")
        print(f"  Trechos de memória encontrados: {len(trechos)}")
        for trecho in trechos[:3]:
            print("   - " + trecho.replace("\n", " ")[:110] + "...")
        print(f"  Contexto montado: {len(contexto)} caracteres -> {'OK' if ok else 'FALHOU'}")
    print("\nResultado:", "TODOS OS TESTES PASSARAM" if not falhas else f"{falhas} FALHA(S)")
    return 1 if falhas else 0


def main() -> int:
    config = carregar_config()
    argumentos = [a for a in sys.argv[1:] if a]
    if argumentos and argumentos[0] == "--teste":
        return teste()
    if argumentos and argumentos[0] == "--ouvir":
        import voz
        print(voz.transcrever(argumentos[1]) if len(argumentos) > 1
              else "Uso: --ouvir arquivo.wav")
        return 0
    falar = bool(argumentos and argumentos[0] == "--falar")
    if falar:
        argumentos = argumentos[1:]
    historico = carregar_historico(config)
    if argumentos:
        resposta = responder(" ".join(argumentos), historico, config)
        print(resposta)
        if falar or config.get("voz_ativada"):
            import voz
            voz.falar(resposta)
        return 0
    print(f"{config['nome_assistente']} local (digite 'sair' para encerrar, "
          "'limpar histórico' para esquecer a conversa salva)")
    while True:
        try:
            mensagem = input(f"{config['nome_usuario']}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if mensagem.lower() in {"sair", "exit", "quit"}:
            return 0
        if normalizar(mensagem) in {"limpar historico", "esquecer conversa"}:
            print("Histórico apagado." if limpar_historico()
                  else "Não havia histórico salvo.")
            historico = []
            continue
        if not mensagem:
            continue
        resposta = responder(mensagem, historico, config)
        print(f"{config['nome_assistente']}: {resposta}\n")
        if falar or config.get("voz_ativada"):
            import voz
            voz.falar(resposta)
        historico = (historico + [
            {"role": "user", "content": mensagem},
            {"role": "assistant", "content": resposta},
        ])[-config["historico_max_mensagens"]:]


if __name__ == "__main__":
    raise SystemExit(main())
