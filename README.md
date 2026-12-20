# Projeto Noelle — chat local com memória e personalidade plugáveis

Um programa simples, gratuito e aberto para conversar com um modelo de IA
**rodando 100% no seu computador**, usando arquivos Markdown como
personalidade e memória. Sem nuvem, sem mensalidade, sem enviar suas
conversas para ninguém.

> Esta é a **versão pública** do projeto: só o código genérico e arquivos
> de exemplo fictícios. Memória, personalidade e skills pessoais de cada
> pessoa ficam fora daqui, nos arquivos locais dela.

## Como funciona

```
Sua mensagem
   │
   ▼
programa/assistente.py
   ├── lê personalidade/personalidade.md  (quem a assistente é)
   ├── busca trechos relevantes em memoria/memoria.md
   ├── consulta o índice de skills em skills/INDICE.md
   └── monta o contexto e envia para o modelo local
   │
   ▼
Ollama (http://127.0.0.1:11434) com um modelo aberto
   │
   ▼
Resposta no seu terminal
```

A memória não é "treinada" no modelo: ela é **consultada** a cada
conversa. Para a assistente aprender algo novo, basta editar os arquivos
Markdown — sem retreinar nada.

## Requisitos

- Python 3.10 ou mais novo (só biblioteca padrão, nada para instalar)
- [Ollama](https://ollama.com) instalado, com um modelo aberto baixado.
  Exemplo para placas de vídeo com 8 GB de memória:

```bash
ollama pull qwen3:8b
```

Você pode trocar o modelo em `programa/config.json` por qualquer outro
modelo aberto que caiba no seu computador.

## Uso

```bash
# Teste sem modelo real: confere a busca na memória e a montagem do contexto
python programa/assistente.py --teste

# Conversa interativa no terminal
python programa/assistente.py

# Uma mensagem só
python programa/assistente.py "O que você sabe sobre mim?"
```

## O que o programa faz

- **Busca de memória com sinônimos**: pergunta vaga como "meus projetos?"
  encontra os trechos certos; um resumo curto (`memoria/resumo.md`) vai
  sempre no contexto.
- **Histórico da conversa**: as últimas mensagens são salvas em
  `conversas/historico.jsonl` (fora do Git) e voltam no contexto.
  Na conversa, digite `limpar histórico` para apagar.
- **Aprender com o uso**: correções, ensinamentos e preferências
  repetidas são detectados sozinhos (e "lembra que ..." continua);
  tudo fica pendente de revisão — nunca vira memória sozinho.
  Veja "Aprendizado próprio" abaixo.
- **Voz local opcional** (desligada por padrão, nada baixa sozinho):
  `--falar` usa a voz do Windows; `--ouvir arquivo.wav` transcreve com
  faster-whisper se instalado. Veja `docs/voz-local.md`.

## Aprendizado próprio (com a sua aprovação)

A assistente detecta sozinha, na conversa (terminal, ponte e Telegram),
correções ("errado", "na verdade..."), ensinamentos ("eu gosto de...",
"meu projeto é...") e preferências repetidas — sem precisar dizer
"lembra que" (que continua valendo). Frase com senha/token/chave/código
nunca é registrada. Tudo vira item pendente em `aprendizado-pendente/`
(`pendentes.jsonl` estruturado + `pendentes.md` legível); **nada vira
memória sem a sua aprovação** na aba **Aprendizados** do `painel.pyw`
(lista com contagem, Aprovar/Descartar por item). Item aprovado vai para
`memoria/aprendidos-<categoria>.md` (`sobre-ele`, `projetos`,
`preferencias`, `correcoes`) e a busca de memória passa a enxergá-lo;
correções aprovadas entram sempre no contexto, com prioridade, para o
erro não se repetir. O botão **Revisar memória** junta duplicados,
atualiza `memoria/resumo.md` e deixa backup datado + log da
consolidação — nada aprovado some sem registro. Detalhes em
[`docs/aprendizado.md`](docs/aprendizado.md). Testes sem Ollama:
`python programa/teste_aprendizado.py`.

## Personalizando

1. Edite `personalidade/personalidade.md`: nome, jeito de falar e regras
   da sua assistente. O arquivo incluído é um exemplo fictício.
2. Edite `memoria/memoria.md`: fatos, preferências e combinados que ela
   deve lembrar. O arquivo incluído é um exemplo fictício.
3. Adicione skills em `skills/`: guias em Markdown do que ela sabe fazer,
   registrados em `skills/INDICE.md`. Há uma skill de exemplo incluída.
4. Ajuste modelo, endereço do Ollama e temperatura em
   `programa/config.json` (veja `programa/config.example.json`).

## Roadmap e integrações opcionais

Projetos abertos já prontos podem ser aproveitados como integrações,
avaliados um por um e respeitando a licença de cada um — sem embutir
código de terceiros neste pacote:

- **Letta** (Apache 2.0): núcleo de memória futuro recomendado.
- **Mem0** (Apache 2.0): camada de memória alternativa.
- **Open WebUI** (licença própria): interface gráfica opcional.
- **Khoj** (AGPL-3.0): apenas referência; nada de copiar código dele sem
  tratar a licença antes.

Detalhes e regras de adoção em
[`docs/integracoes.md`](docs/integracoes.md).

## Privacidade

- Seus arquivos pessoais de memória e personalidade **não** devem ser
  publicados. O `.gitignore` já bloqueia segredos e pastas de dados
  locais, mas confira sempre antes de subir qualquer coisa para um
  repositório público.
- Senhas, tokens e chaves de API nunca entram no Git, nem em repositório
  privado.

## Licença

Código sob licença MIT — veja o arquivo `LICENSE`.

## Telegram (conversar pelo celular)

1. No Telegram, fale com o **@BotFather**, crie um bot com `/newbot` e copie o token.
   **Token colado em qualquer chat deve ser considerado exposto**: revogue com
   `/revoke` no BotFather, gere um novo e nunca cole o novo em chat nenhum.
2. Cole o token **só no seu computador**, em `programa/telegram_token.txt`
   (arquivo local ignorado pelo Git) ou na variável de ambiente
   `TELEGRAM_BOT_TOKEN`. Nunca coloque token no código nem no GitHub.
3. Ligue com dois cliques em `iniciar_telegram.pyw` (sem janela; não inicia
   com o Windows). Mande uma mensagem ao bot: ele responde informando o seu
   `chat_id`. Coloque esse número em `telegram_chat_id` no
   `programa/config.json` — vale sem reiniciar, a config é relida a cada
   mensagem. Só esse chat conversa; os outros são ignorados.
4. Para desligar, dois cliques em `parar_telegram.pyw`.
   O PC precisa estar ligado, com Ollama rodando, para o bot responder.

**Se o bot ficar mudo:** confira `telegram/status.txt` — ele grava um
heartbeat com horário e o `@username` do bot a cada ciclo (confirme que é
o bot certo que você está chamando no Telegram). Erros ficam em
`telegram/erro.txt`, sem o token: token vazio/inválido/revogado aparece
escrito lá. Status com mais de 90 segundos significa processo morto;
nesse caso `iniciar_tudo.pyw`/`iniciar_telegram.pyw` relançam o bot
sozinhos. O bot é instância única (`telegram/bot.lock.json` com PID +
heartbeat): segunda cópia encerra sozinha e `parar_tudo.pyw` encerra
todas em poucos segundos. Para reiniciar na mão: `parar_tudo.pyw`,
esperar ~10 segundos e `iniciar_tudo.pyw`.

## Ligar tudo de uma vez (ponte + Telegram)

Dois cliques em `iniciar_tudo.pyw` ligam a ponte por arquivos e o bot do
Telegram juntos, em segundo plano, sem janela e sem roubar foco. Se algum
já estiver rodando, ele não é duplicado. Não inicia com o Windows.
Dois cliques em `parar_tudo.pyw` desligam os dois.

A ponte sozinha: `iniciar_ponte.pyw` / `parar_ponte.pyw` — a pergunta vai
em `ponte/pergunta.txt` e a resposta cai em `ponte/resposta.txt`.

Se o Ollama não estiver respondendo ao ligar, o aviso fica registrado em
`status_tudo.txt` (nada abre na tela) e os dois sobem mesmo assim, passando
a responder quando o Ollama abrir.

## Painel visual (ver o que está acontecendo)

Dois cliques em `painel.pyw` **na pasta principal do projeto** (não na
cópia pública, que não tem token nem memória pessoal) abrem uma janela simples mostrando, com
bolinha verde/vermelha, se o Ollama, a ponte e o bot do Telegram estão
ligados, qual modelo está configurado e as últimas linhas de registro
(atualiza sozinho a cada poucos segundos). Botões grandes: **Ligar
tudo**, **Desligar tudo** e **Testar conversa** (pergunta de teste ao
núcleo local, sem passar pelo Telegram). Fechar o painel não desliga o
bot nem a ponte, e o painel não inicia com o Windows. O painel mostra
a pasta do projeto e avisa "sem token nesta pasta" se
`programa/telegram_token.txt` não existir ali — sinal de que ele foi
aberto da pasta errada. Todos os caminhos são resolvidos a partir da
pasta do projeto, nunca da pasta de trabalho atual.
