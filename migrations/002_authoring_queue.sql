-- Incremental migration adding the runtime authoring queue table to existing PostgreSQL deployments.
CREATE TABLE IF NOT EXISTS hv_runtime_authoring_queue (
    norm_key TEXT PRIMARY KEY,
    sanitized_question TEXT NOT NULL,
    matched_question_id TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'chua_co_du_lieu',
    needed_document TEXT NOT NULL DEFAULT '',
    runtime_hits INTEGER NOT NULL DEFAULT 1,
    first_asked_at TEXT NOT NULL DEFAULT to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'),
    last_asked_at TEXT NOT NULL DEFAULT to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')
);
CREATE INDEX IF NOT EXISTS hv_runtime_authoring_queue_hits_idx
    ON hv_runtime_authoring_queue(runtime_hits DESC, last_asked_at DESC);
