BEGIN;

CREATE TABLE documents (
    id varchar(36) PRIMARY KEY,
    document_number varchar(100) NOT NULL UNIQUE,
    title varchar(300) NOT NULL,
    classification varchar(50) NOT NULL,
    site_id varchar(36) REFERENCES sites(id),
    project_id varchar(100),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL
);
CREATE INDEX ix_documents_number ON documents(document_number);
CREATE INDEX ix_documents_project ON documents(project_id);

CREATE TABLE document_revisions (
    id varchar(36) PRIMARY KEY,
    document_id varchar(36) NOT NULL REFERENCES documents(id),
    revision varchar(20) NOT NULL,
    state varchar(32) NOT NULL DEFAULT 'InWork',
    description text,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by varchar(200) NOT NULL,
    CONSTRAINT uq_document_revision UNIQUE(document_id, revision),
    CONSTRAINT ck_document_revision_state CHECK (
        state IN ('InWork', 'Review', 'Released', 'Superseded', 'Obsolete')
    )
);
CREATE INDEX ix_document_revisions_document ON document_revisions(document_id);
CREATE INDEX ix_document_revisions_state ON document_revisions(state);
CREATE UNIQUE INDEX uq_current_released_document_revision
    ON document_revisions(document_id)
    WHERE state = 'Released';

CREATE TABLE file_versions (
    id varchar(36) PRIMARY KEY,
    document_revision_id varchar(36) NOT NULL REFERENCES document_revisions(id),
    version integer NOT NULL CHECK (version > 0),
    file_name varchar(300) NOT NULL,
    object_key varchar(500) NOT NULL UNIQUE,
    sha256 varchar(64) NOT NULL,
    size_bytes bigint NOT NULL CHECK (size_bytes > 0),
    content_type varchar(200) NOT NULL,
    scan_status varchar(20) NOT NULL CHECK (scan_status IN ('CLEAN', 'INFECTED', 'ERROR')),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    CONSTRAINT uq_file_version UNIQUE(document_revision_id, version)
);
CREATE INDEX ix_file_versions_revision ON file_versions(document_revision_id);
CREATE INDEX ix_file_versions_sha256 ON file_versions(sha256);

INSERT INTO schema_migrations(version) VALUES ('0002_documents');

COMMIT;
