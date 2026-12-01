BEGIN;

ALTER TABLE bom_lines
    ADD COLUMN alternate_group varchar(100),
    ADD COLUMN alternate_priority integer NOT NULL DEFAULT 0 CHECK (alternate_priority >= 0);

CREATE INDEX ix_bom_lines_alternate_group
    ON bom_lines(parent_revision_id, alternate_group)
    WHERE alternate_group IS NOT NULL;

INSERT INTO schema_migrations(version) VALUES ('0006_bom_alternate_groups');

COMMIT;
