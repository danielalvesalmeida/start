# MultiPost AI — Arquitetura

> Camada de publicação e orquestração para agentes de IA.
> Recebe conteúdo de múltiplos agentes → padroniza → revisa → agenda → publica
> em N redes → mede desempenho → devolve aprendizado aos agentes.

Este documento é a fonte de verdade da **Etapa 1 (Arquitetura)** e **Etapa 2
(Diagrama de módulos)**. As demais etapas (código, banco, workers, dashboard)
referenciam as decisões tomadas aqui.

---

## 1. Princípios

- **Clean / Hexagonal + DDD.** O núcleo de domínio não conhece FastAPI, Redis,
  Postgres nem as APIs das redes sociais. Tudo entra e sai por **ports**
  (interfaces) implementadas por **adapters**.
- **Event-Driven.** Cada etapa do pipeline emite um evento; a próxima reage.
  Isso permite reprocessar, auditar e escalar cada estágio isoladamente.
- **Idempotência.** Todo comando de publicação carrega uma `idempotency_key`.
  Reentrega de fila nunca gera post duplicado.
- **Multi-tenant desde o dia 1.** `workspace_id` está em toda tabela e em toda
  mensagem de fila. Isolamento lógico agora, físico (schema/DB por tenant) quando
  o volume exigir.
- **Conectores desacoplados.** Cada rede social é um plugin que implementa uma
  interface única. Adicionar uma rede não toca no núcleo.

---

## 2. Fluxo de ponta a ponta

```mermaid
flowchart TD
    A[Agente de IA<br/>Claude · GPT · Gemini · Ollama · CrewAI] -->|REST · Webhook · MCP · CLI · SDK| GW(Gateway / Ingestão)
    GW --> N[Normalizador<br/>ContentDraft canônico]
    N --> Q1{{Fila: content.normalized}}
    Q1 --> RV[IA Revisora<br/>gramática · marca · SEO · spam]
    RV --> ST[IA Estratégica<br/>rede · horário · formato · hashtags]
    ST --> SCH[Scheduler<br/>imediato · agendado · recorrente · campanha]
    SCH --> Q2{{Fila: publish.due}}
    Q2 --> PUB[Publisher<br/>conector por rede]
    PUB -->|sucesso| AN[Analytics Collector]
    PUB -->|falha| DLQ[(Dead Letter Queue<br/>+ retry backoff)]
    AN --> LRN[Camada de Aprendizado<br/>knowledge base]
    LRN -->|feedback| A
    ORCH[Orquestrador de Negócios] -.dispara.-> A
```

O **Orquestrador de Negócios** (seção 5) fecha o ciclo: ele não só publica, mas
dispara os agentes que *produzem* o conteúdo e outros processos de negócio
(pesquisa, copy, design, precificação, atendimento).

---

## 3. Componentes

```mermaid
flowchart LR
    subgraph Edge
      TRAEFIK[Traefik / Cloudflare<br/>TLS · rate limit · WAF]
    end
    subgraph Core["Gateway (FastAPI)"]
      API[REST API + Webhooks]
      MCP[MCP Server]
      AUTH[Auth · RBAC · API Keys]
    end
    subgraph Async["Workers (Python)"]
      WN[normalize] --> WR[review] --> WS[strategy] --> WSC[schedule] --> WP[publish] --> WA[analytics]
    end
    subgraph Data
      PG[(PostgreSQL)]
      RD[(Redis · filas + cache)]
      OBJ[(Object Storage<br/>assets)]
    end
    subgraph UI
      NEXT[Next.js Dashboard]
    end
    TRAEFIK --> API & NEXT
    API --> RD & PG & OBJ
    MCP --> RD
    Async --> PG & RD & OBJ
    NEXT --> API
```

### Módulos (mapa para pastas)

| # | Módulo | Responsabilidade | Pasta |
|---|--------|------------------|-------|
| 1 | **Gateway** | Ingestão via REST/Webhook/MCP/CLI/SDK; auth; rate limit | `services/gateway` |
| 2 | **Normalizador** | Converte qualquer payload no `ContentDraft` canônico | `gateway/app/domain/normalizer` |
| 3 | **IA Revisora** | Gramática, tom, marca, SEO, spam, duplicidade | `worker` (`review`) |
| 4 | **IA Estratégica** | Melhor rede/horário/formato/hashtags, cross-post | `worker` (`strategy`) |
| 5 | **Scheduler** | Imediato, agendado, recorrente, campanha, dependências | `worker` (`schedule`) |
| 6 | **Publisher** | Conectores desacoplados por rede | `worker/app/connectors` |
| 7 | **Analytics** | Coleta métricas por post e consolida | `worker` (`analytics`) |
| 8 | **Aprendizado** | Knowledge base + feedback aos agentes | `worker` (`learning`) |
| 9 | **Orquestrador de Negócios** | Dispara agentes de pesquisa/copy/design/preço/CX | `services/orchestrator` (roadmap) |

---

## 4. Portas & Adaptadores (Hexagonal)

O núcleo define **ports**; a infraestrutura fornece **adapters**. Trocar Redis
por SQS, ou Postgres por outra store, é trocar um adapter — o domínio não muda.

| Port (interface) | Adapter hoje | Alternativas |
|------------------|--------------|--------------|
| `QueuePort` | Redis Streams | SQS, RabbitMQ, Kafka |
| `ContentRepositoryPort` | Postgres | qualquer SQL |
| `AssetStoragePort` | S3-compatível | R2, GCS |
| `AIReviewerPort` | Claude (Messages API) | GPT, Gemini, Ollama |
| `SocialConnectorPort` | 1 por rede | — |
| `ClockPort` | relógio do sistema | fake nos testes |

Contrato do conector de rede (item 6 do seu prompt):

```python
class SocialConnectorPort(Protocol):
    async def authenticate(self, creds: Credentials) -> Session: ...
    async def publish(self, post: PreparedPost) -> PublishResult: ...
    async def update(self, external_id: str, post: PreparedPost) -> PublishResult: ...
    async def delete(self, external_id: str) -> None: ...
    async def get_status(self, external_id: str) -> PostStatus: ...
    async def get_analytics(self, external_id: str) -> Analytics: ...
    # retry é política do worker (backoff + DLQ), não do conector.
```

---

## 5. Módulo Orquestrador de Negócios

Transforma a plataforma de "publicador" em "infraestrutura de automação de
empresas". Um **objetivo de negócio** entra e é decomposto em uma DAG de tarefas
delegadas a agentes especializados; a saída de conteúdo alimenta o mesmo pipeline
de publicação descrito acima.

```mermaid
flowchart TD
    OBJ[Objetivo de negócio<br/>&quot;lançar coleção X na próxima semana&quot;] --> PLAN[Planner<br/>decompõe em DAG]
    PLAN --> R[Agente Pesquisa]
    PLAN --> C[Agente Copywriting]
    PLAN --> D[Agente Design]
    PLAN --> P[Agente Precificação]
    R & C & D & P --> ASSEMBLE[Montagem de campanha]
    ASSEMBLE --> GW[Gateway MultiPost]
    GW --> PUBLISH[Pipeline de publicação]
    PUBLISH --> CX[Agente Atendimento<br/>responde comentários/DMs]
    CX --> LRN[Aprendizado]
```

Agentes de negócio (roadmap, cada um é um plugin com a mesma interface de tarefa):
Pesquisa · Copywriting · Design · Autenticação/Verificação · Precificação ·
Atendimento (CX). Todos rodam como jobs na mesma malha de filas/workers, então
herdam retry, DLQ, observabilidade e RBAC de graça.

---

## 6. Confiabilidade

- **Retry com backoff exponencial** por estágio (2s, 4s, 8s, 16s…), máximo
  configurável por conector.
- **Dead Letter Queue** por fila; um job só vai pra DLQ após esgotar retries.
  Reprocessamento manual pelo dashboard.
- **Idempotência**: `idempotency_key = hash(workspace, agent, content, target)`.
- **Outbox pattern**: mudança de estado + publicação de evento na mesma
  transação, evitando "salvou mas não enfileirou".
- **Observabilidade**: logs estruturados (JSON), métricas Prometheus por estágio,
  tracing OpenTelemetry no caminho ingest→publish.

---

## 7. Escala (alvos do prompt)

100 agentes · 10.000 posts/dia (~7 posts/min, picos ~50/min) · múltiplas marcas.

- Workers **stateless e horizontais** — escala por réplica, uma por estágio.
- Redis Streams com **consumer groups** → paralelismo sem perder ordem por chave.
- Postgres com read replicas para analytics; particionamento por tempo em
  `analytics` e `events`.
- Cache de credenciais/estratégia no Redis para não bater no Postgres a cada job.
- Rate limit por conector respeitando os limites de cada rede (o gargalo real
  não é a nossa infra, são as APIs das plataformas).

Ver `docs/ROADMAP.md` para a evolução MVP → SaaS enterprise.
