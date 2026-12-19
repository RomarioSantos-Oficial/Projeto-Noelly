# Integrações opcionais planejadas

Este projeto pode crescer usando projetos abertos já prontos, avaliados
**um por um** antes de adotar qualquer um. Nada de código de terceiros é
embutido neste pacote: as integrações futuras serão adaptadores próprios
que conversam com esses projetos, respeitando a licença de cada um.

## Candidatos

### Letta — núcleo de memória futuro (recomendado)

- Plataforma de agentes com memória avançada, que aprendem e se
  autoaperfeiçoam com o tempo.
- Licença: **Apache 2.0** — uso e modificação livres, mantendo os avisos
  de copyright e licença.
- Plano: avaliar como núcleo de memória de longo prazo, substituindo ou
  complementando a busca simples por palavras-chave atual.

### Mem0 — camada de memória alternativa

- Camada de memória de longo prazo para agentes de IA, muito usada.
- Licença: **Apache 2.0**.
- Plano: alternativa/complemento ao Letta, se a avaliação mostrar que
  encaixa melhor no uso pessoal e local.

### Open WebUI — interface opcional

- Interface de chat local que roda modelos via Ollama, com suporte a
  documentos e RAG.
- Licença: própria do projeto (baseada em BSD, com condições extras de
  marca) — verificar os termos atuais antes de redistribuir qualquer
  versão modificada.
- Plano: interface gráfica opcional por cima do mesmo cérebro local,
  sem mudar onde a memória mora.

### Khoj — apenas referência

- "Segundo cérebro" pessoal auto-hospedável, com agentes e automações.
- Licença: **AGPL-3.0** — código derivado distribuído ou oferecido como
  serviço em rede precisa ser aberto sob a mesma licença.
- Plano: usar só como referência de ideias e comparação. **Não copiar
  código do Khoj para este pacote** sem tratar a licença AGPL antes.

### SillyTavern — referência de persona

- Interface de chat de personagem, conhecida pelo sistema de cartões de
  personagem e lorebooks.
- Plano: referência para formatos de personalidade/memória plugáveis;
  avaliar licença e encaixe antes de qualquer integração.

## Regras de adoção

1. Avaliar um projeto por vez: licença, atividade, tamanho, qualidade em
   português e custo (a meta é gratuito e atualizado, custo mínimo).
2. Preferir adaptador próprio conversando por API a copiar código.
3. Se copiar ou adaptar código de terceiros, manter copyright, licença
   e avisos exigidos, e registrar a origem neste documento.
4. Skills e dados pessoais nunca entram na versão pública — só o código
   genérico e exemplos fictícios.
