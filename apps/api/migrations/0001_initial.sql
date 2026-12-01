BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version varchar(100) PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sites (
    id varchar(36) PRIMARY KEY,
    code varchar(32) NOT NULL UNIQUE,
    name varchar(200) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE part_masters (
    id varchar(36) PRIMARY KEY,
    part_number varchar(100) NOT NULL UNIQUE,
    name varchar(300) NOT NULL,
    classification varchar(32) NOT NULL,
    site_id varchar(36) REFERENCES sites(id),
    project_id varchar(100),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL
);
CREATE INDEX ix_part_masters_part_number ON part_masters(part_number);
CREATE INDEX ix_part_masters_project_id ON part_masters(project_id);

CREATE TABLE part_revisions (
    id varchar(36) PRIMARY KEY,
    part_master_id varchar(36) NOT NULL REFERENCES part_masters(id),
    revision varchar(20) NOT NULL,
    state varchar(32) NOT NULL DEFAULT 'InWork',
    description text,
    attributes jsonb NOT NULL DEFAULT '{}'::jsonb,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by varchar(200) NOT NULL,
    CONSTRAINT uq_part_revision UNIQUE(part_master_id, revision),
    CONSTRAINT ck_part_revision_state CHECK (
        state IN ('InWork', 'Review', 'Released', 'Superseded', 'Obsolete')
    )
);
CREATE INDEX ix_part_revisions_master ON part_revisions(part_master_id);
CREATE INDEX ix_part_revisions_state ON part_revisions(state);
CREATE UNIQUE INDEX uq_current_released_revision
    ON part_revisions(part_master_id)
    WHERE state = 'Released';

CREATE TABLE bom_lines (
    id varchar(36) PRIMARY KEY,
    parent_revision_id varchar(36) NOT NULL REFERENCES part_revisions(id),
    child_revision_id varchar(36) NOT NULL REFERENCES part_revisions(id),
    find_number varchar(32) NOT NULL,
    quantity numeric(24, 8) NOT NULL CHECK (quantity > 0),
    unit varchar(16) NOT NULL DEFAULT 'EA',
    reference_designators text,
    effective_from timestamptz,
    effective_to timestamptz,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    CONSTRAINT uq_bom_find_number UNIQUE(parent_revision_id, find_number),
    CONSTRAINT ck_bom_no_self_reference CHECK (parent_revision_id <> child_revision_id),
    CONSTRAINT ck_bom_effectivity CHECK (
        effective_from IS NULL OR effective_to IS NULL OR effective_from < effective_to
    )
);
CREATE INDEX ix_bom_lines_parent ON bom_lines(parent_revision_id);
CREATE INDEX ix_bom_lines_child ON bom_lines(child_revision_id);

CREATE TABLE engineering_changes (
    id varchar(36) PRIMARY KEY,
    change_number varchar(100) NOT NULL UNIQUE,
    change_type varchar(10) NOT NULL CHECK (change_type IN ('ECR', 'ECO', 'ECN')),
    title varchar(300) NOT NULL,
    reason text NOT NULL,
    state varchar(32) NOT NULL DEFAULT 'Draft',
    affected_revision_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by varchar(200) NOT NULL
);
CREATE INDEX ix_changes_number ON engineering_changes(change_number);

CREATE TABLE bom_baselines (
    id varchar(36) PRIMARY KEY,
    revision_id varchar(36) NOT NULL REFERENCES part_revisions(id),
    eco_id varchar(36) NOT NULL REFERENCES engineering_changes(id),
    checksum varchar(64) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX ix_baselines_revision ON bom_baselines(revision_id);
CREATE INDEX ix_baselines_eco ON bom_baselines(eco_id);

CREATE TABLE bom_baseline_lines (
    id varchar(36) PRIMARY KEY,
    baseline_id varchar(36) NOT NULL REFERENCES bom_baselines(id) ON DELETE CASCADE,
    child_revision_id varchar(36) NOT NULL,
    find_number varchar(32) NOT NULL,
    quantity numeric(24, 8) NOT NULL CHECK (quantity > 0),
    unit varchar(16) NOT NULL
);
CREATE INDEX ix_baseline_lines_baseline ON bom_baseline_lines(baseline_id);

CREATE TABLE audit_events (
    id varchar(36) PRIMARY KEY,
    actor varchar(200) NOT NULL,
    action varchar(100) NOT NULL,
    entity_type varchar(100) NOT NULL,
    entity_id varchar(36) NOT NULL,
    before jsonb,
    after jsonb,
    reason text,
    correlation_id varchar(100) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX ix_audit_actor ON audit_events(actor);
CREATE INDEX ix_audit_action ON audit_events(action);
CREATE INDEX ix_audit_entity ON audit_events(entity_type, entity_id);
CREATE INDEX ix_audit_correlation ON audit_events(correlation_id);

CREATE TABLE outbox_events (
    id varchar(36) PRIMARY KEY,
    event_type varchar(200) NOT NULL,
    aggregate_type varchar(100) NOT NULL,
    aggregate_id varchar(36) NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at timestamptz
);
CREATE INDEX ix_outbox_unpublished ON outbox_events(created_at) WHERE published_at IS NULL;
CREATE INDEX ix_outbox_aggregate ON outbox_events(aggregate_id);

CREATE TABLE idempotency_records (
    id varchar(36) PRIMARY KEY,
    actor varchar(200) NOT NULL,
    route varchar(300) NOT NULL,
    "key" varchar(200) NOT NULL,
    request_hash varchar(64) NOT NULL,
    response_status integer NOT NULL,
    response_body jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_idempotency UNIQUE(actor, route, "key")
);

INSERT INTO schema_migrations(version) VALUES ('0001_initial');

COMMIT;
