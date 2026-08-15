# Roadmap — MVP → SaaS Enterprise

Mapeamento das 13 entregas do briefing ao estado atual. Legenda:
✅ entregue neste commit · 🟡 esqueleto/contrato pronto · ⬜ planejado.

| # | Entrega | Estado | Onde |
|---|---------|--------|------|
| 1 | Arquitetura completa | ✅ | `docs/ARCHITECTURE.md` |
| 2 | Diagrama de módulos | ✅ | `docs/ARCHITECTURE.md` (mermaid) |
| 3 | Estrutura de pastas | ✅ | este repositório |
| 4 | Modelo de banco | ✅ | `infra/db/schema.sql` |
| 5 | APIs REST | 🟡 | `services/gateway` (`/v1/ingest` funcional) |
| 6 | Fluxos MCP | ⬜ | expor `/v1/ingest` como ferramenta MCP |
| 7 | Workers | 🟡 | `services/worker` (retry+DLQ+conectores prontos; estágios a plugar) |
| 8 | Scheduler | ⬜ | tabela `schedules` + loop de `run_at` |
| 9 | Dashboard | ⬜ | Next.js consumindo a REST |
| 10 | Integração Claude/GPT/Gemini/Ollama | 🟡 | `AIReviewerPort` (adapter Claude primeiro) |
| 11 | CI/CD | ✅ | `.github/workflows/ci.yml` |
| 12 | Plano de implantação | ✅ | `infra/docker` + seção abaixo |
| 13 | Orquestrador de Negócios | ⬜ | `services/orchestrator` (arquitetado em ARCHITECTURE §5) |

## Fases

**Fase 0 — Fundação (este commit).** Núcleo hexagonal, contrato canônico,
gateway idempotente rodando e testado, schema multi-tenant, retry/DLQ, CI.

**Fase 1 — MVP publicável.** Plugar os estágios do worker sobre Redis Streams;
adapter Postgres real; 1 conector de rede de verdade (LinkedIn ou Telegram — APIs
mais simples); scheduler de `run_at`. Meta: um post real sai de ponta a ponta.

**Fase 2 — Inteligência.** IA Revisora + Estratégica com adapter Claude;
`ai_suggestions` alimentando o dashboard; coleta de analytics e loop de feedback.

**Fase 3 — Produto.** Dashboard Next.js (calendário, filas, logs, custos de
token); MCP server; SDKs Python/JS; OAuth + RBAC completo.

**Fase 4 — Escala/Enterprise.** Multi-workspace/multi-cliente, particionamento
e read replicas, observabilidade (OTel/Prometheus), Orquestrador de Negócios com
agentes de pesquisa/copy/design/preço/CX, billing por consumo.

## Implantação

Dev: `docker compose -f infra/docker/docker-compose.yml up`.
Prod: imagens por serviço atrás de Traefik/Cloudflare (TLS, rate limit, WAF);
Postgres gerenciado + Redis gerenciado; workers escalam por réplica/estágio.

## Melhorias propostas (desempenho / custo / manutenção)

- **Custo de IA:** cachear sugestões de estratégia por (marca, categoria, rede) —
  conteúdo semelhante não precisa de nova chamada ao modelo. Roteamento de modelo
  por tarefa (Haiku para revisão barata, Opus só para estratégia).
- **Desempenho:** batch de coleta de analytics por rede (1 chamada para N posts)
  respeitando rate limits; índice parcial em `schedules(status,run_at)` já previsto.
- **Manutenção:** conectores como plugins com a mesma interface e testes de
  contrato compartilhados — cada rede nova herda a suíte.
