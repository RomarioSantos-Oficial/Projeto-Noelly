"""Testes do aprendizado com conversas simuladas, sem Ollama real."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "programa"))
import aprendizado as ap  # noqa: E402

falhas = []


def confere(nome, condicao, detalhe=""):
    print(("OK  " if condicao else "FALHA ") + nome
          + (f" — {detalhe}" if detalhe else ""))
    if not condicao:
        falhas.append(nome)


def nova_raiz():
    raiz = Path(tempfile.mkdtemp(prefix="noelle-aprend-"))
    (raiz / "memoria").mkdir()
    (raiz / "personalidade").mkdir()
    (raiz / "personalidade" / "personalidade.md").write_text(
        "# Assistente fictícia\n\nResponde em português.\n", encoding="utf-8")
    (raiz / "memoria" / "memoria.md").write_text(
        "# Memória\n\n## Quem é\n\n- Pessoa fictícia de exemplo para "
        "testes do programa, sem nenhum dado real aqui.\n", encoding="utf-8")
    (raiz / "memoria" / "resumo.md").write_text(
        "- Pessoa fictícia de exemplo.\n", encoding="utf-8")
    return raiz


raiz = nova_raiz()

# 1. Correção
item = ap.detectar_e_registrar(
    "Errado, na verdade meu canal é de culinária, não de games", [], raiz,
    origem="telegram")
confere("correção detectada", item and item["tipo"] == "correcao"
        and item["categoria"] == "correcoes" and item["origem"] == "telegram",
        str(item))

# 2. Ensinamento novo (preferência e fato/projeto)
item2 = ap.detectar_e_registrar("Eu gosto de café sem açúcar de manhã",
                                [], raiz)
confere("ensinamento preferência", item2
        and item2["categoria"] == "preferencias", str(item2))
item3 = ap.detectar_e_registrar("Meu projeto novo é um aplicativo de "
                                "receitas", [], raiz)
confere("ensinamento projeto", item3
        and item3["categoria"] == "projetos", str(item3))

# 3. "lembra que" continua
item4 = ap.detectar_e_registrar("lembra que eu acordo às 6h todo dia",
                                [], raiz)
confere("lembra que", item4 and "acordo" in item4["texto"], str(item4))

# 4. Segredo recusado (palavra e cara de credencial)
for frase in ["lembra que minha senha é abc123",
              "meu token é 123456:AAEexemploDeTokenFicticio1234567890",
              "eu gosto da chave de fenda do meu pai, código 42"]:
    confere(f"segredo recusado: {frase[:32]}",
            ap.detectar_e_registrar(frase, [], raiz) is None)

# 5. Pergunta e conversa comum não viram aprendizado
confere("pergunta não ensina",
        ap.detectar_e_registrar("Você gosta de café sem açúcar?", [], raiz)
        is None)
confere("conversa comum não ensina",
        ap.detectar_e_registrar("Bom dia! Tudo bem por aí hoje?", [], raiz)
        is None)

# 6. Preferência repetida: 2ª vez reforça, sem duplicar
hist = [{"role": "user", "content": "Eu gosto de café sem açúcar de manhã"},
        {"role": "assistant", "content": "Anotado!"}]
antes = len(ap.listar_pendentes(raiz))
item_rep = ap.detectar_e_registrar(
    "Eu gosto de café sem açúcar de manhã", hist, raiz)
depois = ap.listar_pendentes(raiz)
confere("preferência repetida reforça sem duplicar",
        item_rep and item_rep["ocorrencias"] >= 2
        and len(depois) == antes, f"{antes}->{len(depois)} {item_rep}")

# formato estruturado + legível
jsonl = (raiz / "aprendizado-pendente" / "pendentes.jsonl").read_text()
md = (raiz / "aprendizado-pendente" / "pendentes.md").read_text()
confere("pendentes.jsonl estruturado",
        all(json.loads(l)["data"] and json.loads(l)["categoria"]
            for l in jsonl.splitlines()))
confere("pendentes.md legível", "café sem açúcar" in md)

# 7. Aprovar grava por categoria; descartar remove e registra
ap.aprovar(raiz, item["id"])       # correção
ap.aprovar(raiz, item2["id"])      # preferência
confere("aprovar correção grava arquivo",
        "culinária" in (raiz / "memoria" / "aprendidos-correcoes.md")
        .read_text(encoding="utf-8"))
confere("aprovar preferência grava arquivo",
        "café sem açúcar" in
        (raiz / "memoria" / "aprendidos-preferencias.md")
        .read_text(encoding="utf-8"))
ap.descartar(raiz, item3["id"])
confere("descartar remove do pendente",
        all(i["id"] != item3["id"] for i in ap.listar_pendentes(raiz)))
confere("descartado não volta a ser sugerido",
        ap.detectar_e_registrar("Meu projeto novo é um aplicativo de "
                                "receitas", [], raiz) is None)
decisoes = (raiz / "aprendizado-pendente" / "decisoes.jsonl").read_text()
confere("decisões registradas",
        '"aprovado"' in decisoes and '"descartado"' in decisoes)

# 8. Correção aprovada entra no contexto (núcleo, sem Ollama)
sys.path.insert(0, str(BASE / "programa"))
try:
    import noelle  # noqa: E402
except ImportError:  # versão pública
    import assistente as noelle  # noqa: E402
noelle.RAIZ = raiz
ap.aprendizado_raiz = raiz
config = dict(noelle.CONFIG_PADRAO)
contexto = noelle.montar_contexto("qual é o meu canal?", config)
confere("correção aprovada no contexto com prioridade",
        "Correções aprovadas" in contexto and "culinária" in contexto)
trechos = noelle.buscar_trechos("café sem açúcar", 6)
confere("busca enxerga aprendidos aprovados",
        any("café sem açúcar" in t for t in trechos), str(trechos[:2]))

# responder() com modelo mockado: detecção vale no núcleo compartilhado
noelle.conversar_com_ollama = lambda m, h, c: "Entendi!"
resposta = noelle.responder("Na verdade eu prefiro chá à noite", [],
                            config, origem="ponte",
                            registrar_historico=False)
pend = ap.listar_pendentes(raiz)
confere("responder detecta e avisa pendente (origem ponte)",
        "aprendizado pendente" in resposta
        and any(i["origem"] == "ponte" for i in pend), resposta)

# 9. Consolidação sem perda: duplicado juntado, backup + log + resumo
pref = raiz / "memoria" / "aprendidos-preferencias.md"
with pref.open("a", encoding="utf-8") as f:
    f.write("- Eu gosto de café sem açúcar de manhã\n")
    f.write("- Eu gosto de café sem açúcar pela manhã\n")
resultado = ap.consolidar(raiz)
texto_pref = pref.read_text(encoding="utf-8")
confere("consolidação junta duplicados",
        texto_pref.count("café sem açúcar") == 1
        and resultado["juntados"] >= 1, str(resultado))
confere("consolidação deixa backup",
        Path(resultado["backup"]).is_dir()
        and (Path(resultado["backup"])
             / "aprendidos-preferencias.md").exists())
log = (raiz / "memoria" / "consolidacao.log.md").read_text(encoding="utf-8")
confere("consolidação deixa log sem perda",
        "juntado em" in log and "café" in log)
resumo = (raiz / "memoria" / "resumo.md").read_text(encoding="utf-8")
confere("resumo atualizado mantendo o original",
        "Pessoa fictícia" in resumo and "Aprendizados aprovados" in resumo
        and "culinária" in resumo)
# consolidar de novo não duplica a seção do resumo
ap.consolidar(raiz)
resumo2 = (raiz / "memoria" / "resumo.md").read_text(encoding="utf-8")
confere("consolidação repetida não duplica resumo",
        resumo2.count("Aprendizados aprovados") == 1)

# 10. Legado: pendentes.md antigo é importado
raiz2 = nova_raiz()
pasta = raiz2 / "aprendizado-pendente"
pasta.mkdir()
(pasta / "pendentes.md").write_text(
    "- [2026-12-19 10:00] (pendente de revisão) fato antigo de exemplo\n",
    encoding="utf-8")
confere("pendente legado importado",
        any("fato antigo" in i["texto"]
            for i in ap.listar_pendentes(raiz2)))

# 11. Painel: funções da aba (sem janela)
import importlib.util  # noqa: E402
from importlib.machinery import SourceFileLoader  # noqa: E402
spec = importlib.util.spec_from_loader(
    "painel", SourceFileLoader("painel", str(BASE / "painel.pyw")))
painel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(painel)
itens_painel = painel.listar_aprendizados(raiz)
confere("painel lista pendentes", len(itens_painel) >= 1,
        str(len(itens_painel)))
alvo = itens_painel[0]
painel.aprovar_aprendizado(alvo["id"], raiz)
confere("painel aprova", all(i["id"] != alvo["id"]
                             for i in painel.listar_aprendizados(raiz)))
res_painel = painel.revisar_memoria(raiz)
confere("painel revisar memória", "mantidos" in res_painel)

print()
print("RESULTADO:", "TODOS PASSARAM" if not falhas
      else f"{len(falhas)} FALHA(S): {falhas}")
shutil.rmtree(raiz, ignore_errors=True)
shutil.rmtree(raiz2, ignore_errors=True)
raise SystemExit(1 if falhas else 0)
