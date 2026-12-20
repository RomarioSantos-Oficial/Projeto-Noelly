#!/usr/bin/env python3
"""Aprendizado próprio, revisável — núcleo compartilhado do projeto.

Vale para terminal, ponte e Telegram (todos passam por ``responder()``
do núcleo, que chama :func:`detectar_e_registrar` aqui).

Como funciona
-------------
1. **Detecção automática** na conversa, sem precisar "lembra que"
   (que continua funcionando):
   - correção: "errado", "não é assim", "na verdade...", "você errou";
   - ensinamento novo: "eu gosto de...", "meu ... é...", fatos sobre a
     pessoa e os projetos dela;
   - preferência repetida: mesmo tema de preferência 2+ vezes no
     histórico (a repetição reforça o item pendente, sem duplicar).
2. **Nunca guarda segredo**: frase com senha/token/chave/código (ou
   cara de credencial) não é registrada.
3. Tudo vira **item pendente** em ``aprendizado-pendente/``
   (``pendentes.jsonl`` estruturado + ``pendentes.md`` legível).
   Nada vira memória sem aprovação da pessoa no painel.
4. **Aprovar** grava em ``memoria/aprendidos-<categoria>.md`` (a busca
   de memória existente lê ``memoria/*.md``, então passa a enxergar);
   **descartar** remove do pendente e registra a decisão (e o mesmo
   texto não volta a ser sugerido).
5. **Consolidação** ("Revisar memória" no painel): junta duplicados/
   parecidos nos aprendidos, atualiza a seção de aprendizados de
   ``memoria/resumo.md`` e deixa backup + log — nada aprovado some
   sem registro.
6. **Correções aprovadas** são lidas por :func:`correcoes_aprovadas`
   e entram sempre no contexto, com prioridade, para o erro não se
   repetir.

Somente biblioteca padrão. Nenhum dado pessoal neste arquivo: ele só
conhece padrões de frase em português e os arquivos da própria pasta.
"""
import hashlib
import json
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

CATEGORIAS = ("sobre-ele", "projetos", "preferencias", "correcoes")
ROTULOS = {
    "sobre-ele": "Sobre a pessoa",
    "projetos": "Projetos",
    "preferencias": "Preferências",
    "correcoes": "Correções",
}

# Palavras que indicam segredo: a frase inteira é recusada.
SEGREDO = re.compile(
    r"\b(senha|senhas|token|tokens|chave|chaves|codigo|codigos|"
    r"password|passwd|api[ _-]?key|secret|segredo|credencial|"
    r"pin|otp|2fa)\b")
# Cara de credencial mesmo sem a palavra: sequência longa misturando
# letras e números, ou "algo: valor" de token de bot.
CARA_DE_SEGREDO = re.compile(
    r"(\b\d{6,}:[A-Za-z0-9_-]{20,}\b"          # token tipo bot
    r"|\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])"
    r"[A-Za-z0-9_-]{24,}\b"                     # chave longa misturada
    r"|\bsk-[A-Za-z0-9]{16,}\b)")

EXPLICITO = re.compile(
    r"^(?:lembra|anota|guarda|aprende)(?:\s+que|\s*:)?\s+(.+)$",
    re.IGNORECASE)

CORRECAO = re.compile(
    r"(^|\b)(errado|errada|nao e assim|nao e isso|na verdade|"
    r"voce errou|voce esta errad|corrige|correcao|para de|"
    r"nao faca|nunca faca|nao fala|nao fale|nao chama|nao chame|"
    r"o certo e|o correto e|nao e .{1,40},? e )")

ENSINAMENTO = re.compile(
    r"\b(eu gosto|eu adoro|eu amo|eu prefiro|eu odeio|eu detesto|"
    r"nao gosto|eu sou|eu moro|eu trabalho|eu estudo|eu uso|"
    r"eu tenho|eu faco|eu jogo|eu crio|meu nome e|minha idade|"
    r"meu aniversario|eu nasci|prefiro|adoro|odeio)\b"
    r"|\b(meu|minha|meus|minhas)(\s+\w+){1,3}\s+(e|sao|fica|chama)\b")

PREFERENCIA = re.compile(
    r"\b(gosto|adoro|amo|prefiro|preferencia|odeio|detesto|"
    r"sempre|nunca|sem acucar|do meu jeito)\b")

PROJETO = re.compile(
    r"\b(projeto|canal|overlay|programa|aplicativo|app|site|"
    r"youtube|video|videos|shorts|tutorial|aula|aulas|edicao|"
    r"jogo|corrida|trabalho|empresa|negocio)\b")

VAZIAS = {
    "a", "o", "e", "de", "do", "da", "dos", "das", "em", "no", "na",
    "um", "uma", "que", "para", "pra", "com", "sem", "por", "se",
    "eu", "voce", "me", "foi", "ser", "esta", "como", "quando",
    "isso", "esse", "essa", "este", "ao", "ou", "mas", "ja", "so",
    "meu", "minha", "meus", "minhas", "seu", "sua", "sobre", "muito",
    "mais", "tambem", "entao", "ai", "ne", "ta", "to", "vou", "vai",
    "gosto", "adoro", "prefiro", "odeio", "sempre", "nunca",
}


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def contem_segredo(texto: str) -> bool:
    return bool(SEGREDO.search(normalizar(texto))
                or CARA_DE_SEGREDO.search(texto or ""))


def _chaves(texto: str) -> set:
    return {p for p in re.findall(r"[a-z0-9]+", normalizar(texto))
            if len(p) > 2 and p not in VAZIAS}


def _id(texto: str) -> str:
    return hashlib.sha256(
        normalizar(texto).strip().encode("utf-8")).hexdigest()[:12]


def sugerir_categoria(texto: str, tipo: str) -> str:
    if tipo == "correcao":
        return "correcoes"
    norm = normalizar(texto)
    if PREFERENCIA.search(norm):
        return "preferencias"
    if PROJETO.search(norm):
        return "projetos"
    return "sobre-ele"


def detectar(mensagem: str, historico: list = None):
    """Analisa uma mensagem. Retorna dict do aprendizado ou None.

    Não grava nada — quem grava é :func:`detectar_e_registrar`.
    ``historico``: lista de {"role", "content"} (para repetição).
    """
    texto = (mensagem or "").strip()
    if len(texto) < 8 or contem_segredo(texto):
        return None
    norm = normalizar(texto)
    explicito = EXPLICITO.match(texto)
    if explicito:
        fato = explicito.group(1).strip(" .")
        if len(fato) < 4 or contem_segredo(fato):
            return None
        tipo = "correcao" if CORRECAO.search(normalizar(fato)) else "explicito"
        return {"tipo": tipo, "texto": fato,
                "categoria": sugerir_categoria(fato, tipo),
                "ocorrencias": 1}
    # Pergunta não ensina (correção em pergunta, ex. "não é assim?",
    # também não: é dúvida, não fato).
    if texto.endswith("?"):
        return None
    if CORRECAO.search(norm):
        return {"tipo": "correcao", "texto": texto.strip(" ."),
                "categoria": "correcoes", "ocorrencias": 1}
    # Preferência repetida: mesmo tema já apareceu em mensagem
    # anterior da pessoa (2+ vezes contando esta).
    repetida = _tema_repetido(texto, historico or [])
    if ENSINAMENTO.search(norm):
        tipo = "preferencia-repetida" if repetida else "ensinamento"
        return {"tipo": tipo, "texto": texto.strip(" ."),
                "categoria": sugerir_categoria(texto, tipo),
                "ocorrencias": 2 if repetida else 1}
    if repetida and PREFERENCIA.search(norm):
        return {"tipo": "preferencia-repetida",
                "texto": texto.strip(" ."),
                "categoria": "preferencias", "ocorrencias": 2}
    return None


def _tema_repetido(texto: str, historico: list) -> bool:
    chaves = _chaves(texto)
    if len(chaves) < 2:
        return False
    for item in historico:
        if item.get("role") != "user":
            continue
        anterior = item.get("content", "")
        if normalizar(anterior).strip() == normalizar(texto).strip():
            return True  # disse a mesma coisa de novo
        comuns = chaves & _chaves(anterior)
        # Tema = 2+ palavras significativas em comum, cobrindo boa
        # parte da frase atual (evita casar por palavra solta).
        if len(comuns) >= 2 and len(comuns) >= 0.5 * len(chaves):
            return True
    return False


# ---------- armazenamento dos pendentes ----------

def _pasta(raiz: Path) -> Path:
    pasta = Path(raiz) / "aprendizado-pendente"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _ler_jsonl(caminho: Path) -> list:
    itens = []
    if caminho.exists():
        for linha in caminho.read_text(
                encoding="utf-8-sig", errors="replace").splitlines():
            try:
                itens.append(json.loads(linha))
            except json.JSONDecodeError:
                continue
    return itens


def _gravar_jsonl(caminho: Path, itens: list) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(caminho.suffix + ".tmp")
    temporario.write_text(
        "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in itens),
        encoding="utf-8")
    temporario.replace(caminho)


def _importar_legado(raiz: Path, itens: list) -> list:
    """Compatibilidade: pendentes.md antigo (só linhas) entra na lista."""
    caminho = Path(raiz) / "aprendizado-pendente" / "pendentes.md"
    if not caminho.exists():
        return itens
    conhecidos = {_id(i["texto"]) for i in itens}
    for linha in caminho.read_text(
            encoding="utf-8-sig", errors="replace").splitlines():
        achado = re.match(
            r"- \[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\] "
            r"\(pendente de revisão\) (.+)$", linha.strip())
        if not achado:
            continue
        texto = achado.group(2).strip()
        if _id(texto) in conhecidos or contem_segredo(texto):
            continue
        itens.append({
            "id": _id(texto), "data": achado.group(1),
            "categoria": sugerir_categoria(texto, "explicito"),
            "tipo": "explicito", "texto": texto, "origem": "legado",
            "ocorrencias": 1, "status": "pendente"})
        conhecidos.add(_id(texto))
    return itens


def listar_pendentes(raiz: Path) -> list:
    pasta = Path(raiz) / "aprendizado-pendente"
    itens = _ler_jsonl(pasta / "pendentes.jsonl")
    itens = _importar_legado(raiz, itens)
    return [i for i in itens if i.get("status", "pendente") == "pendente"]


def _salvar_pendentes(raiz: Path, itens: list) -> None:
    pasta = _pasta(raiz)
    _gravar_jsonl(pasta / "pendentes.jsonl", itens)
    linhas = ["# Aprendizados pendentes de revisão", "",
              "Nada aqui vira memória sem aprovação no painel "
              "(aba Aprendizados).", ""]
    if not itens:
        linhas.append("Nenhum aprendizado pendente. 🎉")
    for item in itens:
        linhas.append(
            f"- [{item['data']}] [{ROTULOS.get(item['categoria'], item['categoria'])}"
            f" · {item['tipo']} · via {item['origem']}] {item['texto']}")
    (pasta / "pendentes.md").write_text(
        "\n".join(linhas) + "\n", encoding="utf-8")


def _descartados(raiz: Path) -> set:
    return {i.get("id") for i in _ler_jsonl(
        Path(raiz) / "aprendizado-pendente" / "decisoes.jsonl")
        if i.get("decisao") == "descartado"}


def detectar_e_registrar(mensagem: str, historico: list, raiz: Path,
                         origem: str = "terminal"):
    """Detecta e grava o pendente. Retorna o item (novo ou reforçado)."""
    achado = detectar(mensagem, historico)
    if not achado:
        return None
    itens = listar_pendentes(raiz)
    ident = _id(achado["texto"])
    if ident in _descartados(raiz):
        return None  # já foi descartado uma vez: não insiste
    for item in itens:
        if item["id"] == ident or _parecidos(item["texto"], achado["texto"]):
            # Repetição reforça o item existente em vez de duplicar.
            item["ocorrencias"] = max(
                int(item.get("ocorrencias", 1)) + 1,
                int(achado.get("ocorrencias", 1)))
            if achado["tipo"] == "preferencia-repetida":
                item["tipo"] = "preferencia-repetida"
            _salvar_pendentes(raiz, itens)
            return item
    item = {
        "id": ident,
        "data": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "categoria": achado["categoria"], "tipo": achado["tipo"],
        "texto": achado["texto"], "origem": origem,
        "ocorrencias": int(achado.get("ocorrencias", 1)),
        "status": "pendente"}
    itens.append(item)
    _salvar_pendentes(raiz, itens)
    return item


def _parecidos(a: str, b: str) -> bool:
    ca, cb = _chaves(a), _chaves(b)
    if not ca or not cb:
        return normalizar(a).strip() == normalizar(b).strip()
    comuns = len(ca & cb)
    return (comuns / max(len(ca | cb), 1) >= 0.6
            or comuns / max(min(len(ca), len(cb)), 1) >= 0.75)


def _registrar_decisao(raiz: Path, item: dict, decisao: str) -> None:
    caminho = _pasta(raiz) / "decisoes.jsonl"
    with caminho.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps({
            "id": item["id"], "decisao": decisao,
            "data": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "categoria": item["categoria"], "texto": item["texto"]},
            ensure_ascii=False) + "\n")


def arquivo_categoria(raiz: Path, categoria: str) -> Path:
    if categoria not in CATEGORIAS:
        categoria = "sobre-ele"
    return Path(raiz) / "memoria" / f"aprendidos-{categoria}.md"


def aprovar(raiz: Path, ident: str):
    """Aprova: grava na memória da categoria e tira dos pendentes."""
    itens = listar_pendentes(raiz)
    item = next((i for i in itens if i["id"] == ident), None)
    if item is None:
        return None
    destino = arquivo_categoria(raiz, item["categoria"])
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not destino.exists():
        destino.write_text(
            f"# Aprendidos — {ROTULOS[item['categoria']]}\n\n"
            "Aprovados pela pessoa no painel. A busca de memória lê "
            "este arquivo nas respostas.\n\n"
            f"## {ROTULOS[item['categoria']]}\n\n", encoding="utf-8")
    with destino.open("a", encoding="utf-8") as arquivo:
        arquivo.write(f"- [{item['data']}] {item['texto']}\n")
    _salvar_pendentes(raiz, [i for i in itens if i["id"] != ident])
    _registrar_decisao(raiz, item, "aprovado")
    return item


def descartar(raiz: Path, ident: str):
    itens = listar_pendentes(raiz)
    item = next((i for i in itens if i["id"] == ident), None)
    if item is None:
        return None
    _salvar_pendentes(raiz, [i for i in itens if i["id"] != ident])
    _registrar_decisao(raiz, item, "descartado")
    return item


def correcoes_aprovadas(raiz: Path, limite: int = 10) -> list:
    """Correções aprovadas, para entrar sempre no contexto."""
    caminho = arquivo_categoria(raiz, "correcoes")
    if not caminho.exists():
        return []
    itens = []
    for linha in caminho.read_text(
            encoding="utf-8-sig", errors="replace").splitlines():
        if linha.startswith("- "):
            texto = re.sub(r"^- \[\d{4}-\d{2}-\d{2} \d{2}:\d{2}\] ",
                           "", linha).strip()
            if texto:
                itens.append(texto)
    return itens[-limite:]


# ---------- consolidação ("Revisar memória") ----------

def _bullets(caminho: Path) -> list:
    if not caminho.exists():
        return []
    return [linha[2:].strip() for linha in caminho.read_text(
        encoding="utf-8-sig", errors="replace").splitlines()
        if linha.startswith("- ") and linha[2:].strip()]


def consolidar(raiz: Path) -> dict:
    """Junta duplicados/parecidos nos aprendidos, sem perda.

    Antes de mexer: backup datado em ``memoria/backup-consolidacao-*/``
    e, ao final, log em ``memoria/consolidacao.log.md`` listando tudo
    que foi juntado. Atualiza a seção de aprendizados de
    ``memoria/resumo.md`` (cria o arquivo se não existir).
    """
    raiz = Path(raiz)
    memoria = raiz / "memoria"
    memoria.mkdir(parents=True, exist_ok=True)
    agora = datetime.now()
    carimbo = agora.strftime("%Y-%m-%d %H:%M")
    arquivos = [arquivo_categoria(raiz, c) for c in CATEGORIAS]
    existentes = [a for a in arquivos if a.exists()]
    backup = memoria / ("backup-consolidacao-"
                        + agora.strftime("%Y%m%d-%H%M%S"))
    if existentes or (memoria / "resumo.md").exists():
        backup.mkdir(parents=True, exist_ok=True)
        for arquivo in existentes + [memoria / "resumo.md"]:
            if arquivo.exists():
                shutil.copy2(arquivo, backup / arquivo.name)

    juntados, mantidos_total = [], 0
    todos = []
    for categoria in CATEGORIAS:
        caminho = arquivo_categoria(raiz, categoria)
        mantidos = []
        for bullet in _bullets(caminho):
            texto = re.sub(r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}\] ",
                           "", bullet)
            gemeo = next((m for m in mantidos
                          if _parecidos(m, texto)
                          or normalizar(m) == normalizar(texto)), None)
            if gemeo is not None:
                juntados.append((categoria, texto, gemeo))
                # Fica a versão mais completa (mais longa).
                if len(texto) > len(gemeo):
                    mantidos[mantidos.index(gemeo)] = texto
            else:
                mantidos.append(texto)
        mantidos_total += len(mantidos)
        todos.extend((categoria, texto) for texto in mantidos)
        if caminho.exists() or mantidos:
            caminho.write_text(
                f"# Aprendidos — {ROTULOS[categoria]}\n\n"
                "Aprovados pela pessoa no painel. A busca de memória "
                "lê este arquivo nas respostas.\n\n"
                f"## {ROTULOS[categoria]}\n\n"
                + "".join(f"- {texto}\n" for texto in mantidos),
                encoding="utf-8")

    _atualizar_resumo(raiz, todos, carimbo)
    log = memoria / "consolidacao.log.md"
    with log.open("a", encoding="utf-8") as arquivo:
        arquivo.write(f"\n## Consolidação em {carimbo}\n\n")
        arquivo.write(f"- Backup: `{backup.name}/`\n")
        arquivo.write(f"- Aprendizados mantidos: {mantidos_total}\n")
        arquivo.write(f"- Duplicados juntados: {len(juntados)}\n")
        for categoria, removido, mantido in juntados:
            arquivo.write(f"  - [{categoria}] \"{removido}\" "
                          f"juntado em \"{mantido}\"\n")
    return {"mantidos": mantidos_total, "juntados": len(juntados),
            "backup": str(backup), "log": str(log)}


MARCA_RESUMO = "## Aprendizados aprovados"


def _atualizar_resumo(raiz: Path, todos: list, carimbo: str) -> None:
    caminho = Path(raiz) / "memoria" / "resumo.md"
    atual = (caminho.read_text(encoding="utf-8-sig", errors="replace")
             if caminho.exists() else "")
    # Remove a seção antiga de aprendizados (só ela; o resto fica).
    atual = re.split(rf"\n{MARCA_RESUMO}.*?(?=\n## |\Z)", atual,
                     flags=re.DOTALL)[0].rstrip()
    recentes = todos[-10:]
    secao = [f"\n\n{MARCA_RESUMO} (consolidado em {carimbo})\n"]
    if recentes:
        secao += [f"- [{ROTULOS[c]}] {texto}" for c, texto in recentes]
    else:
        secao.append("- Nenhum aprendizado aprovado ainda.")
    caminho.write_text(atual + "\n".join(secao) + "\n", encoding="utf-8")
