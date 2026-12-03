BEGIN;

CREATE TABLE integration_deliveries (
    id varchar(36) PRIMARY KEY,
    event_id varchar(36) NOT NULL,
    event_type varchar(200) NOT NULL,
    target_system varchar(32) NOT NULL CHECK (target_system IN ('ERP', 'MES')),
    status varchar(20) NOT NULL CHECK (status IN ('APPLIED', 'REJECTED')),
    payload_hash varchar(64) NOT NULL,
    payload jsonb NOT NULL,
    received_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_integration_delivery_target UNIQUE(event_id, target_system)
);
CREATE INDEX ix_integration_deliveries_event ON integration_deliveries(event_id);

INSERT INTO schema_migrations(version) VALUES ('0010_integration_deliveries');

COMMIT;
