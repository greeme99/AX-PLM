BEGIN;

CREATE TABLE file_upload_sessions (
    id varchar(36) PRIMARY KEY,
    document_revision_id varchar(36) NOT NULL REFERENCES document_revisions(id),
    file_name varchar(300) NOT NULL,
    object_key varchar(500) NOT NULL UNIQUE,
    expected_sha256 varchar(64) NOT NULL,
    expected_size_bytes bigint NOT NULL CHECK (expected_size_bytes > 0),
    content_type varchar(200) NOT NULL,
    status varchar(32) NOT NULL DEFAULT 'AWAITING_UPLOAD' CHECK (
        status IN ('AWAITING_UPLOAD', 'CLEAN', 'INFECTED', 'ERROR', 'EXPIRED')
    ),
    error text,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    completed_at timestamptz
);
CREATE INDEX ix_file_upload_sessions_revision
    ON file_upload_sessions(document_revision_id);
CREATE INDEX ix_file_upload_sessions_status
    ON file_upload_sessions(status);

ALTER TABLE file_versions
    ADD COLUMN upload_session_id varchar(36) UNIQUE
    REFERENCES file_upload_sessions(id);

INSERT INTO schema_migrations(version) VALUES ('0004_file_upload_sessions');

COMMIT;
