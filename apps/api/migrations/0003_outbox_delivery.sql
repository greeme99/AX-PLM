BEGIN;

ALTER TABLE outbox_events
    ADD COLUMN attempt_count integer NOT NULL DEFAULT 0,
    ADD COLUMN next_attempt_at timestamptz,
    ADD COLUMN last_error text,
    ADD COLUMN dead_lettered_at timestamptz;

CREATE INDEX ix_outbox_dispatch_ready
    ON outbox_events(next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_lettered_at IS NULL;

INSERT INTO schema_migrations(version) VALUES ('0003_outbox_delivery');

COMMIT;
