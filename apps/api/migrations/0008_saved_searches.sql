BEGIN;

CREATE TABLE saved_searches (
    id varchar(36) PRIMARY KEY,
    owner_id varchar(200) NOT NULL,
    name varchar(100) NOT NULL,
    query varchar(200) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_saved_search_owner_name UNIQUE(owner_id, name)
);
CREATE INDEX ix_saved_searches_owner ON saved_searches(owner_id);

INSERT INTO schema_migrations(version) VALUES ('0008_saved_searches');

COMMIT;
