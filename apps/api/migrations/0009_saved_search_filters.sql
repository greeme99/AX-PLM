BEGIN;

ALTER TABLE saved_searches
    ADD COLUMN filters jsonb NOT NULL DEFAULT '{}'::jsonb;

INSERT INTO schema_migrations(version) VALUES ('0009_saved_search_filters');

COMMIT;
