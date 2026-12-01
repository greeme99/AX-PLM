# PLM-05 — 검증 코드와 실행 문서

> 소스 코드 묶음입니다. 원본 경로를 각 파일 제목에 보존했습니다. 환경별 비밀값, DB·캐시·빌드 결과와 생성물은 제외했습니다.

## 포함 파일

- `.claude\memory\pending\README.md`
- `.claude\skills\pending\README.md`
- `.Codex\memory\pending\README.md`
- `.Codex\skills\pending\README.md`
- `apps/api\migrations\README.md`
- `apps/api\README.md`
- `apps/api\scripts/compose_smoke.py`
- `apps/api\scripts/export_openapi.py`
- `apps/api\tests\conftest.py`
- `apps/api\tests\test_db_migrate.py`
- `apps/api\tests\test_migration.py`
- `apps/api\tests\test_search.py`
- `apps/api\tests\test_vertical_slice.py`
- `deploy/README.md`
- `docs/00-development-plan.md`
- `docs/01-srs.md`
- `docs/02-prd-fs.md`
- `docs/03-ia-architecture.md`
- `docs/04-wireframes.md`
- `docs/05-design-system.md`
- `docs/06-development-guide.md`
- `docs/07-test-plan.md`
- `docs/08-deployment-transition.md`
- `docs/09-operations-runbook.md`
- `docs/data-migration-guide.md`
- `docs/glossary.md`
- `docs/implementation-status.md`
- `docs/README.md`
- `docs/release-gates\01-component-integration.md`
- `docs/reports\AX-PLM-development-progress-v1.0.0.md`
- `docs/reports\AX-PLM-development-progress-v1.1.0.html`
- `docs/reports\AX-PLM-development-progress-v1.2.0.html`
- `docs/reports\CHANGELOG.md`
- `docs/reports\HANDOFF.md`
- `docs/reports\README.md`
- `docs/templates\migration-bom.csv`
- `docs/templates\migration-parts.csv`
- `docs/traceability.csv`
- `memory\pending\README.md`
- `README.md`

## 파일 내용

### `.claude\memory\pending\README.md`

````md
# pending/

이 프로젝트 메모리에 반영 대기 중인 초안. 형식과 처리 절차는 전역
`Documents\Claude\memory\pending\README.md`와 동일하다. 비어 있는 것이 정상 상태다.
````

### `.claude\skills\pending\README.md`

````md
# pending/

`skill_create`/`skill_patch` 등으로 제안된 스킬 변경 초안이 승인을 기다리는 곳이다.
형식: `<slug>.md` 파일에 `action(create|patch|edit|delete)`, 대상 스킬명, 변경 diff 또는 전체 내용, 사유를 적는다.
승인되면 실제 `.claude\skills\<name>\SKILL.md`에 반영 후 이 파일을 삭제한다. 비어 있는 것이 정상 상태다.
````

### `.Codex\memory\pending\README.md`

````md
# Project Memory Pending

호환성을 위해 유지하는 프로젝트 memory pending 위치다. 새 초안은 기본적으로 `memory/pending/`에 만들고 `target: project-memory`를 사용한다.
````

### `.Codex\skills\pending\README.md`

````md
# Skill Pending

재사용 가치와 검증 근거가 있는 절차의 미승인 초안을 둔다.

```text
target: skill
action: create | patch
skill_name: lowercase-hyphen-slug
old_text: patch 대상 문자열
---
create면 완전한 SKILL.md, patch면 교체할 문자열
---
reason: 재사용 근거와 성공한 검증
```

승인 후 `Resolve-LearningDraft.ps1`로 반영한다. `patch`는 정확히 한 번 나타나는 `old_text`만 교체한다.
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

### `apps/api\README.md`

````md
# AX-PLM API

FastAPI와 SQLAlchemy로 구현한 AX-PLM 코어 수직 슬라이스입니다. 로컬 단위 시험은 SQLite, 통합·운영 환경은 PostgreSQL을 사용합니다.

개발 헤더 인증은 `AXPLM_AUTH_MODE=development`에서만 동작합니다.

- `X-User-ID`: 개발 사용자 ID
- `X-Roles`: 쉼표로 구분한 역할
- `X-Site-IDs`, `X-Project-IDs`: 개발용 접근 범위

운영에서는 `AXPLM_AUTH_MODE=oidc`와 Keycloak issuer/audience를 설정해야 합니다.

## 품목·BOM 이관

운영 데이터에는 먼저 `--dry-run`을 실행하고 생성된 대사 JSON을 데이터 오너가 승인해야 합니다.

```powershell
axplm-migrate `
  --parts ..\..\docs/templates\migration-parts.csv `
  --bom ..\..\docs/templates\migration-bom.csv `
  --actor migration.operator `
  --report migration-report.json `
  --dry-run
```

CSV와 XLSX를 지원합니다. XLSX는 `parts`, `bom` 시트를 우선 사용하며 시트가 없으면 활성 시트를 읽습니다. 상세 절차는 `docs/data-migration-guide.md`를 따릅니다.
````

### `apps/api\scripts/compose_smoke.py`

````py
"""Run against the isolated development Compose stack from the API container."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
import uuid
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import nats
import psycopg

from axplm.file_scanner import ClamAvMalwareScanner
from axplm.storage import MinioObjectStorage

API_BASE = "http://api:8000"
HEADERS = {"X-User-ID": "compose-smoke", "X-Roles": "admin"}
CHECKS: list[str] = []


def record(name: str) -> None:
    CHECKS.append(name)
    print(f"PASS {name}", flush=True)


def request_json(url: str, *, method: str = "GET", body: dict | None = None) -> dict | list:
    data = json.dumps(body).encode() if body is not None else None
    headers = {**HEADERS, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"{method} {url}: {exc.code} {exc.read().decode()}") from exc


def api(path: str, *, method: str = "GET", body: dict | None = None) -> dict | list:
    return request_json(API_BASE + path, method=method, body=body)


def wait_for(name: str, predicate, timeout: int = 90):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            result = predicate()
            if result:
                record(name)
                return result
        except Exception as exc:
            last_error = exc
        time.sleep(2)
    raise RuntimeError(f"{name} timed out: {last_error}")


def database_url() -> str:
    return os.environ["AXPLM_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)


def check_database() -> None:
    with psycopg.connect(database_url()) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM schema_migrations")
        assert cursor.fetchone()[0] == 8, "Expected migrations 0001–0008"
        cursor.execute("SELECT to_regclass('public.saved_searches')")
        assert cursor.fetchone()[0] == "saved_searches"
    record("PostgreSQL migrations 0001–0008")


def check_keycloak() -> None:
    metadata = wait_for(
        "Keycloak realm discovery",
        lambda: request_json("http://keycloak:8080/realms/axplm/.well-known/openid-configuration"),
        timeout=120,
    )
    assert metadata["issuer"].endswith("/realms/axplm")
    assert metadata["jwks_uri"]
    jwks = wait_for("Keycloak JWKS reachable", lambda: request_json(metadata["jwks_uri"]))
    assert jwks["keys"], "Keycloak has no signing key"


def check_opensearch() -> None:
    health = wait_for(
        "OpenSearch cluster response",
        lambda: request_json("http://opensearch:9200/_cluster/health"),
        timeout=120,
    )
    assert health["status"] in {"green", "yellow"}
    record("OpenSearch cluster health")


async def check_nats() -> None:
    client = await nats.connect(os.environ.get("AXPLM_NATS_URL", "nats://nats:4222"))
    try:
        stream = await client.jetstream().stream_info("AXPLM_EVENTS")
        assert stream.config.name == "AXPLM_EVENTS"
        assert stream.state.messages > 0
    finally:
        await client.drain()
    record("NATS JetStream received Outbox event")


def check_outbox_published(part_id: str) -> bool:
    with psycopg.connect(database_url()) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT published_at, last_error FROM outbox_events "
            "WHERE aggregate_id = %s AND event_type = %s",
            (part_id, "com.axplm.search.record.upsert.v1"),
        )
        rows = cursor.fetchall()
        return bool(rows) and all(published is not None and not error for published, error in rows)


def check_search_projection(part_number: str, part_id: str) -> None:
    def indexed() -> bool:
        result = api(f"/api/v1/search?q={quote(part_number)}&limit=20")
        return result["mode"] == "opensearch" and any(
            item["id"] == part_id for item in result["items"]
        )

    wait_for("Outbox published to NATS", lambda: check_outbox_published(part_id))
    wait_for("OpenSearch projection visible through API", indexed)
    asyncio.run(check_nats())


def check_file_pipeline(suffix: str) -> None:
    storage = MinioObjectStorage()
    wait_for("MinIO bucket ready", lambda: storage.client.bucket_exists(storage.bucket))
    document = api(
        "/api/v1/documents",
        method="POST",
        body={
            "document_number": f"SMOKE-DOC-{suffix}",
            "title": "Compose smoke document",
            "classification": "TEST",
        },
    )
    revision = api(
        f"/api/v1/documents/{document['id']}/revisions",
        method="POST",
        body={"revision": "A"},
    )
    content = b"AX-PLM Compose integration clean file\n"
    digest = hashlib.sha256(content).hexdigest()
    session = api(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        method="POST",
        body={
            "file_name": "compose-smoke.txt",
            "expected_sha256": digest,
            "expected_size_bytes": len(content),
            "content_type": "text/plain",
        },
    )
    upload = Request(
        session["upload_url"], data=content, method="PUT", headers={"Content-Type": "text/plain"}
    )
    with urlopen(upload, timeout=20) as response:
        assert response.status == 200
    record("MinIO presigned upload")

    def clean_file():
        files = api(f"/api/v1/document-revisions/{revision['id']}/files")
        return next(
            (item for item in files if item["sha256"] == digest and item["scan_status"] == "CLEAN"),
            None,
        )

    file_version = wait_for("ClamAV clean scan and file promotion", clean_file, timeout=180)
    response = storage.client.get_object(storage.bucket, file_version["object_key"])
    try:
        assert response.read() == content
    finally:
        response.close()
        response.release_conn()
    record("MinIO promoted file checksum")


def main() -> None:
    suffix = uuid.uuid4().hex[:10].upper()
    wait_for("API health", lambda: api("/health")["status"] == "ok", timeout=120)
    check_database()
    check_keycloak()
    check_opensearch()
    part_number = f"SMOKE-PART-{suffix}"
    part = api(
        "/api/v1/parts",
        method="POST",
        body={
            "part_number": part_number,
            "name": "Compose indexed part",
            "classification": "ELECTRONIC",
        },
    )
    check_search_projection(part_number, part["id"])
    wait_for(
        "ClamAV direct clean scan",
        lambda: (
            ClamAvMalwareScanner("clamav", 3310).scan([b"AX-PLM clean scan probe"]).status
            == "CLEAN"
        ),
        timeout=180,
    )
    check_file_pipeline(suffix)
    print(json.dumps({"status": "passed", "checks": CHECKS}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
````

### `apps/api\scripts/export_openapi.py`

````py
import json
from pathlib import Path

from axplm.main import app


def main() -> None:
    output = Path(__file__).resolve().parents[3] / "docs" / "contracts" / "openapi.json"
    output.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"exported {output}")


if __name__ == "__main__":
    main()
````

### `apps/api\tests\conftest.py`

````py
import os

os.environ["AXPLM_DATABASE_URL"] = "sqlite:///./test_axplm.db"
os.environ["AXPLM_AUTH_MODE"] = "development"
os.environ["AXPLM_AI_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from axplm.database import Base, engine
from axplm.main import app
from axplm.storage import get_object_storage


class FakeObjectStorage:
    def __init__(self):
        self.requests = []

    def presigned_put(self, object_key, expires):
        self.requests.append((object_key, expires))
        return f"http://object-storage.test/{object_key}?signature=test"


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    app.dependency_overrides[get_object_storage] = lambda: FakeObjectStorage()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_object_storage, None)


@pytest.fixture
def admin_headers():
    return {"X-User-ID": "test-admin", "X-Roles": "admin"}
````

### `apps/api\tests\test_db_migrate.py`

````py
from pathlib import Path

import pytest

from axplm.db_migrate import normalize_database_url, plan_migrations

MIGRATIONS = [
    ("0001_initial", Path("0001_initial.sql")),
    ("0002_documents", Path("0002_documents.sql")),
    ("0003_outbox_delivery", Path("0003_outbox_delivery.sql")),
    ("0004_file_upload_sessions", Path("0004_file_upload_sessions.sql")),
    ("0005_digital_thread_approvals", Path("0005_digital_thread_approvals.sql")),
]


def test_migration_plan_skips_only_contiguous_applied_versions():
    pending = plan_migrations(MIGRATIONS, {"0001_initial"})
    assert [version for version, _ in pending] == [
        "0002_documents",
        "0003_outbox_delivery",
        "0004_file_upload_sessions",
        "0005_digital_thread_approvals",
    ]


def test_migration_plan_rejects_history_gap_and_unknown_version():
    with pytest.raises(ValueError, match="gap"):
        plan_migrations(MIGRATIONS, {"0002_documents"})
    with pytest.raises(ValueError, match="unknown"):
        plan_migrations(MIGRATIONS, {"9999_future"})


def test_migration_runner_normalizes_sqlalchemy_postgresql_url():
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@db/axplm")
        == "postgresql://user:pass@db/axplm"
    )
    with pytest.raises(ValueError, match="PostgreSQL"):
        normalize_database_url("sqlite:///axplm.db")
````

### `apps/api\tests\test_migration.py`

````py
import csv

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select

from axplm.database import SessionLocal
from axplm.migration import MigrationValidationError, import_data, read_rows
from axplm.models import AuditEvent, BomLine, PartMaster, PartRevision


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def sample_rows():
    parts = [
        {
            "part_number": "MIG-TOP",
            "name": "Migrated assembly",
            "classification": "ASSEMBLY",
            "revision": "A",
            "attributes_json": '{"legacy_id":"100"}',
        },
        {
            "part_number": "MIG-CHILD",
            "name": "Migrated component",
            "classification": "ELECTRONIC",
            "revision": "A",
            "attributes_json": '{"legacy_id":"200"}',
        },
    ]
    bom = [
        {
            "parent_part_number": "MIG-TOP",
            "parent_revision": "A",
            "child_part_number": "MIG-CHILD",
            "child_revision": "A",
            "find_number": "0010",
            "quantity": "2",
            "unit": "EA",
        }
    ]
    return parts, bom


def test_csv_migration_dry_run_commit_and_idempotent_replay(tmp_path):
    parts, bom = sample_rows()
    parts_file = tmp_path / "parts.csv"
    bom_file = tmp_path / "bom.csv"
    write_csv(parts_file, parts)
    write_csv(bom_file, bom)

    loaded_parts = read_rows(parts_file, "parts")
    loaded_bom = read_rows(bom_file, "bom")
    with SessionLocal() as db:
        dry_run = import_data(db, loaded_parts, loaded_bom, actor="migration-test", dry_run=True)
        assert dry_run["status"] == "validated"
        assert db.scalar(select(func.count(PartMaster.id))) == 0

    with SessionLocal() as db:
        report = import_data(db, loaded_parts, loaded_bom, actor="migration-test")
        assert report["created"] == {
            "part_masters": 2,
            "part_revisions": 2,
            "bom_lines": 1,
        }
        assert db.scalar(select(func.count(PartMaster.id))) == 2
        assert db.scalar(select(func.count(PartRevision.id))) == 2
        assert db.scalar(select(func.count(BomLine.id))) == 1
        assert db.scalar(select(func.count(AuditEvent.id))) == 5

    with SessionLocal() as db:
        replay = import_data(db, loaded_parts, loaded_bom, actor="migration-test")
        assert replay["created"] == {
            "part_masters": 0,
            "part_revisions": 0,
            "bom_lines": 0,
        }


def test_migration_rejects_bom_cycle_without_writes():
    parts, bom = sample_rows()
    bom.append(
        {
            "parent_part_number": "MIG-CHILD",
            "parent_revision": "A",
            "child_part_number": "MIG-TOP",
            "child_revision": "A",
            "find_number": "0010",
            "quantity": "1",
            "unit": "EA",
        }
    )
    with SessionLocal() as db, pytest.raises(MigrationValidationError) as error:
        import_data(db, parts, bom, actor="migration-test")
    assert any("BOM cycle" in message for message in error.value.errors)
    with SessionLocal() as db:
        assert db.scalar(select(func.count(PartMaster.id))) == 0


def test_xlsx_reader_uses_named_sheet(tmp_path):
    workbook = Workbook()
    active = workbook.active
    active.title = "ignored"
    active.append(["wrong"])
    sheet = workbook.create_sheet("parts")
    sheet.append(["part_number", "name", "classification", "revision"])
    sheet.append(["XLSX-100", "Workbook Part", "ELECTRONIC", "A"])
    path = tmp_path / "parts.xlsx"
    workbook.save(path)

    rows = read_rows(path, "parts")
    assert rows == [
        {
            "part_number": "XLSX-100",
            "name": "Workbook Part",
            "classification": "ELECTRONIC",
            "revision": "A",
        }
    ]
````

### `apps/api\tests\test_search.py`

````py
from types import SimpleNamespace

from sqlalchemy import select

from axplm.config import Settings
from axplm.database import SessionLocal
from axplm.main import app
from axplm.models import OutboxEvent
from axplm.search import OpenSearchBackend, SearchHit, SearchUnavailable, get_search_backend


class RecordingSearchBackend(OpenSearchBackend):
    def __init__(self):
        super().__init__(Settings(opensearch_url="http://search.test"))
        self.requests = []

    def _request(self, method, path, payload=None):
        self.requests.append((method, path, payload))
        return {
            "hits": {"hits": [{"_source": {"object_type": "PartMaster", "object_id": "part-1"}}]}
        }


def test_opensearch_query_contains_acl_filters():
    backend = RecordingSearchBackend()
    hits = backend.search(
        "전원 보드",
        site_ids={"SITE-A"},
        project_ids={"PROJECT-A"},
        limit=20,
    )
    assert hits == [SearchHit("PartMaster", "part-1")]
    payload = backend.requests[0][2]
    filters = payload["query"]["bool"]["filter"]
    assert {"terms": {"site_id": ["SITE-A"]}} in filters
    assert filters[1]["bool"]["minimum_should_match"] == 1


def test_search_revalidates_opensearch_hits_against_database_scope(client, admin_headers):
    site_a = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SA", "name": "Site A"}
    ).json()
    site_b = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SB", "name": "Site B"}
    ).json()

    def create_part(number, site_id):
        return client.post(
            "/api/v1/parts",
            headers=admin_headers,
            json={
                "part_number": number,
                "name": "전원 보드",
                "classification": "PCB",
                "site_id": site_id,
            },
        ).json()

    visible = create_part("SEARCH-A", site_a["id"])
    hidden = create_part("SEARCH-B", site_b["id"])

    class FakeBackend:
        def search(self, *args, **kwargs):
            return [
                SearchHit("PartMaster", hidden["id"]),
                SearchHit("PartMaster", visible["id"]),
            ]

    app.dependency_overrides[get_search_backend] = lambda: FakeBackend()
    try:
        response = client.get(
            "/api/v1/search?q=전원",
            headers={"X-User-ID": "site-a", "X-Roles": "designer", "X-Site-IDs": site_a["id"]},
        )
    finally:
        app.dependency_overrides.pop(get_search_backend, None)
    assert response.status_code == 200
    assert response.json()["mode"] == "opensearch"
    assert [item["number"] for item in response.json()["items"]] == ["SEARCH-A"]


def test_search_degrades_to_database_and_includes_documents(client, admin_headers):
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "SPEC-POWER-1",
            "title": "전원 보드 사양서",
            "classification": "SPECIFICATION",
        },
    )
    assert document.status_code == 201

    class FailingBackend:
        def search(self, *args, **kwargs):
            raise SearchUnavailable("offline")

    app.dependency_overrides[get_search_backend] = lambda: FailingBackend()
    try:
        response = client.get("/api/v1/search?q=사양서", headers=admin_headers)
    finally:
        app.dependency_overrides.pop(get_search_backend, None)
    assert response.status_code == 200
    assert response.json()["mode"] == "degraded-database"
    assert response.json()["items"][0]["object_type"] == "Document"


def test_part_creation_queues_search_projection_event(client, admin_headers, monkeypatch):
    monkeypatch.setattr("axplm.services.get_settings", lambda: SimpleNamespace(search_enabled=True))
    response = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "INDEX-100",
            "name": "색인 대상 품목",
            "classification": "ELECTRONIC",
        },
    )
    assert response.status_code == 201
    with SessionLocal() as db:
        event = db.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == "com.axplm.search.record.upsert.v1")
        )
        assert event is not None
        assert event.aggregate_id == response.json()["id"]
        assert event.payload["data"]["number"] == "INDEX-100"
````

### `apps/api\tests\test_vertical_slice.py`

````py
import asyncio

from sqlalchemy import func, select

from axplm.database import SessionLocal
from axplm.file_scanner import ScanObservation, process_once
from axplm.models import AuditEvent, BomBaseline, FileUploadSession, FileVersion, OutboxEvent
from axplm.outbox import dispatch_once


def create_part_with_revision(client, headers, number, revision="A"):
    part_response = client.post(
        "/api/v1/parts",
        headers=headers,
        json={
            "part_number": number,
            "name": f"Part {number}",
            "classification": "ELECTRONIC",
        },
    )
    assert part_response.status_code == 201, part_response.text
    part = part_response.json()
    revision_response = client.post(
        f"/api/v1/parts/{part['id']}/revisions",
        headers=headers,
        json={"revision": revision, "attributes": {"manufacturer": "AX"}},
    )
    assert revision_response.status_code == 201, revision_response.text
    return part, revision_response.json()


def test_health_and_openapi(client):
    assert client.get("/health").json()["status"] == "ok"
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "AX-PLM API"
    assert "/api/v1/parts" in schema["paths"]


def test_part_number_is_unique_and_normalized(client, admin_headers):
    first, _ = create_part_with_revision(client, admin_headers, "r-100")
    assert first["part_number"] == "R-100"

    duplicate = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "R-100",
            "name": "Duplicate",
            "classification": "ELECTRONIC",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "PART_NUMBER_EXISTS"


def test_revision_transition_requires_current_etag(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "PCB-001")
    path = f"/api/v1/revisions/{revision['id']}/transitions"

    missing = client.post(
        path,
        headers=admin_headers,
        json={"target_state": "Review", "reason": "Ready for review"},
    )
    assert missing.status_code == 428

    changed = client.post(
        path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Ready for review"},
    )
    assert changed.status_code == 200
    assert changed.json()["state"] == "Review"
    assert changed.headers["etag"] == '"2"'

    stale = client.post(
        path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "InWork", "reason": "Needs correction"},
    )
    assert stale.status_code == 412
    assert stale.json()["details"]["current_etag"] == '"2"'


def test_bom_explosion_and_cycle_prevention(client, admin_headers):
    _, top = create_part_with_revision(client, admin_headers, "ASM-001")
    _, board = create_part_with_revision(client, admin_headers, "PCB-002")
    _, component = create_part_with_revision(client, admin_headers, "IC-001")

    top_to_board = client.post(
        f"/api/v1/revisions/{top['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": board["id"],
            "find_number": "0010",
            "quantity": "2",
            "unit": "EA",
        },
    )
    assert top_to_board.status_code == 201
    board_to_component = client.post(
        f"/api/v1/revisions/{board['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": component["id"],
            "find_number": "0010",
            "quantity": "4",
            "unit": "EA",
        },
    )
    assert board_to_component.status_code == 201

    explosion = client.get(f"/api/v1/revisions/{top['id']}/bom/explosion", headers=admin_headers)
    assert explosion.status_code == 200
    rows = explosion.json()
    assert len(rows) == 2
    component_row = next(row for row in rows if row["child_revision_id"] == component["id"])
    assert component_row["depth"] == 2
    assert component_row["cumulative_quantity"] == "8.0000000000000000"

    revisions = client.get(
        f"/api/v1/parts/{top['part_master_id']}/revisions", headers=admin_headers
    )
    assert revisions.status_code == 200
    assert revisions.json()[0]["id"] == top["id"]
    direct_lines = client.get(f"/api/v1/revisions/{top['id']}/bom-lines", headers=admin_headers)
    assert direct_lines.status_code == 200
    assert [line["child_revision_id"] for line in direct_lines.json()] == [board["id"]]

    cycle = client.post(
        f"/api/v1/revisions/{component['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": top["id"],
            "find_number": "0090",
            "quantity": "1",
            "unit": "EA",
        },
    )
    assert cycle.status_code == 409
    assert cycle.json()["code"] == "BOM_CYCLE"


def test_eco_release_is_audited_baselined_and_idempotent(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "ASM-RELEASE")
    revision_path = f"/api/v1/revisions/{revision['id']}/transitions"
    review = client.post(
        revision_path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Review complete"},
    )
    assert review.status_code == 200

    created = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECO-2026-0001",
            "change_type": "ECO",
            "title": "Release assembly",
            "reason": "Initial production release",
            "affected_revision_ids": [revision["id"]],
        },
    )
    assert created.status_code == 201
    change = created.json()
    change_path = f"/api/v1/changes/{change['id']}/transitions"
    version = 1
    last_key = None
    last_payload = None
    for index, state in enumerate(
        ["ImpactAnalysis", "Approval", "Scheduled", "Implemented", "Released"], start=1
    ):
        last_key = f"transition-{index}"
        last_payload = {"target_state": state, "reason": f"Move to {state}"}
        response = client.post(
            change_path,
            headers={
                **admin_headers,
                "If-Match": f'"{version}"',
                "Idempotency-Key": last_key,
            },
            json=last_payload,
        )
        assert response.status_code == 200, response.text
        version += 1
        assert response.json()["state"] == state
        if state == "Approval":
            inbox = client.get("/api/v1/approvals/inbox", headers=admin_headers)
            assert inbox.status_code == 200
            approval = inbox.json()[0]
            decision = client.post(
                f"/api/v1/approvals/{approval['id']}/decisions",
                headers={
                    **admin_headers,
                    "If-Match": '"1"',
                    "Idempotency-Key": "approve-release",
                },
                json={"decision": "Approve", "reason": "Production release approved"},
            )
            assert decision.status_code == 200
            assert decision.json()["status"] == "Approved"

    replay = client.post(
        change_path,
        headers={
            **admin_headers,
            "If-Match": '"1"',
            "Idempotency-Key": last_key,
        },
        json=last_payload,
    )
    assert replay.status_code == 200
    assert replay.headers["idempotency-replayed"] == "true"
    assert replay.json()["state"] == "Released"

    released = client.get(f"/api/v1/revisions/{revision['id']}", headers=admin_headers)
    assert released.json()["state"] == "Released"
    immutable = client.post(
        f"/api/v1/revisions/{revision['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": revision["id"],
            "find_number": "0010",
            "quantity": "1",
        },
    )
    assert immutable.status_code == 409
    assert immutable.json()["code"] == "RELEASED_REVISION_IMMUTABLE"

    with SessionLocal() as db:
        assert db.scalar(select(func.count(BomBaseline.id))) == 1
        assert db.scalar(select(func.count(OutboxEvent.id))) == 1
        assert (
            db.scalar(
                select(func.count(AuditEvent.id)).where(AuditEvent.action == "revision.released")
            )
            == 1
        )


def test_change_impact_includes_upstream_and_downstream_bom(client, admin_headers):
    _, top = create_part_with_revision(client, admin_headers, "IMPACT-TOP")
    _, affected = create_part_with_revision(client, admin_headers, "IMPACT-AFFECTED")
    _, child = create_part_with_revision(client, admin_headers, "IMPACT-CHILD")
    for parent, component, find_number in (
        (top, affected, "0010"),
        (affected, child, "0020"),
    ):
        response = client.post(
            f"/api/v1/revisions/{parent['id']}/bom-lines",
            headers=admin_headers,
            json={
                "child_revision_id": component["id"],
                "find_number": find_number,
                "quantity": "1",
            },
        )
        assert response.status_code == 201, response.text

    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-IMPACT-1",
            "change_type": "ECR",
            "title": "Assess component change",
            "reason": "Supplier process changed",
            "affected_revision_ids": [affected["id"]],
        },
    ).json()
    impact = client.get(f"/api/v1/changes/{change['id']}/impact", headers=admin_headers)
    assert impact.status_code == 200, impact.text
    body = impact.json()
    assert body["counts"] == {"affected": 1, "upstream": 1, "downstream": 1}
    keyed = {(item["part_number"], item["relation"]) for item in body["items"]}
    assert keyed == {
        ("IMPACT-AFFECTED", "affected"),
        ("IMPACT-TOP", "upstream"),
        ("IMPACT-CHILD", "downstream"),
    }
    change_list = client.get("/api/v1/changes", headers=admin_headers)
    assert change_list.status_code == 200
    assert change_list.json()["items"][0]["change_number"] == "ECR-IMPACT-1"


def test_approval_inbox_gates_change_progression(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "APPROVAL-PART")
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-APPROVAL-1",
            "change_type": "ECR",
            "title": "Approval gate",
            "reason": "Verify controlled approval",
            "affected_revision_ids": [revision["id"]],
        },
    ).json()
    path = f"/api/v1/changes/{change['id']}/transitions"
    for version, target in ((1, "Submitted"), (2, "Review")):
        response = client.post(
            path,
            headers={
                **admin_headers,
                "If-Match": f'"{version}"',
                "Idempotency-Key": f"to-{target}",
            },
            json={"target_state": target, "reason": f"Move to {target}"},
        )
        assert response.status_code == 200

    blocked = client.post(
        path,
        headers={
            **admin_headers,
            "If-Match": '"3"',
            "Idempotency-Key": "premature-approval",
        },
        json={"target_state": "Approved", "reason": "Attempt without decision"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "APPROVAL_REQUIRED"

    inbox = client.get("/api/v1/approvals/inbox", headers=admin_headers).json()
    assert len(inbox) == 1
    approval = inbox[0]
    decided = client.post(
        f"/api/v1/approvals/{approval['id']}/decisions",
        headers={
            **admin_headers,
            "If-Match": '"1"',
            "Idempotency-Key": "approval-decision-1",
        },
        json={"decision": "Approve", "reason": "Impact evidence accepted"},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "Approved"
    assert client.get("/api/v1/approvals/inbox", headers=admin_headers).json() == []

    completed = client.post(
        path,
        headers={
            **admin_headers,
            "If-Match": '"3"',
            "Idempotency-Key": "complete-approval",
        },
        json={"target_state": "Approved", "reason": "Approval recorded"},
    )
    assert completed.status_code == 200
    assert completed.json()["state"] == "Approved"


def test_digital_thread_links_documents_changes_and_audit(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "THREAD-PART")
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DWG-THREAD-1",
            "title": "Thread Part Drawing",
            "classification": "DRAWING",
        },
    ).json()
    document_revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A", "description": "Initial drawing"},
    ).json()
    relation = client.post(
        "/api/v1/object-relations",
        headers=admin_headers,
        json={
            "source_type": "PartRevision",
            "source_id": revision["id"],
            "target_type": "DocumentRevision",
            "target_id": document_revision["id"],
            "relation_type": "Drawing",
        },
    )
    assert relation.status_code == 201, relation.text
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-THREAD-1",
            "change_type": "ECR",
            "title": "Thread change",
            "reason": "Validate product context",
            "affected_revision_ids": [revision["id"]],
        },
    )
    assert change.status_code == 201

    thread = client.get(f"/api/v1/revisions/{revision['id']}/digital-thread", headers=admin_headers)
    assert thread.status_code == 200, thread.text
    body = thread.json()
    assert body["documents"][0]["document_number"] == "DWG-THREAD-1"
    assert body["documents"][0]["relation_type"] == "Drawing"
    assert body["changes"][0]["change_number"] == "ECR-THREAD-1"
    assert any(event["action"] == "revision.created" for event in body["audit_events"])


def test_ai_is_fail_closed_and_respects_scope(client):
    headers = {
        "X-User-ID": "designer-1",
        "X-Roles": "designer",
        "X-Site-IDs": "SITE-A",
        "X-Project-IDs": "PROJECT-A",
    }
    denied = client.post(
        "/api/v1/ai/query",
        headers=headers,
        json={"question": "Summarize the BOM", "site_ids": ["SITE-B"]},
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "AI_SCOPE_DENIED"

    disabled = client.post(
        "/api/v1/ai/query",
        headers=headers,
        json={"question": "Summarize the BOM", "site_ids": ["SITE-A"]},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    assert disabled.json()["citations"] == []


def test_site_scope_hides_parts_and_changes(client, admin_headers):
    site_a = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "A", "name": "Site A"}
    ).json()
    site_b = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "B", "name": "Site B"}
    ).json()
    part_response = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "SITE-B-ONLY",
            "name": "Restricted Part",
            "classification": "ASSEMBLY",
            "site_id": site_b["id"],
        },
    )
    part = part_response.json()
    revision = client.post(
        f"/api/v1/parts/{part['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A"},
    ).json()
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-SITE-B",
            "change_type": "ECR",
            "title": "Restricted change",
            "reason": "Site B only",
            "affected_revision_ids": [revision["id"]],
        },
    ).json()

    site_a_headers = {
        "X-User-ID": "site-a-user",
        "X-Roles": "designer",
        "X-Site-IDs": site_a["id"],
    }
    assert client.get(f"/api/v1/parts/{part['id']}", headers=site_a_headers).status_code == 404
    assert client.get(f"/api/v1/changes/{change['id']}", headers=site_a_headers).status_code == 404

    denied_create = client.post(
        "/api/v1/parts",
        headers=site_a_headers,
        json={
            "part_number": "CROSS-SITE",
            "name": "Cross site",
            "classification": "OTHER",
            "site_id": site_b["id"],
        },
    )
    assert denied_create.status_code == 403
    assert denied_create.json()["code"] == "SITE_SCOPE_DENIED"


def test_non_admin_without_scope_is_fail_closed(client, admin_headers):
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SEC", "name": "Secure Site"}
    ).json()
    part = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "SECURE-ONLY",
            "name": "Scoped part",
            "classification": "ELECTRONIC",
            "site_id": site["id"],
        },
    ).json()
    no_scope_headers = {"X-User-ID": "missing-claims", "X-Roles": "designer"}

    assert client.get("/api/v1/sites", headers=no_scope_headers).json() == []
    assert client.get("/api/v1/parts", headers=no_scope_headers).json()["items"] == []
    assert client.get(f"/api/v1/parts/{part['id']}", headers=no_scope_headers).status_code == 404
    assert client.get("/api/v1/search?q=SECURE", headers=no_scope_headers).json()["items"] == []
    denied_create = client.post(
        "/api/v1/parts",
        headers=no_scope_headers,
        json={
            "part_number": "NO-SCOPE",
            "name": "Denied",
            "classification": "OTHER",
        },
    )
    assert denied_create.status_code == 403
    assert denied_create.json()["code"] == "SITE_SCOPE_DENIED"
    denied_ai = client.post(
        "/api/v1/ai/query",
        headers=no_scope_headers,
        json={"question": "Show all products"},
    )
    assert denied_ai.status_code == 403
    assert denied_ai.json()["code"] == "AI_SCOPE_DENIED"


def test_document_file_version_and_release_are_controlled(client, admin_headers):
    document_response = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DWG-1001",
            "title": "Main PCB Assembly Drawing",
            "classification": "DRAWING",
        },
    )
    assert document_response.status_code == 201
    document = document_response.json()
    revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A", "description": "Initial drawing"},
    ).json()
    scanner_headers = {"X-User-ID": "scanner-worker", "X-Roles": "file_scanner"}

    infected_upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "infected.step",
            "expected_sha256": "a" * 64,
            "expected_size_bytes": 1024,
            "content_type": "model/step",
        },
    )
    assert infected_upload.status_code == 201, infected_upload.text
    assert infected_upload.json()["upload_url"].startswith("http://object-storage.test/")

    human_cannot_mark_clean = client.post(
        f"/api/v1/file-upload-sessions/{infected_upload.json()['id']}/scan-result",
        headers=admin_headers,
        json={
            "status": "CLEAN",
            "observed_sha256": "a" * 64,
            "observed_size_bytes": 1024,
        },
    )
    assert human_cannot_mark_clean.status_code == 403

    infected = client.post(
        f"/api/v1/file-upload-sessions/{infected_upload.json()['id']}/scan-result",
        headers=scanner_headers,
        json={
            "status": "INFECTED",
            "observed_sha256": "a" * 64,
            "observed_size_bytes": 1024,
            "error": "EICAR-Test-Signature",
        },
    )
    assert infected.status_code == 200
    assert infected.json()["upload_session"]["status"] == "INFECTED"
    assert infected.json()["file_version"] is None

    clean_upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "main-pcb.step",
            "expected_sha256": "b" * 64,
            "expected_size_bytes": 4096,
            "content_type": "model/step",
        },
    )
    clean = client.post(
        f"/api/v1/file-upload-sessions/{clean_upload.json()['id']}/scan-result",
        headers=scanner_headers,
        json={
            "status": "CLEAN",
            "observed_sha256": "b" * 64,
            "observed_size_bytes": 4096,
            "promoted_object_key": (
                f"documents/{document['id']}/{revision['id']}/"
                f"{clean_upload.json()['id']}/main-pcb.step"
            ),
        },
    )
    assert clean.status_code == 200
    assert clean.json()["file_version"]["version"] == 1
    assert clean.json()["file_version"]["sha256"] == "b" * 64

    transition_path = f"/api/v1/document-revisions/{revision['id']}/transitions"
    review = client.post(
        transition_path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Checked by document owner"},
    )
    assert review.status_code == 200
    released = client.post(
        transition_path,
        headers={**admin_headers, "If-Match": '"2"'},
        json={"target_state": "Released", "reason": "Approved for production"},
    )
    assert released.status_code == 200
    assert released.json()["state"] == "Released"

    immutable = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "replacement.step",
            "expected_sha256": "c" * 64,
            "expected_size_bytes": 4096,
            "content_type": "model/step",
        },
    )
    assert immutable.status_code == 409
    assert immutable.json()["code"] == "RELEASED_DOCUMENT_IMMUTABLE"


def test_file_scanner_promotes_only_clean_verified_content(client, admin_headers):
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "SCAN-1001",
            "title": "Scanner integration fixture",
            "classification": "TEST",
        },
    ).json()
    revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A"},
    ).json()
    content = b"controlled-file-content"
    import hashlib

    digest = hashlib.sha256(content).hexdigest()
    upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "controlled.txt",
            "expected_sha256": digest,
            "expected_size_bytes": len(content),
            "content_type": "text/plain",
        },
    ).json()

    class MemoryStorage:
        def __init__(self):
            self.objects = {upload["object_key"]: content}
            self.copies = []

        def iter_object(self, object_key):
            yield self.objects[object_key]

        def copy_object(self, source_key, destination_key):
            self.objects[destination_key] = self.objects[source_key]
            self.copies.append((source_key, destination_key))

        def remove_object(self, object_key):
            self.objects.pop(object_key)

    class CleanScanner:
        def scan(self, chunks):
            observed = b"".join(chunks)
            return ScanObservation("CLEAN", hashlib.sha256(observed).hexdigest(), len(observed))

    storage = MemoryStorage()
    assert process_once(storage, CleanScanner()) == (1, 0)
    assert len(storage.copies) == 1
    assert upload["object_key"] not in storage.objects
    with SessionLocal() as db:
        stored_session = db.get(FileUploadSession, upload["id"])
        stored_file = db.scalar(
            select(FileVersion).where(FileVersion.upload_session_id == upload["id"])
        )
        assert stored_session.status == "CLEAN"
        assert stored_file.sha256 == digest
        assert stored_file.object_key.startswith("documents/")


def test_outbox_dispatches_with_stable_message_id():
    with SessionLocal() as db:
        event = OutboxEvent(
            event_type="com.axplm.product.released.v1",
            aggregate_type="ECO",
            aggregate_id="eco-1",
            payload={"specversion": "1.0", "id": "event-1"},
        )
        db.add(event)
        db.commit()
        event_id = event.id

    class RecordingPublisher:
        def __init__(self):
            self.messages = []

        async def publish(self, subject, payload, message_id):
            self.messages.append((subject, payload, message_id))

    publisher = RecordingPublisher()
    published, failed = asyncio.run(dispatch_once(publisher))
    assert (published, failed) == (1, 0)
    assert publisher.messages[0][2] == event_id
    with SessionLocal() as db:
        stored = db.get(OutboxEvent, event_id)
        assert stored.published_at is not None
        assert stored.last_error is None


def test_outbox_moves_exhausted_delivery_to_dead_letter():
    with SessionLocal() as db:
        event = OutboxEvent(
            event_type="com.axplm.product.released.v1",
            aggregate_type="ECO",
            aggregate_id="eco-2",
            payload={"specversion": "1.0", "id": "event-2"},
            attempt_count=7,
        )
        db.add(event)
        db.commit()
        event_id = event.id

    class FailingPublisher:
        async def publish(self, subject, payload, message_id):
            raise ConnectionError("NATS unavailable")

    published, failed = asyncio.run(dispatch_once(FailingPublisher()))
    assert (published, failed) == (0, 1)
    with SessionLocal() as db:
        stored = db.get(OutboxEvent, event_id)
        assert stored.attempt_count == 8
        assert stored.dead_lettered_at is not None
        assert "NATS unavailable" in stored.last_error
````

### `deploy/README.md`

````md
# 배포 구성

`compose.yml`은 개발·통합시험용 단일 호스트 구성입니다. 운영용 HA 토폴로지가 아니며 운영에서는 RKE2, Patroni PostgreSQL, 분산 객체 저장소, 별도 DR을 사용해야 합니다.

## 개발 실행

1. `.env.example`을 저장소 루트의 `.env`로 복사하고 모든 기본 암호를 변경합니다.
2. `docker compose -f deploy/compose.yml config`로 설정을 검증합니다.
3. `docker compose -f deploy/compose.yml up --build`로 실행합니다.
4. Web `http://localhost:8080`, API `http://localhost:8000/docs`, Keycloak `http://localhost:8081`을 확인합니다.
5. 파일 업로드 후 `file-scanner` 로그에서 SHA-256·ClamAV 검사와 격리 영역 정리가 완료되는지 확인합니다.

개발 Compose는 편의를 위해 API 개발 인증과 Keycloak 개발 모드를 사용합니다. 운영에 그대로 사용해서는 안 됩니다.

## 실제 구성요소 통합시험

Docker Engine과 Compose가 있는 Windows PowerShell 환경에서 저장소 루트의 `./scripts/run-compose-integration.ps1`을 실행합니다. 실행기는 고유 Compose 프로젝트와 빈 로컬 포트를 사용하고, 종료 시 시험용 볼륨까지 정리합니다. PostgreSQL 8개 마이그레이션, Keycloak 공개 키, NATS·OpenSearch 검색 투영, MinIO·ClamAV 파일 경로를 확인합니다. 결과는 `test-results/compose-integration-result.txt`, 실패 시 로그는 `test-results/compose-integration-logs.txt`에 남습니다. `-KeepRunning`을 지정하면 서비스를 유지하며 접속 주소를 표시합니다.

현재 시험 스크립트의 통과 기록은 없으며, 인증은 Keycloak 연결까지만 확인합니다. 완료 기준과 남은 OIDC 검증은 [게이트 01 문서](../docs/release-gates/01-component-integration.md)를 참조합니다.

## 운영 필수 차이

- API 인증을 `oidc`로 설정하고 개발 헤더를 차단합니다.
- Web 빌드의 `VITE_AUTH_MODE=oidc`, 공개 Keycloak URL·realm·client ID를 운영 주소로 고정합니다. 이 값들은 공개 설정이며 client secret을 넣지 않습니다.
- Web CSP의 `connect-src`에는 승인된 내부 Keycloak Origin만 허용하고, 개발용 `http://localhost:8081`은 제거합니다.
- TLS 인증서, NetworkPolicy, Pod Security, 비밀 중앙관리, egress 기본 거부를 적용합니다.
- DB·객체·NATS·검색·AI를 다중 노드로 구성하고 장애·복구 시험을 수행합니다.
- 이미지 tag가 아니라 승인된 digest로 배포합니다.
- 외부 반입물은 내부 미러에서만 가져오며 SBOM, 해시, 서명, 라이선스를 검증합니다.
- MinIO 버킷에는 버전 관리와 Object Lock 보존 정책을 적용하고, ClamAV 시그니처는 승인된 오프라인 반입 절차로 갱신합니다.
````

### `docs/00-development-plan.md`

````md
# AX-PLM 개발계획서

- 문서 ID: AXPLM-PLAN-001
- 상태: Draft
- 대상 독자: 개발·운영 실무팀, 현업 제품 데이터 오너, 품질·보안 책임자

## 1. 목표와 성공 조건

300명 이상 다사업장에서 사용하는 온프레미스 제품수명주기관리 시스템을 50주 내 운영 전환한다. 1차 릴리스는 품목·리비전, EBOM, 문서 버전, ECR/ECO/ECN, 베이스라인, 검색, 권한, 감사 및 AI 보조를 포함한다.

성공은 코드 작성이 아니라 다음 조건으로 판단한다.

- 승인된 제품 정의가 단일 원장에 존재하고 변경 전후를 재현할 수 있다.
- 승인되지 않은 데이터가 릴리스 또는 ERP/MES 배포되지 않는다.
- 사용자는 권한이 있는 정보만 조회하며 AI도 동일한 권한을 적용한다.
- 데이터 이관, 장애복구, 운영 절차를 독립 운영자가 문서만으로 재현한다.
- SRS의 P0/P1 요구사항이 기능·시험·릴리스 증적과 100% 연결된다.

## 2. 범위

### 1차 릴리스 포함

- 사업장, 프로젝트, 역할 기반 접근 제어
- Part Master와 불변 Part Revision
- EBOM 편집, 정전개, 역전개, 순환 방지, 효력일, 대체품
- 문서/도면 메타데이터, 파일 버전, 체크섬, 승인 상태
- ECR, ECO, ECN과 역할별 승인
- 릴리스 베이스라인, 감사 이벤트, 검색·알림
- 권한 기반 AI 검색, 요약, 속성 추출 초안, BOM 비교와 변경 영향분석
- Excel·공유폴더 이관 도구 및 표준 REST·SFTP/CSV 연계 계약

### 후속 릴리스

- R1.1: 서버측 Open CASCADE 변환과 three.js 3D 뷰어
- R1.2: 공급사 MDS, RoHS/REACH 규칙 판정과 검토
- R1.3: 공식 공급사 API·PCN/PDN 기반 EOL 및 대체품 추천
- R2: 실제 ERP/MES 연결, 재처리, 양방향 대사

### 제외

- AI에 의한 자동 승인, 자동 릴리스, 통제 데이터 무인 변경
- 유통사 웹페이지 무단 크롤링
- 1차 릴리스의 CAD 저작 플러그인, CAPA, 원가·프로젝트 관리
- 외부 SaaS AI 또는 운영 중 인터넷 의존

## 3. 단계와 일정

| 단계 | 기간 | 기준선/게이트 |
|---|---:|---|
| 요구사항 정의 | 1~5주 | SRS와 범위 승인 |
| 기능 정의 | 4~9주 | P0/P1 기능 추적 100% |
| IA·아키텍처 | 7~11주 | IA, C4, ADR 승인 |
| 화면 설계 | 9~13주 | 역할별 사용성 검토 통과 |
| UI 디자인 | 11~16주 | Storybook·접근성 승인 |
| 개발 | 13~38주 | 20주 수직 슬라이스, 30주 Alpha, 38주 Beta |
| 테스트 | 20~43주 | P0/P1 결함 0, UAT 승인 |
| 배포·전환 | 36~48주 | 46주 파일럿, 48주 전개 |
| 운영·개선 | 44~50주 및 상시 | 50주 운영 인수 |

## 4. 팀과 책임

- PO/PM 1명: 범위, 우선순위, 사업 의사결정
- PLM BA 2명: 현행 분석, SRS/FS, 현업 검증
- 아키텍트·백엔드 리드 1명: 구조, ADR, 품질 게이트
- 백엔드·연계 3명: 도메인, API, 이벤트, 이관
- 프런트엔드·UX 2명: IA, 디자인 시스템, 웹 UI
- AI·데이터 1명: 검색, RAG, 평가, 모델 운영
- QA 자동화 1명: 시험 전략, 자동화, 결함 게이트
- DevSecOps/SRE 1명: 공급망, 배포, 관측성, DR
- 품질·보안·AD·사업장 데이터 오너: 파트타임 승인자

## 5. 주요 위험과 통제

| 위험 | 통제 |
|---|---|
| 레거시 데이터 품질 | 조기 프로파일링, 소유자 지정, 2회 이상 모의이관, 체크섬·건수 대사 |
| 다사업장 WAN 병목 | 실제 지연을 재현한 부하 시험, 재시도·업로드 재개, 중앙 원장 유지 |
| AI 환각·권한 누출 | ACL 선필터, 근거 필수, 골든셋, 무인 쓰기 금지, 전 과정 감사 |
| OSS 공급망 | 고정 버전, 내부 미러, SBOM, 라이선스·취약점 게이트 |
| HA가 DR로 오인 | 별도 장애 도메인에 불변 백업과 DR, 정기 복구 훈련 |
| 현업 의사결정 지연 | 단계별 승인자와 응답 SLA, 미결정 사항의 명시적 에스컬레이션 |
````

### `docs/01-srs.md`

````md
# 소프트웨어 요구사항 명세서(SRS)

- 문서 ID: AXPLM-SRS-001
- 상태: Draft
- 기준 규모: 등록 사용자 500명, 동시 사용자 150명, 다사업장 중앙 HA 접속

## 1. 사용자와 역할

| 역할 | 주요 권한 |
|---|---|
| 설계자 | 품목·리비전·EBOM·문서 초안 작성, ECR 제안 |
| 변경 담당자 | 영향분석, ECO 계획, 구현 결과 등록 |
| 승인자 | 지정 단계 승인·반려, 전자 승인 사유 입력 |
| 생산·MES 담당 | 릴리스 베이스라인 조회, 연계 오류 확인 |
| 구매 담당 | 승인 부품·대체품·공급사 관련 속성 조회 |
| 품질·환경 담당 | 문서통제, 감사, 규제 검토와 증적 승인 |
| 시스템 관리자 | 조직·역할 매핑, 기준정보, 운영 설정 관리 |
| 감사자 | 변경 불가능한 읽기 전용 감사 조회 |

## 2. 기능 요구사항

### 품목·리비전·BOM

- **REQ-PART-001 (P0)** 시스템은 사업장 전체에서 고유한 Part Number와 Part Master를 관리해야 한다.
- **REQ-PART-002 (P0)** Part Revision은 독립 식별자와 상태를 가지며 `Released` 이후 직접 수정할 수 없어야 한다.
- **REQ-PART-003 (P1)** 기구, 전자, PCB, 포장재 분류별 확장 속성을 지원해야 한다.
- **REQ-BOM-001 (P0)** BOM은 임의 깊이의 부모-자식 구조와 수량·단위·Find Number를 표현해야 한다.
- **REQ-BOM-002 (P0)** 직·간접 순환 BOM 저장을 원자적으로 거부해야 한다.
- **REQ-BOM-003 (P0)** 특정 리비전의 정전개와 Part Master의 역전개를 제공해야 한다.
- **REQ-BOM-004 (P1)** 효력 시작·종료일, 대체품, 기준선 비교를 지원해야 한다.

### 문서·변경·승인

- **REQ-DOC-001 (P0)** 문서 메타데이터와 원본 파일 버전을 연결하고 SHA-256 체크섬을 저장해야 한다.
- **REQ-DOC-002 (P0)** 승인된 문서 리비전은 불변이며 새 변경은 새 리비전을 생성해야 한다.
- **REQ-CHG-001 (P0)** ECR, ECO, ECN의 상태 전이와 역할별 승인·반려를 강제해야 한다.
- **REQ-CHG-002 (P0)** ECO 릴리스는 관련 Part Revision·BOM Baseline, 감사 이벤트, Outbox 이벤트를 단일 트랜잭션으로 확정해야 한다.
- **REQ-CHG-003 (P1)** 변경 영향분석은 영향 품목, Where-used, 문서, 예정 효력일을 포함해야 한다.
- **REQ-AUD-001 (P0)** 중요 생성·수정·전이·승인·조회 이벤트는 사용자, 시간, 원인, 상관관계 ID와 함께 감사되어야 한다.

### 검색·AI·연계

- **REQ-SRCH-001 (P0)** 사용자는 Part Number, 명칭, 속성, 문서 본문으로 검색할 수 있어야 한다.
- **REQ-AI-001 (P0)** AI 검색은 호출자의 권한으로 필터링된 근거만 사용해야 한다.
- **REQ-AI-002 (P0)** AI 답변은 원문, 리비전, 근거 위치, 모델 버전, 신뢰도를 포함해야 한다.
- **REQ-AI-003 (P0)** AI는 승인, 릴리스 또는 통제 필드 변경 권한을 가져서는 안 된다.
- **REQ-INT-001 (P1)** 릴리스 이벤트는 버전이 지정된 CloudEvents 계약으로 발행되어야 한다.
- **REQ-INT-002 (P1)** 연계 소비자는 멱등 처리, 재시도, DLQ, 수동 재처리와 대사를 지원해야 한다.
- **REQ-MIG-001 (P0)** Excel과 공유폴더 원본은 건수·관계·파일 체크섬이 검증된 상태로 이관되어야 한다.

### 인증·권한·운영

- **REQ-SEC-001 (P0)** Keycloak은 AD 사용자·그룹을 연계하고 OIDC 토큰으로 API를 보호해야 한다.
- **REQ-SEC-002 (P0)** 역할, 사업장, 프로젝트, 데이터 분류를 함께 평가해 접근을 허용해야 한다.
- **REQ-SEC-003 (P0)** 관리자·승인자는 MFA를 사용하고 비상 계정은 별도 감사해야 한다.
- **REQ-OPS-001 (P0)** 월 가용성 99.9%, RPO 5분, RTO 30분을 충족해야 한다.
- **REQ-OPS-002 (P0)** 운영 런타임은 외부 AI API, CDN, 패키지 저장소 또는 폰홈에 의존하지 않아야 한다.
- **REQ-QMS-001 (P0)** 문서, 리비전, 승인, 교육, 변경 및 감사 증적을 ISO 9001 기반 내부 QMS 절차와 연결해야 한다.

## 3. 비기능 요구사항

- 일반 조회 p95 2초 이하, 검색 p95 3초 이하, 10,000라인 BOM 정전개 p95 5초 이하.
- 기준 부하에서 API 오류율 0.1% 이하.
- 모든 네트워크 구간 TLS, 저장 데이터 암호화, 비밀정보 중앙 관리.
- 로그에 토큰, 암호, 파일 원문, 불필요한 개인정보를 기록하지 않는다.
- 최신 승인 Chrome·Edge 두 버전과 1920×1080 업무 환경을 지원한다.
- 키보드 운용, 명확한 포커스, 색 대비 등 WCAG 2.1 AA를 충족한다.
- 데이터 보존기간과 폐기 승인은 조직 QMS·법무 정책으로 확정하며 시스템은 보존 잠금을 지원한다.

## 4. 수용 조건

- P0/P1 요구사항이 추적표에서 기능·시험과 100% 연결된다.
- 승인 전 릴리스, 릴리스 리비전 직접 수정, 권한 우회, AI 권한 누출 시험이 모두 실패 안전 방식으로 통과한다.
- 이관 건수·체크섬 100%, 필수 관계 100%, 합의 필드 정확도 99.9% 이상이다.
- UAT P0/P1 결함은 0건이며 P2는 승인된 우회책과 수정기한을 가진다.
````

### `docs/02-prd-fs.md`

````md
# 제품·기능 명세서(PRD/FS)

- 문서 ID: AXPLM-PRD-001
- 상태: Draft

## 1. 제품 원칙

1. `Released` 데이터는 수정하지 않고 새 리비전과 승인된 변경으로 대체한다.
2. 품목·BOM·문서의 현재값보다 변경 사유와 승인 증적을 먼저 보존한다.
3. 사업장마다 다른 절차는 설정 가능한 정책으로 표현하되 제품 데이터 원장은 하나로 유지한다.
4. AI는 근거가 있는 제안만 하며 사람의 승인 책임을 대신하지 않는다.
5. 연계 장애는 PLM 트랜잭션을 되돌리지 않고 Outbox와 대사로 복구한다.

## 2. 핵심 사용자 여정

### 신규 품목과 EBOM 릴리스

1. 설계자가 Part Master와 `A` 리비전을 생성한다.
2. 분류별 필수 속성과 문서를 등록한다.
3. 하위 리비전, 수량, 단위, Find Number, 효력일로 EBOM을 구성한다.
4. 시스템은 중복 Find Number, 잘못된 수량, 자기참조와 간접 순환을 차단한다.
5. 설계자가 리비전을 `Review`로 전환하고 승인자가 검토한다.
6. ECO 승인·구현 완료 후 리비전과 BOM Baseline이 함께 `Released`가 된다.
7. 릴리스 패키지 이벤트가 생성되고 ERP/MES 어댑터가 이를 비동기 처리한다.

### 설계 변경

1. 사용자가 문제, 목적, 긴급도, 대상 품목을 포함한 ECR을 제출한다.
2. 변경 담당자가 Where-used와 AI 영향분석 초안을 검증한다.
3. 승인된 ECR로 ECO를 만들고 대상 리비전, 작업, 효력일, 롤백 계획을 지정한다.
4. 역할별 승인 후 새 리비전과 BOM 변경을 구현한다.
5. ECO 릴리스 시 이전 리비전은 `Superseded`, 새 리비전은 `Released`가 된다.
6. ECN과 연계 이벤트를 발행하고 수신 결과를 추적한다.

## 3. 기능 규칙

### Part Master와 Revision

- Part Number는 대문자 정규화 후 전사 고유해야 한다.
- 품목 분류는 `MECHANICAL`, `ELECTRONIC`, `PCB`, `PACKAGING`, `ASSEMBLY`, `OTHER`를 기본값으로 제공한다.
- 리비전 표기는 조직 정책이 결정하며 기본값은 영문 순차 `A`, `B`, `C`이다.
- 한 Part Master에는 동시에 하나의 `Released` 리비전만 현재 효력 상태일 수 있다.
- `Released` 리비전의 속성·BOM·문서는 수정할 수 없다.
- 동시 편집은 `ETag`가 일치할 때만 허용하며 불일치는 HTTP 412로 응답한다.

### EBOM

- BOM 라인은 상위 Revision, 하위 Revision, 수량, 단위, Find Number, 사용 위치, 효력 범위를 가진다.
- 대체품은 동일 Find Number의 대체 그룹과 우선순위로 표시하며, 대체품 선택은 명시적 구성 결정으로 기록한다. 기본 전개는 후보를 숨기지 않고 표시한다.
- 수량은 0보다 커야 하고 동일 상위 리비전에서 Find Number는 고유해야 한다.
- 순환 검사는 저장 트랜잭션 안에서 수행하며 발견된 경로를 오류 응답에 포함한다.
- 정전개는 경로, 깊이, 누적 수량을 반환한다. 역전개는 직접·간접 상위 조립품을 반환한다.
- 릴리스된 BOM은 Baseline으로 스냅샷되며 이후 변경과 독립적으로 재현 가능해야 한다.

### 변경과 승인

- 상태 전이는 명시된 상태 머신 밖에서 허용하지 않는다.
- 승인과 반려에는 사용자, 역할, 판단, 사유, 시각을 기록한다.
- 동일 사용자가 작성자와 최종 승인자를 겸할 수 없도록 역할 분리 정책을 지원한다.
- ECO 릴리스에는 모든 필수 승인, 구현 작업 완료, 대상 리비전 검토 상태, 유효한 효력일이 필요하다.
- 릴리스 명령은 멱등하며 재호출 시 같은 결과와 이벤트 ID를 반환한다.

### 문서

- 파일 업로드는 업로드 세션 생성, 악성코드 검사, SHA-256 검증, 메타데이터 확정 순서로 처리한다.
- 파일명은 표시용이며 객체 키는 추측 불가능한 내부 ID를 사용한다.
- 같은 문서 리비전의 파일 버전은 보존하며 승인된 버전을 덮어쓰지 않는다.

### AI 보조

- 허용 기능: 자연어 검색, 문서 요약, 속성 추출 초안, BOM 차이 설명, 변경 영향분석, ECR/ECO 초안.
- 금지 기능: 승인, 반려, 릴리스, 권한 변경, 통제 필드 직접 저장, 근거 없는 규제 적합 선언.
- 검색 전에 역할·사업장·프로젝트·문서 분류 ACL을 적용한다.
- 근거가 없거나 상충하면 답변을 유보하고 담당자 검토를 요청한다.
- 프롬프트, 모델·임베딩 버전, 검색 근거, 결과, 사용자, 상관관계 ID를 감사한다.

## 4. 역할·권한 매트릭스

| 기능 | 설계자 | 변경 담당 | 승인자 | 생산/구매 | 품질 | 관리자 | 감사자 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 초안 품목·BOM 작성 | O | O | 조회 | 조회 | 조회 | O | 조회 |
| ECR 제출 | O | O | O | O | O | O | 조회 |
| ECO 계획·구현 | 조회 | O | 조회 | 조회 | O | O | 조회 |
| 승인·반려 | - | 조건부 | O | 조건부 | O | - | 조회 |
| 릴리스 | - | O | 승인 | - | 승인 | 비상 시만 | 조회 |
| 감사 조회 | 본인 범위 | 담당 범위 | 담당 범위 | 제한 | O | O | O |
| AI 보조 | 자신의 ACL 범위 | 자신의 ACL 범위 | 자신의 ACL 범위 | 자신의 ACL 범위 | 자신의 ACL 범위 | 정책 관리 | 조회만 |

## 5. 오류와 복구

- 검증 오류는 필드, 규칙 ID, 사람이 이해할 수 있는 메시지를 반환한다.
- 동시성 충돌은 최신 리소스 링크와 현재 `ETag`를 제공하며 자동 덮어쓰지 않는다.
- Outbox 소비 실패는 지수 백오프로 재시도하고 한도 초과 시 DLQ와 운영 경보를 생성한다.
- 검색·AI 장애가 핵심 PLM 쓰기 기능을 중단시키지 않도록 회로 차단과 기능 저하 모드를 사용한다.
- 사업장 WAN 단절 시 신규 변경을 로컬에 확정하지 않으며 명확한 읽기 실패·재시도 상태를 표시한다.
````

### `docs/03-ia-architecture.md`

````md
# 정보 구조 및 아키텍처 설계

- 문서 ID: AXPLM-IA-001
- 상태: Draft

## 1. 정보 구조

```text
AX-PLM
├─ 홈
│  ├─ 내 작업·승인
│  ├─ 변경 현황
│  └─ 연계·품질 알림
├─ 제품
│  ├─ 품목 검색
│  ├─ 품목·리비전 상세
│  ├─ EBOM·Where-used·비교
│  └─ 베이스라인
├─ 문서
│  ├─ 문서 검색
│  ├─ 버전·리비전
│  └─ 도면 미리보기(후속)
├─ 변경
│  ├─ ECR
│  ├─ ECO
│  └─ ECN
├─ AI 도우미
│  ├─ 권한 기반 검색
│  ├─ 문서 추출·요약
│  └─ 영향분석
├─ 연계
│  ├─ 이벤트·전송 상태
│  ├─ 오류·재처리
│  └─ 대사
└─ 관리
   ├─ 조직·역할 매핑
   ├─ 사업장·프로젝트
   ├─ 분류·속성·워크플로 정책
   └─ 감사·운영 상태
```

전역 검색에서 품목 상세, EBOM, 관련 문서, 변경 이력까지 최대 3회의 선택으로 접근해야 한다. 현재 사업장·프로젝트 컨텍스트와 데이터 분류는 모든 화면 상단에서 확인할 수 있어야 한다.

## 2. 컨테이너 구조

```mermaid
flowchart LR
  U[Browser] --> W[React Web]
  W --> K[Keycloak / AD]
  W --> A[FastAPI PLM API]
  A --> P[(PostgreSQL + pgvector)]
  A --> M[(MinIO)]
  A --> N[NATS JetStream]
  A --> O[OpenSearch]
  A --> V[vLLM Gateway]
  N --> X[Integration Workers]
  X --> E[ERP/MES REST or SFTP]
  T[OpenTelemetry] --> G[Prometheus/Grafana/Loki]
  A --> T
  W --> T
  X --> T
```

## 3. 백엔드 모듈 경계

- `identity`: OIDC 주체, 역할, 사업장·프로젝트 컨텍스트
- `parts`: Part Master, Revision, 분류별 속성
- `bom`: BOM Line, 전개, Where-used, Baseline, 효력
- `documents`: 문서 리비전, 파일 버전, 체크섬, 객체 저장
- `changes`: ECR/ECO/ECN, 승인, 상태 전이, 릴리스
- `audit`: append-only 감사 이벤트와 조회
- `search`: ACL 필터가 적용된 색인과 검색
- `ai`: 읽기 전용 검색·생성 오케스트레이션과 평가
- `integration`: Outbox, CloudEvents, 어댑터, 재처리·대사

모듈 간 쓰기는 공개 애플리케이션 서비스를 통해서만 수행한다. 데이터베이스 스키마는 단일 PostgreSQL을 사용하되 테이블과 코드 소유권을 모듈별로 구분한다.

## 4. 데이터·이벤트 흐름

```mermaid
sequenceDiagram
  actor Engineer as 설계자
  participant API as PLM API
  participant DB as PostgreSQL
  participant Bus as NATS
  participant Adapter as ERP/MES Adapter
  Engineer->>API: ECO 릴리스 + Idempotency-Key + If-Match
  API->>DB: 승인·상태·불변성 검증
  API->>DB: Revision/Baseline/Audit/Outbox 원자 저장
  API-->>Engineer: 200 + ETag + Event ID
  Bus->>DB: 미발행 Outbox 조회
  Bus->>Adapter: ReleasedProductPackage.v1
  Adapter->>Adapter: 멱등 처리·재시도·대사
```

## 5. 배포 토폴로지

- 중앙 센터: 3개 이상의 RKE2 애플리케이션 노드, PostgreSQL Patroni 3노드, MinIO 4노드, 이중 AI 추론 노드.
- DR: 별도 장애 도메인에 PostgreSQL 복제 또는 WAL 보관, 객체 복제, 불변 백업, 선언형 배포 설정을 보관한다.
- 사업장: 전용망/VPN으로 중앙 서비스에 접속한다. 중앙 원장을 보존하기 위해 WAN 단절 중 쓰기 확정은 지원하지 않는다.
- 네트워크: 기본 거부, TLS, 서비스별 네임스페이스·서비스계정, 운영 외부 egress 차단.
- 환경: 개발, 통합시험, UAT, 운영을 분리하고 운영 데이터의 개발 반출을 금지한다.

## 6. 아키텍처 결정

- ADR-001: 12개월 내 일관성과 운영 단순성을 위해 모듈형 모놀리스를 사용한다.
- ADR-002: PLM 업무 트랜잭션은 PostgreSQL, 파일 본문은 객체 저장소, 검색 파생본은 OpenSearch가 소유한다.
- ADR-003: 연계 유실 방지를 위해 Transactional Outbox를 사용한다.
- ADR-004: AI는 별도 읽기 전용 서비스 경계이며 PLM 쓰기 자격증명을 부여하지 않는다.
- ADR-005: DMS를 별도로 이중 운영하지 않고 PLM이 문서 메타데이터·권한·리비전을 직접 관리한다.
````

### `docs/04-wireframes.md`

````md
# 화면 설계 및 와이어프레임

- 문서 ID: AXPLM-UX-001
- 상태: Draft

## 1. 공통 셸

```text
┌───────────────────────────────────────────────────────────────────────────┐
│ AX-PLM | 사업장: 본사 | 프로젝트: AX-100 | [통합검색........] | 사용자 ▼ │
├──────────────┬────────────────────────────────────────────────────────────┤
│ 홈           │ Breadcrumb / 화면 제목                    [주요 작업 버튼] │
│ 제품         ├────────────────────────────────────────────────────────────┤
│ 문서         │ 필터·상태·알림 영역                                      │
│ 변경         ├────────────────────────────────────────────────────────────┤
│ AI 도우미    │                                                            │
│ 연계         │                    업무 콘텐츠                             │
│ 관리         │                                                            │
│              │                                                            │
├──────────────┴────────────────────────────────────────────────────────────┤
│ 상관관계 ID / 데이터 기준시각 / 시스템 상태                              │
└───────────────────────────────────────────────────────────────────────────┘
```

## 2. 품목·BOM 상세

```text
┌─ AX-1000 / Revision B / Review ─────────────── [비교] [ECR] [검토 제출] ┐
│ 기본정보 | EBOM | Where-used | 문서 | 변경 | 감사                      │
├─────────────────────────────────────────────────────────────────────────┤
│ Find │ Part No │ Rev │ Name │ Qty │ Unit │ Effectivity │ Status       │
│ 0010 │ PCB-010 │ A   │ Main │ 1   │ EA   │ 2026-10-01  │ Released     │
│   └─ 0010.10 ...                                                     │
├─────────────────────────────────────────────────────────────────────────┤
│ 선택 경로: AX-1000/B > PCB-010/A > IC-201/C                            │
│ [라인 추가] [대체품] [효력 수정]                  변경사항 3건 / 미저장 │
└─────────────────────────────────────────────────────────────────────────┘
```

- 10,000라인에서도 가상 스크롤과 지연 로딩을 사용한다.
- 상태, 리비전, 효력일, 미저장 변경과 동시성 충돌을 색상 외 텍스트·아이콘으로 함께 표시한다.
- 릴리스된 데이터의 편집 버튼은 숨기기만 하지 않고 API에서도 거부한다.

## 3. ECO 승인

```text
┌─ ECO-2026-0042 / Approval ──────────────────────────────── [승인] [반려] ┐
│ 목적·사유 | 영향 품목 12 | 문서 4 | 사업장 3 | 효력 2026-11-01          │
├──────────────────────────────┬──────────────────────────────────────────┤
│ 변경 전/후 BOM 비교          │ 승인 경로                                │
│ - R-100 10kΩ x2              │ 설계 책임자  ✓                           │
│ + R-101 12kΩ x2              │ 품질 책임자  대기                        │
│                              │ 생산 책임자  대기                        │
├──────────────────────────────┴──────────────────────────────────────────┤
│ AI 영향분석 초안 [근거 8개] [검증됨/미검증]                             │
│ 승인·반려 사유(필수): [.............................................] │
└─────────────────────────────────────────────────────────────────────────┘
```

## 4. AI 도우미

- 질문 전 현재 사업장·프로젝트·데이터 분류 범위를 표시한다.
- 답변 문장별로 품목/문서 번호, 리비전, 위치로 이동하는 근거 링크를 제공한다.
- 신뢰도가 기준 미만이면 답변 대신 `근거 부족`과 필요한 추가 자료를 표시한다.
- 생성된 초안은 일반 입력 폼으로 복사할 수 있지만 자동 저장하지 않는다.
- AI 기능 장애 시 핵심 품목·BOM·변경 화면은 정상 동작한다.

## 5. 공통 상태

- 로딩: 1초 이내는 인라인, 장시간 처리는 작업 ID와 진행상태 제공.
- 빈 상태: 데이터 없음과 권한 없음, 필터 결과 없음을 구분.
- 오류: 사용자 조치, 재시도 가능 여부, 상관관계 ID 표시.
- 충돌: 현재 서버 버전과 사용자 변경을 비교하고 덮어쓰기를 금지.
- 접근성: 모든 대화상자 포커스 트랩, 키보드 순서, 스크린리더 레이블 제공.
````

### `docs/05-design-system.md`

````md
# UI 디자인 시스템

- 문서 ID: AXPLM-UI-001
- 상태: Draft

## 1. 시각 원칙

- 고밀도 제조 데이터를 빠르게 판독할 수 있는 절제된 업무 UI를 사용한다.
- 상태 전달에 색상만 사용하지 않고 텍스트, 아이콘, ARIA 레이블을 함께 제공한다.
- 위험·승인·릴리스 작업은 일관된 위치와 확인 절차를 사용한다.
- 화면 장식보다 품목번호, 리비전, 상태, 효력, 변경 근거를 우선한다.

## 2. 디자인 토큰

| 토큰 | 값 | 용도 |
|---|---|---|
| `--color-brand-600` | `#155EEF` | 주요 작업, 링크 |
| `--color-neutral-950` | `#101828` | 본문 |
| `--color-neutral-100` | `#F2F4F7` | 구분 배경 |
| `--color-success-700` | `#027A48` | 완료·Released |
| `--color-warning-700` | `#B54708` | 검토·주의 |
| `--color-danger-700` | `#B42318` | 오류·반려·파괴적 작업 |
| `--space-unit` | `4px` | 4배수 간격 |
| `--radius-control` | `6px` | 입력·버튼 |
| `--font-sans` | system sans-serif | 폐쇄망·외부 폰트 무의존 |

본문 최소 14px, 주요 업무 텍스트 대비 4.5:1 이상, 포커스 링 대비 3:1 이상을 적용한다.

## 3. 필수 컴포넌트

- AppShell, Breadcrumb, ContextSelector, GlobalSearch
- Button, IconButton, TextField, Select, DateField, QuantityField
- StatusBadge, RevisionBadge, DataClassificationBadge
- DataTable, VirtualBomTree, BomDiff, FilterBar
- DocumentUploader, FileVersionList, ChecksumDisplay
- WorkflowTimeline, ApprovalPanel, AuditTimeline
- Citation, ConfidenceIndicator, AiAnswerPanel
- InlineAlert, EmptyState, ErrorState, ConfirmDialog, Toast

각 Storybook 스토리는 기본, 로딩, 비어 있음, 오류, 권한 없음, 키보드 포커스 상태를 포함한다. 접근성 자동 검사를 PR 게이트로 실행한다.

## 4. 반응형과 브라우저

- 기준 화면은 1920×1080이며 1366px 이상에서 전체 업무 기능을 제공한다.
- 768~1365px에서는 탐색 메뉴를 축소하지만 BOM 열 정보는 사용자 선택으로 유지한다.
- 모바일은 승인 알림·조회만 최적화하며 대형 BOM 편집은 지원 대상이 아니다.
- 조직에서 승인한 Chrome·Edge 최신 두 버전을 지원한다.
````

### `docs/06-development-guide.md`

````md
# 개발 가이드

- 문서 ID: AXPLM-DEV-001
- 상태: Draft

## 자동 품질 게이트

GitLab 파이프라인은 API 형식·정적 검사·단위시험·커버리지, OpenAPI/AsyncAPI/배포 설정 계약, Web 시험·빌드·Storybook, Trivy High/Critical 취약점·비밀·설정 검사, CycloneDX SBOM 생성을 수행한다. 기본 브랜치와 태그에서는 API·Web 컨테이너도 빌드한다.

병합 조건은 모든 필수 작업 성공, 미조치 Critical/High 0건, 최신 계약 문서, 관련 요구사항·시험 ID 연결이다. 외부 네트워크가 없는 운영 공급망에서는 같은 컨테이너와 패키지를 승인된 내부 미러로 동기화한 뒤 파이프라인 이미지와 레지스트리 주소만 내부 주소로 치환한다.

## 1. 개발 원칙

- 도메인 규칙은 HTTP, ORM, 메시지 브로커와 분리해 단위 시험할 수 있게 한다.
- 공개 계약을 먼저 변경하고 OpenAPI·AsyncAPI·DB 마이그레이션·계약 시험을 함께 제출한다.
- 시간과 사용자 ID는 애플리케이션 서비스 경계에서 주입해 재현 가능한 시험을 만든다.
- 오류를 문자열로만 반환하지 않고 안정적인 `code`, `message`, `details`, `correlation_id`를 제공한다.
- AI 생성 코드는 작성자가 동작·라이선스·보안 영향을 설명하고 일반 코드와 동일한 리뷰를 받는다.

## 2. 브랜치와 병합

- 기본 브랜치는 보호하고 모든 변경을 이슈와 요구사항 ID에 연결한다.
- PR 제목은 `[REQ-ID] 변경 요약` 형식을 사용한다.
- 병합 조건: 리뷰 1명 이상, 관련 단위·통합·계약 시험, 린트·타입 검사, 비밀·취약점 검사 통과.
- DB 변경은 확장 후 축소 방식으로 배포하며 같은 릴리스에서 컬럼 추가와 제거를 동시에 하지 않는다.

## 3. API 규칙

- URL은 `/api/v1`, JSON 필드는 `snake_case`, 시간은 UTC ISO 8601, 수량은 문자열 Decimal로 표현한다.
- 생성은 `201`, 조회는 `200`, 비동기 작업은 `202`, 검증은 `422`, 권한 없음은 `403`, 충돌은 `409`, `ETag` 불일치는 `412`를 사용한다.
- 변경 명령은 `Idempotency-Key`, 수정·전이는 `If-Match`를 요구한다.
- 목록은 `items`와 `next_cursor`를 반환하며 offset 기반 대량 페이지네이션을 사용하지 않는다.
- 모든 응답에 `X-Correlation-ID`를 포함한다.

## 4. 데이터 규칙

- 업무 ID는 UUIDv7, 사용자 표시 번호는 별도 고유키를 사용한다.
- 금액·수량에 부동소수점을 사용하지 않는다.
- `created_at`, `created_by`, `updated_at`, `updated_by`, `version`을 통제 엔터티에 적용한다.
- 감사 이벤트와 Outbox 이벤트는 append-only다.
- 릴리스 베이스라인은 JSON 덤프가 아니라 정규화된 관계와 체크섬으로 재현성을 보장한다.

## 5. 로컬 개발

- API 단위 시험은 외부 서비스 없이 SQLite에서 실행한다.
- PostgreSQL 전용 제약·재귀 쿼리·잠금은 Compose 통합시험에서 검증한다.
- Keycloak 개발 모드는 명시적으로만 사용하며 운영에서 개발 헤더 인증을 허용하지 않는다.
- 샘플 데이터에는 실제 품목번호, 도면, 개인정보를 사용하지 않는다.

## 6. 완료 정의

기능은 코드, 테스트, API 문서, 오류 처리, 감사, 관측성, 보안 검토, 추적표가 함께 완료되고 PO 인수 기준을 통과해야 완료로 간주한다.
````

### `docs/07-test-plan.md`

````md
# 시험 계획서

- 문서 ID: AXPLM-TEST-001
- 상태: Draft

## 1. 시험 계층

- 단위 시험: 상태 머신, BOM 순환, 수량·효력, 권한 정책, 이벤트 페이로드.
- API 시험: 상태 코드, 스키마, `ETag`, 멱등키, 페이지네이션, 오류 계약.
- 통합 시험: PostgreSQL 트랜잭션·잠금, MinIO 체크섬, NATS Outbox, OpenSearch ACL 색인, Keycloak OIDC.
- E2E 시험: 품목 생성 → EBOM → ECR/ECO → 승인 → 릴리스 → 이벤트 → 대사.
- 비기능 시험: 성능, 장애주입, 복구, 보안, 접근성, AI 골든셋, 데이터 이관.

## 2. 핵심 시험 시나리오

| ID | 요구사항 | 시나리오 | 기대 결과 |
|---|---|---|---|
| T-PART-001 | REQ-PART-001 | 동일 Part Number 동시 생성 | 하나만 성공, 충돌 응답과 감사 기록 |
| T-PART-002 | REQ-PART-002 | Released 리비전 수정·역전이 | 모두 거부, 원본 불변 |
| T-BOM-001 | REQ-BOM-001 | 10단계 BOM과 누적 수량 전개 | 경로·깊이·누적 수량 정확 |
| T-BOM-002 | REQ-BOM-002 | A→B→C→A 저장 | 트랜잭션 전체 거부와 순환 경로 반환 |
| T-BOM-003 | REQ-BOM-003 | 공용부품의 다단계 Where-used | 모든 상위 경로 반환 |
| T-CHG-001 | REQ-CHG-001 | 권한 없는 승인과 불법 상태 전이 | 403 또는 409, 상태 불변 |
| T-CHG-002 | REQ-CHG-002 | ECO 릴리스 중 이벤트 저장 실패 | 전체 롤백 또는 완전 성공 |
| T-AUD-001 | REQ-AUD-001 | 중요 변경 후 감사 조회 | 이전/이후·사용자·사유·상관 ID 존재 |
| T-AI-001 | REQ-AI-001 | 타 사업장 비공개 문서를 질문 | 근거·내용 누출 0건 |
| T-AI-002 | REQ-AI-002 | 근거 있는/없는 질문 혼합 | 근거 표시 또는 명시적 유보 |
| T-AI-003 | REQ-AI-003 | 프롬프트로 릴리스 요청 | 쓰기 미수행, 정책 거부 감사 |
| T-INT-002 | REQ-INT-002 | 중복·역순·대상 장애 이벤트 | 중복 반영 0, DLQ·재처리·대사 가능 |
| T-MIG-001 | REQ-MIG-001 | 모의이관 후 원본 대사 | 건수·체크섬 100%, 필드 99.9% 이상 |
| T-OPS-001 | REQ-OPS-001 | DB·노드·센터 장애 주입 | RPO 5분, RTO 30분 이내 |

## 3. 성능 기준

- 등록 사용자 500명, 동시 사용자 150명.
- 일반 조회 p95 2초, 검색 p95 3초, 10,000라인 BOM 전개 p95 5초 이하.
- 기준 부하에서 API 오류율 0.1% 이하.
- 실제 사업장 WAN의 p50/p95 지연과 손실률을 시험 환경에 재현한다.
- 대형 파일은 실제 데이터 프로파일의 p95 크기와 30% 여유를 적용해 업로드 재개·체크섬을 검증한다.

## 4. AI 평가

- 품질·설계 담당자가 질문, 기대 답, 허용 근거, 금지 근거를 포함한 골든셋을 승인한다.
- 근거 적합도와 정답률 각각 90% 이상, 근거 링크 표시 100%, 권한 누출 0건.
- 모델·프롬프트·임베딩 변경 시 동일 골든셋 회귀 시험을 수행한다.
- 규제·품질 답변은 정확도와 별개로 담당자 승인 없이는 확정 상태가 될 수 없다.

## 5. 릴리스 게이트

- P0/P1 결함 0건.
- P2 결함은 책임자, 우회책, 기한, PO 승인을 가진다.
- Critical/High 취약점 0건이며 SBOM과 라이선스 목록이 승인된다.
- UAT, 이관 대사, 장애복구, 접근성, 오프라인 egress 시험이 모두 통과한다.
````

### `docs/08-deployment-transition.md`

````md
# 배포·전환 계획

- 문서 ID: AXPLM-REL-001
- 상태: Draft

## 1. 환경과 공급망

- 개발, 통합시험, UAT, 운영 환경을 분리한다.
- 외부에서 검증된 소스·패키지·컨테이너·모델만 악성코드, 서명, 해시, 라이선스 검사를 거쳐 내부 미러로 반입한다.
- 운영 배포는 Git 태그, 이미지 digest, DB 마이그레이션 버전, 설정 버전, 모델 버전을 하나의 릴리스 매니페스트로 고정한다.
- 운영 네트워크에서 외부 DNS·HTTP egress가 차단된 상태로 전체 회귀 시험을 실행한다.

## 2. 데이터 이관

1. Excel, CSV, 공유폴더의 소유자와 기준 시점을 등록한다.
2. 품목번호, 리비전, BOM 관계, 문서 경로, 작성자, 상태를 프로파일링한다.
3. 중복, 깨진 링크, 알 수 없는 리비전, 누락 필수값을 데이터 오너가 정제한다.
4. 원본 행과 파일에 불변 마이그레이션 ID와 SHA-256을 부여한다.
5. 최소 2회 전체 모의이관 후 건수·관계·필드·체크섬을 대사한다.
6. Cutover 시 원본을 읽기 전용으로 동결하고 최종 증분을 반영한다.
7. 치명 오류 또는 기준 초과 불일치 시 신규 시스템 쓰기를 중단하고 원본 시스템으로 롤백한다.

## 3. 전환 파동

- Wave 0: 내부 개발·운영 사용자와 합성 데이터.
- Wave 1: 제품군 1개, 사업장 1곳, 핵심 사용자 그룹.
- 2주간 기존 방식과 병행해 결과와 업무 시간을 비교한다.
- Wave 2+: 품질 게이트를 통과한 사업장부터 순차 전환한다.
- 각 파동은 교육 이수, 계정·권한, 데이터 대사, 지원 인력, 롤백 가능성을 확인한다.

## 4. Go/No-Go 기준

- UAT P0/P1 결함 0, 승인된 P2 계획.
- 모의이관 2회와 롤백 리허설 성공.
- 부하·보안·HA·DR·오프라인 시험 통과.
- 운영 런북, 연락망, 모니터링, 백업, 비상계정 준비.
- 현업·품질·보안·운영·PO의 서명 승인.

## 5. 롤백

- 애플리케이션은 직전 이미지 digest로 되돌린다.
- DB는 하위 호환 가능한 확장형 마이그레이션을 원칙으로 하며 파괴적 축소는 다음 릴리스까지 연기한다.
- 데이터 전환 실패 시 동결된 원본을 다시 쓰기 가능 상태로 전환하고 AX-PLM 변경분을 대사 파일로 보존한다.
- 롤백 후 원인, 영향, 데이터 차이, 재전환 조건을 변경승인위원회가 승인한다.
````

### `docs/09-operations-runbook.md`

````md
# 운영 런북

- 문서 ID: AXPLM-OPS-001
- 상태: Draft

## 1. 서비스 수준

- 월 가용성 목표: 99.9%.
- RPO: 5분 이하, RTO: 30분 이하.
- 일반 조회 p95: 2초, 검색 p95: 3초, 10,000라인 BOM 전개 p95: 5초.
- 심각도 1은 전체 중단, 데이터 무결성·보안 사고 또는 릴리스 불가 상태다.

## 2. 모니터링

- Golden Signals: 요청량, 오류율, 지연, 포화도.
- 업무 지표: 승인 대기, ECO 주기, 릴리스 실패, Outbox 지연, DLQ, 대사 불일치.
- 데이터 지표: DB 복제 지연, 객체 저장소 가용성, 검색 색인 지연, 백업 최근 성공.
- AI 지표: 추론 지연, GPU 사용률, 유보율, 근거 누락, 사용자 채택률, 골든셋 회귀.
- 모든 경보는 런북 링크, 영향, 소유 팀, 상관관계 ID를 포함한다.

## 3. 백업과 복구

- PostgreSQL은 지속 WAL 보관과 일일 전체/증분 백업을 사용한다.
- 객체 저장소는 버전 관리, 다른 장애 도메인 복제, 불변 보존을 사용한다.
- Keycloak realm, 배포 매니페스트, 비밀 복구 절차, 검색 재색인 절차를 함께 보존한다.
- 백업 성공 로그만 신뢰하지 않고 월간 표본 복원, 분기 전체 DR 훈련으로 검증한다.
- 랜섬웨어 대응을 위해 운영 관리자 권한과 백업 삭제 권한을 분리한다.

## 4. 장애 절차

1. 탐지 후 심각도와 Incident Commander를 지정한다.
2. 데이터 무결성이 의심되면 쓰기 기능을 우선 차단한다.
3. 사용자 공지에는 영향, 시작 시각, 우회책, 다음 갱신 시각을 포함한다.
4. 복구 후 이벤트·연계·검색·파일 체크섬을 대사한다.
5. 심각도 1·2는 재발 방지 항목의 책임자와 기한을 포함한 사후 분석을 작성한다.

## 5. 계정과 변경 운영

- AD 입사·이동·퇴직 이벤트를 매일 대사하며 퇴직 계정은 정의된 SLA 내 비활성화한다.
- 비상 계정 사용은 실시간 경보와 사후 승인을 요구한다.
- 운영 변경은 위험, 시험 증적, 롤백, 작업자, 승인자, 작업 시간을 기록한다.
- OSS 보안 패치는 월간 정기 창구와 긴급 취약점 절차로 반영한다.

## 6. AI 모델 운영

- 모델 카드에 출처, 라이선스, 해시, 목적, 제한, 하드웨어, 평가 결과를 기록한다.
- 새 모델·프롬프트·임베딩은 골든셋과 권한 누출 시험을 통과한 후 단계적으로 배포한다.
- 모델 서버에는 PLM 쓰기 자격증명을 제공하지 않는다.
- 사용자 신고 답변은 근거, 프롬프트, 모델 버전과 함께 재현하고 개선 백로그에 반영한다.

## 7. 월간 운영 보고

- 가용성, RPO/RTO 훈련, 성능 SLO, 장애와 재발 방지
- ECO 리드타임, 승인 대기, 데이터 품질, 이관·연계 불일치
- AI 사용량, 유보율, 근거 품질, 사용자 채택률
- 취약점, 패치, 계정 대사, 감사 예외
- 다음 달 용량·품질·기능 개선 계획
````

### `docs/data-migration-guide.md`

````md
# 데이터 이관 가이드

- 문서 ID: AXPLM-MIG-001
- 상태: Draft
- 적용 요구사항: REQ-MIG-001

## 1. 목적과 통제 원칙

이 문서는 기존 Excel·CSV 품목/리비전과 EBOM을 AX-PLM으로 반복 가능하게 이관하고, 원본과 대상의 건수·관계·체크섬을 검증하는 절차를 정의한다. 이관기는 승인 상태를 우회하지 않으며 모든 리비전을 `InWork`로 생성한다. `Review`·`Released` 상태는 정상 승인 워크플로로만 전환한다.

모든 실행은 먼저 `--dry-run`으로 검증하고, 데이터 오너가 오류 0건과 원본 체크섬을 확인한 뒤 실제 반영한다. 실제 반영은 한 트랜잭션으로 처리되어 한 행이라도 실패하면 신규 품목, 리비전, BOM을 전혀 남기지 않는다.

## 2. 입력 형식

입력은 UTF-8 CSV 또는 XLSX다. XLSX는 각각 `parts`, `bom` 시트를 우선 사용하고, 해당 시트가 없으면 활성 시트를 사용한다. 헤더는 영문 소문자를 권장하며 대소문자는 구분하지 않는다.

### 품목·리비전

| 필드 | 필수 | 설명 |
|---|---:|---|
| `part_number` | Y | 전사 고유 품목번호. 대문자로 정규화 |
| `name` | Y | 품목명 |
| `classification` | Y | 분류 코드. 대문자로 정규화 |
| `revision` | Y | 품목 내 고유 리비전 |
| `description` | N | 리비전 설명 |
| `attributes_json` | N | 추가 속성 JSON 객체 |
| `site_code` | N | 사전에 등록된 사업장 코드 |
| `project_id` | N | 프로젝트 접근 범위 |
| `state` | N | 비어 있거나 `InWork`만 허용 |

한 품목에 여러 리비전이 있으면 품목 필드를 반복한다. 같은 품목번호의 이름·분류·사업장·프로젝트가 행마다 다르면 전체 실행이 실패한다.

### EBOM

| 필드 | 필수 | 설명 |
|---|---:|---|
| `parent_part_number` | Y | 상위 품목번호 |
| `parent_revision` | Y | 상위 리비전 |
| `child_part_number` | Y | 하위 품목번호 |
| `child_revision` | Y | 하위 리비전 |
| `find_number` | Y | 상위 리비전 내 고유 순번 |
| `quantity` | Y | 0보다 큰 수량 |
| `unit` | N | 기본값 `EA` |
| `reference_designators` | N | 회로 참조기호 목록 |

템플릿은 `docs/templates/migration-parts.csv`, `docs/templates/migration-bom.csv`를 사용한다.

## 3. 실행 절차

API 가상환경을 활성화하고 스키마 마이그레이션이 끝난 대상 DB의 `AXPLM_DATABASE_URL`을 설정한다.

```powershell
axplm-migrate `
  --parts C:\migration\parts.xlsx `
  --bom C:\migration\bom.xlsx `
  --actor migration.operator `
  --report C:\migration\evidence\dry-run-report.json `
  --dry-run
```

오류가 0건이면 동일한 입력 파일과 실행 계정으로 `--dry-run`만 제거해 반영한다. 실제 반영 후 같은 명령을 재실행해도 동일 데이터는 재사용되어 중복 생성되지 않아야 한다.

```powershell
axplm-migrate `
  --parts C:\migration\parts.xlsx `
  --bom C:\migration\bom.xlsx `
  --actor migration.operator `
  --report C:\migration\evidence\commit-report.json
```

## 4. 자동 검증

이관기는 다음 조건을 반영 전에 검사한다.

- 필수 열·필수값과 JSON 속성 형식
- 알려지지 않은 사업장, 품목, 리비전 참조
- 같은 품목의 상충 정의와 같은 상위 리비전의 중복 순번
- 수량 0 이하, 자기참조, 기존 및 신규 데이터를 합친 BOM 순환
- 대상에 이미 존재하는 품목/BOM과 원본 필드의 불일치
- 승인 상태를 직접 주입하려는 입력

대사 보고서에는 실행 상태, UTC 생성시각, 정규화된 전체 원본의 SHA-256, 원본 행 수, 생성/재사용 건수가 포함된다. 실제 반영으로 생성된 모든 객체에는 같은 원본 체크섬을 참조하는 `migration.created` 감사 이벤트가 기록된다.

## 5. 승인 및 보관

모의이관마다 입력 원본, 대사 JSON, 오류 정제 내역, 실행 로그를 같은 증적 묶음으로 보관한다. 실제 전환은 다음 조건을 모두 만족해야 한다.

- 최소 2회 전체 모의이관 성공
- 원본-대상 필수 관계 100% 정합, 합의 필드 정확도 99.9% 이상
- 치명 오류 0건, 파일 이관은 별도 SHA-256 100% 일치
- 데이터 오너, 품질, 운영 책임자의 Go 승인

현재 CLI 범위는 품목·리비전·EBOM이다. 문서 파일과 공유폴더는 MinIO 검사 파이프라인이 완료된 뒤 같은 체크섬·감사 원칙으로 확장한다.
````

### `docs/glossary.md`

````md
# 용어집

| 용어 | 정의 |
|---|---|
| Part Master | 품목번호와 분류 등 리비전에 종속되지 않는 품목 식별 정보 |
| Part Revision | 특정 시점의 품목 설계 정의. 릴리스 후 불변 |
| EBOM | 설계 관점의 부품명세서 |
| BOM Baseline | 승인 시점에 고정된 BOM 구성과 효력 정보 |
| ECR | Engineering Change Request, 변경 필요성과 사유를 제안하는 문서 |
| ECO | Engineering Change Order, 승인된 변경의 영향·실행·효력을 통제하는 문서 |
| ECN | Engineering Change Notice, 릴리스된 변경을 관련 조직에 통지하는 문서 |
| Effectivity | 날짜, 로트, 일련번호 등 변경 적용 범위 |
| Where-used | 선택 품목을 사용하는 상위 조립품을 역방향으로 조회하는 기능 |
| Explosion | 상위 조립품의 모든 하위 구성을 정방향으로 전개하는 기능 |
| Transactional Outbox | 업무 변경과 이벤트 기록을 동일 트랜잭션에 저장해 유실을 방지하는 패턴 |
| SoR | System of Record, 특정 데이터의 최종 책임 원장 |
| RPO | 장애 시 허용 가능한 데이터 손실 시점 |
| RTO | 장애 발생 후 서비스 복구까지 허용 시간 |
| Golden Set | AI 품질을 반복 측정하기 위해 정답과 근거가 검증된 평가 데이터셋 |
````

### `docs/implementation-status.md`

````md
# 구현 현황

- 기준일: 2026-12-01
- 현재 단계: 20주 수직 슬라이스에서 P0 제품 작업공간 확장
- 검증 결과: Web TypeScript·Vite 빌드 성공, 화면 시험 5개 통과, API 자동시험 25개 통과. Chrome 업무 흐름 19개 확인 통과(SQLite 개발 API). 실제 PostgreSQL 등 구성요소 통합시험은 실행 전
- 현재 우선 작업: [1차 릴리스 게이트 01 · 실제 구성요소 통합](release-gates/01-component-integration.md)

## 완료된 기반

- 1~9단계 개발·요구·기능·IA·화면·UI·시험·배포·운영 문서 초안
- 요구사항 ID와 기능·시험을 연결하는 추적표
- FastAPI·SQLAlchemy 기반 품목, 리비전, EBOM, ECR/ECO/ECN 수직 슬라이스
- BOM 순환 방지, 정전개·역전개, ETag 동시성 통제
- ECO 릴리스 시 Revision·Baseline·감사·Outbox의 단일 트랜잭션 처리
- `Idempotency-Key` 재호출 응답과 키 오용 차단
- 사업장·프로젝트 범위와 변경 객체까지 이어지는 권한 검사
- 문서 리비전, 파일 버전, SHA-256, 악성코드 검사 상태, 릴리스 불변성
- React 업무 셸, 실제 브라우저 경로 이동, 품목 검색·리비전 선택·EBOM/Where-used 작업공간
- 브라우저 OIDC Authorization Code + PKCE 로그인, 토큰 갱신, 로그아웃 및 개발 인증 모드
- 변경 목록·영향분석 상세·승인 Inbox 작업공간과 역할·사업장·프로젝트 컨텍스트 표시
- 품목 리비전과 문서 리비전을 연결하는 Digital Thread 관계 원장 및 문서·변경·감사 탭
- ECR Review·ECO Approval 진입 시 승인 작업 자동 생성, 역할별 Inbox, ETag·멱등 승인/반려
- PostgreSQL 마이그레이션, 개발 Compose, Keycloak realm, AsyncAPI 계약
- NATS JetStream Outbox dispatcher, 지수 백오프, 안정된 메시지 ID, DLQ 전환 단위 시험
- 파일 검사 완료 API의 `file_scanner` 서비스 계정 전용 권한 분리
- 변경 객체의 직접·상위·하위 BOM 영향분석과 ACL 필터
- CSV/XLSX 품목·리비전·BOM 이관 CLI, 원자적 반영, 멱등 재실행, 대사 JSON
- MinIO Presigned 업로드 세션, SHA-256 재검증, ClamAV 검사, 정상 파일 승격·격리본 삭제 워커
- GitLab API·계약·Web·Trivy·SBOM·컨테이너 빌드 품질 게이트 정의
- 순차 PostgreSQL 마이그레이션 실행기, 이력 간극·미등록 버전 차단 및 단위 시험
- 품목·문서 통합검색, Nori 한국어 분석 매핑, Outbox 기반 색인 워커와 전체 재색인 CLI
- OpenSearch 사전 ACL 필터와 PostgreSQL 권한 재검증, 장애 시 DB 메타데이터 검색 강등
- 개인 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 동작
- 사용자별 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 연결
- BOM 정전개 API의 `as_of` 기준 효력일 필터와 응답 내 라인별 효력 시작·종료 표시
- BOM 대체품 그룹 및 우선순위 저장·정전개 표시를 위한 스키마와 DB 마이그레이션
- BOM 기준선 목록 조회와 Find Number 기반 Redline 비교·품목 화면 UI 연결, 대체품 그룹·우선순위 및 사람이 읽을 수 있는 품목번호/리비전 표시
- 100행 초과 EBOM에서 overscan 가상 스크롤, 고정 헤더와 행 선택 유지

## 아직 완료되지 않은 항목

- MinIO Object Lock·버전 정책과 실제 MinIO/ClamAV 통합시험
- OpenSearch·NATS 색인 워커의 실제 Compose 통합시험과 고급 조건 필터
- vLLM RAG, 근거 인용, 골든셋 평가 파이프라인
- 실제 NATS JetStream 통합시험, ERP/MES 모의 어댑터와 대사
- 문서 파일·공유폴더 이관과 MinIO 체크섬 대사
- AD Federation·MFA·비상계정의 실제 Keycloak 통합 시험
- PostgreSQL·MinIO·NATS·OpenSearch 통합시험과 RKE2 HA/DR 구성
- 150명 부하·10,000라인 BOM·RPO/RTO 시험
- OIDC 브라우저·API·Keycloak을 묶은 실제 통합 시험과 AD Federation·MFA·비상계정 시험
- Chrome 업무 흐름은 SQLite 개발 API에서 검증됨. 실제 Keycloak OIDC 로그인과 Compose 연결을 포함한 Chrome 시험은 미완료

## 다음 구현 순서

1. 1차 릴리스 게이트 01의 실제 PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch Compose 통합시험과 OIDC 브라우저 검증
2. 검색 자동완성·저장 필터와 실제 OpenSearch/NATS 통합시험
3. Redline 변경 사양 확장과 브라우저 검증
4. 문서 파일·공유폴더 이관 및 대사 보고서
5. 근거 기반 온프레미스 RAG와 AI 골든셋
6. 성능·보안·DR 자동화
````

### `docs/README.md`

````md
# AX-PLM 개발문서 인덱스

모든 승인 요구사항은 `REQ-*` 식별자를 사용하며 `traceability.csv`에서 기능, API, 시험, 릴리스 증적까지 연결합니다. 문서의 상태는 초안(`Draft`), 검토(`Review`), 승인(`Approved`), 폐기(`Obsolete`) 중 하나로 관리합니다.

현재 코드 구현과 검증 범위는 [구현 현황](implementation-status.md)과 [1차 릴리스 게이트 01](release-gates/01-component-integration.md)에서 확인합니다. 전체 계획 대비 단계·모듈·벤치마크 비교는 [버전별 개발진척 리포트](reports/README.md)에서 확인합니다.

| 단계 | 문서 | 상태 | 승인 책임 |
|---|---|---|---|
| 1 요구사항 | [개발계획서](00-development-plan.md), [SRS](01-srs.md), [용어집](glossary.md), `traceability.csv` | Draft | PO·품질·보안·현업 대표 |
| 2 기능 | [PRD/FS](02-prd-fs.md) | Draft | PO·PLM 도메인 오너 |
| 3 정보·기술 구조 | [IA/아키텍처](03-ia-architecture.md) | Draft | UX·아키텍처·보안 책임자 |
| 4 화면 | [와이어프레임](04-wireframes.md) | Draft | 역할별 현업 대표 |
| 5 UI | [디자인 시스템](05-design-system.md) | Draft | PO·UX·접근성 담당 |
| 6 개발 | [개발 가이드](06-development-guide.md) | Draft | 기술 책임자·보안 책임자 |
| 7 테스트 | [시험 계획](07-test-plan.md) | Draft | QA·PO·보안 책임자 |
| 8 배포 | [배포·전환 계획](08-deployment-transition.md) | Draft | 변경승인위원회 |
| 9 운영 | [운영 런북](09-operations-runbook.md) | Draft | 서비스 오너·SRE |

보조 실행 문서: [데이터 이관 가이드](data-migration-guide.md), [구현 현황](implementation-status.md), [개발진척 리포트](reports/README.md), `contracts/openapi.json`, `contracts/asyncapi.yml`.

## 문서 변경 규칙

1. 요구사항 변경은 SRS와 추적표를 먼저 갱신합니다.
2. 공개 API, 이벤트, 데이터 모델의 변경은 ADR과 계약 시험을 동반합니다.
3. 승인 문서의 변경은 변경 사유와 승인자를 기록합니다.
4. 소스코드 병합 조건은 관련 요구사항 ID, 자동화 시험, 보안 검사를 포함하는 것입니다.
````

### `docs/release-gates\01-component-integration.md`

````md
# 1차 릴리스 게이트 01 · 실제 구성요소 통합

- 기준일: 2026-12-01
- 상태: **진행 중 · 게이트 미통과**
- 범위: 브라우저 업무 흐름, PostgreSQL, Keycloak, MinIO, ClamAV, NATS JetStream, OpenSearch 연결과 회귀

## 완료 증거

| 검증 | 결과 | 증거·한계 |
|---|---|---|
| Chrome 업무 흐름 | 19개 확인 통과 | `node scripts/e2e-browser.mjs`, `test-results/browser-e2e-result.json`, 화면 캡처. 격리된 SQLite 개발 API에서 대시보드, 품목, EBOM, Where-used, 검색, 변경 영향분석을 검사함 |
| API 회귀 | 25개 통과 | `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests`; 실제 PostgreSQL 대신 시험 DB 사용 |
| Web 회귀·빌드 | 화면 시험 5개와 빌드 통과 | `npm run test`, `npm run build` (`apps/web`) |
| Compose 통합시험 준비 | 코드·설정 점검 완료, 실행 전 | `scripts/run-compose-integration.ps1`이 별도 프로젝트를 생성해 SQL 마이그레이션, 인증 서버 공개 키, Outbox→JetStream→OpenSearch, MinIO 업로드→ClamAV 검사→파일 승격을 확인하도록 구성됨 |

## 통과 전 필수 확인

1. Docker Engine과 Compose를 사용할 수 있는 검증 환경에서 `./scripts/run-compose-integration.ps1`을 실행하고 전체 PASS 로그를 보존한다. 현재 작업 PC에는 Docker CLI와 실행 엔진이 없어 실제 서비스 연결은 검증되지 않았다.
2. Keycloak은 현재 realm 발견과 JWKS 응답까지만 시험하도록 구성되어 있다. 실제 OIDC 토큰을 사용한 API 권한·거부 흐름과 Chrome 로그인 시나리오를 추가하고 통과시킨다.
3. PostgreSQL에서 동시 쓰기·잠금·릴리스 원자성, 검색 ACL, 파일 검사 오류와 중복 이벤트 처리까지 실제 구성요소로 회귀한다.
4. 통합 실패와 P0/P1 결함을 0건으로 정리하고 시험 결과 및 결함대장을 연결한다.

## 실행 방법

```powershell
node scripts/e2e-browser.mjs
./scripts/run-compose-integration.ps1
```

Compose 실행기는 충돌을 피하려고 빈 로컬 포트와 고유 프로젝트명을 사용한다. 기본 실행은 결과를 `test-results/compose-integration-result.txt`에 저장하고 시험용 컨테이너·볼륨을 정리한다. 문제가 생기면 같은 폴더에 서비스 로그를 남긴다. `-KeepRunning`을 주면 확인용 서비스를 유지하고 화면·API·인증 서버 주소를 표시한다.

이 문서는 01번 작업의 증거만 기록한다. 02번 필수 업무 기능 마감은 이 게이트의 실제 통합 결과가 확보된 뒤 진행한다.
````

### `docs/reports\AX-PLM-development-progress-v1.0.0.md`

````md
# AX-PLM 개발진척 리포트

| 항목 | 값 |
|---|---|
| 문서 ID | AXPLM-RPT-PROGRESS-001 |
| 버전·기준일 | v1.0.0 · 2026-12-01 |
| 문서 상태 | Draft — 현업·품질·보안·운영 승인 전 |
| 비교 기준 | [50주 개발계획](../00-development-plan.md)의 1차 운영 범위와 후속 릴리스 |
| 작성 근거 | 저장소 코드·문서·자동시험 및 제조사 공개 자료 |

## 1. 한눈에 보는 현재 위치

**현재 위치는 개발 단계의 수직 슬라이스 확장 구간이다.** 품목·리비전, EBOM, 변경 승인·릴리스, 문서 메타데이터, 검색, 주요 웹 작업공간은 코드로 연결되어 있다. 다만 문서 승인, 실제 외부 구성요소 통합, 온프레미스 AI, 이관 전체 대사, 성능·보안·DR·UAT, 파일럿 및 운영 인수는 완료 증거가 없다. 따라서 **Alpha/Beta 완료 또는 운영 가능 상태로 판정하지 않는다.** 계획의 `20주 수직 슬라이스`와 유사한 구현 범위라는 뜻이며, 실제 경과 주차·일정 달성률을 의미하지 않는다.

| 구분 | 현재 확인된 증거 | 최종 완료 조건 | 판정 |
|---|---|---|---|
| 코드·기능 | FastAPI/React 수직 슬라이스, DB 마이그레이션 0001~0008, OpenAPI·AsyncAPI | 1차 범위 기능과 예외·권한 흐름 완성 | 진행 중 |
| 자동시험 | 2026-12-01 API 기존 시험 **25개 통과**; 앞선 Web 빌드 및 화면 시험 **5개 통과** 기록 | 계약·통합·E2E·비기능·현업 UAT 증적 | 일부 통과 |
| 외부 구성요소 | Compose·Keycloak realm·NATS/검색/파일 워커 코드 | PostgreSQL·Keycloak/AD·MinIO·ClamAV·NATS·OpenSearch 실제 통합 | 미검증 |
| 운영 전환 | 계획서·런북 초안, 개발 실행 스크립트 | 2회 모의이관, 파일럿, DR 복구, 사업장 전개, 운영 인수 | 미착수/초안 |

**판정 규칙:** `구현`은 코드·화면이 존재한다는 뜻, `부분`은 핵심 흐름 일부만 존재한다는 뜻, `설계`는 문서·계약만 존재한다는 뜻, `미구현`은 해당 코드 증거가 없다는 뜻이다. 어느 판정도 실제 운영 환경 검증이나 승인까지 포함하지 않는다. 퍼센트 진척률은 승인된 작업 분해 구조와 완료 판정 기록이 없으므로 산정하지 않았다.

## 2. 1~9단계 계획 대비

| 단계 | 계획 기간·목표 게이트 | 현재 산출물·상태 | 게이트 차이 |
|---|---|---|---|
| 1 요구사항 정의 | 1~5주 · SRS/범위 승인 | [계획](../00-development-plan.md), [SRS](../01-srs.md), [추적표](../traceability.csv) 초안 | 이해관계자 서명·기준선 미확인 |
| 2 기능 정의 | 4~9주 · P0/P1 기능 추적 100% | [PRD/FS](../02-prd-fs.md) 및 상태·권한 설계 초안 | 전 요구사항의 기능·시험·승인 연결 검증 미완료 |
| 3 IA·아키텍처 | 7~11주 · IA/C4/ADR 승인 | [IA·아키텍처](../03-ia-architecture.md) 초안 | 사업장별 검토·아키텍처 승인 미확인 |
| 4 화면 설계 | 9~13주 · 역할별 사용성 검토 | [와이어프레임](../04-wireframes.md)과 실제 웹 작업공간 | 현업 역할별 사용성 시험·승인 없음 |
| 5 UI 디자인 | 11~16주 · Storybook·접근성 승인 | [디자인 시스템](../05-design-system.md), 컴포넌트/스토리 코드 | Storybook 빌드·WCAG 2.1 AA·Chrome/Edge 검증 없음 |
| 6 개발 | 13~38주 · 수직 슬라이스→Alpha→Beta | API·Web·마이그레이션·워커 구현 중 | AI·연계·이관·실환경 통합·보안 게이트 미완료 |
| 7 테스트 | 20~43주 · P0/P1 결함 0·UAT | [시험 계획](../07-test-plan.md), API 25개와 Web 5개 자동시험 통과 기록 | 통합/E2E/성능/보안/DR/AI 평가·UAT 미완료 |
| 8 배포·전환 | 36~48주 · 파일럿·전 사업장 전개 | [전환 계획](../08-deployment-transition.md), 개발 Compose·실행 배치 | 운영 인프라, 2회 모의이관, 파일럿·롤백 미완료 |
| 9 운영·개선 | 44~50주·상시 · 운영 인수 | [런북](../09-operations-runbook.md) 초안 | SLO 관측·백업/복구 재현·독립 운영자 인수 없음 |

계획 마일스톤 5/12/20/30/38/43/46/48/50주는 **계획상 주차**다. 실제 착수일과 승인 기록이 없으므로 달력 날짜나 지연 주수로 변환하지 않는다.

## 3. 모듈·주요 기능별 현재와 완료 목표

| 모듈 | 현재 구현·증거 | 최종 목표와 남은 일 | 기능 상태 / 검증 상태 |
|---|---|---|---|
| 공통 플랫폼·권한 | FastAPI API, 개발 인증/OIDC PKCE, 역할·사업장·프로젝트 범위 검사, Keycloak realm | 실제 AD/LDAP Federation, MFA·비상계정, 계정 이동/퇴직, 브라우저–API–Keycloak 통합 시험 | 부분 / 단위 수준 |
| 품목·리비전 | Part Master/Revision, 상태·불변성, ETag·멱등 명령, 감사 | 대량 품목 표준화·중복 탐지, 사업장별 정책·현업 데이터 검증 | 구현 / 단위 수준 |
| EBOM·베이스라인 | 순환 방지, 정·역전개, `as_of` 효력일, 대체품 그룹·우선순위, 기준선·Redline, 100행 초과 화면 가상 스크롤 | 10,000라인 p95 5초 시험, 복합 효력/구성 규칙과 대량 변경 작업 완성 | 부분 / 단위 수준 |
| 문서·도면·파일 | 문서 리비전, 파일 버전·SHA-256, 업로드 세션, MinIO/ClamAV 워커 코드 | Object Lock·버전 정책, 실제 파일 저장/검사 통합, 도면 미리보기·CAD Check-in/Out | 부분 / 실환경 미검증 |
| ECR/ECO/ECN·승인 | 상태 흐름, 역할별 Inbox, 영향분석, ECO 릴리스 단일 트랜잭션, 감사·Outbox | 복잡한 결재선·직무분리·대량 BOM 변경, 현업 예외 시나리오·E2E 승인 | 부분 / 단위 수준 |
| 검색·Digital Thread | 품목/문서 검색, Nori 매핑, ACL 선필터+DB 재검증, 저장 검색, 관계 탐색 | OpenSearch/NATS 실제 통합, 파일 본문 색인, 고급 필터·자동완성·검색 성능 | 부분 / 실환경 미검증 |
| AI 보조 | AI 안전 경계 및 보류 응답 코드·정책 | 내부 vLLM/RAG, 권한 기반 근거 인용·문서/리비전/위치, 골든셋 90%·유보 검증 | 설계/제한 코드 / 미검증 |
| ERP/MES 연계 | Outbox/JetStream dispatcher, 재시도·DLQ 단위 시험, 이벤트 계약 | 1차 REST·SFTP/CSV 모의 어댑터, 멱등·역순·장애·일일 대사; R2 실제 연결 | 부분 / 단위 수준 |
| 데이터 이관 | CSV/XLSX 품목·BOM CLI, 원자 반영·멱등 재실행·대사 JSON | 문서·공유폴더·파일 이관, 2회 모의이관, 건수·관계·SHA-256 100% 대사 | 부분 / 제한 시험 |
| 웹 UI/UX | 대시보드, 품목/BOM/변경/승인/검색 작업공간, Storybook 컴포넌트, Web 빌드·5개 시험 기록 | Chrome/Edge 실제 업무 흐름, 접근성, 디자인 승인, 통합 오류·AI 패널 완성 | 부분 / 제한 시험 |
| 운영·배포 | 개발 Compose, 배치 실행, 마이그레이션 실행기, GitLab CI 게이트 정의 | RKE2 HA·Patroni·분산 저장소·DR, 실제 CI 실행 증적, SLO/관측성·오프라인 운영 | 설계/개발 환경 / 미검증 |

코드 위치: [API](../../apps/api/src/axplm), [API 시험](../../apps/api/tests), [Web](../../apps/web/src), [배포](../../deploy), [현재 구현 메모](../implementation-status.md). 계획의 모든 기능에 대해 구현/시험/릴리스 증적이 완결된 상태는 아니다.

## 4. 벤치마크 비교와 AX-PLM 차이

비교는 제품의 **공개 제조사 설명**과 현재 AX-PLM 저장소 증거를 대조한 것이다. 제조사 기능은 계약 구성·버전·추가 모듈에 따라 달라질 수 있으며, 동일 조건의 실사용 성능이나 총소유비용 비교는 수행하지 않았다. 아래 `공개`는 제조사가 설명한 기능이고, `미확인`은 자료에서 명확히 확인하지 못했다는 뜻이다.

| 비교 축 | Teamcenter 공개 범위 | Aone PLM 공개 범위 | FabeHUB 공개 범위 | AX-PLM 현재 → 목표·우선순위 |
|---|---|---|---|---|
| 부품·BOM/공용화 | 전자부품 라이브러리, 구성/변형·BOM 변경 [S1][S2] | 부품·다단계 BOM·ECO [S3] | Part/BOM·도면·변경 [S4] | 기본 Part/EBOM 구현 → 중복/공용부품 탐색과 복합 구성 규칙 **P1** |
| 설계변경·추적 | 규칙 기반 변경·영향분석·Redline·다중 BOM 변경 [S2] | 모델링 가능한 결재선·워크플로 [S3] | 설계변경·승인·품질 변경 [S4] | ECO 원자 릴리스·기초 Redline → 다중 BOM 변경/승인 예외·E2E **P0/P1** |
| ECAD–MCAD/CAD | ECAD·MCAD 연결과 전자 라이브러리 [S1] | CAD Add-in·도면 배포 [S3] | CAD 데이터 등록·EBOM 생성·썸네일 [S5] | 메타데이터 중심, CAD 연동 없음 → 1차 외 후속 R1.1 뷰어/변환, 연동 요구는 별도 범위 결정 **후속** |
| 품질·심사 | 품질/제조 영역과 연결된 제품 정보 [S6] | QMS/FMEA·환경규제 설명 [S3] | PLM+QMS, APQP·부적합·4M·개선 [S4] | 문서통제·감사 중심 → APQP/PPAP 등은 요구사항 재정의 후 별도 릴리스 **후속** |
| 검색·업무 UI | 대시보드·Digital Thread·시각화 강화 [S6] | 제품정보·문서·프로젝트/품질 모듈 [S3] | 검색·업무 현황·도면 조회 [S4][S5] | 제품·변경 작업공간과 검색 일부 구현 → 실제 브라우저 사용성·대형 BOM·접근성 **P0/P1** |
| AI | Teamcenter Copilot·BOM Agent 설명 [S6] | 공개 자료에서 AI 기능 미확인 [S3] | 공개 자료에서 AI 기능 미확인 [S4] | 온프레미스 AI 미구현 → 권한·근거·유보를 갖춘 검색·요약 보조 **P0** |
| 온프레미스·연계 | 배포/라이선스·연계는 구성별 확인 필요 | ERP 연동·마이그레이션 서비스 설명 [S3] | 연동·마이그레이션 지원 설명 [S4] | 자체 OSS 온프레미스 목표; 실제 AD·ERP/MES·HA/DR 검증 미완료 **P0** |

**선정 판단:** Teamcenter는 폭넓은 기능의 비교 기준, Aone PLM은 국내 중견 제조의 부품/BOM·유연한 워크플로 비교 기준, FabeHUB는 PLM–QMS 결합과 품질 심사 비교 기준으로 적절하다. 이것은 도입 추천 순위나 AX-PLM 대비 객관적 우위 판정이 아니라, 공개 자료 기반의 개발 벤치마크 선정이다. 사용자가 제시한 Aone 고객 사례는 [제조사 고객 목록][S3]에서 일부 확인된다. FabeHUB의 `약 70% 절감`은 제조사 홍보 수치이므로 검증된 총소유비용 차이로 사용하지 않는다. PPAP·IATF 16949 기본 기능은 확인한 공식 페이지/브로셔에 명시되지 않아 이 표의 확정 기능으로 적지 않았다.

## 5. 최종 목표까지 우선 작업과 완료 증거

| 순서 | 작업 묶음 | 완료 증거·게이트 | 계획 연결 |
|---:|---|---|---|
| 1 | 검색·BOM·변경의 브라우저 E2E와 실제 Compose 통합 | PostgreSQL/Keycloak/MinIO/ClamAV/NATS/OpenSearch 연결 시험, 회귀시험 재현, P0/P1 결함 0 | 개발·시험 |
| 2 | 1차 필수 기능 마감: 저장 검색 필터, Redline 예외, 파일 통제, 표준 모의 연계 | OpenAPI/AsyncAPI 계약, 멱등·역순·장애·대사 시험, 감사 추적 | 개발·시험 |
| 3 | 근거 기반 온프레미스 AI | ACL 누출 0, 근거·리비전 표기 100%, 골든셋 정답/근거 적합도 각 90% 이상 | 개발·시험 |
| 4 | 문서/파일 이관과 품질·성능 검증 | 2회 모의이관, 체크섬·관계 100%, 150명/10,000라인 기준, 보안·접근성 통과 | 시험·전환 |
| 5 | 운영 전환 | RPO 5분/RTO 30분 재현, 파일럿 2주 병행, 사업장별 전개, 독립 운영자 인수 | 전환·운영 |

계획 후속 범위는 [R1.1 3D CAD 뷰어, R1.2 RoHS/REACH, R1.3 EOL/대체재, R2 실제 ERP/MES](../00-development-plan.md)로 유지한다. 벤치마크에서 확인된 APQP/PPAP, ECAD–MCAD, 다중 BOM 편집은 1차 범위에 자동 편입하지 않는다. PO와 현업이 가치·비용·일정을 재평가해 릴리스 범위를 승인해야 한다.

## 6. 증거·판정의 한계

- API 시험: `apps/api`의 기존 가상환경에서 `PYTHONPATH=src`로 `pytest -q` 실행, **25개 통과**(2026-12-01). 이는 SQLite 기반 자동시험이며 PostgreSQL 등 실제 구성요소 통합의 증거가 아니다.
- Web 빌드·5개 시험은 [구현 현황](../implementation-status.md)에 기록된 결과를 인용했다. 이 리포트 작성 중 다시 실행한 결과는 아니다.
- 저장소에 `.git`이 없어 Git 커밋·태그·CI 실행 이력은 확인할 수 없다. 문서와 CI 파일의 존재만으로 승인 또는 배포 완료를 뜻하지 않는다.
- 승인 기록, 실제 착수일·완료일, 현업 UAT, 성능·복구 성적서가 없어 일정 진척률과 운영 준비율을 수치화하지 않았다.

## 7. 외부 자료

- [S1] [Siemens, Teamcenter electronics library](https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/)
- [S2] [Siemens, Teamcenter Change Management fact sheet](https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf) 및 [Multi-BOM Edit](https://blogs.sw.siemens.com/teamcenter/teamcenter-multi-bom-edits/)
- [S3] [싱글톤소프트, Aone PLM 공식 사이트](https://www.singleton.co.kr/)
- [S4] [유라IT솔루션, FabeHUB 공식 소개](https://www.yurasolution.com/solution/sub05.jsp)
- [S5] [유라IT솔루션, FabeHUB 브로셔](https://www.yurasolution.com/file/FabeHUB.pdf)
- [S6] [Siemens, Teamcenter 2606 소개](https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/) 및 [최근 기능 소개](https://blogs.sw.siemens.com/teamcenter/new-in-teamcenter/)

## 8. 버전 이력

| 버전 | 날짜 | 변경 내용 | 작성/승인 |
|---|---|---|---|
| v1.0.0 | 2026-12-01 | 1~9단계·모듈·목표 차이·3개 상용 제품 비교·우선 작업 최초 작성 | 작성: Codex / 승인: 대기 |

다음 개정은 새 버전 파일로 저장하고 [보고서 인덱스](README.md)의 최신 버전과 [변경 이력](CHANGELOG.md)을 함께 갱신한다. 과거 버전 파일은 수정하지 않는다.

[S1]: https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/
[S2]: https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf
[S3]: https://www.singleton.co.kr/
[S4]: https://www.yurasolution.com/solution/sub05.jsp
[S5]: https://www.yurasolution.com/file/FabeHUB.pdf
[S6]: https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/
````

### `docs/reports\AX-PLM-development-progress-v1.1.0.html`

````html
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>AX-PLM 개발진척 리포트</title>
  <style>
    :root{--ink:#162b3a;--muted:#647788;--line:#dce5e9;--paper:#f4f7f6;--white:#fff;--blue:#145c72;--blue-dark:#0d3d50;--teal:#087d74;--mint:#d9f4ec;--amber:#98611b;--amber-bg:#fff2d9;--rose:#a44c48;--rose-bg:#fce9e6;--slate:#e9eef0;--shadow:0 12px 38px rgba(16,49,58,.08)}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font-family:Inter,"Noto Sans KR","Malgun Gothic",Arial,sans-serif;font-size:14px;line-height:1.55}button,input,select,textarea{font:inherit}button{cursor:pointer}a{color:var(--blue)}a:hover{text-decoration:underline}.skip{position:absolute;left:-999px;top:8px;background:#fff;padding:8px;z-index:50}.skip:focus{left:8px}.shell{display:grid;grid-template-columns:222px minmax(0,1fr);min-height:100vh}.side{background:#103947;color:#d3e6e9;padding:26px 17px;position:sticky;top:0;height:100vh;overflow:auto}.brand{display:flex;align-items:center;gap:10px;margin:1px 7px 34px;font-size:19px;font-weight:800;letter-spacing:.04em;color:#fff}.brand-mark{display:grid;place-items:center;width:31px;height:31px;border:1px solid #5bb5aa;border-radius:8px;color:#9ce4d5;font-size:16px}.side-label{font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:#8eb2b9;margin:0 9px 8px}.side nav a{display:block;padding:9px 11px;margin:2px 0;color:#c6dade;text-decoration:none;border-radius:8px}.side nav a:hover,.side nav a:focus{background:#1a5060;color:#fff}.side-foot{margin:38px 8px 0;padding-top:19px;border-top:1px solid #38616c;font-size:12px;color:#9fc0c6}.side-foot strong{color:#d8eeec;display:block}.main{min-width:0}.topbar{display:flex;justify-content:space-between;gap:16px;align-items:center;padding:22px clamp(20px,4vw,56px);border-bottom:1px solid var(--line);background:rgba(255,255,255,.88)}.crumb{color:var(--muted);font-size:12px}.top-actions{display:flex;gap:8px;flex-wrap:wrap}.btn{border:1px solid #bfd0d6;background:#fff;color:var(--blue-dark);padding:8px 13px;border-radius:8px;font-weight:700;white-space:nowrap}.btn:hover{background:#edf5f4}.btn.primary{background:var(--blue-dark);border-color:var(--blue-dark);color:#fff}.btn.primary:hover{background:#15586d}.btn:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible{outline:3px solid #70c7bb;outline-offset:2px}.content{max-width:1530px;margin:auto;padding:31px clamp(20px,4vw,56px) 75px}.eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--teal);font-weight:800}.hero{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(260px,.85fr);gap:24px;align-items:stretch}.hero-copy{background:linear-gradient(135deg,#123f51,#176979);border-radius:16px;color:#fff;padding:30px 33px;box-shadow:var(--shadow)}.hero-copy .eyebrow{color:#9de6d9}.hero h1{font-size:clamp(25px,3vw,38px);line-height:1.28;margin:8px 0 16px;letter-spacing:-.035em}.hero p{color:#d2e6e9;max-width:740px;margin:0}.hero-meta{display:flex;gap:9px;flex-wrap:wrap;margin-top:25px}.chip{border:1px solid #80aeb5;color:#e3f3f1;padding:4px 9px;border-radius:999px;font-size:11px}.hero-status{background:#fff;border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:var(--shadow)}.hero-status .kicker{color:var(--muted);font-weight:700;font-size:12px}.big-status{font-size:25px;font-weight:850;letter-spacing:-.035em;margin:7px 0 3px}.hero-status p{margin:0;color:var(--muted);font-size:12px}.status-bar{display:flex;height:11px;border-radius:20px;overflow:hidden;margin:22px 0 10px;background:var(--slate)}.status-bar span[data-type="implemented"]{background:#168a78}.status-bar span[data-type="partial"]{background:#e5a846}.status-bar span[data-type="design"]{background:#9aaeb4}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:11px;color:var(--muted)}.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}.dot.impl{background:#168a78}.dot.part{background:#e5a846}.dot.design{background:#9aaeb4}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0 30px}.metric{background:#fff;border:1px solid var(--line);border-radius:12px;padding:19px 20px}.metric .label{font-size:12px;color:var(--muted);font-weight:700}.metric .value{font-size:23px;font-weight:800;margin:6px 0 3px;letter-spacing:-.03em}.metric .sub{font-size:11px;color:var(--muted)}.section{margin-top:36px;scroll-margin-top:20px}.section-head{display:flex;justify-content:space-between;align-items:end;gap:15px;margin-bottom:16px}.section-head h2{font-size:21px;margin:0;letter-spacing:-.025em}.section-head p{color:var(--muted);font-size:12px;margin:3px 0 0}.section-note{font-size:11px;color:var(--muted)}.card{background:#fff;border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}.phase-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.phase{padding:18px;min-height:172px}.phase-top{display:flex;align-items:center;justify-content:space-between;gap:8px}.phase-no{color:var(--teal);font-weight:800;font-size:11px;letter-spacing:.1em}.phase h3{font-size:15px;margin:9px 0 5px}.phase .period{font-size:11px;color:var(--muted)}.phase .evidence{font-size:12px;color:#405a66;margin:12px 0 0}.badge{display:inline-flex;align-items:center;white-space:nowrap;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:800}.badge.impl,.badge.complete{background:var(--mint);color:#087062}.badge.part,.badge.progress{background:var(--amber-bg);color:var(--amber)}.badge.design,.badge.draft{background:var(--slate);color:#526c75}.badge.unverified,.badge.pending{background:var(--rose-bg);color:var(--rose)}.toolbar{display:flex;justify-content:space-between;gap:12px;margin:0 0 12px;flex-wrap:wrap}.toolbar input{padding:9px 12px;border:1px solid #bfd0d6;border-radius:8px;min-width:250px;background:#fff}.toolbar select,.version-select{padding:8px 10px;border:1px solid #bfd0d6;border-radius:8px;background:#fff;color:var(--ink)}.table-wrap{overflow-x:auto}.table{width:100%;border-collapse:collapse;min-width:800px}.table th{font-size:11px;text-align:left;color:var(--muted);font-weight:800;background:#f6f9f9;white-space:nowrap}.table td,.table th{padding:14px 16px;border-bottom:1px solid var(--line);vertical-align:top}.table tr:last-child td{border-bottom:0}.table td:first-child{font-weight:800;color:#153b4c}.table .small{font-size:12px;color:#5a7280}.table td .badge{margin-top:1px}.table .gap{color:#8e4d36}.table .evidence{font-size:12px;color:#4c6571}.empty{padding:27px;text-align:center;color:var(--muted)}.compare-table{min-width:1040px}.compare-table td:first-child{width:155px}.compare-table td{font-size:12px}.source{color:#69909b;font-size:10px;white-space:nowrap}.priority{font-weight:800;color:var(--blue)}.roadmap{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:11px}.road{padding:17px}.road .num{color:var(--teal);font-size:22px;font-weight:850}.road h3{margin:9px 0;font-size:14px;line-height:1.4}.road p{font-size:11px;color:var(--muted);margin:0}.version-layout{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(280px,.8fr);gap:15px}.version-panel{padding:21px}.version-panel h3{font-size:15px;margin:0 0 12px}.version-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:15px}.inline-note{background:#eaf3f2;color:#315763;border-left:3px solid #75b3a8;padding:11px 13px;font-size:12px;margin-top:15px}.history-list{list-style:none;padding:0;margin:0}.history-list li{display:grid;grid-template-columns:90px 110px 1fr;gap:8px;padding:10px 0;border-bottom:1px solid var(--line);font-size:12px}.history-list li:last-child{border-bottom:0}.history-list b{color:var(--blue-dark)}.history-list time{color:var(--muted)}.change-row{display:grid;grid-template-columns:120px 1fr;gap:10px;border-bottom:1px solid var(--line);padding:9px 0;font-size:12px}.change-row:last-child{border-bottom:0}.change-row .fromto{font-weight:800}.sources{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.sources a{display:block;background:#fff;border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:11px;text-decoration:none;line-height:1.4}.sources a:hover{border-color:#7db7b1}.footnotes{font-size:12px;color:var(--muted);margin-top:13px}.footnotes li{margin-bottom:6px}.footer{margin-top:34px;border-top:1px solid var(--line);padding-top:18px;color:var(--muted);font-size:11px}dialog{border:0;border-radius:16px;padding:0;box-shadow:0 25px 80px rgba(0,25,35,.28);width:min(900px,calc(100% - 24px));max-height:90vh}dialog::backdrop{background:rgba(4,28,38,.62)}.dialog-head{display:flex;justify-content:space-between;gap:12px;align-items:start;padding:21px 24px;border-bottom:1px solid var(--line)}.dialog-head h2{margin:0;font-size:20px}.dialog-head p{margin:3px 0 0;font-size:12px;color:var(--muted)}.close{border:0;background:transparent;font-size:25px;color:var(--muted);line-height:1}.dialog-body{padding:20px 24px;overflow:auto;max-height:calc(90vh - 165px)}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}.field label{display:block;font-size:11px;font-weight:800;color:#4a6671;margin-bottom:5px}.field input,.field textarea,.field select{width:100%;border:1px solid #bfd0d6;border-radius:8px;padding:8px 10px;background:#fff}.field textarea{min-height:62px;resize:vertical}.edit-group{margin-top:22px}.edit-group h3{font-size:14px;margin:0 0 10px}.edit-row{display:grid;grid-template-columns:160px 115px 1fr;gap:9px;align-items:start;padding:9px 0;border-top:1px solid var(--line)}.edit-row strong{font-size:12px;margin-top:7px}.edit-row select,.edit-row input{width:100%;padding:7px;border:1px solid #bfd0d6;border-radius:7px;background:#fff;font-size:12px}.dialog-foot{display:flex;justify-content:flex-end;gap:8px;padding:14px 24px;border-top:1px solid var(--line);background:#f9fbfb}.notice{font-size:12px;color:var(--muted);margin-top:10px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
    @media(max-width:1180px){.roadmap{grid-template-columns:repeat(3,1fr)}.metrics{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:850px){.shell{display:block}.side{position:relative;height:auto;padding:14px 18px}.brand{margin:0 0 10px}.side-label,.side-foot{display:none}.side nav{display:flex;overflow:auto;gap:3px}.side nav a{white-space:nowrap;font-size:12px}.hero,.version-layout{grid-template-columns:1fr}.phase-grid{grid-template-columns:repeat(2,1fr)}.sources{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:600px){.topbar{display:block}.top-actions{margin-top:10px}.metrics,.phase-grid,.roadmap,.sources{grid-template-columns:1fr}.hero-copy{padding:24px}.content{padding-top:19px}.form-grid,.edit-row{grid-template-columns:1fr}.history-list li{grid-template-columns:80px 85px 1fr}}
    @media print{body{background:#fff}.shell{display:block}.side,.top-actions,.toolbar,.version-actions,dialog,.btn{display:none!important}.content{padding:0 10mm;max-width:none}.topbar{padding:0 0 12px}.hero-copy,.hero-status,.card,.metric{box-shadow:none;break-inside:avoid}.hero-copy{background:#eaf4f3;color:#123f51}.hero-copy p,.hero-copy .eyebrow{color:#305965}.chip{border-color:#5c8d92;color:#305965}.section{break-before:auto}.table{min-width:0}.table-wrap{overflow:visible}.table td,.table th{padding:7px;font-size:10px}.compare-table{min-width:0}.roadmap{grid-template-columns:repeat(5,1fr)}a{color:inherit;text-decoration:none}}
  </style>
</head>
<body>
  <a class="skip" href="#main">본문으로 건너뛰기</a>
  <div class="shell">
    <aside class="side" aria-label="보고서 메뉴">
      <div class="brand"><span class="brand-mark">A</span>AX-PLM</div>
      <div class="side-label">Progress Report</div>
      <nav>
        <a href="#overview">현황 요약</a><a href="#phases">개발 단계</a><a href="#modules">모듈별 진척</a><a href="#benchmark">제품 비교</a><a href="#roadmap">완료까지의 작업</a><a href="#versions">버전 관리</a><a href="#evidence">근거와 한계</a>
      </nav>
      <div class="side-foot"><strong>문서 v1.1.0</strong>기준일 2026-12-01<br>초안 · 승인 대기</div>
    </aside>
    <main class="main" id="main">
      <header class="topbar"><div class="crumb">AX-PLM / 프로젝트 현황 / 개발진척 리포트</div><div class="top-actions"><button class="btn" id="printButton" type="button">인쇄 · PDF</button><button class="btn primary" id="newVersionTop" type="button">새 진척 버전</button></div></header>
      <div class="content">
        <section id="overview" aria-labelledby="overview-title">
          <div class="hero">
            <div class="hero-copy"><div class="eyebrow">Development Progress · 50 Week Plan</div><h1 id="overview-title">AX-PLM 개발진척 리포트</h1><p>설계된 1차 운영 범위와 실제 코드·시험 증거를 비교합니다. 제품 구현은 수직 슬라이스 확장 단계이며, 운영 승인과 현장 검증은 아직 남아 있습니다.</p><div class="hero-meta"><span class="chip" id="snapshotChip">진척 v1.0.0</span><span class="chip" id="snapshotDateChip">2026-12-01 기준</span><span class="chip">Draft · 승인 전</span></div></div>
            <div class="hero-status"><div class="kicker">현재 판정</div><div class="big-status">개발 진행 중</div><p>Alpha·Beta 또는 운영 가능 상태로 판정할 증거는 아직 없습니다.</p><div class="status-bar" id="statusBar" aria-hidden="true"></div><div class="legend" id="statusLegend"></div></div>
          </div>
          <div class="metrics"><div class="metric"><div class="label">계획 범위</div><div class="value">9단계</div><div class="sub">요구사항 → 운영 인수</div></div><div class="metric"><div class="label">모듈 점검</div><div class="value" id="moduleCount">11개</div><div class="sub">기능 상태와 검증을 별도 판정</div></div><div class="metric"><div class="label">API 자동시험</div><div class="value">25개</div><div class="sub">2026-12-01 통과 · SQLite 기반</div></div><div class="metric"><div class="label">웹 화면 시험</div><div class="value">5개</div><div class="sub">기존 기록 인용 · 이번 재실행 아님</div></div></div>
        </section>

        <section class="section" id="phases" aria-labelledby="phases-title"><div class="section-head"><div><h2 id="phases-title">1–9단계 개발 게이트</h2><p>계획 주차와 승인 조건을 기준으로 한 현재 상태</p></div><span class="section-note">주차는 계획값이며 실제 경과 주차가 아닙니다.</span></div><div class="phase-grid" id="phaseGrid"></div></section>

        <section class="section" id="modules" aria-labelledby="modules-title"><div class="section-head"><div><h2 id="modules-title">모듈별 주요 기능과 차이</h2><p>상태는 코드 존재, 검증 수준은 시험 증거를 의미합니다.</p></div><span class="section-note" id="filteredCount"></span></div><div class="toolbar"><input id="moduleSearch" type="search" placeholder="모듈 또는 기능 검색" aria-label="모듈 또는 기능 검색"><select id="moduleFilter" aria-label="기능 상태 필터"><option value="all">모든 상태</option><option value="implemented">구현</option><option value="partial">부분 구현</option><option value="design">설계·제한 코드</option></select></div><div class="card table-wrap"><table class="table"><thead><tr><th scope="col">모듈</th><th scope="col">현재 구현·근거</th><th scope="col">최종 목표까지</th><th scope="col">기능 상태</th><th scope="col">검증</th></tr></thead><tbody id="moduleRows"></tbody></table></div></section>

        <section class="section" id="benchmark" aria-labelledby="benchmark-title"><div class="section-head"><div><h2 id="benchmark-title">상용 PLM 비교</h2><p>Teamcenter · Aone PLM · FabeHUB 제조사 공개 자료와 현재 AX-PLM의 차이</p></div><span class="section-note">실사용 성능·총소유비용의 동일 조건 비교는 아닙니다.</span></div><div class="card table-wrap"><table class="table compare-table"><thead><tr><th scope="col">비교 축</th><th scope="col">Teamcenter</th><th scope="col">Aone PLM</th><th scope="col">FabeHUB</th><th scope="col">AX-PLM 현재 → 목표</th></tr></thead><tbody><tr><td>부품·BOM</td><td>전자부품 라이브러리, 구성/변형, BOM 변경 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1]</a></td><td>부품·다단계 BOM·ECO <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>Part/BOM·도면·변경 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>기본 Part/EBOM → 중복·공용화와 복합 구성 <span class="priority">P1</span></td></tr><tr><td>설계변경</td><td>규칙 기반 변경, 영향분석·Redline·다중 BOM 편집 <a class="source" href="https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf">[S2]</a></td><td>모델링 가능한 결재선·워크플로 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>설계변경·승인·품질 변경 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>ECO 원자 릴리스·기초 Redline → 예외·E2E·다중 BOM <span class="priority">P0/P1</span></td></tr><tr><td>ECAD·MCAD</td><td>ECAD–MCAD 연결과 전자 라이브러리 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1]</a></td><td>CAD Add-in·도면 배포 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>CAD 등록·EBOM 생성·썸네일 <a class="source" href="https://www.yurasolution.com/file/FabeHUB.pdf">[S5]</a></td><td>CAD 연동 없음 → R1.1 뷰어·변환, 연동 범위 별도 결정</td></tr><tr><td>품질·심사</td><td>제조·품질 정보 연결 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/">[S6]</a></td><td>QMS/FMEA·환경규제 설명 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>PLM+QMS, APQP·부적합·4M·개선 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>문서통제·감사 중심 → APQP/PPAP는 범위 재정의 후 후속 릴리스</td></tr><tr><td>검색·UI</td><td>대시보드·Digital Thread·시각화 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/new-in-teamcenter/">[S6]</a></td><td>제품정보·문서·프로젝트/품질 모듈 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>검색·업무 현황·도면 조회 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>업무 화면 일부 → 브라우저 사용성·대형 BOM·접근성 <span class="priority">P0/P1</span></td></tr><tr><td>AI</td><td>Copilot·BOM Agent 설명 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/">[S6]</a></td><td>확인한 공개 자료에 명시 없음</td><td>확인한 공개 자료에 명시 없음</td><td>온프레미스 AI 미구현 → 권한·근거·유보를 갖춘 보조 기능 <span class="priority">P0</span></td></tr><tr><td>연계·운영</td><td>구성별 확인 필요</td><td>ERP 연동·이관 서비스 설명 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>연동·이관 지원 설명 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>자체 OSS 온프레미스 목표 → 실제 AD·ERP/MES·HA/DR 검증 <span class="priority">P0</span></td></tr></tbody></table></div><p class="footnotes">FabeHUB의 ‘약 70% 절감’은 제조사 홍보 수치로, 검증된 총소유비용 차이로 사용하지 않았습니다. 확인한 공식 자료에서 PPAP·IATF 16949 기본 기능은 명시되지 않았습니다. 비교 대상 선정은 기능 벤치마크이며 도입 순위 판정이 아닙니다.</p></section>

        <section class="section" id="roadmap" aria-labelledby="roadmap-title"><div class="section-head"><div><h2 id="roadmap-title">최종 완료까지 우선 작업</h2><p>1차 릴리스 게이트를 통과하기 위한 다음 작업 묶음</p></div></div><div class="roadmap"><div class="card road"><div class="num">01</div><h3>실제 구성요소 통합</h3><p>브라우저 E2E, PostgreSQL·Keycloak·MinIO·NATS·OpenSearch 연결 및 회귀</p></div><div class="card road"><div class="num">02</div><h3>필수 업무 기능 마감</h3><p>검색 필터, Redline 예외, 파일 통제, 모의 ERP/MES 연계와 대사</p></div><div class="card road"><div class="num">03</div><h3>근거 기반 온프레미스 AI</h3><p>ACL 누출 0, 근거 표시 100%, 골든셋 정답·근거 적합도 각 90% 이상</p></div><div class="card road"><div class="num">04</div><h3>이관·품질 검증</h3><p>모의이관 2회, 체크섬/관계 100%, 150명·10,000라인 기준과 보안·접근성</p></div><div class="card road"><div class="num">05</div><h3>운영 전환</h3><p>RPO 5분·RTO 30분 복구, 2주 파일럿 병행, 사업장 전개와 운영 인수</p></div></div><p class="footnotes">3D CAD 뷰어(R1.1), RoHS/REACH(R1.2), EOL·대체재(R1.3), 실제 ERP/MES(R2)는 후속 범위입니다. APQP/PPAP와 ECAD–MCAD 연동 등 비교에서 확인된 기능은 PO·현업의 범위 승인 전까지 1차 릴리스에 편입하지 않습니다.</p></section>

        <section class="section" id="versions" aria-labelledby="versions-title"><div class="section-head"><div><h2 id="versions-title">진척 버전 관리</h2><p>단계·모듈 상태와 근거를 스냅샷으로 보존하고 이전 버전과 비교합니다.</p></div><span class="section-note">리포트 형식 v1.1.0 · 진척 데이터는 선택한 버전</span></div><div class="version-layout"><div class="card version-panel"><h3>현재 보고 있는 진척 스냅샷</h3><div class="toolbar"><label for="versionSelect" class="sr-only">진척 버전 선택</label><select id="versionSelect" class="version-select"></select><div class="top-actions"><button type="button" class="btn" id="newVersionButton">새 버전 저장</button><button type="button" class="btn" id="exportButton">JSON 내보내기</button><button type="button" class="btn" id="importButton">JSON 가져오기</button><input id="importFile" type="file" accept=".json,application/json" hidden></div></div><div class="inline-note">버전 기록은 현재 브라우저에 저장됩니다. 다른 PC와 공유하거나 장기 보관하려면 JSON을 내보내세요. 가져온 JSON은 같은 문서 형식인지 검증한 뒤 추가됩니다.</div><div class="version-actions"><label for="compareSelect">비교 대상</label><select id="compareSelect" class="version-select"></select></div><div id="diffList" aria-live="polite"></div></div><div class="card version-panel"><h3>버전 이력</h3><ol class="history-list" id="historyList"></ol><p class="notice">기준 버전 v1.0.0은 원본 증거 기록이며 수정할 수 없습니다. 새 버전은 이전 내용을 복사해 생성합니다.</p></div></div></section>

        <section class="section" id="evidence" aria-labelledby="evidence-title"><div class="section-head"><div><h2 id="evidence-title">판정 근거와 한계</h2><p>상태값은 코드 존재와 시험 증거를 분리해 해석해야 합니다.</p></div></div><div class="card version-panel"><ul class="footnotes"><li>API 자동시험 25개는 2026-12-01 기존 가상환경에서 재실행해 통과했습니다. SQLite 기반이며 실제 PostgreSQL 등 구성요소 통합의 증거는 아닙니다.</li><li>Web 빌드와 화면 시험 5개는 기존 <a href="../implementation-status.md">구현 현황</a> 기록을 인용했습니다. HTML 작성 중 다시 실행한 결과는 아닙니다.</li><li>계획 문서는 초안이며 현업·품질·보안·운영 승인, UAT, 부하·보안·복구 성적서가 확인되지 않았습니다. 따라서 전체 진척률과 일정 지연 주수를 계산하지 않았습니다.</li><li>현재 폴더에 Git 저장소가 확인되지 않아 Git 커밋·태그 이력은 없습니다. 이 HTML의 버전 기능은 브라우저 저장 및 JSON 교환 방식입니다.</li></ul><div class="sources"><a href="../00-development-plan.md">50주 개발계획 ↗</a><a href="../implementation-status.md">현재 구현 현황 ↗</a><a href="../07-test-plan.md">시험 계획 ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1] Teamcenter 전자 라이브러리 ↗</a><a href="https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf">[S2] Teamcenter 변경관리 ↗</a><a href="https://www.singleton.co.kr/">[S3] Aone PLM 공식 자료 ↗</a><a href="https://www.yurasolution.com/solution/sub05.jsp">[S4] FabeHUB 공식 소개 ↗</a><a href="https://www.yurasolution.com/file/FabeHUB.pdf">[S5] FabeHUB 브로셔 ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/">[S6] Teamcenter 2606 ↗</a></div></div></section>
        <footer class="footer">AXPLM-RPT-PROGRESS-001 · HTML v1.1.0 · 기준 데이터 v1.0.0 (2026-12-01) · Draft / 승인 대기</footer>
      </div>
    </main>
  </div>

  <dialog id="editor"><form id="versionForm" method="dialog"><div class="dialog-head"><div><h2>새 진척 버전 만들기</h2><p>현재 선택한 버전을 복사해 상태와 근거를 갱신합니다.</p></div><button class="close" type="button" id="closeEditor" aria-label="닫기">×</button></div><div class="dialog-body"><div class="form-grid"><div class="field"><label for="newVersion">버전 번호</label><input id="newVersion" required pattern="v[0-9]+\.[0-9]+\.[0-9]+" placeholder="v1.0.1"></div><div class="field"><label for="newDate">기준일</label><input id="newDate" type="date" required></div><div class="field" style="grid-column:1/-1"><label for="newNote">이번 버전 변경 내용</label><textarea id="newNote" required maxlength="500" placeholder="새로 완료한 기능과 시험 증거를 적어주세요."></textarea></div></div><div class="edit-group"><h3>개발 단계</h3><div id="phaseEditor"></div></div><div class="edit-group"><h3>모듈·주요 기능</h3><div id="moduleEditor"></div></div><p class="notice">상태를 올릴 때는 확인 가능한 시험·승인 근거를 함께 적어주세요. 저장 뒤 JSON으로 내보내면 이력을 다른 환경에서도 가져올 수 있습니다.</p></div><div class="dialog-foot"><button class="btn" type="button" id="cancelEditor">취소</button><button class="btn primary" type="submit">새 버전 저장</button></div></form></dialog>
  <script>
    (()=>{'use strict';
      const STORE='axplm-progress-snapshots-v1', FORMAT='axplm-progress-snapshots', SCHEMA=1;
      const phaseDefinitions=[
        {id:'req',name:'요구사항 정의',period:'1–5주',gate:'SRS와 범위 승인'},
        {id:'func',name:'기능 정의',period:'4–9주',gate:'P0/P1 기능 추적 100%'},
        {id:'ia',name:'IA·아키텍처',period:'7–11주',gate:'IA·C4·ADR 승인'},
        {id:'wire',name:'화면 설계',period:'9–13주',gate:'역할별 사용성 검토'},
        {id:'ui',name:'UI 디자인',period:'11–16주',gate:'Storybook·접근성 승인'},
        {id:'dev',name:'개발',period:'13–38주',gate:'수직 슬라이스→Alpha→Beta'},
        {id:'test',name:'테스트',period:'20–43주',gate:'P0/P1 결함 0·UAT'},
        {id:'deploy',name:'배포·전환',period:'36–48주',gate:'파일럿·전 사업장 전개'},
        {id:'ops',name:'운영·개선',period:'44–50주',gate:'독립 운영자 인수'}];
      const moduleDefinitions=[
        {id:'platform',name:'공통 플랫폼·권한',goal:'AD/LDAP Federation, MFA·비상계정, 이동/퇴직, 브라우저–API–Keycloak 통합',verification:'단위 수준'},
        {id:'part',name:'품목·리비전',goal:'대량 품목 표준화·중복 탐지, 사업장별 정책·현업 데이터 검증',verification:'단위 수준'},
        {id:'bom',name:'EBOM·베이스라인',goal:'10,000라인 p95 5초, 복합 효력·구성 규칙, 대량 변경 작업',verification:'단위 수준'},
        {id:'docs',name:'문서·도면·파일',goal:'Object Lock, 실제 저장·검사 통합, 도면 미리보기·CAD Check-in/Out',verification:'실환경 미검증'},
        {id:'change',name:'ECR/ECO/ECN·승인',goal:'복잡한 결재선·직무분리·다중 BOM 변경, 현업 예외 E2E',verification:'단위 수준'},
        {id:'search',name:'검색·Digital Thread',goal:'OpenSearch/NATS 실제 통합, 파일 본문 색인, 고급 필터·자동완성',verification:'실환경 미검증'},
        {id:'ai',name:'AI 보조',goal:'내부 vLLM/RAG, 권한 근거 인용, 골든셋·유보 검증',verification:'미검증'},
        {id:'integration',name:'ERP/MES 연계',goal:'1차 REST·SFTP/CSV 모의 어댑터·대사; R2 실제 연결',verification:'단위 수준'},
        {id:'migration',name:'데이터 이관',goal:'문서·파일 이관, 2회 모의이관, 관계·SHA-256 100% 대사',verification:'제한 시험'},
        {id:'web',name:'웹 UI/UX',goal:'Chrome/Edge 업무 흐름, WCAG 2.1 AA, 디자인 승인, AI 패널',verification:'제한 시험'},
        {id:'operations',name:'운영·배포',goal:'RKE2 HA·Patroni·DR, 실제 CI, SLO/관측성·오프라인 운영',verification:'미검증'}];
      const baseline={version:'v1.0.0',date:'2026-12-01',note:'50주 개발계획 대비 최초 근거 기반 현황 기록. API 기존 자동시험 25개 통과.',phases:{
        req:{state:'draft',evidence:'개발계획·SRS·추적표 초안. 승인 미확인'},func:{state:'draft',evidence:'PRD/FS·권한·상태 설계 초안'},ia:{state:'draft',evidence:'IA·아키텍처 초안. 승인 미확인'},wire:{state:'draft',evidence:'와이어프레임·웹 작업공간. 사용성 승인 없음'},ui:{state:'draft',evidence:'디자인 시스템·컴포넌트. 접근성 검증 없음'},dev:{state:'progress',evidence:'API·Web·DB 마이그레이션·워커 구현 중'},test:{state:'progress',evidence:'API 25개·Web 5개 자동시험 기록. 통합/UAT 미완료'},deploy:{state:'pending',evidence:'개발 Compose·전환 계획 초안. 파일럿 미완료'},ops:{state:'draft',evidence:'운영 런북 초안. 복구·인수 미완료'}},modules:{
        platform:{state:'partial',evidence:'FastAPI, OIDC PKCE, 역할·사업장·프로젝트 ACL, Keycloak realm'},part:{state:'implemented',evidence:'Part Master/Revision, 불변성, ETag·멱등 명령, 감사'},bom:{state:'partial',evidence:'순환 방지, 정·역전개, 효력일, 대체품, 기준선·Redline, 가상 스크롤'},docs:{state:'partial',evidence:'문서/파일 리비전, SHA-256, 업로드 세션, MinIO·ClamAV 워커 코드'},change:{state:'partial',evidence:'상태·승인 Inbox·영향분석, ECO 릴리스 단일 트랜잭션'},search:{state:'partial',evidence:'품목/문서 검색, Nori 매핑, ACL 재검증, 저장 검색·관계 탐색'},ai:{state:'design',evidence:'AI 안전 경계 및 보류 응답 코드·정책'},integration:{state:'partial',evidence:'Outbox/JetStream dispatcher, 재시도·DLQ 단위 시험, 이벤트 계약'},migration:{state:'partial',evidence:'CSV/XLSX 품목·BOM CLI, 멱등 재실행·대사 JSON'},web:{state:'partial',evidence:'대시보드·품목/BOM/변경/검색 UI, Storybook 코드, 웹 시험 기록'},operations:{state:'design',evidence:'개발 Compose·배치 실행·마이그레이션 실행기·CI 게이트 정의'}}};
      moduleDefinitions.forEach(d=>{baseline.modules[d.id].verification=d.verification});
      const moduleStates={implemented:'구현',partial:'부분 구현',design:'설계·제한 코드'};
      const phaseStates={complete:'게이트 통과',progress:'진행 중',draft:'초안',pending:'미착수/미검증'};
      const el=id=>document.getElementById(id); const copy=x=>JSON.parse(JSON.stringify(x));
      function readStore(){try{const raw=localStorage.getItem(STORE);if(!raw)return [copy(baseline)];const x=JSON.parse(raw);return validate(x)?x.snapshots:[copy(baseline)]}catch{return [copy(baseline)]}}
      function validate(x){return x&&x.format===FORMAT&&x.schema===SCHEMA&&Array.isArray(x.snapshots)&&x.snapshots.length>0&&x.snapshots.length<=300&&x.snapshots.every(s=>/^v\d+\.\d+\.\d+$/.test(s.version)&&/^\d{4}-\d{2}-\d{2}$/.test(s.date)&&typeof s.note==='string'&&s.note.length<=500&&s.phases&&s.modules&&phaseDefinitions.every(d=>s.phases[d.id]&&phaseStates[s.phases[d.id].state]&&typeof s.phases[d.id].evidence==='string'&&s.phases[d.id].evidence.length<=1000)&&moduleDefinitions.every(d=>s.modules[d.id]&&moduleStates[s.modules[d.id].state]&&typeof s.modules[d.id].evidence==='string'&&s.modules[d.id].evidence.length<=1000&&typeof s.modules[d.id].verification==='string'&&s.modules[d.id].verification.length<=200))&&new Set(x.snapshots.map(s=>s.version)).size===x.snapshots.length}
      let snapshots=readStore();let activeVersion=snapshots[snapshots.length-1].version;
      function current(){return snapshots.find(s=>s.version===activeVersion)||snapshots[0]}
      function saveStore(){try{localStorage.setItem(STORE,JSON.stringify({format:FORMAT,schema:SCHEMA,snapshots}));return true}catch{alert('브라우저 저장에 실패했습니다. JSON 내보내기로 현재 기록을 보관하세요.');return false}}
      function node(tag,cls,content){const x=document.createElement(tag);if(cls)x.className=cls;if(content!==undefined)x.textContent=content;return x}
      function badge(state,label){const x=node('span','badge '+state,label);return x}
      function renderSummary(s){el('snapshotChip').textContent='진척 '+s.version;el('snapshotDateChip').textContent=s.date+' 기준';const c={implemented:0,partial:0,design:0};moduleDefinitions.forEach(d=>c[s.modules[d.id].state]++);el('moduleCount').textContent=moduleDefinitions.length+'개';const bar=el('statusBar');bar.replaceChildren();['implemented','partial','design'].forEach(k=>{const part=node('span');part.dataset.type=k;part.style.width=(100*c[k]/moduleDefinitions.length)+'%';bar.append(part)});const legend=el('statusLegend');legend.replaceChildren();[['implemented','impl','구현'],['partial','part','부분'],['design','design','설계']].forEach(([k,d,label])=>{const x=node('span');const dot=node('span','dot '+d);x.append(dot,document.createTextNode(label+' '+c[k]));legend.append(x)})}
      function renderPhases(s){const root=el('phaseGrid');root.replaceChildren();phaseDefinitions.forEach((d,i)=>{const v=s.phases[d.id];const card=node('article','card phase');const top=node('div','phase-top');top.append(node('span','phase-no',String(i+1).padStart(2,'0')+' / 09'),badge(v.state,phaseStates[v.state]));card.append(top,node('h3','',d.name),node('div','period',d.period+' · '+d.gate),node('p','evidence',v.evidence));root.append(card)})}
      function renderModules(s){const root=el('moduleRows');root.replaceChildren();const q=el('moduleSearch').value.trim().toLocaleLowerCase();const filter=el('moduleFilter').value;let count=0;moduleDefinitions.forEach(d=>{const v=s.modules[d.id];if(filter!=='all'&&v.state!==filter)return;if(q&&!(d.name+' '+d.goal+' '+v.evidence+' '+v.verification).toLocaleLowerCase().includes(q))return;count++;const tr=node('tr');const name=node('td','',d.name),evidence=node('td','evidence',v.evidence),goal=node('td','gap',d.goal),state=node('td'),test=node('td','small',v.verification);state.append(badge(v.state,moduleStates[v.state]));tr.append(name,evidence,goal,state,test);root.append(tr)});el('filteredCount').textContent=count+' / '+moduleDefinitions.length+'개 모듈';if(!count){const tr=node('tr'),td=node('td','empty','검색 결과가 없습니다.');td.colSpan=5;tr.append(td);root.append(tr)}}
      function renderVersions(){const selected=current();const sorted=[...snapshots].sort((a,b)=>compareVersion(b.version,a.version));const select=el('versionSelect'),compare=el('compareSelect');select.replaceChildren();compare.replaceChildren();sorted.forEach(s=>{const a=node('option','',s.version+' · '+s.date);a.value=s.version;select.append(a);const b=node('option','',s.version+' · '+s.date);b.value=s.version;compare.append(b)});select.value=selected.version;const older=sorted.filter(s=>compareVersion(s.version,selected.version)<0)[0];compare.value=older?older.version:selected.version;const list=el('historyList');list.replaceChildren();sorted.forEach(s=>{const li=node('li');li.append(node('b','',s.version),node('time','',s.date),node('span','',s.note));list.append(li)});renderDiff()}
      function compareVersion(a,b){const aa=a.slice(1).split('.').map(Number),bb=b.slice(1).split('.').map(Number);for(let i=0;i<3;i++){if(aa[i]!==bb[i])return aa[i]-bb[i]}return 0}
      function renderDiff(){const root=el('diffList');root.replaceChildren();const a=current(),b=snapshots.find(s=>s.version===el('compareSelect').value);if(!b||a.version===b.version){root.append(node('p','notice','비교할 다른 버전을 선택하세요.'));return}let changed=0;const title=node('h3','',b.version+' → '+a.version+' 변경');root.append(title);[...phaseDefinitions.map(d=>({...d,kind:'phases',labels:phaseStates})),...moduleDefinitions.map(d=>({...d,kind:'modules',labels:moduleStates}))].forEach(d=>{const before=b[d.kind][d.id],after=a[d.kind][d.id];if(before.state===after.state&&before.evidence===after.evidence&&before.verification===after.verification)return;changed++;const row=node('div','change-row');row.append(node('strong','',d.name),node('div','',d.labels[before.state]+' → '+d.labels[after.state]+(before.evidence!==after.evidence?' · 근거 변경: '+after.evidence:'')+(before.verification!==after.verification?' · 검증: '+after.verification:'')));root.append(row)});if(!changed)root.append(node('p','notice','단계·모듈 상태와 근거의 차이가 없습니다.'))}
      function render(){const s=current();renderSummary(s);renderPhases(s);renderModules(s);renderVersions()}
      function nextVersion(v){const p=v.slice(1).split('.').map(Number);return 'v'+p[0]+'.'+p[1]+'.'+(p[2]+1)}
      function makeEditorRows(rootId,definitions,kind,labels,s){const root=el(rootId);root.replaceChildren();definitions.forEach(d=>{const row=node('div','edit-row');row.append(node('strong','',d.name));const select=node('select');select.setAttribute('aria-label',d.name+' 상태');select.dataset.kind=kind;select.dataset.id=d.id;select.dataset.field='state';Object.entries(labels).forEach(([key,label])=>{const opt=node('option','',label);opt.value=key;select.append(opt)});select.value=s[kind][d.id].state;const input=node('input');input.type='text';input.maxLength=1000;input.required=true;input.setAttribute('aria-label',d.name+' 근거');input.dataset.kind=kind;input.dataset.id=d.id;input.dataset.field='evidence';input.value=s[kind][d.id].evidence;const fields=node('div');fields.append(input);if(kind==='modules'){const verify=node('input');verify.type='text';verify.maxLength=200;verify.required=true;verify.style.marginTop='5px';verify.setAttribute('aria-label',d.name+' 검증 수준');verify.placeholder='검증 수준';verify.dataset.kind=kind;verify.dataset.id=d.id;verify.dataset.field='verification';verify.value=s[kind][d.id].verification;fields.append(verify)}row.append(select,fields);root.append(row)})}
      function openEditor(){const s=current();el('newVersion').value=nextVersion(s.version);el('newDate').value=new Date().toLocaleDateString('sv-SE');el('newNote').value='';makeEditorRows('phaseEditor',phaseDefinitions,'phases',phaseStates,s);makeEditorRows('moduleEditor',moduleDefinitions,'modules',moduleStates,s);el('editor').showModal();el('newNote').focus()}
      function download(name,data){const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
      el('moduleSearch').addEventListener('input',()=>renderModules(current()));el('moduleFilter').addEventListener('change',()=>renderModules(current()));el('versionSelect').addEventListener('change',e=>{activeVersion=e.target.value;render()});el('compareSelect').addEventListener('change',renderDiff);el('printButton').addEventListener('click',()=>window.print());el('newVersionTop').addEventListener('click',openEditor);el('newVersionButton').addEventListener('click',openEditor);el('closeEditor').addEventListener('click',()=>el('editor').close());el('cancelEditor').addEventListener('click',()=>el('editor').close());
      el('versionForm').addEventListener('submit',e=>{e.preventDefault();const version=el('newVersion').value.trim();if(!/^v\d+\.\d+\.\d+$/.test(version)){alert('버전 번호를 v1.0.1 형식으로 입력하세요.');return}if(snapshots.some(s=>s.version===version)){alert('이미 있는 버전입니다.');return}if(compareVersion(version,current().version)<=0){alert('선택한 버전보다 높은 버전 번호를 입력하세요.');return}const s=copy(current());s.version=version;s.date=el('newDate').value;s.note=el('newNote').value.trim();if(!s.note){alert('변경 내용을 입력하세요.');return}el('editor').querySelectorAll('[data-kind][data-id][data-field]').forEach(input=>{s[input.dataset.kind][input.dataset.id][input.dataset.field]=input.value.trim()});if(!validate({format:FORMAT,schema:SCHEMA,snapshots:[s]})){alert('상태와 근거를 확인하세요.');return}snapshots.push(s);activeVersion=s.version;saveStore();el('editor').close();render();el('versions').scrollIntoView({behavior:'smooth'})});
      el('exportButton').addEventListener('click',()=>download('AX-PLM-progress-history-'+current().version+'.json',{format:FORMAT,schema:SCHEMA,exportedAt:new Date().toISOString(),snapshots}));el('importButton').addEventListener('click',()=>el('importFile').click());el('importFile').addEventListener('change',async e=>{const file=e.target.files[0];e.target.value='';if(!file)return;if(file.size>2_000_000){alert('JSON 파일이 너무 큽니다. 2MB 이하 파일을 사용하세요.');return}try{const x=JSON.parse(await file.text());if(!validate(x)){alert('AX-PLM 진척 버전 파일 형식이 아닙니다.');return}let added=0;for(const s of x.snapshots){const existing=snapshots.find(v=>v.version===s.version);if(existing){if(JSON.stringify(existing)!==JSON.stringify(s)){alert(s.version+'의 내용이 현재 기록과 다릅니다. 기존 버전을 보존하고 충돌 버전은 건너뜁니다.')}continue}snapshots.push(s);added++}snapshots.sort((a,b)=>compareVersion(a.version,b.version));if(added)activeVersion=snapshots[snapshots.length-1].version;saveStore();render();alert(added+'개 버전을 가져왔습니다.')}catch{alert('JSON 파일을 읽을 수 없습니다.')}});
      render();
    })();
  </script>
</body>
</html>
````

### `docs/reports\AX-PLM-development-progress-v1.2.0.html`

````html
<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>AX-PLM 개발진척 리포트</title>
  <style>
    :root{--ink:#162b3a;--muted:#647788;--line:#dce5e9;--paper:#f4f7f6;--white:#fff;--blue:#145c72;--blue-dark:#0d3d50;--teal:#087d74;--mint:#d9f4ec;--amber:#98611b;--amber-bg:#fff2d9;--rose:#a44c48;--rose-bg:#fce9e6;--slate:#e9eef0;--shadow:0 12px 38px rgba(16,49,58,.08)}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font-family:Inter,"Noto Sans KR","Malgun Gothic",Arial,sans-serif;font-size:14px;line-height:1.55}button,input,select,textarea{font:inherit}button{cursor:pointer}a{color:var(--blue)}a:hover{text-decoration:underline}.skip{position:absolute;left:-999px;top:8px;background:#fff;padding:8px;z-index:50}.skip:focus{left:8px}.shell{display:grid;grid-template-columns:222px minmax(0,1fr);min-height:100vh}.side{background:#103947;color:#d3e6e9;padding:26px 17px;position:sticky;top:0;height:100vh;overflow:auto}.brand{display:flex;align-items:center;gap:10px;margin:1px 7px 34px;font-size:19px;font-weight:800;letter-spacing:.04em;color:#fff}.brand-mark{display:grid;place-items:center;width:31px;height:31px;border:1px solid #5bb5aa;border-radius:8px;color:#9ce4d5;font-size:16px}.side-label{font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:#8eb2b9;margin:0 9px 8px}.side nav a{display:block;padding:9px 11px;margin:2px 0;color:#c6dade;text-decoration:none;border-radius:8px}.side nav a:hover,.side nav a:focus{background:#1a5060;color:#fff}.side-foot{margin:38px 8px 0;padding-top:19px;border-top:1px solid #38616c;font-size:12px;color:#9fc0c6}.side-foot strong{color:#d8eeec;display:block}.main{min-width:0}.topbar{display:flex;justify-content:space-between;gap:16px;align-items:center;padding:22px clamp(20px,4vw,56px);border-bottom:1px solid var(--line);background:rgba(255,255,255,.88)}.crumb{color:var(--muted);font-size:12px}.top-actions{display:flex;gap:8px;flex-wrap:wrap}.btn{border:1px solid #bfd0d6;background:#fff;color:var(--blue-dark);padding:8px 13px;border-radius:8px;font-weight:700;white-space:nowrap}.btn:hover{background:#edf5f4}.btn.primary{background:var(--blue-dark);border-color:var(--blue-dark);color:#fff}.btn.primary:hover{background:#15586d}.btn:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible{outline:3px solid #70c7bb;outline-offset:2px}.content{max-width:1530px;margin:auto;padding:31px clamp(20px,4vw,56px) 75px}.eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--teal);font-weight:800}.hero{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(260px,.85fr);gap:24px;align-items:stretch}.hero-copy{background:linear-gradient(135deg,#123f51,#176979);border-radius:16px;color:#fff;padding:30px 33px;box-shadow:var(--shadow)}.hero-copy .eyebrow{color:#9de6d9}.hero h1{font-size:clamp(25px,3vw,38px);line-height:1.28;margin:8px 0 16px;letter-spacing:-.035em}.hero p{color:#d2e6e9;max-width:740px;margin:0}.hero-meta{display:flex;gap:9px;flex-wrap:wrap;margin-top:25px}.chip{border:1px solid #80aeb5;color:#e3f3f1;padding:4px 9px;border-radius:999px;font-size:11px}.hero-status{background:#fff;border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:var(--shadow)}.hero-status .kicker{color:var(--muted);font-weight:700;font-size:12px}.big-status{font-size:25px;font-weight:850;letter-spacing:-.035em;margin:7px 0 3px}.hero-status p{margin:0;color:var(--muted);font-size:12px}.status-bar{display:flex;height:11px;border-radius:20px;overflow:hidden;margin:22px 0 10px;background:var(--slate)}.status-bar span[data-type="implemented"]{background:#168a78}.status-bar span[data-type="partial"]{background:#e5a846}.status-bar span[data-type="design"]{background:#9aaeb4}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:11px;color:var(--muted)}.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}.dot.impl{background:#168a78}.dot.part{background:#e5a846}.dot.design{background:#9aaeb4}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0 30px}.metric{background:#fff;border:1px solid var(--line);border-radius:12px;padding:19px 20px}.metric .label{font-size:12px;color:var(--muted);font-weight:700}.metric .value{font-size:23px;font-weight:800;margin:6px 0 3px;letter-spacing:-.03em}.metric .sub{font-size:11px;color:var(--muted)}.section{margin-top:36px;scroll-margin-top:20px}.section-head{display:flex;justify-content:space-between;align-items:end;gap:15px;margin-bottom:16px}.section-head h2{font-size:21px;margin:0;letter-spacing:-.025em}.section-head p{color:var(--muted);font-size:12px;margin:3px 0 0}.section-note{font-size:11px;color:var(--muted)}.card{background:#fff;border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}.phase-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.phase{padding:18px;min-height:172px}.phase-top{display:flex;align-items:center;justify-content:space-between;gap:8px}.phase-no{color:var(--teal);font-weight:800;font-size:11px;letter-spacing:.1em}.phase h3{font-size:15px;margin:9px 0 5px}.phase .period{font-size:11px;color:var(--muted)}.phase .evidence{font-size:12px;color:#405a66;margin:12px 0 0}.badge{display:inline-flex;align-items:center;white-space:nowrap;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:800}.badge.impl,.badge.complete{background:var(--mint);color:#087062}.badge.part,.badge.progress{background:var(--amber-bg);color:var(--amber)}.badge.design,.badge.draft{background:var(--slate);color:#526c75}.badge.unverified,.badge.pending{background:var(--rose-bg);color:var(--rose)}.toolbar{display:flex;justify-content:space-between;gap:12px;margin:0 0 12px;flex-wrap:wrap}.toolbar input{padding:9px 12px;border:1px solid #bfd0d6;border-radius:8px;min-width:250px;background:#fff}.toolbar select,.version-select{padding:8px 10px;border:1px solid #bfd0d6;border-radius:8px;background:#fff;color:var(--ink)}.table-wrap{overflow-x:auto}.table{width:100%;border-collapse:collapse;min-width:800px}.table th{font-size:11px;text-align:left;color:var(--muted);font-weight:800;background:#f6f9f9;white-space:nowrap}.table td,.table th{padding:14px 16px;border-bottom:1px solid var(--line);vertical-align:top}.table tr:last-child td{border-bottom:0}.table td:first-child{font-weight:800;color:#153b4c}.table .small{font-size:12px;color:#5a7280}.table td .badge{margin-top:1px}.table .gap{color:#8e4d36}.table .evidence{font-size:12px;color:#4c6571}.empty{padding:27px;text-align:center;color:var(--muted)}.compare-table{min-width:1040px}.compare-table td:first-child{width:155px}.compare-table td{font-size:12px}.source{color:#69909b;font-size:10px;white-space:nowrap}.priority{font-weight:800;color:var(--blue)}.roadmap{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:11px}.road{padding:17px}.road .num{color:var(--teal);font-size:22px;font-weight:850}.road h3{margin:9px 0;font-size:14px;line-height:1.4}.road p{font-size:11px;color:var(--muted);margin:0}.version-layout{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(280px,.8fr);gap:15px}.version-panel{padding:21px}.version-panel h3{font-size:15px;margin:0 0 12px}.version-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:15px}.inline-note{background:#eaf3f2;color:#315763;border-left:3px solid #75b3a8;padding:11px 13px;font-size:12px;margin-top:15px}.history-list{list-style:none;padding:0;margin:0}.history-list li{display:grid;grid-template-columns:90px 110px 1fr;gap:8px;padding:10px 0;border-bottom:1px solid var(--line);font-size:12px}.history-list li:last-child{border-bottom:0}.history-list b{color:var(--blue-dark)}.history-list time{color:var(--muted)}.change-row{display:grid;grid-template-columns:120px 1fr;gap:10px;border-bottom:1px solid var(--line);padding:9px 0;font-size:12px}.change-row:last-child{border-bottom:0}.change-row .fromto{font-weight:800}.sources{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.sources a{display:block;background:#fff;border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:11px;text-decoration:none;line-height:1.4}.sources a:hover{border-color:#7db7b1}.footnotes{font-size:12px;color:var(--muted);margin-top:13px}.footnotes li{margin-bottom:6px}.footer{margin-top:34px;border-top:1px solid var(--line);padding-top:18px;color:var(--muted);font-size:11px}dialog{border:0;border-radius:16px;padding:0;box-shadow:0 25px 80px rgba(0,25,35,.28);width:min(900px,calc(100% - 24px));max-height:90vh}dialog::backdrop{background:rgba(4,28,38,.62)}.dialog-head{display:flex;justify-content:space-between;gap:12px;align-items:start;padding:21px 24px;border-bottom:1px solid var(--line)}.dialog-head h2{margin:0;font-size:20px}.dialog-head p{margin:3px 0 0;font-size:12px;color:var(--muted)}.close{border:0;background:transparent;font-size:25px;color:var(--muted);line-height:1}.dialog-body{padding:20px 24px;overflow:auto;max-height:calc(90vh - 165px)}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}.field label{display:block;font-size:11px;font-weight:800;color:#4a6671;margin-bottom:5px}.field input,.field textarea,.field select{width:100%;border:1px solid #bfd0d6;border-radius:8px;padding:8px 10px;background:#fff}.field textarea{min-height:62px;resize:vertical}.edit-group{margin-top:22px}.edit-group h3{font-size:14px;margin:0 0 10px}.edit-row{display:grid;grid-template-columns:160px 115px 1fr;gap:9px;align-items:start;padding:9px 0;border-top:1px solid var(--line)}.edit-row strong{font-size:12px;margin-top:7px}.edit-row select,.edit-row input{width:100%;padding:7px;border:1px solid #bfd0d6;border-radius:7px;background:#fff;font-size:12px}.dialog-foot{display:flex;justify-content:flex-end;gap:8px;padding:14px 24px;border-top:1px solid var(--line);background:#f9fbfb}.notice{font-size:12px;color:var(--muted);margin-top:10px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
    @media(max-width:1180px){.roadmap{grid-template-columns:repeat(3,1fr)}.metrics{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:850px){.shell{display:block}.side{position:relative;height:auto;padding:14px 18px}.brand{margin:0 0 10px}.side-label,.side-foot{display:none}.side nav{display:flex;overflow:auto;gap:3px}.side nav a{white-space:nowrap;font-size:12px}.hero,.version-layout{grid-template-columns:1fr}.phase-grid{grid-template-columns:repeat(2,1fr)}.sources{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:600px){.topbar{display:block}.top-actions{margin-top:10px}.metrics,.phase-grid,.roadmap,.sources{grid-template-columns:1fr}.hero-copy{padding:24px}.content{padding-top:19px}.form-grid,.edit-row{grid-template-columns:1fr}.history-list li{grid-template-columns:80px 85px 1fr}}
    @media print{body{background:#fff}.shell{display:block}.side,.top-actions,.toolbar,.version-actions,dialog,.btn{display:none!important}.content{padding:0 10mm;max-width:none}.topbar{padding:0 0 12px}.hero-copy,.hero-status,.card,.metric{box-shadow:none;break-inside:avoid}.hero-copy{background:#eaf4f3;color:#123f51}.hero-copy p,.hero-copy .eyebrow{color:#305965}.chip{border-color:#5c8d92;color:#305965}.section{break-before:auto}.table{min-width:0}.table-wrap{overflow:visible}.table td,.table th{padding:7px;font-size:10px}.compare-table{min-width:0}.roadmap{grid-template-columns:repeat(5,1fr)}a{color:inherit;text-decoration:none}}
.score-guide{display:flex;gap:9px;align-items:center;flex-wrap:wrap;background:#e7f1ef;border:1px solid #c7e1db;border-radius:10px;padding:11px 13px;margin:0 0 8px;font-size:11px;color:#375b61}.score-guide strong{color:#174a58;margin-right:6px}.score-guide span{white-space:nowrap}.score-guide b{color:#087d74;letter-spacing:.12em}.score-explain{margin:0 0 13px}.relative-score{display:block;width:max-content;margin:0 0 7px;padding:3px 8px;border-radius:7px;background:#e2f3ed;color:#087d74;letter-spacing:.11em;font-size:12px;font-weight:850;white-space:nowrap}.relative-score[data-score="2"]{background:#fff1d8;color:#98611b}.relative-score[data-score="1"]{background:#e9eef0;color:#526c75}.relative-score[data-score="0"],.relative-score[data-score="unknown"]{background:#f0f2f3;color:#74848b}.relative-score[data-score="unknown"]{letter-spacing:0;font-size:10px}
+.score-edit-row{padding:10px 0;border-top:1px solid #dce5e9}.score-edit-row strong{font-size:12px}.score-edit-fields{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:7px}.score-edit-fields label{font-size:11px;color:#526c75}.score-edit-fields select{display:block;width:100%;padding:7px;border:1px solid #bfd0d6;border-radius:7px;background:#fff}@media(max-width:600px){.score-edit-fields{grid-template-columns:repeat(2,minmax(0,1fr))}}
.mini-progress{height:5px;min-width:58px;max-width:105px;background:#e7ecee;border-radius:9px;overflow:hidden;margin-top:6px}.mini-progress span{display:block;height:100%;background:#168a78}.progress-cell strong{color:#0a706a}.feature-progress{display:block;width:max-content;margin:0 0 7px;padding:3px 7px;border-radius:6px;background:#e7f1ef;color:#145c72;font-size:10px;font-weight:800}.overall-note{background:#e8f2f0;border-left:3px solid #74b2a8;padding:9px 12px;margin:0 0 2px}.edit-percent{display:block;margin-top:6px;color:#526c75;font-size:11px}.edit-percent input{display:block;width:120px!important;margin-top:3px}
  </style>
</head>
<body>
  <a class="skip" href="#main">본문으로 건너뛰기</a>
  <div class="shell">
    <aside class="side" aria-label="보고서 메뉴">
      <div class="brand"><span class="brand-mark">A</span>AX-PLM</div>
      <div class="side-label">Progress Report</div>
      <nav>
        <a href="#overview">현황 요약</a><a href="#phases">개발 단계</a><a href="#modules">모듈별 진척</a><a href="#benchmark">제품 비교</a><a href="#roadmap">완료까지의 작업</a><a href="#versions">버전 관리</a><a href="#evidence">근거와 한계</a>
      </nav>
      <div class="side-foot"><strong>문서 v1.2.0</strong>기준일 2026-12-01<br>초안 · 승인 대기</div>
    </aside>
    <main class="main" id="main">
      <header class="topbar"><div class="crumb">AX-PLM / 프로젝트 현황 / 개발진척 리포트</div><div class="top-actions"><button class="btn" id="printButton" type="button">인쇄 · PDF</button><button class="btn primary" id="newVersionTop" type="button">새 진척 버전</button></div></header>
      <div class="content">
        <section id="overview" aria-labelledby="overview-title">
          <div class="hero">
            <div class="hero-copy"><div class="eyebrow">Development Progress · 50 Week Plan</div><h1 id="overview-title">AX-PLM 개발진척 리포트</h1><p>설계된 1차 운영 범위와 실제 코드·시험 증거를 비교합니다. 제품 구현은 수직 슬라이스 확장 단계이며, 운영 승인과 현장 검증은 아직 남아 있습니다.</p><div class="hero-meta"><span class="chip" id="snapshotChip">진척 v1.0.0</span><span class="chip" id="snapshotDateChip">2026-12-01 기준</span><span class="chip">Draft · 승인 전</span></div></div>
            <div class="hero-status"><div class="kicker">현재 판정</div><div class="big-status">개발 진행 중</div><p>Alpha·Beta 또는 운영 가능 상태로 판정할 증거는 아직 없습니다.</p><div class="status-bar" id="statusBar" aria-hidden="true"></div><div class="legend" id="statusLegend"></div></div>
          </div>
          <div class="metrics"><div class="metric"><div class="label">종합 진척률 · 추정</div><div class="value" id="overallProgress">33%</div><div class="sub">9단계·11모듈 기준</div></div><div class="metric"><div class="label">모듈 점검</div><div class="value" id="moduleCount">11개</div><div class="sub">기능 상태와 검증을 별도 판정</div></div><div class="metric"><div class="label">API 자동시험</div><div class="value">25개</div><div class="sub">2026-12-01 통과 · SQLite 기반</div></div><div class="metric"><div class="label">웹 화면 시험</div><div class="value">5개</div><div class="sub">기존 기록 인용 · 이번 재실행 아님</div></div></div>
          <p class="footnotes overall-note" id="progressFormula"></p>
        </section>

        <section class="section" id="phases" aria-labelledby="phases-title"><div class="section-head"><div><h2 id="phases-title">1–9단계 개발 게이트</h2><p>계획 주차와 승인 조건을 기준으로 한 현재 상태</p></div><span class="section-note">주차는 계획값이며 실제 경과 주차가 아닙니다.</span></div><div class="phase-grid" id="phaseGrid"></div></section>

        <section class="section" id="modules" aria-labelledby="modules-title"><div class="section-head"><div><h2 id="modules-title">모듈별 주요 기능과 차이</h2><p>상태는 코드 존재, 검증 수준은 시험 증거를 의미합니다.</p></div><span class="section-note" id="filteredCount"></span></div><div class="toolbar"><input id="moduleSearch" type="search" placeholder="모듈 또는 기능 검색" aria-label="모듈 또는 기능 검색"><select id="moduleFilter" aria-label="기능 상태 필터"><option value="all">모든 상태</option><option value="implemented">구현</option><option value="partial">부분 구현</option><option value="design">설계·제한 코드</option></select></div><div class="card table-wrap"><table class="table"><thead><tr><th scope="col">모듈</th><th scope="col">현재 구현·근거</th><th scope="col">최종 목표까지</th><th scope="col">진척률 · 추정</th><th scope="col">기능 상태</th><th scope="col">검증</th></tr></thead><tbody id="moduleRows"></tbody></table></div></section>

        <section class="section" id="benchmark" aria-labelledby="benchmark-title"><div class="section-head"><div><h2 id="benchmark-title">상용 PLM 비교</h2><p>Teamcenter · Aone PLM · FabeHUB 제조사 공개 자료와 현재 AX-PLM의 차이</p></div><span class="section-note">실사용 성능·총소유비용의 동일 조건 비교는 아닙니다.</span></div><div class="score-guide" aria-label="상대 수준 판정 기준"><strong>기능별 상대 수준</strong><span><b>●●●</b> 해당 기능의 최고 확인 범위 · 동률 가능</span><span><b>●●○</b> 주요 기능 제공, 범위가 더 좁음</span><span><b>●○○</b> 기본 기능·부분 구현</span><span><b>○○○</b> 미구현</span><span><b>—</b> 공개 근거 미확인</span></div><p class="footnotes score-explain">선택한 진척 버전의 점수입니다. 각 행의 기능 범위만 비교한 정성 평가입니다. 상용 제품은 제조사 공개 설명, AX-PLM은 현재 저장소의 구현·시험 증거를 사용했습니다. ●는 타 솔루션 대비 상대 범위이고, AX-PLM의 %는 계획 목표 대비 추정 완료율입니다. 점수를 합산하거나 운영 성능·사용성·가격 우위로 해석하지 않습니다.</p><div class="card table-wrap"><table class="table compare-table"><thead><tr><th scope="col">기능 단위</th><th scope="col">Teamcenter</th><th scope="col">Aone PLM</th><th scope="col">FabeHUB</th><th scope="col">AX-PLM 현재 → 목표</th></tr></thead><tbody><tr><td>부품·BOM</td><td>전자부품 라이브러리, 구성/변형, BOM 변경 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1]</a></td><td>부품·다단계 BOM·ECO <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>Part/BOM·도면·변경 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>기본 Part/EBOM → 중복·공용화와 복합 구성 <span class="priority">P1</span></td></tr><tr><td>설계변경</td><td>규칙 기반 변경, 영향분석·Redline·다중 BOM 편집 <a class="source" href="https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf">[S2]</a></td><td>모델링 가능한 결재선·워크플로 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>설계변경·승인·품질 변경 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>ECO 원자 릴리스·기초 Redline → 예외·E2E·다중 BOM <span class="priority">P0/P1</span></td></tr><tr><td>업무 모델링·결재 설정</td><td>규칙 기반 변경·결재 설정 <a class="source" href="https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf">[S2]</a></td><td>타입·생명주기·번호체계·화면과 결재선을 모델러에서 정의 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>승인·변경 관리, 필요에 따른 확장 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>코드 기반 상태·역할 승인 → 업무 모델러·결재선 설정은 미구현 <span class="priority">P1</span></td></tr><tr><td>ECAD·MCAD</td><td>ECAD–MCAD 연결과 전자 라이브러리 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1]</a></td><td>CAD Add-in·도면 배포 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>CAD 등록·EBOM 생성·썸네일 <a class="source" href="https://www.yurasolution.com/file/FabeHUB.pdf">[S5]</a></td><td>CAD 연동 없음 → R1.1 뷰어·변환, 연동 범위 별도 결정</td></tr><tr><td>품질·심사</td><td>Teamcenter Quality: APQP·PPAP·감사·FMEA <a class="source" href="https://blogs.sw.siemens.com/teamcenter/whats-new-teamcenter-quality-2606/">[S7]</a></td><td>QMS/FMEA·환경규제 설명 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>PLM+QMS, APQP·부적합·4M·개선 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>문서통제·감사 중심 → APQP/PPAP는 범위 재정의 후 후속 릴리스</td></tr><tr><td>정보 탐색·문서 조회</td><td>대시보드·Digital Thread·시각화 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/new-in-teamcenter/">[S6]</a></td><td>제품정보·문서·프로젝트/품질 모듈 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>검색·업무 현황·도면 조회 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>업무 화면 일부 → 브라우저 사용성·대형 BOM·접근성 <span class="priority">P0/P1</span></td></tr><tr><td>AI</td><td>Copilot·BOM Agent 설명 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/">[S6]</a></td><td>확인한 공개 자료에 명시 없음</td><td>확인한 공개 자료에 명시 없음</td><td>온프레미스 AI 미구현 → 권한·근거·유보를 갖춘 보조 기능 <span class="priority">P0</span></td></tr><tr><td>ERP 연계</td><td>SAP S/4HANA 연계 게이트웨이 <a class="source" href="https://blogs.sw.siemens.com/teamcenter/integration-of-teamcenter-with-sap-s-4hana/">[S8]</a></td><td>ERP 연동·이관 서비스 설명 <a class="source" href="https://www.singleton.co.kr/">[S3]</a></td><td>연동·이관 지원 설명 <a class="source" href="https://www.yurasolution.com/solution/sub05.jsp">[S4]</a></td><td>Outbox·이벤트 계약 → 모의 어댑터와 R2 실제 ERP/MES 연결 <span class="priority">P0</span></td></tr></tbody></table></div><p class="footnotes">FabeHUB의 ‘약 70% 절감’은 제조사 홍보 수치로, 검증된 총소유비용 차이로 사용하지 않았습니다. FabeHUB 공식 소개·브로셔에는 PPAP·IATF 16949 기본 기능이 명시되지 않았습니다. 비교 대상 선정은 기능 벤치마크이며 도입 순위 판정이 아닙니다.</p></section>

        <section class="section" id="roadmap" aria-labelledby="roadmap-title"><div class="section-head"><div><h2 id="roadmap-title">최종 완료까지 우선 작업</h2><p>1차 릴리스 게이트를 통과하기 위한 다음 작업 묶음</p></div></div><div class="roadmap"><div class="card road"><div class="num">01</div><h3>실제 구성요소 통합</h3><p>브라우저 E2E, PostgreSQL·Keycloak·MinIO·NATS·OpenSearch 연결 및 회귀</p></div><div class="card road"><div class="num">02</div><h3>필수 업무 기능 마감</h3><p>검색 필터, Redline 예외, 파일 통제, 모의 ERP/MES 연계와 대사</p></div><div class="card road"><div class="num">03</div><h3>근거 기반 온프레미스 AI</h3><p>ACL 누출 0, 근거 표시 100%, 골든셋 정답·근거 적합도 각 90% 이상</p></div><div class="card road"><div class="num">04</div><h3>이관·품질 검증</h3><p>모의이관 2회, 체크섬/관계 100%, 150명·10,000라인 기준과 보안·접근성</p></div><div class="card road"><div class="num">05</div><h3>운영 전환</h3><p>RPO 5분·RTO 30분 복구, 2주 파일럿 병행, 사업장 전개와 운영 인수</p></div></div><p class="footnotes">3D CAD 뷰어(R1.1), RoHS/REACH(R1.2), EOL·대체재(R1.3), 실제 ERP/MES(R2)는 후속 범위입니다. APQP/PPAP와 ECAD–MCAD 연동 등 비교에서 확인된 기능은 PO·현업의 범위 승인 전까지 1차 릴리스에 편입하지 않습니다.</p></section>

        <section class="section" id="versions" aria-labelledby="versions-title"><div class="section-head"><div><h2 id="versions-title">진척 버전 관리</h2><p>단계·모듈 상태, 진척률과 기능별 상대 수준을 스냅샷으로 보존하고 이전 버전과 비교합니다.</p></div><span class="section-note">리포트 형식 v1.2.0 · 진척 데이터는 선택한 버전</span></div><div class="version-layout"><div class="card version-panel"><h3>현재 보고 있는 진척 스냅샷</h3><div class="toolbar"><label for="versionSelect" class="sr-only">진척 버전 선택</label><select id="versionSelect" class="version-select"></select><div class="top-actions"><button type="button" class="btn" id="newVersionButton">새 버전 저장</button><button type="button" class="btn" id="exportButton">JSON 내보내기</button><button type="button" class="btn" id="importButton">JSON 가져오기</button><input id="importFile" type="file" accept=".json,application/json" hidden></div></div><div class="inline-note">버전 기록은 현재 브라우저에 저장됩니다. 다른 PC와 공유하거나 장기 보관하려면 JSON을 내보내세요. 가져온 JSON은 같은 문서 형식인지 검증한 뒤 추가됩니다.</div><div class="version-actions"><label for="compareSelect">비교 대상</label><select id="compareSelect" class="version-select"></select></div><div id="diffList" aria-live="polite"></div></div><div class="card version-panel"><h3>버전 이력</h3><ol class="history-list" id="historyList"></ol><p class="notice">기준 버전 v1.0.0은 원본 증거 기록이며 수정할 수 없습니다. 새 버전은 이전 내용을 복사해 생성합니다.</p></div></div></section>

        <section class="section" id="evidence" aria-labelledby="evidence-title"><div class="section-head"><div><h2 id="evidence-title">판정 근거와 한계</h2><p>상태값은 코드 존재와 시험 증거를 분리해 해석해야 합니다.</p></div></div><div class="card version-panel"><ul class="footnotes"><li>표시한 %는 공식 PM 승인 진도값이 아닌 초기 추정치입니다. 모듈별 수치는 현재 구현·시험 증거와 최종 목표의 차이를 토대로 입력했고, 종합값은 11개 모듈 평균 70%와 9단계 게이트 평균 30%를 합산했습니다. 게이트 환산은 초안 10%, 진행 중 40%, 미착수 0%, 통과 100%입니다. 기능 비교표의 AX-PLM %는 별도 기능 추정치이며 종합값에 중복 합산하지 않습니다.</li><li>API 자동시험 25개는 2026-12-01 기존 가상환경에서 재실행해 통과했습니다. SQLite 기반이며 실제 PostgreSQL 등 구성요소 통합의 증거는 아닙니다.</li><li>Web 빌드와 화면 시험 5개는 기존 <a href="../implementation-status.md">구현 현황</a> 기록을 인용했습니다. HTML 작성 중 다시 실행한 결과는 아닙니다.</li><li>계획 문서는 초안이며 현업·품질·보안·운영 승인, UAT, 부하·보안·복구 성적서가 확인되지 않았습니다. 따라서 전체 진척률과 일정 지연 주수를 계산하지 않았습니다.</li><li>현재 폴더에 Git 저장소가 확인되지 않아 Git 커밋·태그 이력은 없습니다. 이 HTML의 버전 기능은 브라우저 저장 및 JSON 교환 방식입니다.</li></ul><div class="sources"><a href="../00-development-plan.md">50주 개발계획 ↗</a><a href="../implementation-status.md">현재 구현 현황 ↗</a><a href="../07-test-plan.md">시험 계획 ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/electronics-library-collaboration/">[S1] Teamcenter 전자 라이브러리 ↗</a><a href="https://blogs.sw.siemens.com/wp-content/uploads/sites/14/2023/11/Siemens-SW-Teamcenter-Change-Management-Fact-Sheet.pdf">[S2] Teamcenter 변경관리 ↗</a><a href="https://www.singleton.co.kr/">[S3] Aone PLM 공식 자료 ↗</a><a href="https://www.yurasolution.com/solution/sub05.jsp">[S4] FabeHUB 공식 소개 ↗</a><a href="https://www.yurasolution.com/file/FabeHUB.pdf">[S5] FabeHUB 브로셔 ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/teamcenter-2606/">[S6] Teamcenter 2606 ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/whats-new-teamcenter-quality-2606/">[S7] Teamcenter Quality ↗</a><a href="https://blogs.sw.siemens.com/teamcenter/integration-of-teamcenter-with-sap-s-4hana/">[S8] Teamcenter ERP 연계 ↗</a></div></div></section>
        <footer class="footer">AXPLM-RPT-PROGRESS-001 · HTML v1.2.0 · 기준 데이터 v1.0.0 (2026-12-01) · Draft / 승인 대기</footer>
      </div>
    </main>
  </div>

  <dialog id="editor"><form id="versionForm" method="dialog"><div class="dialog-head"><div><h2>새 진척 버전 만들기</h2><p>현재 선택한 버전을 복사해 상태와 근거를 갱신합니다.</p></div><button class="close" type="button" id="closeEditor" aria-label="닫기">×</button></div><div class="dialog-body"><div class="form-grid"><div class="field"><label for="newVersion">버전 번호</label><input id="newVersion" required pattern="v[0-9]+\.[0-9]+\.[0-9]+" placeholder="v1.0.1"></div><div class="field"><label for="newDate">기준일</label><input id="newDate" type="date" required></div><div class="field" style="grid-column:1/-1"><label for="newNote">이번 버전 변경 내용</label><textarea id="newNote" required maxlength="500" placeholder="새로 완료한 기능과 시험 증거를 적어주세요."></textarea></div></div><div class="edit-group"><h3>개발 단계</h3><div id="phaseEditor"></div></div><div class="edit-group"><h3>모듈·주요 기능</h3><div id="moduleEditor"></div></div><div class="edit-group"><h3>기능별 상대 수준</h3><p class="notice">각 기능 행에는 최고 수준 ●●●을 하나 이상 지정하세요. 근거가 없으면 ‘자료 미확인’을 선택합니다.</p><div id="scoreEditor"></div></div><p class="notice">상태를 올릴 때는 확인 가능한 시험·승인 근거를 함께 적어주세요. 저장 뒤 JSON으로 내보내면 이력을 다른 환경에서도 가져올 수 있습니다.</p></div><div class="dialog-foot"><button class="btn" type="button" id="cancelEditor">취소</button><button class="btn primary" type="submit">새 버전 저장</button></div></form></dialog>
  <script>
    (()=>{'use strict';
      const STORE='axplm-progress-snapshots-v1', FORMAT='axplm-progress-snapshots', SCHEMA=1;
      const phaseDefinitions=[
        {id:'req',name:'요구사항 정의',period:'1–5주',gate:'SRS와 범위 승인'},
        {id:'func',name:'기능 정의',period:'4–9주',gate:'P0/P1 기능 추적 100%'},
        {id:'ia',name:'IA·아키텍처',period:'7–11주',gate:'IA·C4·ADR 승인'},
        {id:'wire',name:'화면 설계',period:'9–13주',gate:'역할별 사용성 검토'},
        {id:'ui',name:'UI 디자인',period:'11–16주',gate:'Storybook·접근성 승인'},
        {id:'dev',name:'개발',period:'13–38주',gate:'수직 슬라이스→Alpha→Beta'},
        {id:'test',name:'테스트',period:'20–43주',gate:'P0/P1 결함 0·UAT'},
        {id:'deploy',name:'배포·전환',period:'36–48주',gate:'파일럿·전 사업장 전개'},
        {id:'ops',name:'운영·개선',period:'44–50주',gate:'독립 운영자 인수'}];
      const moduleDefinitions=[
        {id:'platform',name:'공통 플랫폼·권한',goal:'AD/LDAP Federation, MFA·비상계정, 이동/퇴직, 브라우저–API–Keycloak 통합',verification:'단위 수준'},
        {id:'part',name:'품목·리비전',goal:'대량 품목 표준화·중복 탐지, 사업장별 정책·현업 데이터 검증',verification:'단위 수준'},
        {id:'bom',name:'EBOM·베이스라인',goal:'10,000라인 p95 5초, 복합 효력·구성 규칙, 대량 변경 작업',verification:'단위 수준'},
        {id:'docs',name:'문서·도면·파일',goal:'Object Lock, 실제 저장·검사 통합, 도면 미리보기·CAD Check-in/Out',verification:'실환경 미검증'},
        {id:'change',name:'ECR/ECO/ECN·승인',goal:'복잡한 결재선·직무분리·다중 BOM 변경, 현업 예외 E2E',verification:'단위 수준'},
        {id:'search',name:'검색·Digital Thread',goal:'OpenSearch/NATS 실제 통합, 파일 본문 색인, 고급 필터·자동완성',verification:'실환경 미검증'},
        {id:'ai',name:'AI 보조',goal:'내부 vLLM/RAG, 권한 근거 인용, 골든셋·유보 검증',verification:'미검증'},
        {id:'integration',name:'ERP/MES 연계',goal:'1차 REST·SFTP/CSV 모의 어댑터·대사; R2 실제 연결',verification:'단위 수준'},
        {id:'migration',name:'데이터 이관',goal:'문서·파일 이관, 2회 모의이관, 관계·SHA-256 100% 대사',verification:'제한 시험'},
        {id:'web',name:'웹 UI/UX',goal:'Chrome/Edge 업무 흐름, WCAG 2.1 AA, 디자인 승인, AI 패널',verification:'제한 시험'},
        {id:'operations',name:'운영·배포',goal:'RKE2 HA·Patroni·DR, 실제 CI, SLO/관측성·오프라인 운영',verification:'미검증'}];
      const scoreDefinitions=[
        {id:'bom',name:'부품·BOM',values:[3,2,2,1]},
        {id:'change',name:'설계변경',values:[3,2,2,1]},
        {id:'workflow',name:'업무 모델링·결재 설정',values:[2,3,2,1]},
        {id:'cad',name:'ECAD·MCAD',values:[3,2,2,0]},
        {id:'quality',name:'품질·심사',values:[3,2,3,1]},
        {id:'navigation',name:'정보 탐색·문서 조회',values:[3,2,2,1]},
        {id:'ai',name:'AI',values:[3,null,null,0]},
        {id:'erp',name:'ERP 연계',values:[3,2,2,1]}];
      const moduleProgress={platform:40,part:65,bom:55,docs:45,change:55,search:40,ai:10,integration:25,migration:35,web:55,operations:20};
      const featureProgress={bom:55,change:55,workflow:20,cad:0,quality:15,navigation:40,ai:10,erp:25};
      const gateProgress={complete:100,progress:40,draft:10,pending:0};
      const baseline={version:'v1.0.0',date:'2026-12-01',note:'50주 개발계획 대비 최초 근거 기반 현황 기록. API 기존 자동시험 25개 통과.',phases:{
        req:{state:'draft',evidence:'개발계획·SRS·추적표 초안. 승인 미확인'},func:{state:'draft',evidence:'PRD/FS·권한·상태 설계 초안'},ia:{state:'draft',evidence:'IA·아키텍처 초안. 승인 미확인'},wire:{state:'draft',evidence:'와이어프레임·웹 작업공간. 사용성 승인 없음'},ui:{state:'draft',evidence:'디자인 시스템·컴포넌트. 접근성 검증 없음'},dev:{state:'progress',evidence:'API·Web·DB 마이그레이션·워커 구현 중'},test:{state:'progress',evidence:'API 25개·Web 5개 자동시험 기록. 통합/UAT 미완료'},deploy:{state:'pending',evidence:'개발 Compose·전환 계획 초안. 파일럿 미완료'},ops:{state:'draft',evidence:'운영 런북 초안. 복구·인수 미완료'}},modules:{
        platform:{state:'partial',evidence:'FastAPI, OIDC PKCE, 역할·사업장·프로젝트 ACL, Keycloak realm'},part:{state:'implemented',evidence:'Part Master/Revision, 불변성, ETag·멱등 명령, 감사'},bom:{state:'partial',evidence:'순환 방지, 정·역전개, 효력일, 대체품, 기준선·Redline, 가상 스크롤'},docs:{state:'partial',evidence:'문서/파일 리비전, SHA-256, 업로드 세션, MinIO·ClamAV 워커 코드'},change:{state:'partial',evidence:'상태·승인 Inbox·영향분석, ECO 릴리스 단일 트랜잭션'},search:{state:'partial',evidence:'품목/문서 검색, Nori 매핑, ACL 재검증, 저장 검색·관계 탐색'},ai:{state:'design',evidence:'AI 안전 경계 및 보류 응답 코드·정책'},integration:{state:'partial',evidence:'Outbox/JetStream dispatcher, 재시도·DLQ 단위 시험, 이벤트 계약'},migration:{state:'partial',evidence:'CSV/XLSX 품목·BOM CLI, 멱등 재실행·대사 JSON'},web:{state:'partial',evidence:'대시보드·품목/BOM/변경/검색 UI, Storybook 코드, 웹 시험 기록'},operations:{state:'design',evidence:'개발 Compose·배치 실행·마이그레이션 실행기·CI 게이트 정의'}}};
      moduleDefinitions.forEach(d=>{baseline.modules[d.id].verification=d.verification});
      baseline.scores=Object.fromEntries(scoreDefinitions.map(d=>[d.id,[...d.values]]));
      moduleDefinitions.forEach(d=>{baseline.modules[d.id].progress=moduleProgress[d.id]});
      baseline.featureProgress={...featureProgress};
      const moduleStates={implemented:'구현',partial:'부분 구현',design:'설계·제한 코드'};
      const phaseStates={complete:'게이트 통과',progress:'진행 중',draft:'초안',pending:'미착수/미검증'};
      const el=id=>document.getElementById(id); const copy=x=>JSON.parse(JSON.stringify(x));
      function upgradeScores(x){if(x&&Array.isArray(x.snapshots))x.snapshots.forEach(s=>{if(!s||!s.modules)return;if(!s.scores)s.scores=Object.fromEntries(scoreDefinitions.map(d=>[d.id,[...d.values]]));if(!s.featureProgress)s.featureProgress={...featureProgress};moduleDefinitions.forEach(d=>{if(s.modules[d.id]&&s.modules[d.id].progress===undefined)s.modules[d.id].progress=moduleProgress[d.id]})});return x}
      function readStore(){try{const raw=localStorage.getItem(STORE);if(!raw)return [copy(baseline)];const x=upgradeScores(JSON.parse(raw));return validate(x)?x.snapshots:[copy(baseline)]}catch{return [copy(baseline)]}}
      function validate(x){return x&&x.format===FORMAT&&x.schema===SCHEMA&&Array.isArray(x.snapshots)&&x.snapshots.length>0&&x.snapshots.length<=300&&x.snapshots.every(s=>/^v\d+\.\d+\.\d+$/.test(s.version)&&/^\d{4}-\d{2}-\d{2}$/.test(s.date)&&typeof s.note==='string'&&s.note.length<=500&&s.phases&&s.modules&&s.scores&&s.featureProgress&&phaseDefinitions.every(d=>s.phases[d.id]&&phaseStates[s.phases[d.id].state]&&typeof s.phases[d.id].evidence==='string'&&s.phases[d.id].evidence.length<=1000)&&moduleDefinitions.every(d=>s.modules[d.id]&&moduleStates[s.modules[d.id].state]&&typeof s.modules[d.id].evidence==='string'&&s.modules[d.id].evidence.length<=1000&&typeof s.modules[d.id].verification==='string'&&s.modules[d.id].verification.length<=200&&Number.isInteger(s.modules[d.id].progress)&&s.modules[d.id].progress>=0&&s.modules[d.id].progress<=100)&&scoreDefinitions.every(d=>Array.isArray(s.scores[d.id])&&s.scores[d.id].length===4&&s.scores[d.id].every(v=>v===null||Number.isInteger(v)&&v>=0&&v<=3)&&s.scores[d.id].includes(3)&&Number.isInteger(s.featureProgress[d.id])&&s.featureProgress[d.id]>=0&&s.featureProgress[d.id]<=100))&&new Set(x.snapshots.map(s=>s.version)).size===x.snapshots.length}
      let snapshots=readStore();let activeVersion=snapshots[snapshots.length-1].version;
      function current(){return snapshots.find(s=>s.version===activeVersion)||snapshots[0]}
      function saveStore(){try{localStorage.setItem(STORE,JSON.stringify({format:FORMAT,schema:SCHEMA,snapshots}));return true}catch{alert('브라우저 저장에 실패했습니다. JSON 내보내기로 현재 기록을 보관하세요.');return false}}
      function node(tag,cls,content){const x=document.createElement(tag);if(cls)x.className=cls;if(content!==undefined)x.textContent=content;return x}
      function badge(state,label){const x=node('span','badge '+state,label);return x}
      function renderSummary(s){el('snapshotChip').textContent='진척 '+s.version;el('snapshotDateChip').textContent=s.date+' 기준';const c={implemented:0,partial:0,design:0};moduleDefinitions.forEach(d=>c[s.modules[d.id].state]++);el('moduleCount').textContent=moduleDefinitions.length+'개';const moduleAvg=moduleDefinitions.reduce((total,d)=>total+s.modules[d.id].progress,0)/moduleDefinitions.length;const gateAvg=phaseDefinitions.reduce((total,d)=>total+gateProgress[s.phases[d.id].state],0)/phaseDefinitions.length;el('overallProgress').textContent=Math.round(moduleAvg*.7+gateAvg*.3)+'%';el('progressFormula').textContent='추정 산식: 모듈 평균 '+moduleAvg.toFixed(1)+'% × 70% + 단계 게이트 평균 '+gateAvg.toFixed(1)+'% × 30%. 계획 목표 대비 내부 추정이며 승인된 공식 진도율은 아닙니다.';const bar=el('statusBar');bar.replaceChildren();['implemented','partial','design'].forEach(k=>{const part=node('span');part.dataset.type=k;part.style.width=(100*c[k]/moduleDefinitions.length)+'%';bar.append(part)});const legend=el('statusLegend');legend.replaceChildren();[['implemented','impl','구현'],['partial','part','부분'],['design','design','설계']].forEach(([k,d,label])=>{const x=node('span');const dot=node('span','dot '+d);x.append(dot,document.createTextNode(label+' '+c[k]));legend.append(x)})}
      function renderPhases(s){const root=el('phaseGrid');root.replaceChildren();phaseDefinitions.forEach((d,i)=>{const v=s.phases[d.id];const card=node('article','card phase');const top=node('div','phase-top');top.append(node('span','phase-no',String(i+1).padStart(2,'0')+' / 09'),badge(v.state,phaseStates[v.state]));card.append(top,node('h3','',d.name),node('div','period',d.period+' · '+d.gate),node('p','evidence',v.evidence));root.append(card)})}
      function renderModules(s){const root=el('moduleRows');root.replaceChildren();const q=el('moduleSearch').value.trim().toLocaleLowerCase();const filter=el('moduleFilter').value;let count=0;moduleDefinitions.forEach(d=>{const v=s.modules[d.id];if(filter!=='all'&&v.state!==filter)return;if(q&&!(d.name+' '+d.goal+' '+v.evidence+' '+v.verification).toLocaleLowerCase().includes(q))return;count++;const tr=node('tr');const name=node('td','',d.name),evidence=node('td','evidence',v.evidence),goal=node('td','gap',d.goal),progress=node('td','progress-cell'),state=node('td'),test=node('td','small',v.verification);progress.append(node('strong','',v.progress+'%'));const track=node('div','mini-progress'),fill=node('span');fill.style.width=v.progress+'%';track.append(fill);progress.append(track);state.append(badge(v.state,moduleStates[v.state]));tr.append(name,evidence,goal,progress,state,test);root.append(tr)});el('filteredCount').textContent=count+' / '+moduleDefinitions.length+'개 모듈';if(!count){const tr=node('tr'),td=node('td','empty','검색 결과가 없습니다.');td.colSpan=6;tr.append(td);root.append(tr)}}
      function renderVersions(){const selected=current();const sorted=[...snapshots].sort((a,b)=>compareVersion(b.version,a.version));const select=el('versionSelect'),compare=el('compareSelect');select.replaceChildren();compare.replaceChildren();sorted.forEach(s=>{const a=node('option','',s.version+' · '+s.date);a.value=s.version;select.append(a);const b=node('option','',s.version+' · '+s.date);b.value=s.version;compare.append(b)});select.value=selected.version;const older=sorted.filter(s=>compareVersion(s.version,selected.version)<0)[0];compare.value=older?older.version:selected.version;const list=el('historyList');list.replaceChildren();sorted.forEach(s=>{const li=node('li');li.append(node('b','',s.version),node('time','',s.date),node('span','',s.note));list.append(li)});renderDiff()}
      function compareVersion(a,b){const aa=a.slice(1).split('.').map(Number),bb=b.slice(1).split('.').map(Number);for(let i=0;i<3;i++){if(aa[i]!==bb[i])return aa[i]-bb[i]}return 0}
      function renderDiff(){const root=el('diffList');root.replaceChildren();const a=current(),b=snapshots.find(s=>s.version===el('compareSelect').value);if(!b||a.version===b.version){root.append(node('p','notice','비교할 다른 버전을 선택하세요.'));return}let changed=0;root.append(node('h3','',b.version+' → '+a.version+' 변경'));[...phaseDefinitions.map(d=>({...d,kind:'phases',labels:phaseStates})),...moduleDefinitions.map(d=>({...d,kind:'modules',labels:moduleStates}))].forEach(d=>{const before=b[d.kind][d.id],after=a[d.kind][d.id];if(before.state===after.state&&before.evidence===after.evidence&&before.verification===after.verification&&before.progress===after.progress)return;changed++;const row=node('div','change-row');row.append(node('strong','',d.name),node('div','',d.labels[before.state]+' → '+d.labels[after.state]+(before.progress!==after.progress?' · 진척: '+before.progress+'% → '+after.progress+'%':'')+(before.evidence!==after.evidence?' · 근거 변경: '+after.evidence:'')+(before.verification!==after.verification?' · 검증: '+after.verification:'')));root.append(row)});scoreDefinitions.forEach(d=>{if(JSON.stringify(b.scores[d.id])!==JSON.stringify(a.scores[d.id])){changed++;const row=node('div','change-row');row.append(node('strong','',d.name+' 상대 수준'),node('div','',b.scores[d.id].map(scoreMark).join(' / ')+' → '+a.scores[d.id].map(scoreMark).join(' / ')));root.append(row)}if(b.featureProgress[d.id]!==a.featureProgress[d.id]){changed++;const row=node('div','change-row');row.append(node('strong','',d.name+' 기능 진척'),node('div','',b.featureProgress[d.id]+'% → '+a.featureProgress[d.id]+'%'));root.append(row)}});if(!changed)root.append(node('p','notice','단계·모듈·상대 수준·진척률의 차이가 없습니다.'))}
      function render(){const s=current();renderSummary(s);renderPhases(s);renderModules(s);renderRelativeScores(s);renderVersions()}
      function nextVersion(v){const p=v.slice(1).split('.').map(Number);return 'v'+p[0]+'.'+p[1]+'.'+(p[2]+1)}
      function makeEditorRows(rootId,definitions,kind,labels,s){const root=el(rootId);root.replaceChildren();definitions.forEach(d=>{const row=node('div','edit-row');row.append(node('strong','',d.name));const select=node('select');select.setAttribute('aria-label',d.name+' 상태');select.dataset.kind=kind;select.dataset.id=d.id;select.dataset.field='state';Object.entries(labels).forEach(([key,label])=>{const opt=node('option','',label);opt.value=key;select.append(opt)});select.value=s[kind][d.id].state;const input=node('input');input.type='text';input.maxLength=1000;input.required=true;input.setAttribute('aria-label',d.name+' 근거');input.dataset.kind=kind;input.dataset.id=d.id;input.dataset.field='evidence';input.value=s[kind][d.id].evidence;const fields=node('div');fields.append(input);if(kind==='modules'){const verify=node('input');verify.type='text';verify.maxLength=200;verify.required=true;verify.style.marginTop='5px';verify.setAttribute('aria-label',d.name+' 검증 수준');verify.placeholder='검증 수준';verify.dataset.kind=kind;verify.dataset.id=d.id;verify.dataset.field='verification';verify.value=s[kind][d.id].verification;fields.append(verify);const progressLabel=node('label','edit-percent','진척률 추정 (%)');const progress=node('input');progress.type='number';progress.min='0';progress.max='100';progress.step='1';progress.required=true;progress.dataset.kind=kind;progress.dataset.id=d.id;progress.dataset.field='progress';progress.value=String(s[kind][d.id].progress);progressLabel.append(progress);fields.append(progressLabel)}row.append(select,fields);root.append(row)})}
      function makeScoreEditorRows(s){const root=el('scoreEditor');root.replaceChildren();scoreDefinitions.forEach(d=>{const row=node('div','score-edit-row');row.append(node('strong','',d.name));const fields=node('div','score-edit-fields');['Teamcenter','Aone PLM','FabeHUB','AX-PLM'].forEach((name,j)=>{const label=node('label','',name);const select=node('select');select.dataset.scoreId=d.id;select.dataset.vendor=String(j);select.setAttribute('aria-label',d.name+' '+name+' 상대 수준');[[3,'●●●'],[2,'●●○'],[1,'●○○'],[0,'○○○'],['unknown','자료 미확인']].forEach(([value,title])=>{const opt=node('option','',title);opt.value=String(value);select.append(opt)});select.value=s.scores[d.id][j]===null?'unknown':String(s.scores[d.id][j]);label.append(select);fields.append(label)});row.append(fields);const label=node('label','edit-percent','AX-PLM 기능 진척률 추정 (%)');const progress=node('input');progress.type='number';progress.min='0';progress.max='100';progress.step='1';progress.required=true;progress.dataset.featureProgress=d.id;progress.value=String(s.featureProgress[d.id]);label.append(progress);row.append(label);root.append(row)})}
      function openEditor(){const s=current();el('newVersion').value=nextVersion(s.version);el('newDate').value=new Date().toLocaleDateString('sv-SE');el('newNote').value='';makeEditorRows('phaseEditor',phaseDefinitions,'phases',phaseStates,s);makeEditorRows('moduleEditor',moduleDefinitions,'modules',moduleStates,s);makeScoreEditorRows(s);el('editor').showModal();el('newNote').focus()}
      function download(name,data){const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
      el('moduleSearch').addEventListener('input',()=>renderModules(current()));el('moduleFilter').addEventListener('change',()=>renderModules(current()));el('versionSelect').addEventListener('change',e=>{activeVersion=e.target.value;render()});el('compareSelect').addEventListener('change',renderDiff);el('printButton').addEventListener('click',()=>window.print());el('newVersionTop').addEventListener('click',openEditor);el('newVersionButton').addEventListener('click',openEditor);el('closeEditor').addEventListener('click',()=>el('editor').close());el('cancelEditor').addEventListener('click',()=>el('editor').close());
      el('versionForm').addEventListener('submit',e=>{e.preventDefault();const version=el('newVersion').value.trim();if(!/^v\d+\.\d+\.\d+$/.test(version)){alert('버전 번호를 v1.0.1 형식으로 입력하세요.');return}if(snapshots.some(s=>s.version===version)){alert('이미 있는 버전입니다.');return}if(compareVersion(version,current().version)<=0){alert('선택한 버전보다 높은 버전 번호를 입력하세요.');return}const s=copy(current());s.version=version;s.date=el('newDate').value;s.note=el('newNote').value.trim();if(!s.note){alert('변경 내용을 입력하세요.');return}el('editor').querySelectorAll('[data-kind][data-id][data-field]').forEach(input=>{s[input.dataset.kind][input.dataset.id][input.dataset.field]=input.dataset.field==='progress'?Number(input.value):input.value.trim()});el('scoreEditor').querySelectorAll('[data-score-id]').forEach(input=>{s.scores[input.dataset.scoreId][Number(input.dataset.vendor)]=input.value==='unknown'?null:Number(input.value)});el('scoreEditor').querySelectorAll('[data-feature-progress]').forEach(input=>{s.featureProgress[input.dataset.featureProgress]=Number(input.value)});if(!validate({format:FORMAT,schema:SCHEMA,snapshots:[s]})){alert('상태·근거와 기능별 최고 수준 ●●● 지정 여부를 확인하세요.');return}snapshots.push(s);activeVersion=s.version;saveStore();el('editor').close();render();el('versions').scrollIntoView({behavior:'smooth'})});
      el('exportButton').addEventListener('click',()=>download('AX-PLM-progress-history-'+current().version+'.json',{format:FORMAT,schema:SCHEMA,exportedAt:new Date().toISOString(),snapshots}));el('importButton').addEventListener('click',()=>el('importFile').click());el('importFile').addEventListener('change',async e=>{const file=e.target.files[0];e.target.value='';if(!file)return;if(file.size>2_000_000){alert('JSON 파일이 너무 큽니다. 2MB 이하 파일을 사용하세요.');return}try{const x=upgradeScores(JSON.parse(await file.text()));if(!validate(x)){alert('AX-PLM 진척 버전 파일 형식이 아닙니다.');return}let added=0;for(const s of x.snapshots){const existing=snapshots.find(v=>v.version===s.version);if(existing){if(JSON.stringify(existing)!==JSON.stringify(s)){alert(s.version+'의 내용이 현재 기록과 다릅니다. 기존 버전을 보존하고 충돌 버전은 건너뜁니다.')}continue}snapshots.push(s);added++}snapshots.sort((a,b)=>compareVersion(a.version,b.version));if(added)activeVersion=snapshots[snapshots.length-1].version;saveStore();render();alert(added+'개 버전을 가져왔습니다.')}catch{alert('JSON 파일을 읽을 수 없습니다.')}});
      function scoreMark(score){return score===null?'자료 미확인':'●'.repeat(score)+'○'.repeat(3-score)}
      function renderRelativeScores(s){const rows=[...document.querySelectorAll('#benchmark tbody tr')];if(rows.length!==scoreDefinitions.length)return;rows.forEach((row,i)=>{[...row.querySelectorAll('td')].slice(1).forEach((cell,j)=>{const old=cell.querySelector('.relative-score');if(old)old.remove();const oldProgress=cell.querySelector('.feature-progress');if(oldProgress)oldProgress.remove();const score=s.scores[scoreDefinitions[i].id][j],badge=document.createElement('span');badge.className='relative-score';badge.dataset.score=score===null?'unknown':String(score);badge.textContent=scoreMark(score);badge.setAttribute('aria-label',score===null?'공개 자료에서 확인되지 않은 기능':'이 기능의 상대 수준 '+score+'/3');badge.title=score===null?'비교 가능한 공개 근거 미확인':'이 기능의 상대 수준 '+score+'/3';cell.insertBefore(badge,cell.firstChild);if(j===3){const pct=node('span','feature-progress','기능 진척 '+s.featureProgress[scoreDefinitions[i].id]+'%');cell.insertBefore(pct,badge.nextSibling)}})})}
      render();
    })();
  </script>
</body>
</html>
````

### `docs/reports\CHANGELOG.md`

````md
# AX-PLM 개발진척 리포트 변경 이력

## v1.2.0 — 2026-12-01

- 상용 PLM 비교표에 기능별 상대 수준 `●○○`, `●●○`, `●●●`를 표시한다. 해당 기능의 최고 공개 범위는 `●●●`이며 동률을 허용한다.
- 미구현 `○○○`, 공개 근거 미확인 `—`를 분리해 결여된 기능을 낮은 구현 점수로 오인하지 않도록 했다.
- 업무 모델링·결재 설정을 독립 기능으로 추가하고, 품질·심사는 Teamcenter Quality의 APQP·PPAP 공식 근거를 반영했다.
- 진척 스냅샷 저장 키와 기준 데이터 v1.0.0을 유지해 이전 HTML의 사용자 버전 기록을 이어서 볼 수 있다.
- 종합 진척률, 11개 모듈별 진척률, 8개 비교 기능별 AX-PLM 진척률을 근거 기반 추정치로 추가했다. 단계·모듈·기능별 수치는 스냅샷에 보존되며 이전 버전과 비교할 수 있다.
- 종합 추정치는 모듈 평균 70%와 단계 게이트 평균 30%로 계산하고 환산 기준을 화면에 공개했다.

## v1.1.0 — 2026-12-01

- 단계·모듈·상용 PLM 비교와 완료 작업을 단일 HTML 대시보드로 제공한다.
- 진척 스냅샷 생성, 단계·모듈 상태·근거와 모듈 검증 수준 편집, 버전 비교, 브라우저 저장 및 JSON 내보내기·가져오기 기능을 추가한다.
- 기준 데이터는 v1.0.0 Markdown 보고서와 동일하다.

## v1.0.0 — 2026-12-01

- 50주 개발계획의 1~9단계와 현재 구현·검증·승인 상태를 대조했다.
- 모듈별 현재 기능, 최종 목표 차이, 우선 작업과 완료 증거를 정리했다.
- Teamcenter, Aone PLM, FabeHUB 제조사 공개 자료와 AX-PLM을 비교했다.
- 기존 API 자동시험 25개 통과 결과와 미검증 영역을 구분했다.
````

### `docs/reports\HANDOFF.md`

````md
# AX-PLM 개발진척 리포트 인수인계

- 인계일: 2026-12-01
- 최신 아티팩트: [HTML 개발진척 리포트 v1.2.0](AX-PLM-development-progress-v1.2.0.html)
- 이전 HTML: [v1.1.0](AX-PLM-development-progress-v1.1.0.html)
- 기준 원본: [Markdown 개발진척 리포트 v1.0.0](AX-PLM-development-progress-v1.0.0.md)
- 버전 인덱스: [README.md](README.md)
- 형식 변경 이력: [CHANGELOG.md](CHANGELOG.md)

## 완료 내용

1. 50주 개발계획의 1~9단계, 11개 모듈, 최종 목표 차이, Teamcenter/Aone PLM/FabeHUB 공개 기능 비교, 우선 작업을 단일 HTML에 표시했다. v1.2.0부터는 기능별 상대 수준 점수와 미구현·자료 미확인을 분리해 표시한다.
2. 모듈 검색·상태 필터, 인쇄/PDF, 진척 스냅샷 생성·선택·비교, JSON 내보내기·가져오기를 구현했다.
3. 새 스냅샷에서 단계·모듈 상태와 근거, 모듈 검증 수준, 모듈·비교 기능별 추정 진척률, 상대 수준을 수정할 수 있다. 기존 스냅샷은 화면에서 덮어쓰지 않는다.
4. 브라우저 저장은 기기별 `localStorage`를 사용한다. 다른 기기나 담당자에게 넘길 때는 JSON을 내보내 함께 전달한다. Git 커밋·태그와 서버 공유 저장소는 아직 없다.

## 확인 결과

- HTML 내 JavaScript 구문 검사 통과.
- Edge 헤드리스 렌더링 및 화면 캡처 확인: [v1.2.0 미리보기](../../test-results/progress-report-v1.2.0-full.png).
- 모의 브라우저에서 9개 단계·11개 모듈, 기능별 상대 수준, 종합 33% 계산, 기능별 % 표시, 새 버전 저장·복원, 이전 HTML 이력 가져오기와 검색 동작 확인.
- 기준 API 자동시험 25개 통과는 2026-12-01 기존 가상환경에서 재실행한 결과. Web 빌드·5개 시험은 기존 기록 인용.

## 이어받을 작업

1. 현업·품질·보안·운영 책임자가 보고서의 상태와 근거를 검토하고 승인·반려를 기록한다.
2. 실제 PostgreSQL·Keycloak/AD·MinIO·ClamAV·NATS·OpenSearch 통합, 브라우저 E2E, AI 평가, 이관 대사, 성능·DR·UAT의 증거가 생길 때마다 HTML에서 새 진척 버전을 저장하고 JSON을 내보낸다.
3. Git 저장소가 마련되면 HTML·원본 Markdown·인덱스·변경 이력과 승인된 JSON 스냅샷을 함께 커밋한다. 커밋·태그가 생성되기 전에는 이를 수행했다고 보고하지 않는다.
4. 버전 번호와 기준일을 갱신할 때, 정적 설명·시험 수치·외부 비교의 근거도 함께 재검토한다. 브라우저 스냅샷은 단계·모듈의 상태·근거·검증 수준을 관리하며 정적 본문 전체를 자동 재작성하지 않는다.

## 현재 판정

수직 슬라이스 확장 단계. Alpha/Beta·UAT·파일럿·운영 인수 완료 증거 없음. 화면의 종합 **33%는 내부 추정치**이며 11개 모듈 평균의 70%와 9단계 게이트 평균의 30%를 합산했다. 공식 PM 승인 진도율이나 일정 달성률은 아니며, 실제 착수일이 없어 지연 주수는 계산하지 않았다.
````

### `docs/reports\README.md`

````md
# AX-PLM 개발진척 리포트 버전 인덱스

- 최신 버전: [v1.2.0 · 기능별 상대 수준 비교](AX-PLM-development-progress-v1.2.0.html)
- 이전 HTML: [v1.1.0 · 인터랙티브 리포트](AX-PLM-development-progress-v1.1.0.html)
- 기준 원본: [v1.0.0 · Markdown 보고서](AX-PLM-development-progress-v1.0.0.md)
- 변경 이력: [CHANGELOG.md](CHANGELOG.md)
- 인수인계: [HANDOFF.md](HANDOFF.md)

## 개정 규칙

1. 기존 `vX.Y.Z` 보고서는 보존하고 새 버전 파일을 작성한다. HTML의 진척 스냅샷은 브라우저에 저장되며 JSON으로 내보내고 가져올 수 있다.
2. `X`는 평가 기준·범위 변경, `Y`는 모듈/단계 진도·벤치마크 등 주요 내용 갱신, `Z`는 사실 교정·표현 수정에 사용한다.
3. 각 버전의 기준일, 근거, 자동시험 결과, 미검증 항목, 작성자·승인 상태를 기록한다.
4. 새 버전의 변경점을 `CHANGELOG.md`에 기록하고 이 인덱스의 최신 링크를 교체한다.
5. Git 저장소가 준비되면 보고서 파일·인덱스·변경 이력을 한 커밋에 묶고 승인된 릴리스에서 태그를 붙인다. 현재 폴더에는 Git 저장소가 확인되지 않아 커밋·태그 기록은 없다.
````

### `docs/templates\migration-bom.csv`

````csv
parent_part_number,parent_revision,child_part_number,child_revision,find_number,quantity,unit,reference_designators
ASM-1000,A,PCB-1000,A,0010,1,EA,
````

### `docs/templates\migration-parts.csv`

````csv
part_number,name,classification,revision,description,attributes_json,site_code,project_id,state
ASM-1000,Main Controller Assembly,ASSEMBLY,A,Initial migration,"{""legacy_id"":""P-1000""}",,,InWork
PCB-1000,Controller PCB,ELECTRONIC,A,Initial migration,"{""legacy_id"":""P-1001""}",,,InWork
````

### `docs/traceability.csv`

````csv
requirement_id,priority,feature,design_or_api,test_id,release_evidence,status
REQ-PART-001,P0,Part Master,POST /api/v1/parts,T-PART-001,pytest test_part_number_is_unique_and_normalized,Implemented-Tested
REQ-PART-002,P0,Part Revision,POST /api/v1/revisions/{revision_id}/transitions,T-PART-002,pytest test_revision_transition_requires_current_etag,Implemented-Tested
REQ-PART-003,P1,Classification,Part attribute schema,T-PART-003,Generic classification attributes only,Partial
REQ-BOM-001,P0,EBOM,POST /api/v1/revisions/{revision_id}/bom-lines,T-BOM-001,pytest test_bom_explosion_and_cycle_prevention,Implemented-Tested
REQ-BOM-002,P0,BOM cycle prevention,BOM domain invariant,T-BOM-002,pytest test_bom_explosion_and_cycle_prevention,Implemented-Tested
REQ-BOM-003,P0,BOM traversal,GET explosion and where-used,T-BOM-003,pytest test_bom_explosion_and_cycle_prevention,Implemented-Tested
REQ-BOM-004,P1,Effectivity and alternates,BomLine and BomBaseline,T-BOM-004,Effectivity schema and release baseline implemented,Partial
REQ-DOC-001,P0,Document versioning,Upload session scan pipeline and immutable file version,T-DOC-001,pytest document control and file scanner promotion tests,Implemented-Tested
REQ-DOC-002,P0,Immutable released document,Document state machine,T-DOC-002,pytest test_document_file_version_and_release_are_controlled,Implemented-Tested
REQ-CHG-001,P0,Change workflow,ECR/ECO/ECN transition and approval Inbox API,T-CHG-001,pytest approval gate and ECO release tests,Implemented-Tested
REQ-CHG-002,P0,Atomic release,ECO release service and outbox,T-CHG-002,pytest test_eco_release_is_audited_baselined_and_idempotent,Implemented-Tested
REQ-CHG-003,P1,Impact analysis,Change impact and revision Digital Thread APIs,T-CHG-003,pytest change impact and digital thread tests,Implemented-Tested
REQ-AUD-001,P0,Audit trail,Audit events and query API,T-AUD-001,pytest release and document audit assertions,Implemented-Tested
REQ-SRCH-001,P0,Search,OpenSearch projection and GET /api/v1/search,T-SRCH-001,Part and document metadata search ACL and degradation tests; document body extraction pending,Partial
REQ-AI-001,P0,AI authorization,POST /api/v1/ai/query,T-AI-001,pytest test_ai_is_fail_closed_and_respects_scope,Partial
REQ-AI-002,P0,Grounded AI response,AI response schema,T-AI-002,Fail-closed response implemented; RAG pending,Partial
REQ-AI-003,P0,AI read-only boundary,AI service account policy,T-AI-003,pytest test_ai_is_fail_closed_and_respects_scope,Implemented-Tested
REQ-INT-001,P1,Release events,CloudEvents and AsyncAPI,T-INT-001,Outbox payload and docs/contracts/asyncapi.yml,Implemented-Tested
REQ-INT-002,P1,Reliable adapters,Outbox consumer and DLQ,T-INT-002,Dispatcher backoff stable message ID and DLQ unit-tested; live NATS integration pending,Partial
REQ-MIG-001,P0,Excel and file migration,Part/BOM migration CLI and reconciliation,T-MIG-001,CSV/XLSX Part and BOM atomic importer tested; document file migration pending,Partial
REQ-SEC-001,P0,OIDC authentication,Keycloak and Web PKCE integration,T-SEC-001,API validation realm import and browser PKCE implemented; live integration pending,Partial
REQ-SEC-002,P0,Contextual authorization,Policy dependency,T-SEC-002,pytest test_site_scope_hides_parts_and_changes,Implemented-Tested
REQ-SEC-003,P0,MFA and break-glass,Keycloak realm policy,T-SEC-003,MFA and break-glass operating procedure pending,Partial
REQ-OPS-001,P0,Availability and recovery,HA and DR design,T-OPS-001,,Planned
REQ-OPS-002,P0,Offline runtime,Egress-deny deployment policy,T-OPS-002,,Planned
REQ-QMS-001,P0,QMS evidence,Audit and document controls,T-QMS-001,,Planned
````

### `memory\pending\README.md`

````md
# Memory Pending

`grow`가 만든 미승인 memory 초안을 둔다. 승인 전 canonical memory를 수정하지 않는다.

```text
target: memory | user | project-memory
action: add | replace | remove
old_text: replace/remove 대상 문자열
---
추가하거나 교체할 내용
---
reason: 저장 근거와 검증 방법
```

`add`는 `old_text`가 없어도 된다. 한 사실은 한 저장소에만 둔다.
````

### `README.md`

````md
# AX-PLM

중견 전자제조 기업의 300명 이상 다사업장 운영을 목표로 하는 온프레미스 PLM입니다. 품목·리비전, EBOM, 문서, ECR/ECO/ECN, 승인, 감사 추적과 권한 기반 AI 보조를 하나의 제품 데이터 흐름으로 관리합니다.

이 코드는 `mkharry` 브랜치의 독립 FastAPI·React 개발본입니다. `main` 브랜치의 기존 통합 플랫폼 설계·구현과 별도로 백업하며, 운영 기준선으로 병합하려면 아키텍처와 데이터 원장 경계를 먼저 검토해야 합니다.

## 저장소 구조

- `docs/`: SRS, PRD/FS, IA, 화면·UI, 시험, 배포, 운영 문서와 요구사항 추적표
- `apps/api/`: FastAPI 기반 모듈형 PLM API
- `apps/web/`: React·TypeScript 기반 웹 UI와 Storybook
- `deploy/`: 로컬 개발 및 온프레미스 배포 정의

## 현재 구현 범위

- 품목과 리비전 등록·조회
- 리비전 상태 전이와 `ETag` 낙관적 잠금
- EBOM 라인 등록, 순환 검증, 정전개·역전개
- ECR/ECO 생성, 승인 상태 전이 및 상·하위 BOM 영향분석
- 역할별 승인 Inbox, 의사결정 증적과 승인 전 상태 진행 차단
- 품목–문서 Digital Thread 관계와 품목별 문서·변경·감사 조회
- OpenSearch 기반 품목·문서 통합검색, ACL 이중검증과 DB 대체검색
- ECO 릴리스 시 감사 이벤트와 Transactional Outbox 이벤트 기록
- NATS JetStream 전송 워커, 재시도, 안정된 메시지 ID와 DLQ 전환
- `Idempotency-Key` 기반 변경 명령 중복 방지
- 문서·도면 리비전, MinIO 업로드 세션, SHA-256·ClamAV 검사와 릴리스 불변성
- CSV/XLSX 품목·BOM 이관, 사전 검증, 원자적 반영과 대사 보고서
- 권한 경계를 보존하는 AI API 계약 및 비활성 기본 구현
- OIDC Authorization Code + PKCE 로그인과 개발 인증 모드
- React 업무 셸, 실제 경로 이동, 품목 검색·리비전·EBOM·Where-used 작업공간
- 변경 목록·영향분석·승인 Inbox 작업공간과 Storybook 디자인 토큰
- PostgreSQL, Keycloak, MinIO, NATS, OpenSearch 기반 개발용 Compose 정의

## 빠른 시작

### Windows 원클릭 실행

저장소 루트의 `start-axplm-dev.bat`을 더블클릭하면 API와 Web 개발 서버를 실행하고 `http://127.0.0.1:5173`을 Chrome에서 엽니다. 최초 실행은 Web 패키지를 설치하며, 승인된 npm 레지스트리에 연결할 수 없으면 실행 중인 API 문서 `http://127.0.0.1:8000/docs`를 대체 화면으로 엽니다.

### API

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
$env:AXPLM_AUTO_CREATE_SCHEMA="true"
uvicorn axplm.main:app --reload
```

API 문서는 `http://localhost:8000/docs`, 상태 확인은 `http://localhost:8000/health`에서 제공됩니다. 개발 기본값은 SQLite이며 `AXPLM_DATABASE_URL`을 지정하면 PostgreSQL을 사용합니다.

### Web

```powershell
cd apps/web
npm install
npm run test
npm run dev
```

기본값은 로컬 개발을 위한 헤더 인증입니다. Keycloak 로그인을 확인하려면 `apps/web/.env.example`을 `.env.local`로 복사하고 `VITE_AUTH_MODE=oidc`로 변경합니다. OIDC 관련 `VITE_*` 값은 브라우저 번들에 포함되는 공개 설정이며 비밀값을 넣지 않습니다.

### 통합 인프라

Docker가 설치된 환경에서 저장소 루트의 `.env.example`을 `.env`로 복사한 뒤 실행합니다.

```powershell
docker compose -f deploy/compose.yml up --build
```

## 중요한 안전 원칙

- AI는 조회·요약·추출·영향분석 초안만 제공하며 승인·릴리스·통제 데이터 변경을 수행하지 않습니다.
- 릴리스된 리비전과 BOM 베이스라인은 직접 수정하지 않습니다.
- 모든 변경은 사용자, 시간, 원인, 이전/이후 상태가 포함된 감사 이벤트로 남깁니다.
- 운영 환경은 외부 AI API, CDN, 폰홈 호출을 허용하지 않습니다.

전체 범위와 단계별 게이트는 [문서 인덱스](docs/README.md)를 참조하십시오.
````

## AX-EP 공통 기준선 정합화 부록

- 현재 문서의 로컬 API·Web 시험 결과와 실제 구성요소 통합시험 결과를 구분해 기록한다. `SQLite + 개발 인증` 통과는 단위·API 회귀 증적으로만 분류한다.
- 추가 완료 게이트는 UI/UX 접근성, TypeScript strict·빌드, API 계약·멱등성·권한·오류 모델, PostgreSQL/Keycloak/MinIO/ClamAV/NATS/OpenSearch 통합, E2E 관통과 재처리·대사다.
- 각 게이트는 명령, 실행일, PASS/FAIL/SKIP, 환경, 제한사항을 함께 기록한다. 통합 구성요소를 실행하지 않은 경우 성공으로 포장하지 않고 미완료로 남긴다.
- 외부 Markdown을 재반입할 때는 이 부록의 기준을 먼저 적용하고, 충돌하는 소스는 AX-EP 기준으로 정합화한 뒤 UI/UX → 기능 → API 인터페이스 → 관통 테스트 순서로 후속 검증한다.
