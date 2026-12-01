BEGIN;

ALTER TABLE bom_baseline_lines
    ADD COLUMN IF NOT EXISTS alternate_group varchar(100),
    ADD COLUMN IF NOT EXISTS alternate_priority integer NOT NULL DEFAULT 0 CHECK (alternate_priority >= 0);

INSERT INTO schema_migrations(version) VALUES ('0007_baseline_alternates');

COMMIT;
