BEGIN;

CREATE TABLE approvals (
    id varchar(36) PRIMARY KEY,
    change_id varchar(36) NOT NULL REFERENCES engineering_changes(id),
    stage varchar(32) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'Pending' CHECK (
        status IN ('Pending', 'Approved', 'Rejected', 'Cancelled')
    ),
    assignee_role varchar(50) NOT NULL DEFAULT 'approver',
    assignee_id varchar(200),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    decision_reason text,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at timestamptz,
    decided_by varchar(200),
    CONSTRAINT uq_approval_change_stage UNIQUE(change_id, stage)
);
CREATE INDEX ix_approvals_change ON approvals(change_id);
CREATE INDEX ix_approvals_status ON approvals(status);
CREATE INDEX ix_approvals_assignee ON approvals(assignee_id);

CREATE TABLE object_relations (
    id varchar(36) PRIMARY KEY,
    source_type varchar(50) NOT NULL,
    source_id varchar(36) NOT NULL,
    target_type varchar(50) NOT NULL,
    target_id varchar(36) NOT NULL,
    relation_type varchar(50) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by varchar(200) NOT NULL,
    CONSTRAINT uq_object_relation UNIQUE(
        source_type, source_id, target_type, target_id, relation_type
    ),
    CONSTRAINT ck_relation_object_types CHECK (
        source_type IN ('PartRevision', 'DocumentRevision') AND
        target_type IN ('PartRevision', 'DocumentRevision') AND
        source_type <> target_type
    ),
    CONSTRAINT ck_relation_type CHECK (
        relation_type IN ('Specification', 'Drawing', 'Reference')
    )
);
CREATE INDEX ix_object_relations_source ON object_relations(source_type, source_id);
CREATE INDEX ix_object_relations_target ON object_relations(target_type, target_id);
CREATE INDEX ix_object_relations_type ON object_relations(relation_type);

INSERT INTO schema_migrations(version) VALUES ('0005_digital_thread_approvals');

COMMIT;
