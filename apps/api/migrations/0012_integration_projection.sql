BEGIN;

ALTER TABLE integration_deliveries
    DROP CONSTRAINT IF EXISTS integration_deliveries_status_check,
    ADD CONSTRAINT integration_deliveries_status_check
        CHECK (status IN ('APPLIED', 'REJECTED', 'FAILED')),
    ADD COLUMN IF NOT EXISTS projection jsonb,
    ADD COLUMN IF NOT EXISTS attempts integer NOT NULL DEFAULT 1 CHECK (attempts >= 1),
    ADD COLUMN IF NOT EXISTS last_error varchar(200),
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP;

INSERT INTO schema_migrations(version) VALUES ('0012_integration_projection');

COMMIT;
