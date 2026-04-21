-- FinComply Database Initialization
-- Run order: extensions → functions → tables → indexes → triggers

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ─── Trigger: deny mutations on regulatory records ────────────────────────────
CREATE OR REPLACE FUNCTION deny_mutation()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Mutation of regulatory records is prohibited (SEC Rule 17a-4). Record: %', OLD.id;
END;
$$;

-- ─── Tables ──────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS users (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username    TEXT UNIQUE NOT NULL,
    email       TEXT UNIQUE NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('admin','supervisor','senior_analyst','analyst','cco','auditor','examiner')),
    desk        TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT true,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS playbooks (
    id                   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_class_id   INTEGER UNIQUE NOT NULL,
    class_name           TEXT NOT NULL,
    rule_citation        TEXT NOT NULL,
    authorization_tier   TEXT NOT NULL CHECK (authorization_tier IN ('PLAYBOOK_ELIGIBLE','SUPERVISOR_REQUIRED')),
    investigation_steps  JSONB NOT NULL DEFAULT '[]',
    correction_template  JSONB NOT NULL DEFAULT '{}',
    wsp_evidence_template JSONB NOT NULL DEFAULT '{}',
    version              INTEGER NOT NULL DEFAULT 1,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS feedback_files (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    filename            TEXT NOT NULL,
    file_hash_sha256    TEXT UNIQUE NOT NULL,
    minio_path          TEXT,
    event_count         INTEGER NOT NULL DEFAULT 0,
    processed_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status              TEXT NOT NULL DEFAULT 'processed' CHECK (status IN ('processing','processed','failed'))
);

CREATE TABLE IF NOT EXISTS exceptions (
    id                   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_class_id   INTEGER NOT NULL,
    class_name           TEXT NOT NULL,
    rule_citation        TEXT NOT NULL,
    authorization_tier   TEXT NOT NULL CHECK (authorization_tier IN ('PLAYBOOK_ELIGIBLE','SUPERVISOR_REQUIRED')),
    severity             TEXT NOT NULL CHECK (severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    state                TEXT NOT NULL DEFAULT 'INGESTED' CHECK (state IN (
        'INGESTED','PLANNING','EXECUTING','EVALUATING',
        'ANALYST_QUEUE','SUPERVISOR_QUEUE','REWORK','AGENT_FAILED',
        'APPROVED','REJECTED','SUBMITTED','CONFIRMED','RESUBMIT_FAILED','CLOSED'
    )),
    event_id             TEXT NOT NULL,
    parent_order_id      TEXT,
    symbol               TEXT,
    field_name           TEXT,
    expected_value       TEXT,
    actual_value         TEXT,
    raw_event            JSONB NOT NULL DEFAULT '{}',
    proposed_correction  JSONB,
    override_notes       TEXT,
    feedback_file_id     UUID REFERENCES feedback_files(id),
    assigned_to          UUID REFERENCES users(id),
    loop_count           INTEGER NOT NULL DEFAULT 0,
    rework_reason        TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_exceptions_state         ON exceptions(state);
CREATE INDEX IF NOT EXISTS idx_exceptions_severity      ON exceptions(severity);
CREATE INDEX IF NOT EXISTS idx_exceptions_class_id      ON exceptions(exception_class_id);
CREATE INDEX IF NOT EXISTS idx_exceptions_created_at    ON exceptions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_exceptions_assigned_to   ON exceptions(assigned_to);
CREATE INDEX IF NOT EXISTS idx_exceptions_event_id      ON exceptions(event_id);

CREATE TABLE IF NOT EXISTS agent_plans (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_id    UUID NOT NULL REFERENCES exceptions(id),
    loop_iteration  INTEGER NOT NULL DEFAULT 1,
    model           TEXT NOT NULL,
    plan_json       JSONB NOT NULL,
    input_tokens    INTEGER,
    output_tokens   INTEGER,
    cache_read_tokens INTEGER,
    latency_ms      INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_plans_exception ON agent_plans(exception_id);

CREATE TABLE IF NOT EXISTS agent_executions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_id    UUID NOT NULL REFERENCES exceptions(id),
    plan_id         UUID REFERENCES agent_plans(id),
    loop_iteration  INTEGER NOT NULL DEFAULT 1,
    model           TEXT NOT NULL,
    tool_calls      JSONB NOT NULL DEFAULT '[]',
    evidence_bundle JSONB NOT NULL DEFAULT '{}',
    input_tokens    INTEGER,
    output_tokens   INTEGER,
    cache_read_tokens INTEGER,
    latency_ms      INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_executions_exception ON agent_executions(exception_id);

CREATE TABLE IF NOT EXISTS agent_evaluations (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_id      UUID NOT NULL REFERENCES exceptions(id),
    execution_id      UUID REFERENCES agent_executions(id),
    loop_iteration    INTEGER NOT NULL DEFAULT 1,
    model             TEXT NOT NULL,
    verdict           TEXT NOT NULL CHECK (verdict IN ('READY_FOR_HUMAN','NEEDS_REWORK','AGENT_FAILED')),
    confidence_score  NUMERIC(5,4),
    rework_reason     TEXT,
    evaluation_json   JSONB NOT NULL DEFAULT '{}',
    input_tokens      INTEGER,
    output_tokens     INTEGER,
    latency_ms        INTEGER,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_evaluations_exception ON agent_evaluations(exception_id);

CREATE TABLE IF NOT EXISTS wsp_records (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exception_id        UUID NOT NULL REFERENCES exceptions(id),
    rule_cited          TEXT NOT NULL,
    reviewer_id         UUID NOT NULL REFERENCES users(id),
    reviewer_role       TEXT NOT NULL CHECK (reviewer_role IN ('analyst','senior_analyst','supervisor','cco','admin')),
    review_timestamp    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    disposition         TEXT NOT NULL CHECK (disposition IN ('APPROVED','REJECTED','OVERRIDE')),
    agent_trace_hash    TEXT NOT NULL,
    dse_trace_hash      TEXT NOT NULL,
    hash_chain_prev     TEXT NOT NULL,
    record_hash         TEXT NOT NULL,
    corpus_version      TEXT NOT NULL DEFAULT '1.0.0',
    override_notes      TEXT,
    wsp_json            JSONB NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_wsp_records_exception ON wsp_records(exception_id);
CREATE INDEX IF NOT EXISTS idx_wsp_records_reviewer  ON wsp_records(reviewer_id);
CREATE INDEX IF NOT EXISTS idx_wsp_records_created   ON wsp_records(review_timestamp DESC);

CREATE TRIGGER wsp_records_no_update
    BEFORE UPDATE OR DELETE ON wsp_records
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

CREATE TABLE IF NOT EXISTS rag_documents (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source      TEXT NOT NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL,
    embedding   vector(1024),
    metadata    JSONB NOT NULL DEFAULT '{}',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rag_docs_source ON rag_documents(source);

CREATE TABLE IF NOT EXISTS rag_change_proposals (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_url      TEXT NOT NULL,
    detected_change TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED')),
    reviewed_by     UUID REFERENCES users(id),
    reviewed_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_events (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    actor_id    UUID REFERENCES users(id),
    action      TEXT NOT NULL,
    resource    TEXT NOT NULL,
    resource_id TEXT,
    detail      JSONB NOT NULL DEFAULT '{}',
    ip_address  TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_events_actor    ON audit_events(actor_id);
CREATE INDEX IF NOT EXISTS idx_audit_events_created  ON audit_events(created_at DESC);

CREATE TABLE IF NOT EXISTS error_rate_daily (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    date            DATE UNIQUE NOT NULL,
    total_events    INTEGER NOT NULL DEFAULT 0,
    error_count     INTEGER NOT NULL DEFAULT 0,
    error_rate      NUMERIC(8,6) NOT NULL DEFAULT 0,
    threshold_hit   BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS security_master (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    symbol      TEXT UNIQUE NOT NULL,
    cusip       TEXT,
    exchange    TEXT,
    tick_size   NUMERIC(10,4),
    lot_size    INTEGER,
    is_active   BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS clock_sync_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    device_id       TEXT NOT NULL,
    event_timestamp TIMESTAMPTZ NOT NULL,
    nist_timestamp  TIMESTAMPTZ NOT NULL,
    drift_ms        NUMERIC(10,3) NOT NULL,
    threshold_ms    NUMERIC(10,3) NOT NULL DEFAULT 50,
    is_outlier      BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS memory_versions (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    version     INTEGER NOT NULL DEFAULT 1,
    content     TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
