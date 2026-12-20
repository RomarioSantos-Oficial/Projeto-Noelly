# Aprendizado próprio (sistema implementado)

> Documento do sistema como foi implementado em 2026-12-19, incluindo
> a pesquisa/comparação com projetos prontos de memória e aprendizado
> local (seção final).

## Ideia central

A assistente **aprende com o uso, mas nunca sozinha**: tudo que ela
detecta na conversa vira item **pendente de revisão**. Só vira memória
permanente depois da aprovação da pessoa no painel. Custo zero, só
biblioteca padrão do Python, nenhum modelo extra.

## Detecção automática (`programa/aprendizado.py`)

Vale para terminal, ponte e Telegram, porque os três passam pelo
mesmo núcleo (`responder()`), que chama a detecção guardando a origem
(`terminal` / `ponte` / `telegram`). Sem precisar dizer "lembra que"
(que continua funcionando):

- **Correção** — "errado", "não é assim", "na verdade...", "você
  errou", "para de...", "o certo é...". Categoria sugerida: `correcoes`.
- **Ensinamento novo** — "eu gosto de...", "eu prefiro...", "meu
  projeto é...", "eu moro...", "meu nome é...". Categoria sugerida
  conforme o conteúdo: `preferencias`, `projetos` ou `sobre-ele`.
- **Preferência repetida** — mesmo tema de preferência aparecendo 2+
  vezes no histórico: a repetição reforça o item pendente
  (contador de ocorrências) em vez de duplicar.

Perguntas e conversa comum não viram aprendizado.

### Nunca guarda segredo

Frase contendo senha/token/chave/código (ou com cara de credencial:
sequência longa misturando letras e números, formato de token de bot)
**não é registrada** — nem como pendente.

## Pendentes

Em `aprendizado-pendente/` (fora do Git):

- `pendentes.jsonl` — estruturado: `id`, `data`, `categoria`, `tipo`,
  `texto`, `origem`, `ocorrencias`, `status`. Fácil de listar por
  programa.
- `pendentes.md` — o mesmo, legível para humanos.
- `decisoes.jsonl` — registro de aprovações e descartes. Item
  descartado não volta a ser sugerido.

Pendentes antigos só em `pendentes.md` (formato anterior) são
importados automaticamente para a lista.

## Revisão no painel (`painel.pyw`, aba Aprendizados)

- Lista os pendentes com **contagem** (também no título da aba).
- **Aprovar selecionado** / **Descartar selecionado**, com detalhe do
  item (data, categoria, tipo, origem, ocorrências).
- **Revisar memória** — consolidação (abaixo).

## Aprovação → memória organizada

Aprovar grava o item em `memoria/aprendidos-<categoria>.md`
(`aprendidos-sobre-ele.md`, `aprendidos-projetos.md`,
`aprendidos-preferencias.md`, `aprendidos-correcoes.md`). Como a busca
de memória existente lê todos os `memoria/*.md`, os aprovados passam
a aparecer nas respostas sem mudar a busca.

**Correções aprovadas** têm prioridade: entram sempre no contexto,
numa seção própria ("não repita estes erros"), antes do resumo.

## Consolidação ("Revisar memória")

- Junta itens duplicados/parecidos nos arquivos de aprendidos,
  mantendo a versão mais completa.
- Atualiza a seção "Aprendizados aprovados" de `memoria/resumo.md`
  (cria o arquivo se não existir; o restante do resumo fica intacto).
- **Sem perda**: antes de mexer, backup datado em
  `memoria/backup-consolidacao-<data-hora>/`; ao final, log em
  `memoria/consolidacao.log.md` listando cada item juntado e em qual
  ele foi juntado.

## Testes

`programa/teste_aprendizado.py` (versão pública) roda com conversas
simuladas e modelo mockado, sem Ollama: detecção de correção,
ensinamento e preferência repetida, segredo recusado, pergunta não
ensina, aprovar/descartar, descartado não volta, correção aprovada no
contexto, busca enxergando aprendidos, consolidação sem perda
(backup + log + resumo) e as funções da aba do painel.

## Pesquisa: projetos prontos de memória/aprendizado (dez/2026)

Pesquisa feita em 19/12/2026 para um assistente local em Python só com
biblioteca padrão, modelo local pequeno via Ollama (ex.: `qwen3:8b`),
custo zero. Nada foi baixado ou instalado; foram lidas páginas e
repositórios públicos. Datas de release são as mais recentes
encontradas nessa data — esse ecossistema muda de forma a cada poucos
meses.

### Tabela comparativa resumida

| Projeto | O que é | Licença | Atividade (dez/2026) | Peso / encaixe local | Ideia aproveitável em código próprio |
|---|---|---|---|---|---|
| **Letta** (ex-MemGPT) | Harness de agente com estado: o agente reescreve a própria memória (Markdown versionado em git), consolidação em segundo plano ("dreaming") | Apache-2.0 (nome/logo fora) | Muito ativo, mas mudou de forma: servidor Python aposentado (0.16.8, mai/2026); produto atual é agente em TypeScript/Node | Adotar = trocar o programa próprio por ele; foco em modelos fortes de nuvem | **Muito**: memória em camadas, blocos editáveis, consolidação offline |
| **Mem0** | Camada de memória: `add` extrai fatos da conversa com LLM, `search` recupera antes da resposta | Apache-2.0 | Ativo: `mem0ai` 2.2.1 (set/2026); extração em 1 passada, só adiciona | Pacote + banco vetorial (Qdrant, normalmente Docker) + modelo de embedding; telemetria ligada por padrão; padrões apontam para nuvem | **Muito**: extração de fatos, busca-antes/adiciona-depois, deduplicação, escopos |
| **Graphiti** (motor do Zep) | Grafo de conhecimento temporal: fatos com janela de validade; fato contradito é invalidado, não apagado | Apache-2.0 (Zep, o serviço, é comercial/fechado) | Ativo: v0.31.2 (out/2026) | Banco de grafo servidor (Neo4j/FalkorDB); ~4–6 chamadas de LLM por episódio; exige saída estruturada confiável (modelo pequeno erra) | **Sim**: validade temporal, proveniência, nunca apagar |
| **Cognee** | Plataforma de memória: documentos/código/conversas viram grafo + índice vetorial; `remember/recall/forget/improve` | Apache-2.0 (complementos de produção pagos) | Muito ativo: v1.6.12 (dez/2026) | O mais pesado da categoria (~174 pacotes, ~1,2 GB); telemetria ligada por padrão; modelos locais médios falham no esquema estruturado dele | **Parcial**: o ciclo remember/recall/forget/improve e tipos definidos |
| **LangMem** (LangChain) | Primitivas: ferramentas de memória durante a conversa + gerenciador em segundo plano + otimizador de prompt | MIT | Envelhecendo: último release 0.0.30 (out/2025) | Puxa o ecossistema LangChain/LangGraph inteiro | **Sim**: tipos semântica/episódica/procedural; separar "durante" × "depois" |
| **Basic Memory** | Conhecimento em Markdown local (observações + links viram grafo), índice SQLite, servidor MCP | **AGPL-3.0 — só referência de ideia, não copiar código** | Ativo: v1.0.0 (out/2026) | Desenho leve, mas é servidor MCP para outros clientes, não biblioteca | **Sim, desenho mais próximo do ideal**: Markdown fonte da verdade, índice reconstruível |
| **Memary** | Memória inspirada em memória humana: grafo + fluxo com carimbo de tempo + frequência/recência | MIT | Parado desde out/2024 | Python ≤ 3.11, LlamaIndex, banco de grafo servidor | **Só a pontuação** por recência × frequência |
| **Khoj** | "Segundo cérebro": indexa notas/documentos e responde a partir deles | **AGPL-3.0 — só referência** | Desacelerando: nuvem fechou (abr/2026), último commit ago/2026 | Pesado: Docker Compose com ~5 contêineres; no Windows, via WSL2 | **Pouco**: confirma o valor de indexar os próprios arquivos |
| **Supermemory** | Motor de memória/contexto com perfil de usuário e esquecimento de fatos vencidos | **Motor fechado** (repositório MIT tem só SDKs/plugins) | Ativo | Binário local fechado, limite de documentos, telemetria por padrão | **Não integrar** (caixa-preta); ideias: perfil resumido, esquecimento programado |

### Licenças — leitura prática

- **Permissivas** (Apache-2.0/MIT: Letta, Mem0, Graphiti, Cognee,
  LangMem, Memary): permitiriam integrar ou até copiar código com
  atribuição — o problema delas não é licença, é **peso e encaixe**
  num programa local pequeno, sem custo e sem dependências.
- **AGPL** (Basic Memory, Khoj): usar só como referência de desenho;
  não copiar código para este projeto (que tem versão pública).
- **Fechado disfarçado de aberto** (Supermemory, Zep serviço): evitar
  dependência; o motor não pode ser lido nem corrigido.
- Benchmarks publicados pelos próprios fabricantes (LoCoMo,
  LongMemEval etc.) não são critério de escolha para um assistente
  pessoal local — cada um vence na própria tabela.

### Recomendação (adotada neste projeto)

**Não instalar nenhum framework inteiro.** Todos ou são pesados
(dezenas a centenas de pacotes, banco servidor, Docker), ou exigem
modelo forte para extração estruturada (um 8B local sofre nisso), ou
estão parados, ou têm o motor fechado. Em vez disso, as **ideias**
vencedoras foram integradas com **código próprio**, só biblioteca
padrão — é o sistema descrito nas seções acima:

1. **Memória em camadas** (Letta): núcleo sempre no contexto +
   aprendidos buscáveis + arquivo de longo prazo.
2. **Extração só adicionando, com aprovação** (Mem0 + LangMem
   "background"): o que é detectado vira pendente; só entra na
   memória após revisão — protege contra alucinação de modelo
   pequeno gravando "fato" falso, risco que os frameworks grandes
   mitigam com modelo forte.
3. **Nunca apagar sem registro** (Graphiti): descartes e
   consolidações ficam registrados, com backup antes de mexer.
4. **Markdown como fonte da verdade** (ideia do Basic Memory):
   humano e assistente leem/editam os mesmos arquivos; qualquer
   índice é reconstruível.
5. **Tipos/categorias de memória** (LangMem): correções,
   preferências, projetos e sobre a pessoa, com correções tendo
   prioridade no contexto.
6. **Consolidação fora do caminho da conversa** (Letta "dreaming",
   Cognee "improve"): passo explícito ("Revisar memória") que funde
   duplicados e atualiza o resumo — nada rodando sozinho sem pedido.
7. **Reforço por repetição** (Memary): preferência repetida aumenta
   o contador de ocorrências em vez de duplicar.

### Passo futuro: embeddings locais via Ollama

Busca por significado é o próximo passo natural e também cabe sem
dependência: modelo pequeno de embedding no Ollama (ex.:
`nomic-embed-text`, ~274 MB, vetores de 768 dimensões) chamado via
`urllib`, vetores guardados como BLOB no SQLite e cosseno calculado
em Python puro — para milhares de memórias é rápido o bastante, sem
banco vetorial. Só depois que fatos + busca por palavras estiverem
funcionando bem; trocar de modelo de embedding exige reindexar tudo,
então o nome do modelo deve ficar guardado junto dos vetores.
Outras ideias futuras: detecção com o próprio modelo local
(classificar a frase), validade temporal explícita nos fatos
(`valido_de`/`valido_ate`), expiração de pendentes antigos e
categorias novas.

### O que não fazer

- Não copiar código AGPL (Basic Memory, Khoj) para o projeto.
- Não depender de motor fechado (Supermemory, Zep serviço) para a
  memória pessoal.
- Não deixar extração automática gravar fato sem aprovação enquanto
  o modelo for pequeno e local.
- Não ligar telemetria de nenhum pacote; se um dia algo for
  instalado, desligar a telemetria antes do primeiro uso (Mem0,
  Graphiti, Cognee e Supermemory ligam por padrão, segundo as fontes
  consultadas).

### Fontes principais

- Letta: https://aiagentmemory.org/articles/letta-ai-guide/
- Mem0: https://aiagentmemory.org/articles/mem0-memory/
- Graphiti: https://github.com/getzep/graphiti
- Cognee: https://github.com/topoteretes/cognee
- LangMem: https://github.com/langchain-ai/langmem
- Basic Memory: https://docs.basicmemory.com/reference/technical-information
- Memary: https://github.com/kingjulio8238/Memary
- Khoj: https://openbotlist.com/tools/khoj/
- Supermemory: https://github.com/supermemoryai/supermemory
- Embeddings locais com SQLite: https://blog.gyaanstack.com/local-rag-with-ollama/
