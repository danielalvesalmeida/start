-- MultiPost AI — Esquema PostgreSQL (Etapa 4)
-- Multi-tenant por workspace_id. Requer Postgres 14+.
-- Convenções: chaves UUID, timestamps UTC, soft-context via workspaces.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- gen_random_uuid()

-- ---------------------------------------------------------------------------
-- Tenancy & identidade
-- ---------------------------------------------------------------------------
CREATE TABLE workspaces (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    plan        TEXT NOT NULL DEFAULT 'free',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    email         CITEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'member',  -- RBAC: owner|admin|member|viewer
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, email)
);

CREATE TABLE api_keys (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    key_hash      TEXT NOT NULL,          -- nunca armazenar em claro
    scopes        TEXT[] NOT NULL DEFAULT '{}',
    revoked_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agents (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,          -- Claude, GPT, Gemini, Ollama, CrewAI...
    provider      TEXT NOT NULL,
    config        JSONB NOT NULL DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE brands (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    voice         JSONB NOT NULL DEFAULT '{}',  -- tom, palavras proibidas, CTA padrão
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Plataformas & credenciais
-- ---------------------------------------------------------------------------
CREATE TABLE platforms (
    id      TEXT PRIMARY KEY,            -- 'instagram','linkedin','x','tiktok'...
    name    TEXT NOT NULL,
    kind    TEXT NOT NULL                -- social | blog | messaging | newsletter
);

CREATE TABLE credentials (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    brand_id      UUID REFERENCES brands(id) ON DELETE CASCADE,
    platform_id   TEXT NOT NULL REFERENCES platforms(id),
    -- segredos cifrados em repouso (envelope encryption); só o ciphertext aqui
    secret_ciphertext BYTEA NOT NULL,
    meta          JSONB NOT NULL DEFAULT '{}',
    expires_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Conteúdo
-- ---------------------------------------------------------------------------
CREATE TABLE assets (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    kind          TEXT NOT NULL,          -- image | video | doc
    url           TEXT NOT NULL,
    meta          JSONB NOT NULL DEFAULT '{}',  -- largura, duração, mime...
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Um "post" é o ContentDraft normalizado (fonte única antes do fan-out por rede)
CREATE TABLE posts (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    agent_id      UUID REFERENCES agents(id),
    brand_id      UUID REFERENCES brands(id),
    campaign_id   UUID,                   -- FK adicionada abaixo
    idempotency_key TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'ingested',
        -- ingested|normalized|reviewed|strategized|scheduled|publishing|published|failed
    -- Modelo canônico (Etapa 2 / Normalizador):
    title         TEXT,
    summary       TEXT,
    caption       TEXT,
    body          TEXT,
    hashtags      TEXT[] NOT NULL DEFAULT '{}',
    cta           TEXT,
    links         TEXT[] NOT NULL DEFAULT '{}',
    language      TEXT,
    category      TEXT,
    tags          TEXT[] NOT NULL DEFAULT '{}',
    persona       TEXT,
    objective     TEXT,
    priority      INT NOT NULL DEFAULT 5,
    asset_ids     UUID[] NOT NULL DEFAULT '{}',
    raw_payload   JSONB NOT NULL DEFAULT '{}',  -- entrada original do agente
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, idempotency_key)
);

CREATE TABLE campaigns (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    brand_id      UUID REFERENCES brands(id),
    name          TEXT NOT NULL,
    objective     TEXT,
    starts_at     TIMESTAMPTZ,
    ends_at       TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE posts
    ADD CONSTRAINT posts_campaign_fk
    FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE SET NULL;

-- Fan-out: uma linha por (post, plataforma) — o alvo concreto de publicação
CREATE TABLE schedules (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    post_id       UUID NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    platform_id   TEXT NOT NULL REFERENCES platforms(id),
    run_at        TIMESTAMPTZ NOT NULL,   -- imediato = now()
    recurrence    TEXT,                   -- cron ou NULL
    depends_on    UUID REFERENCES schedules(id),  -- dependência entre posts
    status        TEXT NOT NULL DEFAULT 'pending', -- pending|due|publishing|done|failed
    external_id   TEXT,                   -- id do post na rede, após publicar
    attempts      INT NOT NULL DEFAULT 0,
    prepared      JSONB NOT NULL DEFAULT '{}',  -- variante já adaptada à rede
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_schedules_due ON schedules (status, run_at);

-- ---------------------------------------------------------------------------
-- Analytics & aprendizado
-- ---------------------------------------------------------------------------
CREATE TABLE analytics (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    schedule_id   UUID NOT NULL REFERENCES schedules(id) ON DELETE CASCADE,
    collected_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    impressions   BIGINT,
    reach         BIGINT,
    clicks        BIGINT,
    likes         BIGINT,
    comments      BIGINT,
    shares        BIGINT,
    saves         BIGINT,
    ctr           NUMERIC,
    conversions   BIGINT,
    watch_time_s  BIGINT,
    raw           JSONB NOT NULL DEFAULT '{}'
) PARTITION BY RANGE (collected_at);
-- Exemplo de partição inicial (crie mensalmente via job de manutenção):
CREATE TABLE analytics_2026_08 PARTITION OF analytics
    FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');

CREATE TABLE feedback (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    agent_id      UUID REFERENCES agents(id),
    schedule_id   UUID REFERENCES schedules(id),
    signal        TEXT NOT NULL,          -- best_time|best_hashtags|winning_cta|style
    payload       JSONB NOT NULL DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai_suggestions (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    post_id       UUID REFERENCES posts(id) ON DELETE CASCADE,
    kind          TEXT NOT NULL,          -- best_time|platform|hashtags|title|thumbnail
    suggestion    JSONB NOT NULL,
    model         TEXT,
    tokens_in     INT,
    tokens_out    INT,
    cost_usd      NUMERIC,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Infra: jobs, filas, eventos, logs (auditoria & DLQ)
-- ---------------------------------------------------------------------------
CREATE TABLE jobs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    stage         TEXT NOT NULL,          -- normalize|review|strategy|schedule|publish|analytics
    ref_id        UUID,                   -- post_id ou schedule_id
    status        TEXT NOT NULL DEFAULT 'queued', -- queued|running|done|failed|dead
    attempts      INT NOT NULL DEFAULT 0,
    last_error    TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_jobs_stage_status ON jobs (stage, status);

-- Outbox pattern: eventos gravados na mesma transação da mudança de estado
CREATE TABLE events (
    id            BIGSERIAL PRIMARY KEY,
    workspace_id  UUID NOT NULL,
    topic         TEXT NOT NULL,          -- content.normalized, publish.due...
    payload       JSONB NOT NULL,
    published     BOOLEAN NOT NULL DEFAULT false,  -- relay marca após enviar à fila
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
) PARTITION BY RANGE (created_at);
CREATE TABLE events_2026_08 PARTITION OF events
    FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');
CREATE INDEX idx_events_unpublished ON events (published) WHERE published = false;

CREATE TABLE logs (
    id            BIGSERIAL PRIMARY KEY,
    workspace_id  UUID,
    level         TEXT NOT NULL,
    actor         TEXT,                   -- user:<id> | agent:<id> | system
    action        TEXT NOT NULL,          -- auditoria: quem fez o quê
    context       JSONB NOT NULL DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Seed mínimo de plataformas suportadas
INSERT INTO platforms (id, name, kind) VALUES
    ('instagram','Instagram','social'),
    ('facebook','Facebook','social'),
    ('threads','Threads','social'),
    ('linkedin','LinkedIn','social'),
    ('tiktok','TikTok','social'),
    ('youtube','YouTube','social'),
    ('pinterest','Pinterest','social'),
    ('x','Twitter/X','social'),
    ('telegram','Telegram','messaging'),
    ('whatsapp','WhatsApp','messaging'),
    ('wordpress','WordPress','blog'),
    ('ghost','Ghost','blog'),
    ('medium','Medium','blog'),
    ('newsletter','Newsletter','newsletter'),
    ('discord','Discord','messaging'),
    ('slack','Slack','messaging')
ON CONFLICT (id) DO NOTHING;
