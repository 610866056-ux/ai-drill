CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS signal_sources (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    base_url TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'public_web',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (name, base_url)
);

CREATE TABLE IF NOT EXISTS signal_items (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES signal_sources(id) ON DELETE CASCADE,
    external_id TEXT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    url TEXT NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS clusters (
    id BIGSERIAL PRIMARY KEY,
    niche TEXT NOT NULL,
    cluster_key TEXT NOT NULL,
    label TEXT NOT NULL,
    pain_summary TEXT NOT NULL,
    evidence_count INTEGER NOT NULL DEFAULT 0,
    evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (niche, cluster_key)
);

CREATE TABLE IF NOT EXISTS opportunities (
    id BIGSERIAL PRIMARY KEY,
    niche TEXT NOT NULL,
    cluster_id BIGINT REFERENCES clusters(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    pain_statement TEXT NOT NULL,
    promise TEXT NOT NULL,
    score_total NUMERIC(6,2) NOT NULL,
    score_components JSONB NOT NULL DEFAULT '{}'::jsonb,
    status TEXT NOT NULL DEFAULT 'pending_review',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS offers (
    id BIGSERIAL PRIMARY KEY,
    opportunity_id BIGINT REFERENCES opportunities(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    pricing_ladder JSONB NOT NULL DEFAULT '[]'::jsonb,
    scope TEXT NOT NULL DEFAULT '',
    exclusions TEXT NOT NULL DEFAULT '',
    cta TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leads (
    id BIGSERIAL PRIMARY KEY,
    campaign_id BIGINT,
    channel TEXT NOT NULL,
    contact_name TEXT NOT NULL DEFAULT '',
    contact_identifier TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    fit_score NUMERIC(6,2) NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'discovered',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS campaigns (
    id BIGSERIAL PRIMARY KEY,
    offer_id BIGINT REFERENCES offers(id) ON DELETE SET NULL,
    channel TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    cadence JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    offer_id BIGINT REFERENCES offers(id) ON DELETE SET NULL,
    client_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    intake_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS deliverables (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT REFERENCES orders(id) ON DELETE CASCADE,
    artifact_type TEXT NOT NULL,
    content_markdown TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS prompt_versions (
    id BIGSERIAL PRIMARY KEY,
    prompt_key TEXT NOT NULL,
    version TEXT NOT NULL,
    body TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (prompt_key, version)
);

CREATE TABLE IF NOT EXISTS eval_results (
    id BIGSERIAL PRIMARY KEY,
    workflow_name TEXT NOT NULL,
    prompt_version_id BIGINT REFERENCES prompt_versions(id) ON DELETE SET NULL,
    score NUMERIC(6,2) NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS prompt_promotion_events (
    id BIGSERIAL PRIMARY KEY,
    prompt_key TEXT NOT NULL,
    decision TEXT NOT NULL DEFAULT 'promoted',
    from_prompt_version_id BIGINT REFERENCES prompt_versions(id) ON DELETE SET NULL,
    to_prompt_version_id BIGINT REFERENCES prompt_versions(id) ON DELETE SET NULL,
    reason TEXT NOT NULL DEFAULT '',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE campaigns
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE leads
    ADD COLUMN IF NOT EXISTS campaign_id BIGINT;

ALTER TABLE leads
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'discovered';

ALTER TABLE leads
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_leads_campaign_id'
    ) THEN
        ALTER TABLE leads
            ADD CONSTRAINT fk_leads_campaign_id
            FOREIGN KEY (campaign_id)
            REFERENCES campaigns(id)
            ON DELETE SET NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_opportunities_status_created
    ON opportunities (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_signal_items_collected
    ON signal_items (collected_at DESC);

CREATE INDEX IF NOT EXISTS idx_prompt_promotion_events_key_created
    ON prompt_promotion_events (prompt_key, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_leads_status_created
    ON leads (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_status_created
    ON orders (status, created_at DESC);
