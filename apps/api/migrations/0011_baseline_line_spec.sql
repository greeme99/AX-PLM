BEGIN;

ALTER TABLE bom_baseline_lines
    ADD COLUMN IF NOT EXISTS reference_designators text,
    ADD COLUMN IF NOT EXISTS effective_from timestamptz,
    ADD COLUMN IF NOT EXISTS effective_to timestamptz,
    ADD COLUMN IF NOT EXISTS spec_recorded boolean NOT NULL DEFAULT false;

INSERT INTO schema_migrations(version) VALUES ('0011_baseline_line_spec');

COMMIT;
