# PLM-03 — 데이터베이스와 공개 계약

> 소스 코드 묶음입니다. 원본 경로를 각 파일 제목에 보존했습니다. 환경별 비밀값, DB·캐시·빌드 결과와 생성물은 제외했습니다.

## 포함 파일

- `apps/api\migrations\0001_initial.sql`
- `apps/api\migrations\0002_documents.sql`
- `apps/api\migrations\0003_outbox_delivery.sql`
- `apps/api\migrations\0004_file_upload_sessions.sql`
- `apps/api\migrations\0005_digital_thread_approvals.sql`
- `apps/api\migrations\0006_bom_alternate_groups.sql`
- `apps/api\migrations\0007_baseline_alternates.sql`
- `apps/api\migrations\0008_saved_searches.sql`
- `apps/api\migrations\README.md`
- `docs/contracts\asyncapi.yml`
- `docs/contracts\openapi.json`
- `domains\core\contracts\openapi.yaml`
- `domains\core\contracts\plm-event-proposals.yaml`
- `domains\core\contracts\rd-npi-integration.yaml`

## 파일 내용

### `apps/api\migrations\0001_initial.sql`

````sql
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
````

### `apps/api\migrations\0002_documents.sql`

````sql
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
````

### `apps/api\migrations\0003_outbox_delivery.sql`

````sql
BEGIN;

ALTER TABLE outbox_events
    ADD COLUMN attempt_count integer NOT NULL DEFAULT 0,
    ADD COLUMN next_attempt_at timestamptz,
    ADD COLUMN last_error text,
    ADD COLUMN dead_lettered_at timestamptz;

CREATE INDEX ix_outbox_dispatch_ready
    ON outbox_events(next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_lettered_at IS NULL;

INSERT INTO schema_migrations(version) VALUES ('0003_outbox_delivery');

COMMIT;
````

### `apps/api\migrations\0004_file_upload_sessions.sql`

````sql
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
````

### `apps/api\migrations\0005_digital_thread_approvals.sql`

````sql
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
````

### `apps/api\migrations\0006_bom_alternate_groups.sql`

````sql
BEGIN;

ALTER TABLE bom_lines
    ADD COLUMN alternate_group varchar(100),
    ADD COLUMN alternate_priority integer NOT NULL DEFAULT 0 CHECK (alternate_priority >= 0);

CREATE INDEX ix_bom_lines_alternate_group
    ON bom_lines(parent_revision_id, alternate_group)
    WHERE alternate_group IS NOT NULL;

INSERT INTO schema_migrations(version) VALUES ('0006_bom_alternate_groups');

COMMIT;
````

### `apps/api\migrations\0007_baseline_alternates.sql`

````sql
BEGIN;

ALTER TABLE bom_baseline_lines
    ADD COLUMN IF NOT EXISTS alternate_group varchar(100),
    ADD COLUMN IF NOT EXISTS alternate_priority integer NOT NULL DEFAULT 0 CHECK (alternate_priority >= 0);

INSERT INTO schema_migrations(version) VALUES ('0007_baseline_alternates');

COMMIT;
````

### `apps/api\migrations\0008_saved_searches.sql`

````sql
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
````

### `apps/api\migrations\README.md`

````md
# 데이터베이스 마이그레이션

운영 환경은 애플리케이션의 자동 테이블 생성을 사용하지 않습니다. PostgreSQL 관리자 승인 후 마이그레이션 러너가 `schema_migrations`를 확인하여 아직 적용되지 않은 연속 버전만 적용합니다. 이미 적용된 SQL은 재실행하지 않으며 이력에 공백 또는 알 수 없는 버전이 있으면 중단합니다.

```powershell
axplm-db-migrate --database-url $env:AXPLM_DATABASE_URL --dry-run
axplm-db-migrate --database-url $env:AXPLM_DATABASE_URL
```

적용 전 백업·복구 가능성과 dry-run 결과를 확인하고, 적용 후 `schema_migrations`와 API 준비 상태를 검증합니다. 이미 적용된 마이그레이션을 수정하지 않고 새 버전 파일을 추가합니다. 각 파일은 자체 트랜잭션과 자신의 버전 기록을 포함해야 합니다.
````

### `docs/contracts\asyncapi.yml`

````yml
asyncapi: 3.0.0
info:
  title: AX-PLM Integration Events
  version: 1.0.0
  description: 릴리스 제품 데이터를 ERP/MES 어댑터에 전달하는 내부 이벤트 계약
defaultContentType: application/cloudevents+json
servers:
  production:
    host: nats.axplm.internal:4222
    protocol: nats
    description: 온프레미스 NATS JetStream
channels:
  productReleased:
    address: com.axplm.product.released.v1
    messages:
      productReleased:
        $ref: '#/components/messages/ProductReleased'
  searchRecordUpsert:
    address: com.axplm.search.record.upsert.v1
    messages:
      searchRecordUpsert:
        $ref: '#/components/messages/SearchRecordUpsert'
operations:
  publishProductReleased:
    action: send
    channel:
      $ref: '#/channels/productReleased'
  projectSearchRecord:
    action: receive
    channel:
      $ref: '#/channels/searchRecordUpsert'
components:
  messages:
    ProductReleased:
      name: ReleasedProductPackage
      title: Released product package
      payload:
        $ref: '#/components/schemas/CloudEvent'
    SearchRecordUpsert:
      name: SearchRecordUpsert
      title: Search projection upsert
      payload:
        $ref: '#/components/schemas/SearchCloudEvent'
  schemas:
    CloudEvent:
      type: object
      required: [specversion, type, source, id, time, subject, data]
      properties:
        specversion: { type: string, const: '1.0' }
        type: { type: string, const: com.axplm.product.released.v1 }
        source: { type: string, const: /axplm/changes }
        id: { type: string, format: uuid }
        time: { type: string, format: date-time }
        subject: { type: string }
        data:
          type: object
          required: [eco_id, eco_number, revision_ids, baseline_ids]
          properties:
            eco_id: { type: string, format: uuid }
            eco_number: { type: string }
            revision_ids:
              type: array
              items: { type: string, format: uuid }
            baseline_ids:
              type: array
              items: { type: string, format: uuid }
    SearchCloudEvent:
      type: object
      required: [specversion, type, source, id, time, subject, data]
      properties:
        specversion: { type: string, const: '1.0' }
        type: { type: string, const: com.axplm.search.record.upsert.v1 }
        source: { type: string, const: /axplm/search-index }
        id: { type: string, format: uuid }
        time: { type: string, format: date-time }
        subject: { type: string, format: uuid }
        data:
          type: object
          required: [object_type, object_id, number, title, classification, updated_at]
          properties:
            object_type: { type: string, enum: [PartMaster, Document] }
            object_id: { type: string, format: uuid }
            number: { type: string }
            title: { type: string }
            classification: { type: string }
            site_id: { type: [string, 'null'] }
            project_id: { type: [string, 'null'] }
            content: { type: string }
            updated_at: { type: string, format: date-time }
````

### `docs/contracts\openapi.json`

````json
{
  "openapi": "3.1.0",
  "info": {
    "title": "AX-PLM API",
    "description": "On-premise product lifecycle management core API",
    "version": "0.1.0"
  },
  "paths": {
    "/health": {
      "get": {
        "tags": [
          "system"
        ],
        "summary": "Health",
        "operationId": "health_health_get",
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "additionalProperties": true,
                  "type": "object",
                  "title": "Response Health Health Get"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/sites": {
      "post": {
        "tags": [
          "administration"
        ],
        "summary": "Post Site",
        "operationId": "post_site_api_v1_sites_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/SiteCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SiteRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "administration"
        ],
        "summary": "List Sites",
        "operationId": "list_sites_api_v1_sites_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/SiteRead"
                  },
                  "title": "Response List Sites Api V1 Sites Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/parts": {
      "post": {
        "tags": [
          "parts"
        ],
        "summary": "Post Part",
        "operationId": "post_part_api_v1_parts_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/PartCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PartRead"
                }
              }
            }
          },
          "409": {
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ErrorBody"
                }
              }
            },
            "description": "Conflict"
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "parts"
        ],
        "summary": "List Parts",
        "operationId": "list_parts_api_v1_parts_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 200,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "cursor",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Cursor"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Parts Api V1 Parts Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/parts/{part_id}": {
      "get": {
        "tags": [
          "parts"
        ],
        "summary": "Get Part",
        "operationId": "get_part_api_v1_parts__part_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "part_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Part Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PartRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/parts/{part_id}/revisions": {
      "post": {
        "tags": [
          "parts"
        ],
        "summary": "Post Revision",
        "operationId": "post_revision_api_v1_parts__part_id__revisions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "part_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Part Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/RevisionCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/RevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "parts"
        ],
        "summary": "List Part Revisions",
        "operationId": "list_part_revisions_api_v1_parts__part_id__revisions_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "part_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Part Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/RevisionRead"
                  },
                  "title": "Response List Part Revisions Api V1 Parts  Part Id  Revisions Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}": {
      "get": {
        "tags": [
          "parts"
        ],
        "summary": "Get Revision",
        "operationId": "get_revision_api_v1_revisions__revision_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/RevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/transitions": {
      "post": {
        "tags": [
          "parts"
        ],
        "summary": "Post Revision Transition",
        "operationId": "post_revision_transition_api_v1_revisions__revision_id__transitions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "If-Match",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "If-Match"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/TransitionRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/RevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/bom-lines": {
      "post": {
        "tags": [
          "bom"
        ],
        "summary": "Post Bom Line",
        "operationId": "post_bom_line_api_v1_revisions__revision_id__bom_lines_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/BomLineCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/BomLineRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "bom"
        ],
        "summary": "List Bom Lines",
        "operationId": "list_bom_lines_api_v1_revisions__revision_id__bom_lines_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/BomLineRead"
                  },
                  "title": "Response List Bom Lines Api V1 Revisions  Revision Id  Bom Lines Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/bom/explosion": {
      "get": {
        "tags": [
          "bom"
        ],
        "summary": "Get Bom Explosion",
        "operationId": "get_bom_explosion_api_v1_revisions__revision_id__bom_explosion_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "as_of",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "format": "date-time"
                },
                {
                  "type": "null"
                }
              ],
              "title": "As Of"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/BomNode"
                  },
                  "title": "Response Get Bom Explosion Api V1 Revisions  Revision Id  Bom Explosion Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}": {
      "get": {
        "tags": [
          "bom"
        ],
        "summary": "Compare Bom Baselines",
        "operationId": "compare_bom_baselines_api_v1_bom_baselines__baseline_id__compare__comparison_baseline_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "baseline_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Baseline Id"
            }
          },
          {
            "name": "comparison_baseline_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Comparison Baseline Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/BomRedlineRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/bom-baselines": {
      "get": {
        "tags": [
          "bom"
        ],
        "summary": "List Bom Baselines",
        "operationId": "list_bom_baselines_api_v1_revisions__revision_id__bom_baselines_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/BomBaselineRead"
                  },
                  "title": "Response List Bom Baselines Api V1 Revisions  Revision Id  Bom Baselines Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/bom/where-used": {
      "get": {
        "tags": [
          "bom"
        ],
        "summary": "Get Where Used",
        "operationId": "get_where_used_api_v1_revisions__revision_id__bom_where_used_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/BomNode"
                  },
                  "title": "Response Get Where Used Api V1 Revisions  Revision Id  Bom Where Used Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/documents": {
      "post": {
        "tags": [
          "documents"
        ],
        "summary": "Post Document",
        "operationId": "post_document_api_v1_documents_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/DocumentCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DocumentRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/documents/{document_id}": {
      "get": {
        "tags": [
          "documents"
        ],
        "summary": "Get Document",
        "operationId": "get_document_api_v1_documents__document_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "document_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DocumentRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/documents/{document_id}/revisions": {
      "post": {
        "tags": [
          "documents"
        ],
        "summary": "Post Document Revision",
        "operationId": "post_document_revision_api_v1_documents__document_id__revisions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "document_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Document Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/DocumentRevisionCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DocumentRevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/document-revisions/{revision_id}": {
      "get": {
        "tags": [
          "documents"
        ],
        "summary": "Get Document Revision",
        "operationId": "get_document_revision_api_v1_document_revisions__revision_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DocumentRevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/document-revisions/{revision_id}/upload-sessions": {
      "post": {
        "tags": [
          "documents"
        ],
        "summary": "Post File Upload Session",
        "operationId": "post_file_upload_session_api_v1_document_revisions__revision_id__upload_sessions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/FileUploadCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/FileUploadRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/file-upload-sessions/pending": {
      "get": {
        "tags": [
          "documents"
        ],
        "summary": "List Pending File Upload Sessions",
        "operationId": "list_pending_file_upload_sessions_api_v1_file_upload_sessions_pending_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 200,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/FileUploadRead"
                  },
                  "title": "Response List Pending File Upload Sessions Api V1 File Upload Sessions Pending Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/file-upload-sessions/{upload_session_id}/scan-result": {
      "post": {
        "tags": [
          "documents"
        ],
        "summary": "Post File Scan Result",
        "operationId": "post_file_scan_result_api_v1_file_upload_sessions__upload_session_id__scan_result_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "upload_session_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Upload Session Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/FileScanResult"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/FileScanResultRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/document-revisions/{revision_id}/files": {
      "get": {
        "tags": [
          "documents"
        ],
        "summary": "List File Versions",
        "operationId": "list_file_versions_api_v1_document_revisions__revision_id__files_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/FileVersionRead"
                  },
                  "title": "Response List File Versions Api V1 Document Revisions  Revision Id  Files Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/document-revisions/{revision_id}/transitions": {
      "post": {
        "tags": [
          "documents"
        ],
        "summary": "Post Document Transition",
        "operationId": "post_document_transition_api_v1_document_revisions__revision_id__transitions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "If-Match",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "If-Match"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/TransitionRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DocumentRevisionRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/changes": {
      "post": {
        "tags": [
          "changes"
        ],
        "summary": "Post Change",
        "operationId": "post_change_api_v1_changes_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ChangeCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ChangeRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "get": {
        "tags": [
          "changes"
        ],
        "summary": "List Changes",
        "operationId": "list_changes_api_v1_changes_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 200,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "additionalProperties": true,
                  "title": "Response List Changes Api V1 Changes Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/changes/{change_id}": {
      "get": {
        "tags": [
          "changes"
        ],
        "summary": "Get Change",
        "operationId": "get_change_api_v1_changes__change_id__get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "change_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Change Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ChangeRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/changes/{change_id}/impact": {
      "get": {
        "tags": [
          "changes"
        ],
        "summary": "Get Change Impact",
        "operationId": "get_change_impact_api_v1_changes__change_id__impact_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "change_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Change Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ChangeImpactRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/changes/{change_id}/transitions": {
      "post": {
        "tags": [
          "changes"
        ],
        "summary": "Post Change Transition",
        "operationId": "post_change_transition_api_v1_changes__change_id__transitions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "change_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Change Id"
            }
          },
          {
            "name": "If-Match",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "If-Match"
            }
          },
          {
            "name": "Idempotency-Key",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Idempotency-Key"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/TransitionRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ChangeRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/approvals/inbox": {
      "get": {
        "tags": [
          "approvals"
        ],
        "summary": "Get Approval Inbox",
        "operationId": "get_approval_inbox_api_v1_approvals_inbox_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 200,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/ApprovalInboxItem"
                  },
                  "title": "Response Get Approval Inbox Api V1 Approvals Inbox Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/approvals/{approval_id}/decisions": {
      "post": {
        "tags": [
          "approvals"
        ],
        "summary": "Post Approval Decision",
        "operationId": "post_approval_decision_api_v1_approvals__approval_id__decisions_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "approval_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Approval Id"
            }
          },
          {
            "name": "If-Match",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "If-Match"
            }
          },
          {
            "name": "Idempotency-Key",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Idempotency-Key"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ApprovalDecisionRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ApprovalRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/object-relations": {
      "post": {
        "tags": [
          "digital-thread"
        ],
        "summary": "Post Object Relation",
        "operationId": "post_object_relation_api_v1_object_relations_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ObjectRelationCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ObjectRelationRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/revisions/{revision_id}/digital-thread": {
      "get": {
        "tags": [
          "digital-thread"
        ],
        "summary": "Get Digital Thread",
        "operationId": "get_digital_thread_api_v1_revisions__revision_id__digital_thread_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "revision_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Revision Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/DigitalThreadRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/search": {
      "get": {
        "tags": [
          "search"
        ],
        "summary": "Search Parts",
        "operationId": "search_parts_api_v1_search_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "q",
            "in": "query",
            "required": true,
            "schema": {
              "type": "string",
              "minLength": 2,
              "maxLength": 200,
              "title": "Q"
            }
          },
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 100,
              "minimum": 1,
              "default": 25,
              "title": "Limit"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SearchRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/search/saved": {
      "get": {
        "tags": [
          "search"
        ],
        "summary": "List Saved Searches",
        "operationId": "list_saved_searches_api_v1_search_saved_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/SavedSearchRead"
                  },
                  "title": "Response List Saved Searches Api V1 Search Saved Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      },
      "post": {
        "tags": [
          "search"
        ],
        "summary": "Create Saved Search",
        "operationId": "create_saved_search_api_v1_search_saved_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/SavedSearchCreate"
              }
            }
          }
        },
        "responses": {
          "201": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SavedSearchRead"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/search/saved/{saved_search_id}": {
      "delete": {
        "tags": [
          "search"
        ],
        "summary": "Delete Saved Search",
        "operationId": "delete_saved_search_api_v1_search_saved__saved_search_id__delete",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "saved_search_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Saved Search Id"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "204": {
            "description": "Successful Response"
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/audit-events": {
      "get": {
        "tags": [
          "audit"
        ],
        "summary": "Get Audit Events",
        "operationId": "get_audit_events_api_v1_audit_events_get",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "entity_type",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Entity Type"
            }
          },
          {
            "name": "entity_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Entity Id"
            }
          },
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 500,
              "minimum": 1,
              "default": 100,
              "title": "Limit"
            }
          },
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/AuditRead"
                  },
                  "title": "Response Get Audit Events Api V1 Audit Events Get"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/v1/ai/query": {
      "post": {
        "tags": [
          "ai"
        ],
        "summary": "Post Ai Query",
        "operationId": "post_ai_query_api_v1_ai_query_post",
        "security": [
          {
            "HTTPBearer": []
          }
        ],
        "parameters": [
          {
            "name": "x-user-id",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-User-Id"
            }
          },
          {
            "name": "x-roles",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Roles"
            }
          },
          {
            "name": "x-site-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Site-Ids"
            }
          },
          {
            "name": "x-project-ids",
            "in": "header",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "title": "X-Project-Ids"
            }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/AiQuery"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/AiAnswer"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    }
  },
  "components": {
    "schemas": {
      "AiAnswer": {
        "properties": {
          "answer": {
            "type": "string",
            "title": "Answer"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "confidence": {
            "type": "number",
            "maximum": 1.0,
            "minimum": 0.0,
            "title": "Confidence"
          },
          "model_version": {
            "type": "string",
            "title": "Model Version"
          },
          "citations": {
            "items": {
              "$ref": "#/components/schemas/Citation"
            },
            "type": "array",
            "title": "Citations"
          },
          "correlation_id": {
            "type": "string",
            "title": "Correlation Id"
          }
        },
        "type": "object",
        "required": [
          "answer",
          "status",
          "confidence",
          "model_version",
          "citations",
          "correlation_id"
        ],
        "title": "AiAnswer"
      },
      "AiQuery": {
        "properties": {
          "question": {
            "type": "string",
            "maxLength": 4000,
            "minLength": 3,
            "title": "Question"
          },
          "site_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Site Ids"
          },
          "project_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Project Ids"
          }
        },
        "type": "object",
        "required": [
          "question"
        ],
        "title": "AiQuery"
      },
      "ApprovalDecision": {
        "type": "string",
        "enum": [
          "Approve",
          "Reject"
        ],
        "title": "ApprovalDecision"
      },
      "ApprovalDecisionRequest": {
        "properties": {
          "decision": {
            "$ref": "#/components/schemas/ApprovalDecision"
          },
          "reason": {
            "type": "string",
            "maxLength": 2000,
            "minLength": 3,
            "title": "Reason"
          }
        },
        "type": "object",
        "required": [
          "decision",
          "reason"
        ],
        "title": "ApprovalDecisionRequest"
      },
      "ApprovalInboxItem": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "change_id": {
            "type": "string",
            "title": "Change Id"
          },
          "stage": {
            "type": "string",
            "title": "Stage"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "assignee_role": {
            "type": "string",
            "title": "Assignee Role"
          },
          "assignee_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Assignee Id"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "decision_reason": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decision Reason"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "decided_at": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decided At"
          },
          "decided_by": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decided By"
          },
          "change_number": {
            "type": "string",
            "title": "Change Number"
          },
          "change_type": {
            "type": "string",
            "title": "Change Type"
          },
          "change_title": {
            "type": "string",
            "title": "Change Title"
          },
          "change_state": {
            "type": "string",
            "title": "Change State"
          }
        },
        "type": "object",
        "required": [
          "id",
          "change_id",
          "stage",
          "status",
          "assignee_role",
          "assignee_id",
          "version",
          "decision_reason",
          "created_at",
          "decided_at",
          "decided_by",
          "change_number",
          "change_type",
          "change_title",
          "change_state"
        ],
        "title": "ApprovalInboxItem"
      },
      "ApprovalRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "change_id": {
            "type": "string",
            "title": "Change Id"
          },
          "stage": {
            "type": "string",
            "title": "Stage"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "assignee_role": {
            "type": "string",
            "title": "Assignee Role"
          },
          "assignee_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Assignee Id"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "decision_reason": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decision Reason"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "decided_at": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decided At"
          },
          "decided_by": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Decided By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "change_id",
          "stage",
          "status",
          "assignee_role",
          "assignee_id",
          "version",
          "decision_reason",
          "created_at",
          "decided_at",
          "decided_by"
        ],
        "title": "ApprovalRead"
      },
      "AuditRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "actor": {
            "type": "string",
            "title": "Actor"
          },
          "action": {
            "type": "string",
            "title": "Action"
          },
          "entity_type": {
            "type": "string",
            "title": "Entity Type"
          },
          "entity_id": {
            "type": "string",
            "title": "Entity Id"
          },
          "before": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "Before"
          },
          "after": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "After"
          },
          "reason": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Reason"
          },
          "correlation_id": {
            "type": "string",
            "title": "Correlation Id"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          }
        },
        "type": "object",
        "required": [
          "id",
          "actor",
          "action",
          "entity_type",
          "entity_id",
          "before",
          "after",
          "reason",
          "correlation_id",
          "created_at"
        ],
        "title": "AuditRead"
      },
      "BomBaselineRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "revision_id": {
            "type": "string",
            "title": "Revision Id"
          },
          "eco_id": {
            "type": "string",
            "title": "Eco Id"
          },
          "checksum": {
            "type": "string",
            "title": "Checksum"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          }
        },
        "type": "object",
        "required": [
          "id",
          "revision_id",
          "eco_id",
          "checksum",
          "created_at"
        ],
        "title": "BomBaselineRead"
      },
      "BomLineCreate": {
        "properties": {
          "child_revision_id": {
            "type": "string",
            "title": "Child Revision Id"
          },
          "find_number": {
            "type": "string",
            "maxLength": 32,
            "minLength": 1,
            "title": "Find Number"
          },
          "quantity": {
            "anyOf": [
              {
                "type": "number",
                "exclusiveMinimum": 0.0
              },
              {
                "type": "string",
                "pattern": "^(?!^[-+.]*$)[+-]?0*(?:\\d{0,16}|(?=[\\d.]{1,25}0*$)\\d{0,16}\\.\\d{0,8}0*$)"
              }
            ],
            "title": "Quantity"
          },
          "unit": {
            "type": "string",
            "maxLength": 16,
            "minLength": 1,
            "title": "Unit",
            "default": "EA"
          },
          "reference_designators": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Reference Designators"
          },
          "effective_from": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective From"
          },
          "effective_to": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective To"
          },
          "alternate_group": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 100,
                "minLength": 1
              },
              {
                "type": "null"
              }
            ],
            "title": "Alternate Group"
          },
          "alternate_priority": {
            "type": "integer",
            "maximum": 1000.0,
            "minimum": 0.0,
            "title": "Alternate Priority",
            "default": 0
          }
        },
        "type": "object",
        "required": [
          "child_revision_id",
          "find_number",
          "quantity"
        ],
        "title": "BomLineCreate"
      },
      "BomLineRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "parent_revision_id": {
            "type": "string",
            "title": "Parent Revision Id"
          },
          "child_revision_id": {
            "type": "string",
            "title": "Child Revision Id"
          },
          "find_number": {
            "type": "string",
            "title": "Find Number"
          },
          "quantity": {
            "type": "string",
            "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
            "title": "Quantity"
          },
          "unit": {
            "type": "string",
            "title": "Unit"
          },
          "reference_designators": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Reference Designators"
          },
          "effective_from": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective From"
          },
          "effective_to": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective To"
          },
          "alternate_group": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Alternate Group"
          },
          "alternate_priority": {
            "type": "integer",
            "title": "Alternate Priority"
          }
        },
        "type": "object",
        "required": [
          "id",
          "parent_revision_id",
          "child_revision_id",
          "find_number",
          "quantity",
          "unit",
          "reference_designators",
          "effective_from",
          "effective_to",
          "alternate_group",
          "alternate_priority"
        ],
        "title": "BomLineRead"
      },
      "BomNode": {
        "properties": {
          "line_id": {
            "type": "string",
            "title": "Line Id"
          },
          "parent_revision_id": {
            "type": "string",
            "title": "Parent Revision Id"
          },
          "child_revision_id": {
            "type": "string",
            "title": "Child Revision Id"
          },
          "find_number": {
            "type": "string",
            "title": "Find Number"
          },
          "depth": {
            "type": "integer",
            "title": "Depth"
          },
          "path": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Path"
          },
          "quantity": {
            "type": "string",
            "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
            "title": "Quantity"
          },
          "cumulative_quantity": {
            "type": "string",
            "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
            "title": "Cumulative Quantity"
          },
          "unit": {
            "type": "string",
            "title": "Unit"
          },
          "effective_from": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective From"
          },
          "effective_to": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Effective To"
          },
          "alternate_group": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Alternate Group"
          },
          "alternate_priority": {
            "type": "integer",
            "title": "Alternate Priority",
            "default": 0
          },
          "display_revision_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Display Revision Id"
          },
          "part_number": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Part Number"
          },
          "revision": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Revision"
          },
          "part_name": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Part Name"
          },
          "state": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "State"
          }
        },
        "type": "object",
        "required": [
          "line_id",
          "parent_revision_id",
          "child_revision_id",
          "find_number",
          "depth",
          "path",
          "quantity",
          "cumulative_quantity",
          "unit"
        ],
        "title": "BomNode"
      },
      "BomRedlineItem": {
        "properties": {
          "find_number": {
            "type": "string",
            "title": "Find Number"
          },
          "change": {
            "type": "string",
            "title": "Change"
          },
          "changed_fields": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Changed Fields"
          },
          "before": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "Before"
          },
          "after": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "After"
          }
        },
        "type": "object",
        "required": [
          "find_number",
          "change"
        ],
        "title": "BomRedlineItem"
      },
      "BomRedlineRead": {
        "properties": {
          "baseline_id": {
            "type": "string",
            "title": "Baseline Id"
          },
          "comparison_baseline_id": {
            "type": "string",
            "title": "Comparison Baseline Id"
          },
          "items": {
            "items": {
              "$ref": "#/components/schemas/BomRedlineItem"
            },
            "type": "array",
            "title": "Items"
          },
          "counts": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Counts"
          }
        },
        "type": "object",
        "required": [
          "baseline_id",
          "comparison_baseline_id",
          "items",
          "counts"
        ],
        "title": "BomRedlineRead"
      },
      "ChangeCreate": {
        "properties": {
          "change_number": {
            "type": "string",
            "maxLength": 100,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Change Number"
          },
          "change_type": {
            "$ref": "#/components/schemas/ChangeType"
          },
          "title": {
            "type": "string",
            "maxLength": 300,
            "minLength": 1,
            "title": "Title"
          },
          "reason": {
            "type": "string",
            "maxLength": 5000,
            "minLength": 3,
            "title": "Reason"
          },
          "affected_revision_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "minItems": 1,
            "title": "Affected Revision Ids"
          }
        },
        "type": "object",
        "required": [
          "change_number",
          "change_type",
          "title",
          "reason",
          "affected_revision_ids"
        ],
        "title": "ChangeCreate"
      },
      "ChangeImpactItem": {
        "properties": {
          "revision_id": {
            "type": "string",
            "title": "Revision Id"
          },
          "part_id": {
            "type": "string",
            "title": "Part Id"
          },
          "part_number": {
            "type": "string",
            "title": "Part Number"
          },
          "revision": {
            "type": "string",
            "title": "Revision"
          },
          "relation": {
            "type": "string",
            "title": "Relation"
          },
          "depth": {
            "type": "integer",
            "title": "Depth"
          },
          "source_revision_id": {
            "type": "string",
            "title": "Source Revision Id"
          }
        },
        "type": "object",
        "required": [
          "revision_id",
          "part_id",
          "part_number",
          "revision",
          "relation",
          "depth",
          "source_revision_id"
        ],
        "title": "ChangeImpactItem"
      },
      "ChangeImpactRead": {
        "properties": {
          "change_id": {
            "type": "string",
            "title": "Change Id"
          },
          "change_number": {
            "type": "string",
            "title": "Change Number"
          },
          "items": {
            "items": {
              "$ref": "#/components/schemas/ChangeImpactItem"
            },
            "type": "array",
            "title": "Items"
          },
          "counts": {
            "additionalProperties": {
              "type": "integer"
            },
            "type": "object",
            "title": "Counts"
          },
          "warnings": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Warnings"
          }
        },
        "type": "object",
        "required": [
          "change_id",
          "change_number",
          "items",
          "counts",
          "warnings"
        ],
        "title": "ChangeImpactRead"
      },
      "ChangeRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "change_number": {
            "type": "string",
            "title": "Change Number"
          },
          "change_type": {
            "type": "string",
            "title": "Change Type"
          },
          "title": {
            "type": "string",
            "title": "Title"
          },
          "reason": {
            "type": "string",
            "title": "Reason"
          },
          "state": {
            "type": "string",
            "title": "State"
          },
          "affected_revision_ids": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Affected Revision Ids"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          },
          "updated_at": {
            "type": "string",
            "format": "date-time",
            "title": "Updated At"
          },
          "updated_by": {
            "type": "string",
            "title": "Updated By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "change_number",
          "change_type",
          "title",
          "reason",
          "state",
          "affected_revision_ids",
          "version",
          "created_at",
          "created_by",
          "updated_at",
          "updated_by"
        ],
        "title": "ChangeRead"
      },
      "ChangeType": {
        "type": "string",
        "enum": [
          "ECR",
          "ECO",
          "ECN"
        ],
        "title": "ChangeType"
      },
      "Citation": {
        "properties": {
          "entity_type": {
            "type": "string",
            "title": "Entity Type"
          },
          "entity_id": {
            "type": "string",
            "title": "Entity Id"
          },
          "revision": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Revision"
          },
          "location": {
            "type": "string",
            "title": "Location"
          }
        },
        "type": "object",
        "required": [
          "entity_type",
          "entity_id",
          "location"
        ],
        "title": "Citation"
      },
      "DigitalThreadRead": {
        "properties": {
          "revision_id": {
            "type": "string",
            "title": "Revision Id"
          },
          "documents": {
            "items": {
              "$ref": "#/components/schemas/RelatedDocument"
            },
            "type": "array",
            "title": "Documents"
          },
          "changes": {
            "items": {
              "$ref": "#/components/schemas/ChangeRead"
            },
            "type": "array",
            "title": "Changes"
          },
          "audit_events": {
            "items": {
              "$ref": "#/components/schemas/AuditRead"
            },
            "type": "array",
            "title": "Audit Events"
          }
        },
        "type": "object",
        "required": [
          "revision_id",
          "documents",
          "changes",
          "audit_events"
        ],
        "title": "DigitalThreadRead"
      },
      "DocumentCreate": {
        "properties": {
          "document_number": {
            "type": "string",
            "maxLength": 100,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Document Number"
          },
          "title": {
            "type": "string",
            "maxLength": 300,
            "minLength": 1,
            "title": "Title"
          },
          "classification": {
            "type": "string",
            "maxLength": 50,
            "minLength": 1,
            "title": "Classification"
          },
          "site_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Site Id"
          },
          "project_id": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 100
              },
              {
                "type": "null"
              }
            ],
            "title": "Project Id"
          }
        },
        "type": "object",
        "required": [
          "document_number",
          "title",
          "classification"
        ],
        "title": "DocumentCreate"
      },
      "DocumentRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "document_number": {
            "type": "string",
            "title": "Document Number"
          },
          "title": {
            "type": "string",
            "title": "Title"
          },
          "classification": {
            "type": "string",
            "title": "Classification"
          },
          "site_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Site Id"
          },
          "project_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Project Id"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "document_number",
          "title",
          "classification",
          "site_id",
          "project_id",
          "version",
          "created_at",
          "created_by"
        ],
        "title": "DocumentRead"
      },
      "DocumentRevisionCreate": {
        "properties": {
          "revision": {
            "type": "string",
            "maxLength": 20,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Revision"
          },
          "description": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Description"
          }
        },
        "type": "object",
        "required": [
          "revision"
        ],
        "title": "DocumentRevisionCreate"
      },
      "DocumentRevisionRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "document_id": {
            "type": "string",
            "title": "Document Id"
          },
          "revision": {
            "type": "string",
            "title": "Revision"
          },
          "state": {
            "type": "string",
            "title": "State"
          },
          "description": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Description"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          },
          "updated_at": {
            "type": "string",
            "format": "date-time",
            "title": "Updated At"
          },
          "updated_by": {
            "type": "string",
            "title": "Updated By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "document_id",
          "revision",
          "state",
          "description",
          "version",
          "created_at",
          "created_by",
          "updated_at",
          "updated_by"
        ],
        "title": "DocumentRevisionRead"
      },
      "ErrorBody": {
        "properties": {
          "code": {
            "type": "string",
            "title": "Code"
          },
          "message": {
            "type": "string",
            "title": "Message"
          },
          "details": {
            "additionalProperties": true,
            "type": "object",
            "title": "Details"
          },
          "correlation_id": {
            "type": "string",
            "title": "Correlation Id"
          }
        },
        "type": "object",
        "required": [
          "code",
          "message",
          "correlation_id"
        ],
        "title": "ErrorBody"
      },
      "FileScanResult": {
        "properties": {
          "status": {
            "type": "string",
            "pattern": "^(CLEAN|INFECTED|ERROR)$",
            "title": "Status"
          },
          "observed_sha256": {
            "type": "string",
            "pattern": "^[a-fA-F0-9]{64}$",
            "title": "Observed Sha256"
          },
          "observed_size_bytes": {
            "type": "integer",
            "exclusiveMinimum": 0.0,
            "title": "Observed Size Bytes"
          },
          "error": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 2000
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          },
          "promoted_object_key": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 500
              },
              {
                "type": "null"
              }
            ],
            "title": "Promoted Object Key"
          }
        },
        "type": "object",
        "required": [
          "status",
          "observed_sha256",
          "observed_size_bytes"
        ],
        "title": "FileScanResult"
      },
      "FileScanResultRead": {
        "properties": {
          "upload_session": {
            "$ref": "#/components/schemas/FileUploadRead"
          },
          "file_version": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/FileVersionRead"
              },
              {
                "type": "null"
              }
            ]
          }
        },
        "type": "object",
        "required": [
          "upload_session"
        ],
        "title": "FileScanResultRead"
      },
      "FileUploadCreate": {
        "properties": {
          "file_name": {
            "type": "string",
            "maxLength": 300,
            "minLength": 1,
            "title": "File Name"
          },
          "expected_sha256": {
            "type": "string",
            "pattern": "^[a-fA-F0-9]{64}$",
            "title": "Expected Sha256"
          },
          "expected_size_bytes": {
            "type": "integer",
            "exclusiveMinimum": 0.0,
            "title": "Expected Size Bytes"
          },
          "content_type": {
            "type": "string",
            "maxLength": 200,
            "minLength": 1,
            "title": "Content Type"
          }
        },
        "type": "object",
        "required": [
          "file_name",
          "expected_sha256",
          "expected_size_bytes",
          "content_type"
        ],
        "title": "FileUploadCreate"
      },
      "FileUploadRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "document_revision_id": {
            "type": "string",
            "title": "Document Revision Id"
          },
          "file_name": {
            "type": "string",
            "title": "File Name"
          },
          "object_key": {
            "type": "string",
            "title": "Object Key"
          },
          "expected_sha256": {
            "type": "string",
            "title": "Expected Sha256"
          },
          "expected_size_bytes": {
            "type": "integer",
            "title": "Expected Size Bytes"
          },
          "content_type": {
            "type": "string",
            "title": "Content Type"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          },
          "expires_at": {
            "type": "string",
            "format": "date-time",
            "title": "Expires At"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          },
          "completed_at": {
            "anyOf": [
              {
                "type": "string",
                "format": "date-time"
              },
              {
                "type": "null"
              }
            ],
            "title": "Completed At"
          },
          "upload_url": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Upload Url"
          }
        },
        "type": "object",
        "required": [
          "id",
          "document_revision_id",
          "file_name",
          "object_key",
          "expected_sha256",
          "expected_size_bytes",
          "content_type",
          "status",
          "error",
          "expires_at",
          "created_at",
          "created_by",
          "completed_at"
        ],
        "title": "FileUploadRead"
      },
      "FileVersionRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "document_revision_id": {
            "type": "string",
            "title": "Document Revision Id"
          },
          "upload_session_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Upload Session Id"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "file_name": {
            "type": "string",
            "title": "File Name"
          },
          "object_key": {
            "type": "string",
            "title": "Object Key"
          },
          "sha256": {
            "type": "string",
            "title": "Sha256"
          },
          "size_bytes": {
            "type": "integer",
            "title": "Size Bytes"
          },
          "content_type": {
            "type": "string",
            "title": "Content Type"
          },
          "scan_status": {
            "type": "string",
            "title": "Scan Status"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "document_revision_id",
          "upload_session_id",
          "version",
          "file_name",
          "object_key",
          "sha256",
          "size_bytes",
          "content_type",
          "scan_status",
          "created_at",
          "created_by"
        ],
        "title": "FileVersionRead"
      },
      "HTTPValidationError": {
        "properties": {
          "detail": {
            "items": {
              "$ref": "#/components/schemas/ValidationError"
            },
            "type": "array",
            "title": "Detail"
          }
        },
        "type": "object",
        "title": "HTTPValidationError"
      },
      "ObjectRelationCreate": {
        "properties": {
          "source_type": {
            "type": "string",
            "pattern": "^(PartRevision|DocumentRevision)$",
            "title": "Source Type"
          },
          "source_id": {
            "type": "string",
            "title": "Source Id"
          },
          "target_type": {
            "type": "string",
            "pattern": "^(PartRevision|DocumentRevision)$",
            "title": "Target Type"
          },
          "target_id": {
            "type": "string",
            "title": "Target Id"
          },
          "relation_type": {
            "type": "string",
            "pattern": "^(Specification|Drawing|Reference)$",
            "title": "Relation Type"
          }
        },
        "type": "object",
        "required": [
          "source_type",
          "source_id",
          "target_type",
          "target_id",
          "relation_type"
        ],
        "title": "ObjectRelationCreate"
      },
      "ObjectRelationRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "source_type": {
            "type": "string",
            "title": "Source Type"
          },
          "source_id": {
            "type": "string",
            "title": "Source Id"
          },
          "target_type": {
            "type": "string",
            "title": "Target Type"
          },
          "target_id": {
            "type": "string",
            "title": "Target Id"
          },
          "relation_type": {
            "type": "string",
            "title": "Relation Type"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "source_type",
          "source_id",
          "target_type",
          "target_id",
          "relation_type",
          "created_at",
          "created_by"
        ],
        "title": "ObjectRelationRead"
      },
      "PartClassification": {
        "type": "string",
        "enum": [
          "MECHANICAL",
          "ELECTRONIC",
          "PCB",
          "PACKAGING",
          "ASSEMBLY",
          "OTHER"
        ],
        "title": "PartClassification"
      },
      "PartCreate": {
        "properties": {
          "part_number": {
            "type": "string",
            "maxLength": 100,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Part Number"
          },
          "name": {
            "type": "string",
            "maxLength": 300,
            "minLength": 1,
            "title": "Name"
          },
          "classification": {
            "$ref": "#/components/schemas/PartClassification"
          },
          "site_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Site Id"
          },
          "project_id": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 100
              },
              {
                "type": "null"
              }
            ],
            "title": "Project Id"
          }
        },
        "type": "object",
        "required": [
          "part_number",
          "name",
          "classification"
        ],
        "title": "PartCreate"
      },
      "PartRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "part_number": {
            "type": "string",
            "title": "Part Number"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "classification": {
            "type": "string",
            "title": "Classification"
          },
          "site_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Site Id"
          },
          "project_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Project Id"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "part_number",
          "name",
          "classification",
          "site_id",
          "project_id",
          "version",
          "created_at",
          "created_by"
        ],
        "title": "PartRead"
      },
      "RelatedDocument": {
        "properties": {
          "relation_id": {
            "type": "string",
            "title": "Relation Id"
          },
          "relation_type": {
            "type": "string",
            "title": "Relation Type"
          },
          "document_id": {
            "type": "string",
            "title": "Document Id"
          },
          "document_number": {
            "type": "string",
            "title": "Document Number"
          },
          "title": {
            "type": "string",
            "title": "Title"
          },
          "document_revision_id": {
            "type": "string",
            "title": "Document Revision Id"
          },
          "revision": {
            "type": "string",
            "title": "Revision"
          },
          "state": {
            "type": "string",
            "title": "State"
          }
        },
        "type": "object",
        "required": [
          "relation_id",
          "relation_type",
          "document_id",
          "document_number",
          "title",
          "document_revision_id",
          "revision",
          "state"
        ],
        "title": "RelatedDocument"
      },
      "RevisionCreate": {
        "properties": {
          "revision": {
            "type": "string",
            "maxLength": 20,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Revision"
          },
          "description": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Description"
          },
          "attributes": {
            "additionalProperties": true,
            "type": "object",
            "title": "Attributes"
          }
        },
        "type": "object",
        "required": [
          "revision"
        ],
        "title": "RevisionCreate"
      },
      "RevisionRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "part_master_id": {
            "type": "string",
            "title": "Part Master Id"
          },
          "revision": {
            "type": "string",
            "title": "Revision"
          },
          "state": {
            "type": "string",
            "title": "State"
          },
          "description": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Description"
          },
          "attributes": {
            "additionalProperties": true,
            "type": "object",
            "title": "Attributes"
          },
          "version": {
            "type": "integer",
            "title": "Version"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          },
          "created_by": {
            "type": "string",
            "title": "Created By"
          },
          "updated_at": {
            "type": "string",
            "format": "date-time",
            "title": "Updated At"
          },
          "updated_by": {
            "type": "string",
            "title": "Updated By"
          }
        },
        "type": "object",
        "required": [
          "id",
          "part_master_id",
          "revision",
          "state",
          "description",
          "attributes",
          "version",
          "created_at",
          "created_by",
          "updated_at",
          "updated_by"
        ],
        "title": "RevisionRead"
      },
      "SavedSearchCreate": {
        "properties": {
          "name": {
            "type": "string",
            "maxLength": 100,
            "minLength": 1,
            "title": "Name"
          },
          "query": {
            "type": "string",
            "maxLength": 200,
            "minLength": 2,
            "title": "Query"
          }
        },
        "type": "object",
        "required": [
          "name",
          "query"
        ],
        "title": "SavedSearchCreate"
      },
      "SavedSearchRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "owner_id": {
            "type": "string",
            "title": "Owner Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "query": {
            "type": "string",
            "title": "Query"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          }
        },
        "type": "object",
        "required": [
          "id",
          "owner_id",
          "name",
          "query",
          "created_at"
        ],
        "title": "SavedSearchRead"
      },
      "SearchItem": {
        "properties": {
          "object_type": {
            "type": "string",
            "title": "Object Type"
          },
          "id": {
            "type": "string",
            "title": "Id"
          },
          "number": {
            "type": "string",
            "title": "Number"
          },
          "title": {
            "type": "string",
            "title": "Title"
          },
          "classification": {
            "type": "string",
            "title": "Classification"
          },
          "site_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Site Id"
          },
          "project_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Project Id"
          }
        },
        "type": "object",
        "required": [
          "object_type",
          "id",
          "number",
          "title",
          "classification",
          "site_id",
          "project_id"
        ],
        "title": "SearchItem"
      },
      "SearchRead": {
        "properties": {
          "items": {
            "items": {
              "$ref": "#/components/schemas/SearchItem"
            },
            "type": "array",
            "title": "Items"
          },
          "mode": {
            "type": "string",
            "title": "Mode"
          }
        },
        "type": "object",
        "required": [
          "items",
          "mode"
        ],
        "title": "SearchRead"
      },
      "SiteCreate": {
        "properties": {
          "code": {
            "type": "string",
            "maxLength": 32,
            "minLength": 1,
            "pattern": "^[A-Za-z0-9._-]+$",
            "title": "Code"
          },
          "name": {
            "type": "string",
            "maxLength": 200,
            "minLength": 1,
            "title": "Name"
          }
        },
        "type": "object",
        "required": [
          "code",
          "name"
        ],
        "title": "SiteCreate"
      },
      "SiteRead": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "code": {
            "type": "string",
            "title": "Code"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "title": "Created At"
          }
        },
        "type": "object",
        "required": [
          "id",
          "code",
          "name",
          "created_at"
        ],
        "title": "SiteRead"
      },
      "TransitionRequest": {
        "properties": {
          "target_state": {
            "type": "string",
            "maxLength": 32,
            "minLength": 1,
            "title": "Target State"
          },
          "reason": {
            "type": "string",
            "maxLength": 2000,
            "minLength": 3,
            "title": "Reason"
          }
        },
        "type": "object",
        "required": [
          "target_state",
          "reason"
        ],
        "title": "TransitionRequest"
      },
      "ValidationError": {
        "properties": {
          "loc": {
            "items": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "integer"
                }
              ]
            },
            "type": "array",
            "title": "Location"
          },
          "msg": {
            "type": "string",
            "title": "Message"
          },
          "type": {
            "type": "string",
            "title": "Error Type"
          },
          "input": {
            "title": "Input"
          },
          "ctx": {
            "type": "object",
            "title": "Context"
          }
        },
        "type": "object",
        "required": [
          "loc",
          "msg",
          "type"
        ],
        "title": "ValidationError"
      }
    },
    "securitySchemes": {
      "HTTPBearer": {
        "type": "http",
        "scheme": "bearer"
      }
    }
  }
}
````

### `domains\core\contracts\openapi.yaml`

````yaml
# AX-PLM 승인 Contract와 G2-2 EBOM Lifecycle 보완을 정의하며 중앙 패키지는 변경하지 않는다.
openapi: 3.1.0
info:
  title: AX PLM Service API
  version: 0.3.0-g2-2
  description: >
    Product·Revision·EBOM·Engineering Change·Engineering Document 메타데이터의
    독립 PLM 후보 계약이다. 모든 쓰기는 Idempotency-Key가 필수이고 오류는
    RFC 9457 Problem Details를 사용한다.
servers:
  - url: /api/v1
security:
  - bearerAuth: []
tags:
  - { name: Health }
  - { name: Products }
  - { name: Revisions }
  - { name: Structures }
  - { name: EngineeringChanges }
  - { name: EngineeringDocuments }

paths:
  /health:
    get:
      tags: [Health]
      operationId: getHealth
      security: []
      responses:
        "200":
          description: 서비스 Health
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Health" }

  /products:
    get:
      tags: [Products]
      operationId: listProducts
      parameters:
        - { name: status, in: query, schema: { $ref: "#/components/schemas/ProductStatus" } }
        - { name: productType, in: query, schema: { $ref: "#/components/schemas/ProductType" } }
        - { name: q, in: query, schema: { type: string, maxLength: 200 } }
        - { name: page, in: query, schema: { type: integer, minimum: 1, default: 1 } }
        - { name: size, in: query, schema: { type: integer, minimum: 1, maximum: 200, default: 50 } }
      responses:
        "200":
          description: Product 목록
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductPage" }
        default: { $ref: "#/components/responses/Error" }
    post:
      tags: [Products]
      operationId: createProduct
      parameters: [{ $ref: "#/components/parameters/IdempotencyKey" }]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ProductCreate" }
      responses:
        "201":
          description: Product 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Product" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /products/{id}:
    get:
      tags: [Products]
      operationId: getProduct
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Product 상세
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Product" }
        default: { $ref: "#/components/responses/Error" }
    patch:
      tags: [Products]
      operationId: updateProduct
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
        - { $ref: "#/components/parameters/IfMatchVersion" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ProductUpdate" }
      responses:
        "200":
          description: Product 수정
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Product" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /products/{id}/revisions:
    get:
      tags: [Revisions]
      operationId: listProductRevisions
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Product Revision 목록
          content:
            application/json:
              schema:
                type: array
                items: { $ref: "#/components/schemas/ItemRevision" }
        default: { $ref: "#/components/responses/Error" }
    post:
      tags: [Revisions]
      operationId: createProductRevision
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/RevisionCreate" }
      responses:
        "201":
          description: Draft Revision 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /revisions/{id}:
    get:
      tags: [Revisions]
      operationId: getRevision
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Revision 상세
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        default: { $ref: "#/components/responses/Error" }
    patch:
      tags: [Revisions]
      operationId: updateRevision
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
        - { $ref: "#/components/parameters/IfMatchVersion" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/RevisionUpdate" }
      responses:
        "200":
          description: Draft Revision 수정
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /revisions/{id}/submit:
    post:
      tags: [Revisions]
      operationId: submitRevision
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      responses:
        "200":
          description: Revision 검토 제출
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /revisions/{id}/release:
    post:
      tags: [Revisions]
      operationId: releaseRevision
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ApprovalCommand" }
      responses:
        "200":
          description: Revision Release와 이전 Revision Supersede
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /revisions/{id}/review:
    post:
      tags: [Revisions]
      operationId: reviewRevision
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ReviewCommand" }
      responses:
        "200":
          description: Reviewer 검토 완료 증적 기록
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ItemRevision" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /revisions/{id}/structures:
    get:
      tags: [Structures]
      operationId: listRevisionStructures
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Revision EBOM 목록
          content:
            application/json:
              schema:
                type: array
                items: { $ref: "#/components/schemas/ProductStructure" }
        default: { $ref: "#/components/responses/Error" }
    post:
      tags: [Structures]
      operationId: createRevisionStructure
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/StructureCreate" }
      responses:
        "201":
          description: Draft EBOM 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /structures/{id}:
    get:
      tags: [Structures]
      operationId: getStructure
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: EBOM 상세
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        default: { $ref: "#/components/responses/Error" }
    patch:
      tags: [Structures]
      operationId: updateStructure
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
        - { $ref: "#/components/parameters/IfMatchVersion" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/StructureUpdate" }
      responses:
        "200":
          description: Draft EBOM 수정
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /structures/{id}/release:
    post:
      tags: [Structures]
      operationId: releaseStructure
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ApprovalCommand" }
      responses:
        "200":
          description: EBOM Release
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /structures/{id}/submit:
    post:
      tags: [Structures]
      operationId: submitStructure
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      responses:
        "200":
          description: EBOM 검토 제출
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /structures/{id}/review:
    post:
      tags: [Structures]
      operationId: reviewStructure
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ReviewCommand" }
      responses:
        "200":
          description: EBOM Reviewer 검토 완료 증적 기록
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ProductStructure" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /products/{id}/where-used:
    get:
      tags: [Structures]
      operationId: getProductWhereUsed
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Component Where-used 결과
          content:
            application/json:
              schema:
                type: array
                items: { $ref: "#/components/schemas/WhereUsedResult" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes:
    get:
      tags: [EngineeringChanges]
      operationId: listEngineeringChanges
      parameters:
        - { name: type, in: query, schema: { $ref: "#/components/schemas/ChangeType" } }
        - { name: status, in: query, schema: { $ref: "#/components/schemas/ChangeStatus" } }
        - { name: sourceSystem, in: query, schema: { type: string, maxLength: 30 } }
        - { name: sourceRefId, in: query, schema: { type: string, maxLength: 100 } }
      responses:
        "200":
          description: Engineering Change 목록
          content:
            application/json:
              schema:
                type: array
                items: { $ref: "#/components/schemas/EngineeringChange" }
        default: { $ref: "#/components/responses/Error" }
    post:
      tags: [EngineeringChanges]
      operationId: createEngineeringChange
      parameters: [{ $ref: "#/components/parameters/IdempotencyKey" }]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ChangeCreate" }
      responses:
        "201":
          description: ECR 또는 ECO Draft 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}:
    get:
      tags: [EngineeringChanges]
      operationId: getEngineeringChange
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Engineering Change 상세
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/submit:
    post:
      tags: [EngineeringChanges]
      operationId: submitEngineeringChange
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      responses:
        "200":
          description: Engineering Change 제출
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/impacts:
    post:
      tags: [EngineeringChanges]
      operationId: addChangeImpact
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ImpactCreate" }
      responses:
        "201":
          description: 변경 영향 Snapshot 등록
          content:
            application/json:
              schema: { $ref: "#/components/schemas/ChangeImpact" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/approve:
    post:
      tags: [EngineeringChanges]
      operationId: approveEngineeringChange
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ApprovalCommand" }
      responses:
        "200":
          description: ECR 또는 ECO 승인
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/reject:
    post:
      tags: [EngineeringChanges]
      operationId: rejectEngineeringChange
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/RejectionCommand" }
      responses:
        "200":
          description: ECR 또는 ECO 반려
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/convert-to-eco:
    post:
      tags: [EngineeringChanges]
      operationId: convertEcrToEco
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      responses:
        "201":
          description: 승인 ECR 기반 ECO Draft 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/start:
    post:
      tags: [EngineeringChanges]
      operationId: startEngineeringChangeImplementation
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      responses:
        "200":
          description: 승인 ECO 시행 시작
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-changes/{id}/complete:
    post:
      tags: [EngineeringChanges]
      operationId: completeEngineeringChange
      parameters:
        - { $ref: "#/components/parameters/Id" }
        - { $ref: "#/components/parameters/IdempotencyKey" }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/ChangeCompletionCommand" }
      responses:
        "200":
          description: ECO 완료와 새 Baseline Release
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringChange" }
        "403": { $ref: "#/components/responses/Forbidden" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-documents:
    post:
      tags: [EngineeringDocuments]
      operationId: createEngineeringDocument
      parameters: [{ $ref: "#/components/parameters/IdempotencyKey" }]
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/DocumentCreate" }
      responses:
        "201":
          description: Engineering Document 메타데이터 생성
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringDocument" }
        "409": { $ref: "#/components/responses/Conflict" }
        default: { $ref: "#/components/responses/Error" }

  /engineering-documents/{id}:
    get:
      tags: [EngineeringDocuments]
      operationId: getEngineeringDocument
      parameters: [{ $ref: "#/components/parameters/Id" }]
      responses:
        "200":
          description: Engineering Document 메타데이터 조회
          content:
            application/json:
              schema: { $ref: "#/components/schemas/EngineeringDocument" }
        default: { $ref: "#/components/responses/Error" }

components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, bearerFormat: JWT }

  parameters:
    Id:
      name: id
      in: path
      required: true
      schema: { type: string, format: uuid }
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      schema: { type: string, minLength: 1, maxLength: 128 }
    IfMatchVersion:
      name: If-Match-Version
      in: header
      required: true
      schema: { type: integer, minimum: 1 }

  responses:
    Error:
      description: RFC 9457 Problem Details
      content:
        application/problem+json:
          schema: { $ref: "#/components/schemas/Problem" }
    Conflict:
      description: 상태·Version·불변식 충돌
      content:
        application/problem+json:
          schema: { $ref: "#/components/schemas/Problem" }
    Forbidden:
      description: 역할·직무분리·회사 경계 위반
      content:
        application/problem+json:
          schema: { $ref: "#/components/schemas/Problem" }

  schemas:
    Health:
      type: object
      required: [status, service, version]
      properties:
        status: { type: string, const: ok }
        service: { type: string, const: ax-plm }
        version: { type: string }

    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string }
        traceId: { type: string }
        errors:
          type: array
          items:
            type: object
            required: [field, message]
            properties:
              field: { type: string }
              message: { type: string }

    ProductType:
      type: string
      enum: [PRODUCT, SEMI_PRODUCT, RAW_MATERIAL, COMPONENT, CONSUMABLE]
    ProductStatus:
      type: string
      enum: [DRAFT, ACTIVE, INACTIVE, OBSOLETE]
    RevisionStatus:
      type: string
      enum: [DRAFT, IN_REVIEW, RELEASED, SUPERSEDED, CANCELLED]
    StructureStatus:
      type: string
      enum: [DRAFT, IN_REVIEW, RELEASED, SUPERSEDED]
    ChangeType:
      type: string
      enum: [ECR, ECO]
    ChangeStatus:
      type: string
      enum: [DRAFT, SUBMITTED, IMPACT_ANALYSIS, APPROVED, CONVERTED, REJECTED, IN_IMPLEMENTATION, COMPLETED, CANCELLED]
    ChangePriority:
      type: string
      enum: [LOW, MEDIUM, HIGH, CRITICAL]
    DocumentStatus:
      type: string
      enum: [DRAFT, IN_REVIEW, RELEASED, SUPERSEDED, CANCELLED]

    Product:
      type: object
      required: [id, productCode, productName, productType, baseUom, status, companyCode, version]
      properties:
        id: { type: string, format: uuid, description: MDM Item UUID 승계 }
        productCode: { type: string, maxLength: 50 }
        productName: { type: string, maxLength: 200 }
        productNameEn: { type: string, maxLength: 200 }
        productType: { $ref: "#/components/schemas/ProductType" }
        productGroup: { type: string, maxLength: 50 }
        baseUom: { type: string, maxLength: 10 }
        status: { $ref: "#/components/schemas/ProductStatus" }
        companyCode: { type: string, maxLength: 10 }
        plantCode: { type: string, maxLength: 10 }
        currentRevisionId: { type: string, format: uuid }
        version: { type: integer, minimum: 1 }
        createdAt: { type: string, format: date-time }
        updatedAt: { type: string, format: date-time }
    ProductCreate:
      type: object
      required: [productCode, productName, productType, baseUom]
      properties:
        productCode: { type: string, maxLength: 50 }
        productName: { type: string, maxLength: 200 }
        productNameEn: { type: string, maxLength: 200 }
        productType: { $ref: "#/components/schemas/ProductType" }
        productGroup: { type: string, maxLength: 50 }
        baseUom: { type: string, maxLength: 10 }
        plantCode: { type: string, maxLength: 10 }
        legacyMdmItemId: { type: string, format: uuid }
    ProductUpdate:
      type: object
      minProperties: 1
      properties:
        productName: { type: string, maxLength: 200 }
        productNameEn: { type: string, maxLength: 200 }
        productGroup: { type: string, maxLength: 50 }
        status: { $ref: "#/components/schemas/ProductStatus" }
    ProductPage:
      type: object
      required: [items, page, size, total]
      properties:
        items:
          type: array
          items: { $ref: "#/components/schemas/Product" }
        page: { type: integer }
        size: { type: integer }
        total: { type: integer }

    ItemRevision:
      type: object
      required: [id, productId, revisionCode, status, version]
      properties:
        id: { type: string, format: uuid }
        productId: { type: string, format: uuid }
        revisionCode: { type: string, maxLength: 20 }
        spec: { type: string, maxLength: 2000 }
        drawingNo: { type: string, maxLength: 100 }
        status: { $ref: "#/components/schemas/RevisionStatus" }
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date }
        releasedAt: { type: string, format: date-time }
        releasedBy: { type: string, maxLength: 100 }
        submittedAt: { type: string, format: date-time }
        submittedBy: { type: string, maxLength: 100 }
        reviewedAt: { type: string, format: date-time }
        reviewedBy: { type: string, maxLength: 100 }
        reviewComment: { type: string, maxLength: 2000 }
        supersedesRevisionId: { type: string, format: uuid }
        changeId: { type: string, format: uuid }
        version: { type: integer, minimum: 1 }
    RevisionCreate:
      type: object
      required: [revisionCode]
      properties:
        revisionCode: { type: string, maxLength: 20 }
        spec: { type: string, maxLength: 2000 }
        drawingNo: { type: string, maxLength: 100 }
        effectiveFrom: { type: string, format: date }
        supersedesRevisionId: { type: string, format: uuid }
        changeId: { type: string, format: uuid }
    RevisionUpdate:
      type: object
      minProperties: 1
      properties:
        spec: { type: string, maxLength: 2000 }
        drawingNo: { type: string, maxLength: 100 }
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date }

    ProductStructure:
      type: object
      required: [id, parentRevisionId, structureVersion, status, lines, version]
      properties:
        id: { type: string, format: uuid }
        parentRevisionId: { type: string, format: uuid }
        structureVersion: { type: string, maxLength: 20 }
        status: { $ref: "#/components/schemas/StructureStatus" }
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date }
        legacyMdmBomId: { type: string, format: uuid }
        createdBy: { type: string, maxLength: 100 }
        submittedAt: { type: string, format: date-time }
        submittedBy: { type: string, maxLength: 100 }
        reviewedAt: { type: string, format: date-time }
        reviewedBy: { type: string, maxLength: 100 }
        reviewComment: { type: string, maxLength: 2000 }
        releasedAt: { type: string, format: date-time }
        releasedBy: { type: string, maxLength: 100 }
        previousStructureId: { type: string, format: uuid }
        lines:
          type: array
          items: { $ref: "#/components/schemas/StructureLine" }
        version: { type: integer, minimum: 1 }
    StructureLine:
      type: object
      required: [id, sequence, componentProductId, quantity, scrapRate]
      properties:
        id: { type: string, format: uuid }
        sequence: { type: integer, minimum: 1 }
        componentProductId: { type: string, format: uuid }
        componentRevisionId: { type: string, format: uuid }
        quantity: { type: string, pattern: "^[0-9]+(\\.[0-9]{1,6})?$" }
        scrapRate: { type: string, pattern: "^(0(\\.[0-9]{1,4})?|1(\\.0{1,4})?)$" }
        note: { type: string, maxLength: 500 }
    StructureCreate:
      type: object
      required: [structureVersion, effectiveFrom, lines]
      properties:
        structureVersion: { type: string, maxLength: 20 }
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date }
        legacyMdmBomId: { type: string, format: uuid }
        lines:
          type: array
          minItems: 1
          items: { $ref: "#/components/schemas/StructureLineInput" }
    StructureUpdate:
      type: object
      minProperties: 1
      properties:
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date }
        lines:
          type: array
          minItems: 1
          items: { $ref: "#/components/schemas/StructureLineInput" }
    StructureLineInput:
      type: object
      required: [sequence, componentProductId, quantity]
      properties:
        sequence: { type: integer, minimum: 1 }
        componentProductId: { type: string, format: uuid }
        componentRevisionId: { type: string, format: uuid }
        quantity: { type: string, pattern: "^[0-9]+(\\.[0-9]{1,6})?$" }
        scrapRate: { type: string, pattern: "^(0(\\.[0-9]{1,4})?|1(\\.0{1,4})?)$", default: "0" }
        note: { type: string, maxLength: 500 }
    WhereUsedResult:
      type: object
      required: [parentProductId, parentRevisionId, structureId, paths]
      properties:
        parentProductId: { type: string, format: uuid }
        parentRevisionId: { type: string, format: uuid }
        structureId: { type: string, format: uuid }
        paths:
          type: array
          items:
            type: array
            items: { type: string, format: uuid }

    EngineeringChange:
      type: object
      required: [id, changeNo, type, status, title, reason, priority, requestedBy, impacts, actions, version]
      properties:
        id: { type: string, format: uuid }
        changeNo: { type: string, maxLength: 50 }
        type: { $ref: "#/components/schemas/ChangeType" }
        status: { $ref: "#/components/schemas/ChangeStatus" }
        title: { type: string, maxLength: 200 }
        reason: { type: string, maxLength: 2000 }
        priority: { $ref: "#/components/schemas/ChangePriority" }
        requestedBy: { type: string, maxLength: 100 }
        approvedBy: { type: string, maxLength: 100 }
        sourceSystem: { type: string, maxLength: 30 }
        sourceRefType: { type: string, maxLength: 50 }
        sourceRefId: { type: string, maxLength: 100 }
        parentEcrId: { type: string, format: uuid }
        impacts:
          type: array
          items: { $ref: "#/components/schemas/ChangeImpact" }
        actions:
          type: array
          items: { $ref: "#/components/schemas/ChangeAction" }
        version: { type: integer, minimum: 1 }
    ChangeCreate:
      type: object
      required: [type, title, reason, priority]
      properties:
        type: { $ref: "#/components/schemas/ChangeType" }
        title: { type: string, maxLength: 200 }
        reason: { type: string, maxLength: 2000 }
        priority: { $ref: "#/components/schemas/ChangePriority" }
        sourceSystem: { type: string, maxLength: 30 }
        sourceRefType: { type: string, maxLength: 50 }
        sourceRefId: { type: string, maxLength: 100 }
        parentEcrId: { type: string, format: uuid }
    ChangeImpact:
      type: object
      required: [id, targetType, targetId, snapshot, impactType, disposition]
      properties:
        id: { type: string, format: uuid }
        targetType: { type: string, enum: [PRODUCT, REVISION, STRUCTURE, DOCUMENT, EXTERNAL_REF] }
        targetId: { type: string, maxLength: 100 }
        snapshot: { type: object, additionalProperties: true }
        impactType: { type: string, enum: [FORM, FIT, FUNCTION, COST, QUALITY, SUPPLY, MANUFACTURING, COMPLIANCE] }
        disposition: { type: string, enum: [CHANGE_REQUIRED, REVIEW_REQUIRED, NO_IMPACT] }
        comment: { type: string, maxLength: 2000 }
    ImpactCreate:
      type: object
      required: [targetType, targetId, impactType, disposition]
      properties:
        targetType: { type: string, enum: [PRODUCT, REVISION, STRUCTURE, DOCUMENT, EXTERNAL_REF] }
        targetId: { type: string, maxLength: 100 }
        impactType: { type: string, enum: [FORM, FIT, FUNCTION, COST, QUALITY, SUPPLY, MANUFACTURING, COMPLIANCE] }
        disposition: { type: string, enum: [CHANGE_REQUIRED, REVIEW_REQUIRED, NO_IMPACT] }
        comment: { type: string, maxLength: 2000 }
    ChangeAction:
      type: object
      required: [id, actionType, ownerId, status]
      properties:
        id: { type: string, format: uuid }
        actionType: { type: string, enum: [CREATE_REVISION, UPDATE_EBOM, UPDATE_DOCUMENT, REQUEST_EXTERNAL_REVIEW] }
        ownerId: { type: string, maxLength: 100 }
        dueAt: { type: string, format: date-time }
        status: { type: string, enum: [OPEN, IN_PROGRESS, COMPLETED, CANCELLED] }
        resultRef: { type: string, maxLength: 200 }

    ApprovalCommand:
      type: object
      required: [comment]
      properties:
        comment: { type: string, minLength: 1, maxLength: 2000 }
    ReviewCommand:
      type: object
      required: [comment]
      properties:
        comment: { type: string, minLength: 1, maxLength: 2000 }
    RejectionCommand:
      type: object
      required: [reason]
      properties:
        reason: { type: string, minLength: 1, maxLength: 2000 }
    ChangeCompletionCommand:
      type: object
      required: [comment, releaseRevisionIds]
      properties:
        comment: { type: string, minLength: 1, maxLength: 2000 }
        releaseRevisionIds:
          type: array
          minItems: 1
          items: { type: string, format: uuid }
        releaseStructureIds:
          type: array
          items: { type: string, format: uuid }

    EngineeringDocument:
      type: object
      required: [id, documentNo, revision, title, storageUri, checksum, status]
      properties:
        id: { type: string, format: uuid }
        documentNo: { type: string, maxLength: 100 }
        revision: { type: string, maxLength: 20 }
        title: { type: string, maxLength: 200 }
        storageUri: { type: string, format: uri, maxLength: 2000 }
        checksum: { type: string, pattern: "^[a-fA-F0-9]{64}$" }
        mimeType: { type: string, maxLength: 100 }
        status: { $ref: "#/components/schemas/DocumentStatus" }
        productId: { type: string, format: uuid }
        revisionId: { type: string, format: uuid }
        sourceSystem: { type: string, maxLength: 30 }
        sourceRefId: { type: string, maxLength: 100 }
    DocumentCreate:
      type: object
      required: [documentNo, revision, title, storageUri, checksum]
      properties:
        documentNo: { type: string, maxLength: 100 }
        revision: { type: string, maxLength: 20 }
        title: { type: string, maxLength: 200 }
        storageUri: { type: string, format: uri, maxLength: 2000 }
        checksum: { type: string, pattern: "^[a-fA-F0-9]{64}$" }
        mimeType: { type: string, maxLength: 100 }
        productId: { type: string, format: uuid }
        revisionId: { type: string, format: uuid }
        sourceSystem: { type: string, maxLength: 30 }
        sourceRefId: { type: string, maxLength: 100 }
````

### `domains\core\contracts\plm-event-proposals.yaml`

````yaml
# AX-PLM Event 계약과 MDM 소유 발행 경계를 정의한다.
catalogVersion: 0.2.0-adr-020
cloudEventsVersion: "1.0"
owner: PLM
sourceProposal: urn:ax:plm

mdmOwnedEvents:
  - type: com.ax.mdm.item.created.v1
    rule: MDM만 발행하며 PLM 직접 발행을 금지한다.
  - type: com.ax.mdm.item.updated.v1
    rule: MDM만 발행하며 PLM 직접 발행을 금지한다.
  - type: com.ax.mdm.item.deactivated.v1
    rule: MDM만 발행하며 PLM 직접 발행을 금지한다.
  - type: com.ax.mdm.bom.released.v1
    rule: MDM만 발행하며 PLM 직접 발행을 금지한다.

mdmDelegation:
  mode: INTERNAL_API
  status: CONTRACT_REQUIRED
  rule: 승인된 멱등·재처리 계약 전까지 PLM이 임의 호출이나 대체 Event를 추가하지 않는다.

registeredEvents:
  - type: com.ax.plm.revision.released.v1
    version: 1
    trigger: ItemRevision이 RELEASED로 전이하고 이전 Current Revision이 SUPERSEDED될 때.
    businessKey: "{companyCode}:{productId}:{revisionCode}"
    payload:
      required:
        - productId
        - productCode
        - revisionId
        - revisionCode
        - status
        - effectiveFrom
        - companyCode
      properties:
        productId: { type: string, format: uuid }
        productCode: { type: string }
        revisionId: { type: string, format: uuid }
        revisionCode: { type: string }
        status: { type: string, const: RELEASED }
        effectiveFrom: { type: string, format: date }
        effectiveTo: { type: string, format: date, optional: true }
        supersedesRevisionId: { type: string, format: uuid, optional: true }
        changeId: { type: string, format: uuid, optional: true }
        drawingNo: { type: string, optional: true }
        companyCode: { type: string }

  - type: com.ax.plm.engineering-change.approved.v1
    version: 1
    trigger: ECR 또는 ECO가 APPROVED로 전이할 때.
    businessKey: "{companyCode}:{changeNo}"
    payload:
      required:
        - changeId
        - changeNo
        - changeType
        - status
        - approvedAt
        - approvedBy
        - companyCode
      properties:
        changeId: { type: string, format: uuid }
        changeNo: { type: string }
        changeType: { type: string, enum: [ECR, ECO] }
        status: { type: string, const: APPROVED }
        approvedAt: { type: string, format: date-time }
        approvedBy: { type: string }
        sourceSystem: { type: string, optional: true }
        sourceRefType: { type: string, optional: true }
        sourceRefId: { type: string, optional: true }
        impactedTargets:
          type: array
          items:
            targetType: { type: string }
            targetId: { type: string }
        companyCode: { type: string }

  - type: com.ax.plm.engineering-change.completed.v1
    version: 1
    trigger: ECO 시행 Action과 새 Baseline 검증이 끝나 COMPLETED로 전이할 때.
    businessKey: "{companyCode}:{changeNo}"
    payload:
      required:
        - changeId
        - changeNo
        - status
        - completedAt
        - releasedRevisionIds
        - companyCode
      properties:
        changeId: { type: string, format: uuid }
        changeNo: { type: string }
        status: { type: string, const: COMPLETED }
        completedAt: { type: string, format: date-time }
        releasedRevisionIds:
          type: array
          items: { type: string, format: uuid }
        releasedStructureIds:
          type: array
          items: { type: string, format: uuid }
        sourceSystem: { type: string, optional: true }
        sourceRefType: { type: string, optional: true }
        sourceRefId: { type: string, optional: true }
        companyCode: { type: string }

delivery:
  mode: at-least-once
  producer:
    pattern: transactional-outbox
  consumer:
    idempotency:
      keys: [eventId, businessKey, payloadHash]
  retry:
    required: true
  dlq:
    required: true
  ordering:
    key: businessKey

compatibilityRules:
  - 기존 필수 필드 삭제와 의미 변경을 금지한다.
  - 선택 필드 가산은 하위호환 검증 후 허용한다.
  - Event ID는 재시도에서 유지한다.
  - Product UUID와 Product Code를 Cutover 전후 유지한다.
  - 중앙 Catalog 등록과 버전 승격은 Platform Team이 수행한다.
````

### `domains\core\contracts\rd-npi-integration.yaml`

````yaml
# R&D NPI와 PLM Product Baseline 연계 후보 계약이다.
contractVersion: 0.1.0-g0-proposal
parties:
  provider: AX-PLM
  consumer: AX-R&D

ownership:
  plm:
    - Product
    - ItemRevision
    - EBOM
    - EngineeringChange
    - ProductReleaseGate
    - ProductBaseline
  rd:
    - Project
    - NpiExecution
    - TestPlan
    - TestResult
    - TechnicalDocumentContent
    - Schedule

interactions:
  - id: RND-PLM-001
    name: Released Product Baseline 조회
    direction: R&D_TO_PLM
    protocol: REST
    operations:
      - GET /api/v1/products/{id}
      - GET /api/v1/products/{id}/revisions
      - GET /api/v1/revisions/{id}/structures
    rdStores:
      - productId
      - revisionId
      - structureId
      - baselineSnapshot
    forbidden:
      - PLM DB 직접 조회
      - R&D가 Product·Revision·EBOM 원본 수정

  - id: RND-PLM-002
    name: NPI 설계변경 요청
    direction: R&D_TO_PLM
    protocol: REST
    operation: POST /api/v1/engineering-changes
    idempotencyKey: required
    requestBinding:
      type: ECR
      sourceSystem: RND
      sourceRefType: NPI_TASK
      sourceRefId: R&D NPI Task ID
      title: R&D 변경요청 제목
      reason: 시험·검토에서 확인한 변경사유
      priority: LOW|MEDIUM|HIGH|CRITICAL
    responseBinding:
      plmChangeId: EngineeringChange.id
      changeNo: EngineeringChange.changeNo
      status: EngineeringChange.status
    forbidden:
      - R&D Project·Test·Document 본문 복제
      - PLM이 R&D 업무상태 변경

  - id: RND-PLM-003
    name: 변경 승인·완료 상태 소비
    direction: PLM_TO_R&D
    protocol: Event
    events:
      - com.ax.plm.engineering-change.approved.v1
      - com.ax.plm.engineering-change.completed.v1
      - com.ax.plm.revision.released.v1
    correlation:
      sourceSystem: RND
      sourceRefType: NPI_TASK
      sourceRefId: R&D NPI Task ID
    consumerRule:
      - Event ID·Business Key·Payload Hash로 멱등 처리한다.
      - R&D는 NPI 실행 Projection만 갱신한다.
      - PLM Product Baseline을 로컬에서 원본으로 수정하지 않는다.

errorHandling:
  problemDetails: RFC9457
  retryableStatuses: [429, 502, 503, 504]
  nonRetryableStatuses: [400, 401, 403, 404, 409, 422]
  duplicateRequest:
    sameKeySameBody: 기존 응답 재생
    sameKeyDifferentBody: HTTP 409
  eventDelivery:
    mode: at-least-once
    retry: required
    dlq: required

security:
  authentication: OIDC Bearer JWT
  serviceRole: plm:integration
  companyBoundary: JWT company_code와 대상 Product company_code 일치
  audit:
    - actor
    - roles
    - companyCode
    - sourceRefId
    - action
    - traceId
    - occurredAt

acceptanceCriteria:
  - 동일 R&D NPI Task 요청 재전송에서 ECR이 중복 생성되지 않는다.
  - R&D는 Released Product Baseline만 실행 기준으로 사용한다.
  - PLM에는 R&D 과제·시험·문서 본문이 저장되지 않는다.
  - PLM 변경상태 Event가 R&D 상관키로 정확히 귀속된다.
  - 타 회사 Product와 NPI Task 연계를 차단한다.
````

## AX-EP 공통 기준선 정합화 부록

- 공개 계약은 현재 OpenAPI 3.1과 AsyncAPI/CloudEvents 초안을 보존한다. AX-EP 기준에 맞춰 `/api/v1/`, RFC 9457, 쓰기 `Idempotency-Key`, 중앙 Event Catalog, Transactional Outbox를 정본으로 관리한다.
- 현재 개발 인증 헤더와 SQLite 시험 편의 설정은 운영 계약이 아니다. PostgreSQL 도메인 스키마 분리와 OIDC/Keycloak 검증을 별도 통합 게이트로 둔다.
- 이벤트 계약 변경은 PLM 문서에서 임의 승격하지 않고 Platform Team의 중앙 Catalog 등록과 승인된 producer/consumer 경계를 거친다. 다른 도메인 DB 직접 FK·JOIN·Dual Write는 추가하지 않는다.
- 추가 API 검증은 OpenAPI 문서와 런타임 스키마 일치, 오류 모델, 멱등키 오용 차단, ETag/동시성, 회사·사업장 범위, CloudEvents 봉투·중복 소비·Outbox 재처리 시험이다.
