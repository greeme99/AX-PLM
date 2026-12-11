# PLM-09 — PLM-08 이후 증분 개발 내용 (B-09~B-12, 시험 DB 전환)



- 기준 커밋: `436b4d4` (PLM-08 이후 Redline 수정 반영 코드 기준선)

- 결과 커밋: `e258156` (현재 로컬 HEAD). `origin/main` 대비 로컬 커밋 26개 미푸시(이 문서가 만들어진 시점)

- 푸시 상태: 사용자 결정으로 푸시 보류. 이 문서로 GitHub 백업·B-PC 전달을 한다

- 증분

  - B-09 모의 ERP/MES 업무 필드 대사와 오류 재처리 (`0012_integration_projection.sql`)

  - B-10 파일 통제 예외: 통제된 다운로드, 파일 형식 정책, 감염·오류·만료 표시, 문서 체크아웃 잠금 (`0013_document_checkout.sql`)

  - B-11 검색 필터(상태·사업장·프로젝트·수정일)와 접두 자동완성, 저장 검색 전체 필터

  - B-12 후속 정리: 최신 리비전 기준 상태 필터, KST 날짜 경계, 검색·대사 N+1 개선, 저장 검색 50개 상한, NATS 재전달 5회 후 종료, 스캐너 잠금 대기

  - 시험 속도: API 시험을 인메모리 SQLite로 전환(전체 3분 55초 → 약 55초). `pytest-xdist`는 A-PC에서 더 느려 미채택

- 스키마

  - `0012_integration_projection.sql`: 모의 ERP/MES 전달 기록에 projection 보관

  - `0013_document_checkout.sql`: `document_revisions`에 `checked_out_by`, `checked_out_at`, `checkout_expires_at` 추가

- API 추가·변경

  - `POST /api/v1/integrations/deliveries/{event_id}/reprocess`(admin), `GET /api/v1/integrations/reconciliation?limit=`(admin·auditor, 전사 조회)

  - `GET /api/v1/file-versions/{id}/content`, `GET /api/v1/document-revisions/{id}/upload-sessions/failed`

  - `GET|POST /api/v1/document-revisions/{id}/checkout`, `POST .../checkin`, `POST .../checkout/force-release`

  - `GET /api/v1/search` 필터 `state`, `site_id`, `project_id`, `updated_from`, `updated_to`, `GET /api/v1/search/suggest`

- 보안: 다운로드는 CLEAN 파일만 API 스트리밍(확장자 기준 content-type, `nosniff`, CSP sandbox, 감사 기록), 검색 필터와 제안은 사이트·프로젝트 범위와 AND, 저장 검색 필터 하얀리스트와 길이·날짜 검증, LIKE 와일드카드 이스케이프

- 검증(A-PC): API 84개, Web 24개, Chrome E2E 55개, 변경 파일 Ruff·tsc·빌드 통과. 독립 reviewer와 security-reviewer 지적은 반영함

- 제한 및 후속

  - 이 PC에는 Docker가 없어 Gate 01(PostgreSQL·Keycloak·MinIO·NATS·OpenSearch 실연동)은 미실행. 마이그레이션 0011~0013의 PostgreSQL 적용, MinIO 다운로드, NATS 재전달 한도, OpenSearch 필터 후처리, 상태 필터 실행계획은 B-PC에서 확인

  - 소비자 `max_deliver`·`ack_wait` 명시와 DLQ, 대사 창(최근 200개 이벤트)을 넘는 페이지 처리, 저장 검색 한도 동시성 엄격화, 제안 부분일치 여부는 후속

  - 체크아웃 잠금은 업로드 시작·PUT·스캔·확정 단계에서 차단한다. presigned URL로 스토리지에 직접 올리는 것 자체는 막지 못하나 스캐너가 승격하지 않는다

  - `main.py` 기존 import 순서 I001 1건은 이전부터 있던 사항

- B-PC 적용

  1. 저장소를 받아 마이그레이션 `0012`, `0013`을 순서대로 적용(`0011`이 먼저 적용돼 있어야 함)

  2. API(`apps/api`)와 Web(`apps/web`) 시험을 재실행해 84개·24개 통과 확인

  3. `./scripts/run-compose-integration.ps1`로 Gate 01 실행하고 PASS 로그 보존

  4. `node scripts/e2e-browser.mjs`(Chrome 필요)로 55개 통과 확인

- 시험 DB: API 시험은 `sqlite://` 인메모리를 쓴다. `database.py`는 이 주소일 때만 `StaticPool`을 쓴다



## 포함 커밋



```text

e258156 feat(plm): follow-ups for search, reconciliation, NATS retry and scanner lock

fa5d446 docs(plm): record pytest-xdist measurement and decision to stay serial

03197a2 test(plm-api): run API tests on in-memory SQLite with per-test data cleanup

090b5c6 docs(plm): record B-11 search filter decisions and session handoff

daa357a feat(plm): add search filters, prefix autocomplete and full saved-search filters

2ce7b36 docs(plm): record B-10 file control decisions and session handoff

293f579 feat(plm-web): show checkout lock, downloads and failed uploads on document files

201c7d1 feat(plm-api): control file downloads, types and document checkout locks

9908d36 docs(plm): record B-09 ERP/MES reconciliation decisions and follow-ups

bf0b69b feat(plm-web): show integration failures, field mismatches and reprocess actions

3e55f55 feat(plm-api): reconcile mock ERP/MES business fields and reprocess failures

```



## 변경 파일 목록



- 신규: `apps/api/migrations/0012_integration_projection.sql`

- 신규: `apps/api/migrations/0013_document_checkout.sql`

- 수정: `apps/api/src/axplm/config.py`

- 수정: `apps/api/src/axplm/database.py`

- 신규: `apps/api/src/axplm/file_policy.py`

- 수정: `apps/api/src/axplm/file_scanner.py`

- 수정: `apps/api/src/axplm/integration_adapter.py`

- 수정: `apps/api/src/axplm/main.py`

- 수정: `apps/api/src/axplm/models.py`

- 신규: `apps/api/src/axplm/nats_retry.py`

- 수정: `apps/api/src/axplm/schemas.py`

- 수정: `apps/api/src/axplm/search_indexer.py`

- 수정: `apps/api/src/axplm/services.py`

- 수정: `apps/api/tests/conftest.py`

- 신규: `apps/api/tests/test_file_control.py`

- 신규: `apps/api/tests/test_integration_reconciliation.py`

- 신규: `apps/api/tests/test_nats_retry.py`

- 수정: `apps/api/tests/test_search.py`

- 수정: `apps/web/src/WorkspaceApp.tsx`

- 수정: `apps/web/src/api.ts`

- 신규: `apps/web/src/components/DocumentFileList.test.tsx`

- 수정: `apps/web/src/components/DocumentFileList.tsx`

- 신규: `apps/web/src/components/GlobalSearchBox.test.tsx`

- 신규: `apps/web/src/components/GlobalSearchBox.tsx`

- 신규: `apps/web/src/pages/IntegrationsPage.test.tsx`

- 수정: `apps/web/src/pages/IntegrationsPage.tsx`

- 신규: `apps/web/src/pages/SearchPage.test.tsx`

- 수정: `apps/web/src/pages/SearchPage.tsx`

- 수정: `apps/web/src/styles.css`

- 수정: `apps/web/src/types.ts`

- 수정: `domains/core/checklist.md`

- 수정: `domains/core/context-notes.md`

- 수정: `scripts/e2e-browser.mjs`



## 수정 파일 증분



````diff

diff --git a/apps/api/migrations/0012_integration_projection.sql b/apps/api/migrations/0012_integration_projection.sql

new file mode 100644

index 0000000..c8f7ffa

--- /dev/null

+++ b/apps/api/migrations/0012_integration_projection.sql

@@ -0,0 +1,14 @@

+BEGIN;

+

+ALTER TABLE integration_deliveries

+    DROP CONSTRAINT IF EXISTS integration_deliveries_status_check,

+    ADD CONSTRAINT integration_deliveries_status_check

+        CHECK (status IN ('APPLIED', 'REJECTED', 'FAILED')),

+    ADD COLUMN IF NOT EXISTS projection jsonb,

+    ADD COLUMN IF NOT EXISTS attempts integer NOT NULL DEFAULT 1 CHECK (attempts >= 1),

+    ADD COLUMN IF NOT EXISTS last_error varchar(200),

+    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP;

+

+INSERT INTO schema_migrations(version) VALUES ('0012_integration_projection');

+

+COMMIT;

diff --git a/apps/api/migrations/0013_document_checkout.sql b/apps/api/migrations/0013_document_checkout.sql

new file mode 100644

index 0000000..b184ad8

--- /dev/null

+++ b/apps/api/migrations/0013_document_checkout.sql

@@ -0,0 +1,11 @@

+BEGIN;

+

+-- 문서 리비전 체크아웃 잠금. 잠금은 내용이 아니므로 revision.version(ETag)을 올리지 않는다.

+ALTER TABLE document_revisions

+    ADD COLUMN IF NOT EXISTS checked_out_by varchar(200),

+    ADD COLUMN IF NOT EXISTS checked_out_at timestamptz,

+    ADD COLUMN IF NOT EXISTS checkout_expires_at timestamptz;

+

+INSERT INTO schema_migrations(version) VALUES ('0013_document_checkout');

+

+COMMIT;

diff --git a/apps/api/src/axplm/config.py b/apps/api/src/axplm/config.py

index 6f8f8ec..b0bb11d 100644

--- a/apps/api/src/axplm/config.py

+++ b/apps/api/src/axplm/config.py

@@ -27,6 +27,11 @@ class Settings(BaseSettings):

     minio_bucket: str = "axplm-files"

     minio_secure: bool = False

     upload_session_minutes: int = 15

+    # 쉼표 구분 허용 확장자. 형식별 content-type 대응은 file_policy.CONTENT_TYPES에 둔다.

+    allowed_file_extensions: str = (

+        "pdf,docx,xlsx,pptx,dwg,dxf,step,stp,igs,iges,png,jpg,jpeg,zip,txt,csv"

+    )

+    checkout_hours: int = 24

     clamav_host: str = "localhost"

     clamav_port: int = 3310

     file_scanner_poll_seconds: float = 2.0

diff --git a/apps/api/src/axplm/database.py b/apps/api/src/axplm/database.py

index d48935e..d61fa6f 100644

--- a/apps/api/src/axplm/database.py

+++ b/apps/api/src/axplm/database.py

@@ -2,6 +2,7 @@ from collections.abc import Generator

 

 from sqlalchemy import create_engine

 from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

+from sqlalchemy.pool import StaticPool

 

 from .config import get_settings

 

@@ -12,7 +13,14 @@ class Base(DeclarativeBase):

 

 settings = get_settings()

 connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

-engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)

+# In-memory SQLite (tests) needs one shared connection, or each connection sees an empty DB.

+memory = settings.database_url in ("sqlite://", "sqlite:///:memory:")

+engine = create_engine(

+    settings.database_url,

+    connect_args=connect_args,

+    pool_pre_ping=True,

+    **({"poolclass": StaticPool} if memory else {}),

+)

 SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

 

 

diff --git a/apps/api/src/axplm/file_policy.py b/apps/api/src/axplm/file_policy.py

new file mode 100644

index 0000000..6f675d9

--- /dev/null

+++ b/apps/api/src/axplm/file_policy.py

@@ -0,0 +1,71 @@

+"""업로드 파일 형식 정책: 허용 확장자, 위장 확장자, 확장자·content-type 일치."""

+

+import unicodedata

+

+from .errors import DomainError

+

+# 확장자별 허용 content-type. 브라우저가 형식을 모를 때 보내는 octet-stream은 모두 허용한다.

+# ponytail: 내용(매직 바이트) 검사는 하지 않는다. 필요하면 스캐너 단계에 추가한다.

+CONTENT_TYPES: dict[str, frozenset[str]] = {

+    "pdf": frozenset({"application/pdf"}),

+    "docx": frozenset({"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}),

+    "xlsx": frozenset({"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}),

+    "pptx": frozenset(

+        {"application/vnd.openxmlformats-officedocument.presentationml.presentation"}

+    ),

+    "dwg": frozenset({"image/vnd.dwg", "application/acad", "application/dwg"}),

+    "dxf": frozenset({"image/vnd.dxf", "application/dxf"}),

+    "step": frozenset({"model/step", "application/step"}),

+    "stp": frozenset({"model/step", "application/step"}),

+    "igs": frozenset({"model/iges", "application/iges"}),

+    "iges": frozenset({"model/iges", "application/iges"}),

+    "png": frozenset({"image/png"}),

+    "jpg": frozenset({"image/jpeg"}),

+    "jpeg": frozenset({"image/jpeg"}),

+    "zip": frozenset({"application/zip", "application/x-zip-compressed"}),

+    "txt": frozenset({"text/plain"}),

+    "csv": frozenset({"text/csv", "application/vnd.ms-excel"}),

+}

+GENERIC_TYPE = "application/octet-stream"

+# 마지막이 아닌 자리에 오면 실행 파일 위장으로 보는 확장자(예: drawing.exe.pdf).

+EXECUTABLE_EXTENSIONS = frozenset(

+    {"exe", "bat", "cmd", "vbs", "ps1", "scr", "msi", "dll", "jar", "hta"}

+)

+

+

+def allowed_extensions(raw: str) -> frozenset[str]:

+    return frozenset(item.strip().lower().lstrip(".") for item in raw.split(",") if item.strip())

+

+

+FORBIDDEN_NAME_CHARS = frozenset(':<>"|?*')

+

+

+def served_content_type(file_name: str) -> str:

+    """다운로드 응답용 형식. 사용자가 신고한 값 대신 확장자로 서버가 정한다."""

+    options = CONTENT_TYPES.get(file_name.rpartition(".")[2].lower())

+    return sorted(options)[0] if options else GENERIC_TYPE

+

+

+def validate_file_type(file_name: str, content_type: str, allowed: frozenset[str]) -> None:

+    if unicodedata.normalize("NFC", file_name) != file_name or any(

+        char in FORBIDDEN_NAME_CHARS or unicodedata.category(char) in {"Cc", "Cf"}

+        for char in file_name

+    ):

+        raise DomainError(

+            "INVALID_FILE_NAME", "File name contains forbidden characters", status_code=422

+        )

+    stem, dot, extension = file_name.rpartition(".")

+    extension = extension.lower()

+    if not dot or not stem or extension not in allowed:

+        raise DomainError("FILE_TYPE_NOT_ALLOWED", "File extension is not allowed", status_code=422)

+    if EXECUTABLE_EXTENSIONS.intersection(part.lower() for part in stem.split(".")[1:]):

+        raise DomainError(

+            "FILE_TYPE_NOT_ALLOWED", "File name hides an executable extension", status_code=422

+        )

+    media_type = content_type.split(";", 1)[0].strip().lower()

+    if media_type != GENERIC_TYPE and media_type not in CONTENT_TYPES.get(extension, ()):

+        raise DomainError(

+            "FILE_TYPE_MISMATCH",

+            "Content type does not match the file extension",

+            status_code=422,

+        )

diff --git a/apps/api/src/axplm/file_scanner.py b/apps/api/src/axplm/file_scanner.py

index f7ce9ce..b016a7e 100644

--- a/apps/api/src/axplm/file_scanner.py

+++ b/apps/api/src/axplm/file_scanner.py

@@ -1,6 +1,7 @@

 from __future__ import annotations

 

 import hashlib

+import logging

 import socket

 import struct

 import time

@@ -14,9 +15,11 @@ from .config import get_settings

 from .database import SessionLocal

 from .models import FileUploadSession, utc_now

 from .schemas import FileScanResult

-from .services import finalize_file_upload_session

+from .services import active_checkout, finalize_file_upload_session

 from .storage import ObjectStorage, get_object_storage

 

+logger = logging.getLogger(__name__)

+

 

 @dataclass(frozen=True)

 class ScanObservation:

@@ -103,6 +106,13 @@ def process_once(

                 promoted_object_key = None

                 if status == "CLEAN":

                     revision = upload_session.document_revision

+                    db.refresh(revision)  # 다른 프로세스의 최신 체크아웃을 읽는다.

+                    holder = active_checkout(revision)

+                    if holder is not None and holder != upload_session.created_by:

+                        # 일시적 잠금이다: 파일을 지우지 않고 다음 폴링에서 재시도한다.

+                        # 업로드 세션 만료가 상한이며, finalize도 잠금을 다시 막는다.

+                        continue

+                if status == "CLEAN":

                     promoted_object_key = (

                         f"documents/{revision.document_id}/{revision.id}/"

                         f"{upload_session.id}/{upload_session.file_name}"

@@ -125,7 +135,9 @@ def process_once(

                 processed += 1

             except Exception as exc:  # retry transient storage, scanner, and database failures

                 db.rollback()

-                upload_session.error = str(exc)[:2000]

+                # 사용자에게 보이는 사유에는 예외 원문(호스트·자격 등)을 넣지 않고 로그에만 남긴다.

+                logger.exception("file scan attempt failed", extra={"upload": upload_session.id})

+                upload_session.error = f"Scan attempt failed ({type(exc).__name__}); retrying"

                 db.commit()

                 failed += 1

     return processed, failed

diff --git a/apps/api/src/axplm/integration_adapter.py b/apps/api/src/axplm/integration_adapter.py

index f1ae217..b19c1ca 100644

--- a/apps/api/src/axplm/integration_adapter.py

+++ b/apps/api/src/axplm/integration_adapter.py

@@ -7,16 +7,29 @@ import logging

 

 from sqlalchemy import select

 from sqlalchemy.exc import IntegrityError

+from sqlalchemy.orm import Session

 

 from .config import get_settings

 from .database import SessionLocal

-from .models import IntegrationDelivery

+from .errors import DomainError

+from .models import BomBaseline, IntegrationDelivery, OutboxEvent, PartRevision

+from .nats_retry import retry_or_terminate

+from .services import add_audit

 

 logger = logging.getLogger(__name__)

 RELEASE_EVENT = "com.axplm.product.released.v1"

 

 

-def apply_release(event: dict) -> int:

+TARGETS = ("ERP", "MES")

+LIVE_STATES = ("Released", "Superseded")

+

+

+def payload_digest(payload: dict) -> str:

+    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

+    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

+

+

+def validate_release(event: dict) -> dict:

     if event.get("type") != RELEASE_EVENT or not isinstance(event.get("data"), dict):

         raise ValueError("Unsupported product release event")

     payload = event["data"]

@@ -26,37 +39,248 @@ def apply_release(event: dict) -> int:

         or not payload.get("baseline_ids")

     ):

         raise ValueError("Product release event is missing required identifiers")

-    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

-    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

-    created = 0

+    return payload

+

+

+def build_projection(db: Session, payload: dict) -> dict:

+    """payload의 ID를 PLM 원본에서 풀어 대사 대상 업무 필드를 만든다."""

+    revisions: dict = {}

+    for revision_id in sorted(payload["revision_ids"]):

+        revision = db.get(PartRevision, revision_id)

+        revisions[revision_id] = (

+            None

+            if revision is None

+            else {

+                "part_number": revision.part_master.part_number,

+                "revision": revision.revision,

+                "state": revision.state,

+            }

+        )

+    baselines: dict = {}

+    for baseline_id in sorted(payload["baseline_ids"]):

+        baseline = db.get(BomBaseline, baseline_id)

+        baselines[baseline_id] = (

+            None

+            if baseline is None

+            else {

+                "checksum": baseline.checksum,

+                "released_at": baseline.created_at.isoformat(),

+                "lines": {

+                    line.find_number: {"quantity": str(line.quantity), "unit": line.unit}

+                    for line in baseline.lines

+                },

+            }

+        )

+    return {"revisions": revisions, "baselines": baselines}

+

+

+def _diff(expected, actual, path: str = ""):

+    if isinstance(expected, dict) and isinstance(actual, dict):

+        for key in sorted(expected.keys() | actual.keys()):

+            yield from _diff(expected.get(key), actual.get(key), f"{path}.{key}" if path else key)

+    elif expected != actual:

+        yield {"path": path, "expected": expected, "actual": actual}

+

+

+def find_mismatches(

+    db: Session, delivery: IntegrationDelivery, cache: dict | None = None

+) -> list[dict] | None:

+    """보관된 projection과 현재 PLM 원본의 차이. projection이 없으면 None(미기록).

+

+    cache: 같은 payload(ERP·MES 쌍)는 현재 projection을 한 번만 만든다.

+    """

+    if delivery.projection is None:

+        return None

+    if cache is None:

+        current = build_projection(db, delivery.payload)

+    else:

+        if delivery.payload_hash not in cache:

+            cache[delivery.payload_hash] = build_projection(db, delivery.payload)

+        current = cache[delivery.payload_hash]

+    return [

+        item

+        for item in _diff(delivery.projection, current)

+        # 이후 다른 ECO로 Superseded 되는 것은 정상 경로다.

+        if not (

+            item["path"].endswith(".state")

+            and item["expected"] in LIVE_STATES

+            and item["actual"] in LIVE_STATES

+        )

+    ]

+

+

+def _new_delivery(db: Session, event_id: str, target: str, payload: dict) -> IntegrationDelivery:

+    delivery = IntegrationDelivery(

+        event_id=event_id,

+        event_type=RELEASE_EVENT,

+        target_system=target,

+        payload_hash=payload_digest(payload),

+        payload=payload,

+        attempts=0,

+    )

+    db.add(delivery)

+    return delivery

+

+

+def _find_delivery(db: Session, event_id: str, target: str) -> IntegrationDelivery | None:

+    return db.scalar(

+        select(IntegrationDelivery).where(

+            IntegrationDelivery.event_id == event_id,

+            IntegrationDelivery.target_system == target,

+        )

+    )

+

+

+def apply_release(event: dict) -> int:

+    payload = validate_release(event)

+    created = failures = 0

     with SessionLocal() as db:

-        for target in ("ERP", "MES"):

-            exists = db.scalar(

-                select(IntegrationDelivery.id).where(

-                    IntegrationDelivery.event_id == event["id"],

-                    IntegrationDelivery.target_system == target,

-                )

-            )

-            if exists:

+        for target in TARGETS:

+            delivery = _find_delivery(db, event["id"], target)

+            # APPLIED는 멱등 건너뜀. FAILED·REJECTED(현재 생성 경로 없음)는 재전달 시 재적용.

+            if delivery is not None and delivery.status == "APPLIED":

                 continue

-            db.add(

-                IntegrationDelivery(

-                    event_id=event["id"],

-                    event_type=event["type"],

-                    target_system=target,

-                    status="APPLIED",

-                    payload_hash=digest,

-                    payload=payload,

+            if delivery is None:

+                delivery = _new_delivery(db, event["id"], target, payload)

+            delivery.attempts += 1

+            try:

+                delivery.projection = build_projection(db, payload)

+                delivery.status = "APPLIED"

+                delivery.last_error = None

+            except Exception as exc:  # 원인 전문은 로그에만 남기고 기록에는 유형만 보관한다.

+                logger.exception("release projection build failed", extra={"target": target})

+                failures += 1

+                db.rollback()  # DB 오류 뒤에도 세션을 복구해 FAILED를 기록할 수 있게 한다.

+                delivery = _find_delivery(db, event["id"], target) or _new_delivery(

+                    db, event["id"], target, payload

                 )

-            )

+                delivery.attempts += 1

+                delivery.status = "FAILED"

+                delivery.last_error = type(exc).__name__

             try:

                 db.commit()

-                created += 1

+                created += delivery.status == "APPLIED"

             except IntegrityError:

                 db.rollback()

+    if failures:

+        raise RuntimeError("release projection failed")

     return created

 

 

+def reprocess_delivery(db: Session, event_id: str, target: str, *, actor: str, correlation_id: str):

+    """수동 재처리: Outbox 원본 payload로 대상 기록을 다시 만들어 적용한다."""

+    if target not in TARGETS:

+        raise DomainError("INVALID_TARGET", "Target system must be ERP or MES", status_code=422)

+    source = db.scalar(

+        select(OutboxEvent)

+        .where(OutboxEvent.aggregate_id == event_id, OutboxEvent.event_type == RELEASE_EVENT)

+        .order_by(OutboxEvent.created_at.desc())

+        .limit(1)

+    )

+    if source is None:

+        raise DomainError("EVENT_NOT_FOUND", "Release event was not found", status_code=404)

+    payload = validate_release(source.payload)

+    delivery = _find_delivery(db, event_id, target)

+    # 재처리는 기존 기록을 덮어쓰므로, 무엇을 덮었는지 감사 before에 남긴다(값이 아닌 경로만).

+    before = (

+        None

+        if delivery is None

+        else {

+            "status": delivery.status,

+            "attempts": delivery.attempts,

+            "payload_hash": delivery.payload_hash,

+            "mismatch_paths": [m["path"] for m in find_mismatches(db, delivery) or []],

+        }

+    )

+    if delivery is None:

+        delivery = _new_delivery(db, event_id, target, payload)

+    delivery.payload = payload

+    delivery.payload_hash = payload_digest(payload)

+    delivery.projection = build_projection(db, payload)

+    delivery.status = "APPLIED"

+    delivery.attempts += 1

+    delivery.last_error = None

+    add_audit(

+        db,

+        actor=actor,

+        action="integration.reprocessed",

+        entity_type="IntegrationDelivery",

+        entity_id=event_id,

+        correlation_id=correlation_id,

+        before=before,

+        after={"target_system": target, "status": "APPLIED", "attempts": delivery.attempts},

+        reason=f"Manual reprocess of {target} delivery",

+    )

+    db.commit()

+    return delivery

+

+

+def build_reconciliation(db: Session, limit: int = 200) -> dict:

+    # ponytail: 최근 limit개 이벤트만 대사한다(건수는 이 창 기준). 페이지 처리로 확장 가능.

+    release_events = db.scalars(

+        select(OutboxEvent)

+        .where(OutboxEvent.event_type == RELEASE_EVENT)

+        .order_by(OutboxEvent.created_at.desc())

+        .limit(limit)

+    ).all()

+    deliveries = db.scalars(

+        select(IntegrationDelivery)

+        .where(IntegrationDelivery.event_id.in_([e.aggregate_id for e in release_events]))

+        .order_by(IntegrationDelivery.received_at.desc())

+    ).all()

+    projection_cache: dict = {}

+    items: dict[str, dict] = {}

+

+    def row_for(event_id: str, event_type: str, payload_hash: str | None, received_at):

+        return items.setdefault(

+            event_id,

+            {

+                "event_id": event_id,

+                "event_type": event_type,

+                "payload_hash": payload_hash,

+                "targets": {},

+                "target_details": {},

+                "mismatches": {},

+                "received_at": received_at,

+            },

+        )

+

+    for delivery in deliveries:

+        item = row_for(

+            delivery.event_id, delivery.event_type, delivery.payload_hash, delivery.received_at

+        )

+        item["targets"][delivery.target_system] = delivery.status

+        item["target_details"][delivery.target_system] = {

+            "attempts": delivery.attempts,

+            "last_error": delivery.last_error,

+            "updated_at": delivery.updated_at,

+        }

+        item["mismatches"][delivery.target_system] = find_mismatches(

+            db, delivery, projection_cache

+        )

+    for event in release_events:

+        # CloudEvent id는 ECO id이고 Outbox 행 id와 다르므로 aggregate_id로 맞춘다.

+        row_for(event.aggregate_id, event.event_type, None, event.created_at)

+    rows = list(items.values())

+    for item in rows:

+        # projection이 없는 0012 이전 기록(None)은 검증 전이므로 완료로 세지 않는다.

+        item["reconciled"] = all(

+            item["targets"].get(target) == "APPLIED" and item["mismatches"].get(target) == []

+            for target in TARGETS

+        )

+    return {

+        "delivery_count": len(deliveries),

+        "event_count": len(rows),

+        "reconciled_count": sum(1 for item in rows if item["reconciled"]),

+        "pending_count": sum(1 for item in rows if not item["reconciled"]),

+        "failed_count": sum(1 for row in deliveries if row.status == "FAILED"),

+        "mismatch_count": sum(

+            len(found or []) for item in rows for found in item["mismatches"].values()

+        ),

+        "items": rows,

+    }

+

+

 async def consume_forever() -> None:

     import nats

     from nats.errors import TimeoutError as NatsTimeoutError

@@ -88,7 +312,7 @@ async def consume_forever() -> None:

                     logger.info("release projection applied", extra={"deliveries_created": created})

                 except Exception:

                     logger.exception("release projection failed")

-                    await message.nak()

+                    await retry_or_terminate(message)

     finally:

         await client.drain()

 

diff --git a/apps/api/src/axplm/main.py b/apps/api/src/axplm/main.py

index b615b61..f351566 100644

--- a/apps/api/src/axplm/main.py

+++ b/apps/api/src/axplm/main.py

@@ -5,18 +5,22 @@ import hashlib

 import io

 import json

 from contextlib import asynccontextmanager

-from datetime import UTC, datetime, timedelta

+from datetime import UTC, date, datetime, time, timedelta, timezone

+from urllib.parse import quote

 from uuid import uuid4

 

 from fastapi import Depends, FastAPI, Header, Query, Request, Response

-from sqlalchemy import false, or_, select

+from fastapi.responses import StreamingResponse

+from sqlalchemy import and_, exists, false, func, or_, select

 from sqlalchemy.exc import IntegrityError

-from sqlalchemy.orm import Session

+from sqlalchemy.orm import Session, aliased

 

 from .auth import Principal, get_principal, require_any_role, require_service_role

 from .config import get_settings

 from .database import Base, engine, get_db

 from .errors import DomainError, domain_error_handler

+from .file_policy import allowed_extensions, served_content_type, validate_file_type

+from .integration_adapter import build_reconciliation, reprocess_delivery

 from .models import (

     Approval,

     AuditEvent,

@@ -28,8 +32,6 @@ from .models import (

     EngineeringChange,

     FileUploadSession,

     FileVersion,

-    IntegrationDelivery,

-    OutboxEvent,

     ObjectRelation,

     PartMaster,

     PartRevision,

@@ -43,6 +45,8 @@ from .schemas import (

     ApprovalDecisionRequest,

     ApprovalInboxItem,

     ApprovalRead,

+    CheckoutForceRelease,

+    CheckoutRead,

     AuditRead,

     BomBaselineRead,

     BomLineCreate,

@@ -54,6 +58,7 @@ from .schemas import (

     ChangeRead,

     DigitalThreadRead,

     DocumentCreate,

+    DeliveryReprocess,

     DocumentRead,

     DocumentRevisionCreate,

     DocumentRevisionRead,

@@ -72,15 +77,19 @@ from .schemas import (

     SavedSearchCreate,

     SavedSearchRead,

     SearchRead,

+    SuggestRead,

     SiteCreate,

     SiteRead,

     TransitionRequest,

 )

 from .search import OpenSearchBackend, SearchUnavailable, get_search_backend

 from .services import (

+    active_checkout,

+    add_audit,

     add_bom_line,

     analyze_change_impact,

     as_etag,

+    checkout_document_revision,

     create_change,

     create_document,

     create_document_revision,

@@ -90,9 +99,11 @@ from .services import (

     create_revision,

     create_site,

     decide_approval,

+    ensure_upload_allowed_by_checkout,

     explode_bom,

     finalize_file_upload_session,

     find_idempotent_response,

+    release_document_checkout,

     remember_idempotent_response,

     transition_change,

     transition_document_revision,

@@ -104,6 +115,10 @@ from .storage import ObjectStorage, get_object_storage

 settings = get_settings()

 

 

+KST = timezone(timedelta(hours=9))

+SAVED_SEARCH_LIMIT = 50

+

+

 @asynccontextmanager

 async def lifespan(_: FastAPI):

     if settings.auto_create_schema:

@@ -853,6 +868,9 @@ def post_file_upload_session(

         marker in payload.file_name for marker in ("/", "\\", "\x00")

     ):

         raise DomainError("INVALID_FILE_NAME", "File name must not contain a path", status_code=422)

+    allowed = allowed_extensions(settings.allowed_file_extensions)

+    validate_file_type(payload.file_name, payload.content_type, allowed)

+    ensure_upload_allowed_by_checkout(revision, principal.user_id)

     session_id = new_id()

     object_key = f"quarantine/{revision.document_id}/{revision.id}/{session_id}/{payload.file_name}"

     expires_delta = timedelta(minutes=settings.upload_session_minutes)

@@ -901,6 +919,7 @@ async def put_file_upload_content(

         raise DomainError(

             "UPLOAD_SESSION_FORBIDDEN", "Upload session belongs to another user", status_code=403

         )

+    ensure_upload_allowed_by_checkout(revision, principal.user_id)

     if upload.status != "AWAITING_UPLOAD":

         raise DomainError(

             "UPLOAD_SESSION_FINALIZED", "Upload session is already finalized", status_code=409

@@ -1037,6 +1056,171 @@ def list_file_versions(

     )

 

 

+FAILED_UPLOAD_STATES = {"INFECTED", "ERROR", "EXPIRED"}

+

+

+@app.get(

+    "/api/v1/document-revisions/{revision_id}/upload-sessions/failed",

+    response_model=list[FileUploadRead],

+    tags=["documents"],

+)

+def list_failed_upload_sessions(

+    revision_id: str,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(get_principal),

+) -> list[dict]:

+    """감염·오류·만료 세션. 세션 단건 조회와 같이 비관리자는 본인 세션만 본다."""

+    revision = get_document_revision_or_404(db, revision_id)

+    enforce_document_scope(principal, revision.document)

+    now = datetime.now(UTC)

+    # 실패 조건을 SQL에서 먼저 걸러야 최근 성공 세션이 많아도 오래된 실패가 limit에 밀려나지 않는다.

+    query = select(FileUploadSession).where(

+        FileUploadSession.document_revision_id == revision_id,

+        or_(

+            FileUploadSession.status.in_(FAILED_UPLOAD_STATES),

+            (FileUploadSession.status == "AWAITING_UPLOAD") & (FileUploadSession.expires_at <= now),

+        ),

+    )

+    if "admin" not in principal.roles:

+        query = query.where(FileUploadSession.created_by == principal.user_id)

+    failed = []

+    for upload in db.scalars(query.order_by(FileUploadSession.created_at.desc()).limit(20)):

+        rendered = FileUploadRead.model_validate(upload).model_dump(mode="json")

+        if upload.status == "AWAITING_UPLOAD":

+            rendered["status"] = "EXPIRED"  # 스캐너가 아직 정리하지 않은 만료 세션

+        failed.append(rendered)

+    return failed

+

+

+@app.get("/api/v1/file-versions/{file_version_id}/content", tags=["documents"])

+def download_file_version(

+    file_version_id: str,

+    request: Request,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(get_principal),

+    storage: ObjectStorage = Depends(get_object_storage),

+) -> StreamingResponse:

+    file_version = db.get(FileVersion, file_version_id)

+    if file_version is None:

+        raise DomainError("FILE_VERSION_NOT_FOUND", "File version was not found", status_code=404)

+    enforce_document_scope(principal, file_version.document_revision.document)

+    if file_version.scan_status != "CLEAN" or not file_version.object_key.startswith("documents/"):

+        raise DomainError(

+            "FILE_NOT_CLEAN", "Only clean controlled files can be downloaded", status_code=409

+        )

+    add_audit(

+        db,

+        actor=principal.user_id,

+        action="file_version.downloaded",

+        entity_type="FileVersion",

+        entity_id=file_version.id,

+        after={"sha256": file_version.sha256, "version": file_version.version},

+        correlation_id=correlation_id(request),

+    )

+    db.commit()

+    return StreamingResponse(

+        storage.iter_object(file_version.object_key),

+        media_type=served_content_type(file_version.file_name),

+        headers={

+            "Content-Disposition": (

+                f"attachment; filename*=UTF-8''{quote(file_version.file_name, safe='')}"

+            ),

+            "X-Content-Type-Options": "nosniff",

+            "Content-Security-Policy": "sandbox; default-src 'none'",

+        },

+    )

+

+

+def _checkout_view(revision: DocumentRevision, principal: Principal) -> dict:

+    holder = active_checkout(revision)

+    return {

+        "revision_id": revision.id,

+        "state": revision.state,

+        "checked_out_by": holder,

+        "checked_out_at": revision.checked_out_at if holder else None,

+        "expires_at": revision.checkout_expires_at if holder else None,

+        "held_by_me": holder is not None and holder == principal.user_id,

+        "can_force_release": holder is not None and "admin" in principal.roles,

+    }

+

+

+@app.get(

+    "/api/v1/document-revisions/{revision_id}/checkout",

+    response_model=CheckoutRead,

+    tags=["documents"],

+)

+def get_document_checkout(

+    revision_id: str,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(get_principal),

+) -> dict:

+    revision = get_document_revision_or_404(db, revision_id)

+    enforce_document_scope(principal, revision.document)

+    return _checkout_view(revision, principal)

+

+

+@app.post(

+    "/api/v1/document-revisions/{revision_id}/checkout",

+    response_model=CheckoutRead,

+    tags=["documents"],

+)

+def post_document_checkout(

+    revision_id: str,

+    request: Request,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(require_any_role("designer", "quality")),

+) -> dict:

+    revision = get_document_revision_or_404(db, revision_id)

+    enforce_document_scope(principal, revision.document)

+    checkout_document_revision(

+        db, revision, actor=principal.user_id, correlation_id=correlation_id(request)

+    )

+    return _checkout_view(revision, principal)

+

+

+@app.post(

+    "/api/v1/document-revisions/{revision_id}/checkin",

+    response_model=CheckoutRead,

+    tags=["documents"],

+)

+def post_document_checkin(

+    revision_id: str,

+    request: Request,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(require_any_role("designer", "quality")),

+) -> dict:

+    revision = get_document_revision_or_404(db, revision_id)

+    enforce_document_scope(principal, revision.document)

+    release_document_checkout(

+        db, revision, actor=principal.user_id, correlation_id=correlation_id(request)

+    )

+    return _checkout_view(revision, principal)

+

+

+@app.post(

+    "/api/v1/document-revisions/{revision_id}/checkout/force-release",

+    response_model=CheckoutRead,

+    tags=["documents"],

+)

+def post_document_checkout_force_release(

+    revision_id: str,

+    payload: CheckoutForceRelease,

+    request: Request,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(require_any_role("admin")),

+) -> dict:

+    revision = get_document_revision_or_404(db, revision_id)

+    enforce_document_scope(principal, revision.document)

+    release_document_checkout(

+        db,

+        revision,

+        actor=principal.user_id,

+        correlation_id=correlation_id(request),

+        force_reason=payload.reason,

+    )

+    return _checkout_view(revision, principal)

+

+

 @app.post(

     "/api/v1/document-revisions/{revision_id}/transitions",

     response_model=DocumentRevisionRead,

@@ -1412,10 +1596,31 @@ def search_parts(

     limit: int = Query(default=25, ge=1, le=100),

     object_type: str | None = Query(default=None, pattern=r"^(PartMaster|Document)$"),

     classification: str | None = Query(default=None, min_length=1, max_length=50),

+    state: str | None = Query(

+        default=None, pattern=r"^(InWork|Review|Released|Superseded|Obsolete)$"

+    ),

+    site_id: str | None = Query(default=None, min_length=1, max_length=36),

+    project_id: str | None = Query(default=None, min_length=1, max_length=100),

+    updated_from: date | None = Query(default=None),

+    updated_to: date | None = Query(default=None),

     db: Session = Depends(get_db),

     principal: Principal = Depends(get_principal),

     search_backend: OpenSearchBackend | None = Depends(get_search_backend),

 ) -> dict:

+    if updated_from and updated_to and updated_from > updated_to:

+        raise DomainError(

+            "INVALID_DATE_RANGE", "updated_from must not be after updated_to", status_code=422

+        )

+    # 수정일은 KST(+09:00) 하루 기준이다. DB 비교는 UTC로 환산해 한다.

+    start = (

+        datetime.combine(updated_from, time.min, tzinfo=KST).astimezone(UTC)

+        if updated_from

+        else None

+    )

+    end = (

+        datetime.combine(updated_to, time.max, tzinfo=KST).astimezone(UTC) if updated_to else None

+    )

+

     def render(record: PartMaster | Document) -> dict:

         if isinstance(record, PartMaster):

             return {

@@ -1437,27 +1642,76 @@ def search_parts(

             "project_id": record.project_id,

         }

 

+    def revision_filter(model, revision_model, fk):

+        """State and update date apply to the latest revision (by created_at)."""

+        if state is None and start is None and end is None:

+            return None

+        newer = aliased(revision_model)

+        conditions = [

+            fk == model.id,

+            ~exists()

+            .where(

+                getattr(newer, fk.key) == model.id,

+                or_(

+                    newer.created_at > revision_model.created_at,

+                    and_(

+                        newer.created_at == revision_model.created_at,

+                        newer.id > revision_model.id,

+                    ),

+                ),

+            )

+            .correlate(model, revision_model),

+        ]

+        if state is not None:

+            conditions.append(revision_model.state == state)

+        if start is not None:

+            conditions.append(revision_model.updated_at >= start)

+        if end is not None:

+            conditions.append(revision_model.updated_at <= end)

+        return exists().where(*conditions)

+

+    def passing_ids(model, revision_model, fk, ids: list[str]) -> set[str]:

+        """One query per type: ids whose records satisfy the revision filter."""

+        clause = revision_filter(model, revision_model, fk)

+        if clause is None or not ids:

+            return set(ids)

+        return set(db.scalars(select(model.id).where(model.id.in_(ids), clause)).all())

+

+    has_extra = any(v is not None for v in (state, site_id, project_id, start, end))

     if search_backend is not None:

         try:

+            is_admin = "admin" in principal.roles

+            site_scope = None if is_admin else set(principal.site_ids)

+            if site_id is not None:

+                site_scope = {site_id} if site_scope is None else site_scope & {site_id}

+            # ponytail: state/date/project post-filtered in DB (wider fetch); index to push down

             hits = search_backend.search(

                 q,

-                site_ids=None if "admin" in principal.roles else set(principal.site_ids),

-                project_ids=None if "admin" in principal.roles else set(principal.project_ids),

+                site_ids=site_scope,

+                project_ids=None if is_admin else set(principal.project_ids),

                 object_type=object_type,

                 classification=classification,

-                limit=limit * 2,

+                limit=limit * (5 if has_extra else 2),

             )

-            items = []

+            part_ids = [h.object_id for h in hits if h.object_type == "PartMaster"]

+            document_ids = [h.object_id for h in hits if h.object_type == "Document"]

+            parts = {

+                r.id: r for r in db.scalars(select(PartMaster).where(PartMaster.id.in_(part_ids)))

+            }

+            documents = {

+                r.id: r for r in db.scalars(select(Document).where(Document.id.in_(document_ids)))

+            }

+            in_scope: dict[str, PartMaster | Document] = {}

             for hit in hits:

-                record = (

-                    db.get(PartMaster, hit.object_id)

-                    if hit.object_type == "PartMaster"

-                    else db.get(Document, hit.object_id)

-                    if hit.object_type == "Document"

-                    else None

+                record = (parts if hit.object_type == "PartMaster" else documents).get(

+                    hit.object_id

                 )

                 if record is None:

                     continue

+                if site_id is not None and record.site_id != site_id:

+                    continue

+                if project_id is not None and record.project_id != project_id:

+                    continue

                 try:

                     if isinstance(record, PartMaster):

                         enforce_part_scope(principal, record)

@@ -1465,9 +1719,25 @@ def search_parts(

                         enforce_document_scope(principal, record)

                 except DomainError:

                     continue

-                items.append(render(record))

-                if len(items) == limit:

-                    break

+                in_scope[record.id] = record

+            if has_extra:

+                allowed = passing_ids(

+                    PartMaster,

+                    PartRevision,

+                    PartRevision.part_master_id,

+                    [i for i in in_scope if i in parts],

+                ) | passing_ids(

+                    Document,

+                    DocumentRevision,

+                    DocumentRevision.document_id,

+                    [i for i in in_scope if i in documents],

+                )

+            else:

+                allowed = set(in_scope)

+            items = []

+            for hit in hits:

+                if hit.object_id in allowed and len(items) < limit:

+                    items.append(render(in_scope[hit.object_id]))

             return {"items": items, "mode": "opensearch"}

         except SearchUnavailable:

             search_mode = "degraded-database"

@@ -1489,8 +1759,6 @@ def search_parts(

     )

     if object_type == "Document":

         part_statement = part_statement.where(false())

-    if classification is not None:

-        part_statement = part_statement.where(PartMaster.classification == classification)

     document_statement = (

         select(Document)

         .where(

@@ -1505,36 +1773,77 @@ def search_parts(

     if object_type == "PartMaster":

         document_statement = document_statement.where(false())

     if classification is not None:

+        part_statement = part_statement.where(PartMaster.classification == classification)

         document_statement = document_statement.where(Document.classification == classification)

-    if "admin" not in principal.roles:

-        part_statement = (

-            part_statement.where(PartMaster.site_id.in_(principal.site_ids))

-            if principal.site_ids

-            else part_statement.where(false())

-        )

-        document_statement = (

-            document_statement.where(Document.site_id.in_(principal.site_ids))

-            if principal.site_ids

-            else document_statement.where(false())

+    if site_id is not None:

+        part_statement = part_statement.where(PartMaster.site_id == site_id)

+        document_statement = document_statement.where(Document.site_id == site_id)

+    if project_id is not None:

+        part_statement = part_statement.where(PartMaster.project_id == project_id)

+        document_statement = document_statement.where(Document.project_id == project_id)

+    part_clause = revision_filter(PartMaster, PartRevision, PartRevision.part_master_id)

+    if part_clause is not None:

+        part_statement = part_statement.where(part_clause)

+    document_clause = revision_filter(Document, DocumentRevision, DocumentRevision.document_id)

+    if document_clause is not None:

+        document_statement = document_statement.where(document_clause)

+    part_statement = scope_statement(part_statement, PartMaster, principal)

+    document_statement = scope_statement(document_statement, Document, principal)

+    records = [*db.scalars(part_statement).all(), *db.scalars(document_statement).all()]

+    return {"items": [render(record) for record in records[:limit]], "mode": search_mode}

+

+

+def scope_statement(statement, model, principal: Principal):

+    """Restrict a PartMaster/Document query to the principal's site/project scope."""

+    if "admin" in principal.roles:

+        return statement

+    if not principal.site_ids:

+        return statement.where(false())

+    statement = statement.where(model.site_id.in_(principal.site_ids))

+    if principal.project_ids:

+        return statement.where(

+            or_(model.project_id.is_(None), model.project_id.in_(principal.project_ids))

         )

-        if principal.project_ids:

-            part_statement = part_statement.where(

-                or_(

-                    PartMaster.project_id.is_(None),

-                    PartMaster.project_id.in_(principal.project_ids),

-                )

-            )

-            document_statement = document_statement.where(

+    return statement.where(model.project_id.is_(None))

+

+

+@app.get("/api/v1/search/suggest", response_model=SuggestRead, tags=["search"])

+def suggest_records(

+    q: str = Query(min_length=2, max_length=100),

+    limit: int = Query(default=8, ge=1, le=20),

+    object_type: str | None = Query(default=None, pattern=r"^(PartMaster|Document)$"),

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(get_principal),

+) -> dict:

+    # ponytail: DB prefix match on number/title; swap to OpenSearch completion suggester at volume

+    if len(q.strip()) < 2:

+        raise DomainError("QUERY_TOO_SHORT", "q must have at least 2 characters", status_code=422)

+    escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

+    prefix = f"{escaped}%"

+    items: list[dict] = []

+    for model, number_col, title_col, kind in (

+        (PartMaster, PartMaster.part_number, PartMaster.name, "PartMaster"),

+        (Document, Document.document_number, Document.title, "Document"),

+    ):

+        if object_type not in (None, kind):

+            continue

+        statement = (

+            select(model)

+            .where(

                 or_(

-                    Document.project_id.is_(None),

-                    Document.project_id.in_(principal.project_ids),

+                    number_col.ilike(prefix, escape="\\"),

+                    title_col.ilike(prefix, escape="\\"),

                 )

             )

-        else:

-            part_statement = part_statement.where(PartMaster.project_id.is_(None))

-            document_statement = document_statement.where(Document.project_id.is_(None))

-    records = [*db.scalars(part_statement).all(), *db.scalars(document_statement).all()]

-    return {"items": [render(record) for record in records[:limit]], "mode": search_mode}

+            .order_by(number_col)

+            .limit(limit)

+        )

+        for record in db.scalars(scope_statement(statement, model, principal)).all():

+            number = record.part_number if kind == "PartMaster" else record.document_number

+            title = record.name if kind == "PartMaster" else record.title

+            items.append({"object_type": kind, "id": record.id, "number": number, "title": title})

+    items.sort(key=lambda item: item["number"])

+    return {"items": items[:limit]}

 

 

 @app.get("/api/v1/search/saved", response_model=list[SavedSearchRead], tags=["search"])

@@ -1556,14 +1865,21 @@ def create_saved_search(

     db: Session = Depends(get_db),

     principal: Principal = Depends(get_principal),

 ) -> SavedSearch:

+    # ponytail: 동시 요청이면 한도를 약간 넘을 수 있다(소프트 한도). 엄격히 하려면 사용자 행 잠금.

+    owned = db.scalar(

+        select(func.count()).where(SavedSearch.owner_id == principal.user_id)

+    )

+    if owned >= SAVED_SEARCH_LIMIT:

+        raise DomainError(

+            "SAVED_SEARCH_LIMIT",

+            f"At most {SAVED_SEARCH_LIMIT} saved searches are allowed",

+            status_code=409,

+        )

     saved = SavedSearch(

         owner_id=principal.user_id,

         name=payload.name.strip(),

         query=payload.query.strip(),

-        filters={

-            "object_type": payload.filters.get("object_type"),

-            "classification": payload.filters.get("classification"),

-        },

+        filters=payload.filters,

     )

     db.add(saved)

     try:

@@ -1613,59 +1929,34 @@ def get_audit_events(

 

 @app.get("/api/v1/integrations/reconciliation", tags=["integrations"])

 def get_integration_reconciliation(

+    limit: int = Query(default=200, ge=1, le=1000),

     db: Session = Depends(get_db),

     _: Principal = Depends(require_any_role("admin", "auditor")),

 ) -> dict:

-    release_events = db.scalars(

-        select(OutboxEvent)

-        .where(OutboxEvent.event_type == "com.axplm.product.released.v1")

-        .order_by(OutboxEvent.created_at.desc())

-    ).all()

-    rows = db.execute(

-        select(

-            IntegrationDelivery.event_id,

-            IntegrationDelivery.event_type,

-            IntegrationDelivery.target_system,

-            IntegrationDelivery.status,

-            IntegrationDelivery.payload_hash,

-            IntegrationDelivery.received_at,

-        ).order_by(IntegrationDelivery.received_at.desc())

-    ).all()

-    targets: dict[str, dict] = {}

-    for row in rows:

-        item = targets.setdefault(

-            row.event_id,

-            {

-                "event_id": row.event_id,

-                "event_type": row.event_type,

-                "payload_hash": row.payload_hash,

-                "targets": {},

-                "received_at": row.received_at,

-            },

-        )

-        item["targets"][row.target_system] = row.status

-    for event in release_events:

-        targets.setdefault(

-            event.id,

-            {

-                "event_id": event.id,

-                "event_type": event.event_type,

-                "payload_hash": None,

-                "targets": {},

-                "received_at": event.created_at,

-            },

-        )

-    deliveries = list(targets.values())

-    for item in deliveries:

-        item["reconciled"] = (

-            item["targets"].get("ERP") == "APPLIED" and item["targets"].get("MES") == "APPLIED"

-        )

+    # auditor는 감사 목적상 사업장 범위 없이 전사 대사 결과를 읽기 전용으로 본다(결정 2026-12-10).

+    return build_reconciliation(db, limit)

+

+

+@app.post("/api/v1/integrations/deliveries/{event_id}/reprocess", tags=["integrations"])

+def post_integration_reprocess(

+    event_id: str,

+    payload: DeliveryReprocess,

+    request: Request,

+    db: Session = Depends(get_db),

+    principal: Principal = Depends(require_any_role("admin")),

+) -> dict:

+    delivery = reprocess_delivery(

+        db,

+        event_id,

+        payload.target_system,

+        actor=principal.user_id,

+        correlation_id=correlation_id(request),

+    )

     return {

-        "delivery_count": len(rows),

-        "event_count": len(deliveries),

-        "reconciled_count": sum(1 for item in deliveries if item["reconciled"]),

-        "pending_count": sum(1 for item in deliveries if not item["reconciled"]),

-        "items": deliveries,

+        "event_id": delivery.event_id,

+        "target_system": delivery.target_system,

+        "status": delivery.status,

+        "attempts": delivery.attempts,

     }

 

 

diff --git a/apps/api/src/axplm/models.py b/apps/api/src/axplm/models.py

index 99e1484..557d87f 100644

--- a/apps/api/src/axplm/models.py

+++ b/apps/api/src/axplm/models.py

@@ -143,6 +143,11 @@ class DocumentRevision(Base):

     created_by: Mapped[str] = mapped_column(String(200), nullable=False)

     updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

     updated_by: Mapped[str] = mapped_column(String(200), nullable=False)

+    checked_out_by: Mapped[str | None] = mapped_column(String(200), nullable=True)

+    checked_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

+    checkout_expires_at: Mapped[datetime | None] = mapped_column(

+        DateTime(timezone=True), nullable=True

+    )

 

     document: Mapped[Document] = relationship(back_populates="revisions")

     files: Mapped[list[FileVersion]] = relationship(

@@ -363,6 +368,13 @@ class IntegrationDelivery(Base):

     payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)

     payload: Mapped[dict] = mapped_column(JSON, nullable=False)

     received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

+    # 적용 시점에 모의 ERP/MES가 PLM 원본에서 읽어 보관한 업무 필드. 0012 이전 기록은 None.

+    projection: Mapped[dict | None] = mapped_column(JSON, nullable=True)

+    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

+    last_error: Mapped[str | None] = mapped_column(String(200), nullable=True)

+    updated_at: Mapped[datetime] = mapped_column(

+        DateTime(timezone=True), default=utc_now, onupdate=utc_now

+    )

 

 

 class IdempotencyRecord(Base):

diff --git a/apps/api/src/axplm/nats_retry.py b/apps/api/src/axplm/nats_retry.py

new file mode 100644

index 0000000..5509da2

--- /dev/null

+++ b/apps/api/src/axplm/nats_retry.py

@@ -0,0 +1,25 @@

+from __future__ import annotations

+

+import logging

+

+MAX_DELIVERIES = 5

+

+logger = logging.getLogger(__name__)

+

+

+async def retry_or_terminate(message, max_deliveries: int = MAX_DELIVERIES) -> bool:

+    """실패한 메시지를 지연을 두고 재전달하되, 한도에 이르면 term()으로 멈춘다.

+

+    True면 종료(term)했다는 뜻이다.

+    ponytail: 서버 max_deliver·DLQ는 B-PC에서 설정. 영구 실패 메시지가 무한 재전달되는 것을 막는다.

+    """

+    try:

+        delivered = message.metadata.num_delivered

+        if delivered >= max_deliveries:

+            logger.error("message terminated after %s deliveries", delivered)

+            await message.term()

+            return True

+        await message.nak(delay=min(30, 2**delivered))

+    except Exception:  # 소비 루프가 settle 실패로 죽지 않게 한다.

+        logger.exception("could not settle failed message")

+    return False

diff --git a/apps/api/src/axplm/schemas.py b/apps/api/src/axplm/schemas.py

index d4f9ed5..92f9898 100644

--- a/apps/api/src/axplm/schemas.py

+++ b/apps/api/src/axplm/schemas.py

@@ -1,6 +1,7 @@

-from datetime import datetime

+from datetime import date, datetime

 from decimal import Decimal

 from enum import StrEnum

+from typing import Literal

 

 from pydantic import BaseModel, ConfigDict, Field, model_validator

 

@@ -235,6 +236,20 @@ class FileUploadRead(OrmModel):

     upload_url: str | None = None

 

 

+class CheckoutRead(BaseModel):

+    revision_id: str

+    state: str

+    checked_out_by: str | None

+    checked_out_at: datetime | None

+    expires_at: datetime | None

+    held_by_me: bool

+    can_force_release: bool

+

+

+class CheckoutForceRelease(BaseModel):

+    reason: str = Field(min_length=3, max_length=500)

+

+

 class FileScanResult(BaseModel):

     status: str = Field(pattern=r"^(CLEAN|INFECTED|ERROR)$")

     observed_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")

@@ -412,6 +427,32 @@ class SearchRead(BaseModel):

     mode: str

 

 

+class SuggestItem(BaseModel):

+    object_type: str

+    id: str

+    number: str

+    title: str

+

+

+class SuggestRead(BaseModel):

+    items: list[SuggestItem]

+

+

+SAVED_SEARCH_FILTER_KEYS = (

+    "object_type",

+    "classification",

+    "state",

+    "site_id",

+    "project_id",

+    "updated_from",

+    "updated_to",

+)

+

+

+FILTER_MAX_LENGTH = {"classification": 50, "site_id": 36}

+FILTER_MAX_LENGTH = {k: FILTER_MAX_LENGTH.get(k, 100) for k in SAVED_SEARCH_FILTER_KEYS}

+

+

 class SavedSearchCreate(BaseModel):

     name: str = Field(min_length=1, max_length=100)

     query: str = Field(min_length=2, max_length=200)

@@ -421,6 +462,23 @@ class SavedSearchCreate(BaseModel):

     def nonblank_values(self):

         if not self.name.strip() or len(self.query.strip()) < 2:

             raise ValueError("name and query must contain nonblank text")

+        clean: dict[str, str | None] = {}

+        for key in SAVED_SEARCH_FILTER_KEYS:

+            value = (self.filters.get(key) or "").strip() or None

+            if value is not None:

+                if len(value) > FILTER_MAX_LENGTH[key]:

+                    raise ValueError(f"filter {key} is too long")

+                if key == "object_type" and value not in {"PartMaster", "Document"}:

+                    raise ValueError("invalid object_type filter")

+                if key == "state" and value not in {s.value for s in PartState}:

+                    raise ValueError("invalid state filter")

+                if key in {"updated_from", "updated_to"}:

+                    value = date.fromisoformat(value).isoformat()

+            clean[key] = value

+        start, stop = clean["updated_from"], clean["updated_to"]

+        if start and stop and start > stop:

+            raise ValueError("updated_from must not be after updated_to")

+        self.filters = clean

         return self

 

 

@@ -460,3 +518,7 @@ class ErrorBody(BaseModel):

     message: str

     details: dict = Field(default_factory=dict)

     correlation_id: str

+

+

+class DeliveryReprocess(BaseModel):

+    target_system: Literal["ERP", "MES"]

diff --git a/apps/api/src/axplm/search_indexer.py b/apps/api/src/axplm/search_indexer.py

index dd409e9..8d7c391 100644

--- a/apps/api/src/axplm/search_indexer.py

+++ b/apps/api/src/axplm/search_indexer.py

@@ -10,6 +10,7 @@ from sqlalchemy import select

 from .config import get_settings

 from .database import SessionLocal

 from .models import Document, PartMaster

+from .nats_retry import retry_or_terminate

 from .search import OpenSearchBackend

 

 logger = logging.getLogger(__name__)

@@ -87,7 +88,7 @@ async def consume_forever(backend: OpenSearchBackend) -> None:

                     await message.ack()

                 except Exception:

                     logger.exception("search indexing failed")

-                    await message.nak()

+                    await retry_or_terminate(message)

     finally:

         await client.drain()

 

diff --git a/apps/api/src/axplm/services.py b/apps/api/src/axplm/services.py

index 4af2a66..93c26eb 100644

--- a/apps/api/src/axplm/services.py

+++ b/apps/api/src/axplm/services.py

@@ -2,7 +2,7 @@ from __future__ import annotations

 

 import hashlib

 import json

-from datetime import UTC, datetime

+from datetime import UTC, datetime, timedelta

 from decimal import Decimal

 

 from sqlalchemy import func, or_, select

@@ -744,6 +744,17 @@ def finalize_file_upload_session(

     file_version = None

     if payload.status == "CLEAN":

         revision = upload_session.document_revision

+        holder = active_checkout(revision)

+        if holder is not None and holder != upload_session.created_by:

+            # 업로드 시작 뒤에 다른 사용자가 체크아웃했다면 새 파일 버전을 만들지 않는다.

+            upload_session.status = "ERROR"

+            upload_session.error = "Document revision was checked out by another user"

+            db.commit()

+            raise DomainError(

+                "DOCUMENT_CHECKED_OUT",

+                "Document revision is checked out by another user",

+                status_code=409,

+            )

         if revision.state == "Released":

             raise DomainError(

                 "RELEASED_DOCUMENT_IMMUTABLE",

@@ -842,11 +853,16 @@ def transition_document_revision(

             previous.version += 1

             previous.updated_at = utc_now()

             previous.updated_by = actor

-    before = {"state": revision.state, "version": revision.version}

+    before = {

+        "state": revision.state,

+        "version": revision.version,

+        "checked_out_by": active_checkout(revision),

+    }

     revision.state = target

     revision.version += 1

     revision.updated_at = utc_now()

     revision.updated_by = actor

+    _clear_checkout(revision)  # 상태가 바뀌면 작업 중 잠금은 의미가 없으므로 자동 해제한다.

     add_audit(

         db,

         actor=actor,

@@ -862,6 +878,105 @@ def transition_document_revision(

     return revision

 

 

+def _aware(value: datetime) -> datetime:

+    return value.replace(tzinfo=UTC) if value.tzinfo is None else value

+

+

+def active_checkout(revision: DocumentRevision) -> str | None:

+    """만료되지 않은 체크아웃 보유자. 만료 잠금은 별도 작업 없이 읽는 시점에 무시한다."""

+    if not revision.checked_out_by or revision.checkout_expires_at is None:

+        return None

+    if _aware(revision.checkout_expires_at) <= utc_now():

+        return None

+    return revision.checked_out_by

+

+

+def _clear_checkout(revision: DocumentRevision) -> None:

+    revision.checked_out_by = None

+    revision.checked_out_at = None

+    revision.checkout_expires_at = None

+

+

+def ensure_upload_allowed_by_checkout(revision: DocumentRevision, user_id: str) -> None:

+    holder = active_checkout(revision)

+    if holder is not None and holder != user_id:

+        raise DomainError(

+            "DOCUMENT_CHECKED_OUT",

+            "Document revision is checked out by another user",

+            status_code=409,

+        )

+

+

+def checkout_document_revision(

+    db: Session, revision: DocumentRevision, *, actor: str, correlation_id: str

+) -> DocumentRevision:

+    if revision.state != "InWork":

+        raise DomainError(

+            "CHECKOUT_NOT_ALLOWED",

+            "Only InWork document revisions can be checked out",

+            status_code=409,

+        )

+    db.refresh(revision, with_for_update=True)  # 동시 체크아웃 경합을 행 잠금으로 직렬화한다.

+    ensure_upload_allowed_by_checkout(revision, actor)

+    if active_checkout(revision) == actor:

+        return revision  # 이미 본인 잠금이면 만료를 연장하지 않는다(잠금 독점 방지).

+    now = utc_now()

+    revision.checked_out_by = actor

+    revision.checked_out_at = now

+    revision.checkout_expires_at = now + timedelta(hours=get_settings().checkout_hours)

+    add_audit(

+        db,

+        actor=actor,

+        action="document_revision.checked_out",

+        entity_type="DocumentRevision",

+        entity_id=revision.id,

+        after={"checkout_expires_at": revision.checkout_expires_at.isoformat()},

+        correlation_id=correlation_id,

+    )

+    db.commit()

+    return revision

+

+

+def release_document_checkout(

+    db: Session,

+    revision: DocumentRevision,

+    *,

+    actor: str,

+    correlation_id: str,

+    force_reason: str | None = None,

+) -> DocumentRevision:

+    """본인 체크인, 또는 force_reason을 준 관리자 강제 해제(역할 확인은 라우트에서)."""

+    db.refresh(revision, with_for_update=True)

+    holder = active_checkout(revision)

+    if holder is None:

+        raise DomainError(

+            "NOT_CHECKED_OUT", "Document revision is not checked out", status_code=409

+        )

+    if force_reason is None and holder != actor:

+        raise DomainError(

+            "DOCUMENT_CHECKED_OUT",

+            "Document revision is checked out by another user",

+            status_code=409,

+        )

+    _clear_checkout(revision)

+    add_audit(

+        db,

+        actor=actor,

+        action=(

+            "document_revision.checkout_force_released"

+            if force_reason is not None

+            else "document_revision.checked_in"

+        ),

+        entity_type="DocumentRevision",

+        entity_id=revision.id,

+        before={"checked_out_by": holder},

+        reason=force_reason,

+        correlation_id=correlation_id,

+    )

+    db.commit()

+    return revision

+

+

 def create_change(

     db: Session, payload: ChangeCreate, *, actor: str, correlation_id: str

 ) -> EngineeringChange:

diff --git a/apps/api/tests/conftest.py b/apps/api/tests/conftest.py

index 59f886f..704431e 100644

--- a/apps/api/tests/conftest.py

+++ b/apps/api/tests/conftest.py

@@ -1,6 +1,6 @@

 import os

 

-os.environ["AXPLM_DATABASE_URL"] = "sqlite:///./test_axplm.db"

+os.environ["AXPLM_DATABASE_URL"] = "sqlite://"

 os.environ["AXPLM_AUTH_MODE"] = "development"

 os.environ["AXPLM_AI_ENABLED"] = "false"

 

@@ -21,12 +21,18 @@ class FakeObjectStorage:

         return f"http://object-storage.test/{object_key}?signature=test"

 

 

-@pytest.fixture(autouse=True)

-def clean_database():

-    Base.metadata.drop_all(bind=engine)

+@pytest.fixture(scope="session", autouse=True)

+def schema():

     Base.metadata.create_all(bind=engine)

     yield

-    Base.metadata.drop_all(bind=engine)

+

+

+@pytest.fixture(autouse=True)

+def clean_database(schema):

+    yield

+    with engine.begin() as connection:

+        for table in reversed(Base.metadata.sorted_tables):

+            connection.execute(table.delete())

 

 

 @pytest.fixture

diff --git a/apps/api/tests/test_file_control.py b/apps/api/tests/test_file_control.py

new file mode 100644

index 0000000..59964cc

--- /dev/null

+++ b/apps/api/tests/test_file_control.py

@@ -0,0 +1,457 @@

+from datetime import timedelta

+from urllib.parse import quote

+

+import pytest

+from sqlalchemy import select

+

+from axplm.database import SessionLocal

+from axplm.main import app

+from axplm.models import AuditEvent, DocumentRevision, FileUploadSession, FileVersion, utc_now

+from axplm.storage import get_object_storage

+

+SCANNER = {"X-User-ID": "scanner-worker", "X-Roles": "file_scanner"}

+

+

+class MemoryStorage:

+    def __init__(self):

+        self.objects = {}

+

+    def presigned_put(self, object_key, expires):

+        return f"http://object-storage.test/{object_key}"

+

+    def iter_object(self, object_key):

+        yield self.objects[object_key]

+

+

+@pytest.fixture

+def storage(client):

+    memory = MemoryStorage()

+    app.dependency_overrides[get_object_storage] = lambda: memory

+    return memory

+

+

+@pytest.fixture

+def scoped(client, admin_headers):

+    """사이트 A 문서 리비전과 그 사이트 범위의 설계자 두 명, 범위 밖 사용자."""

+    site = client.post(

+        "/api/v1/sites", headers=admin_headers, json={"code": "FC", "name": "File Site"}

+    ).json()

+    document = client.post(

+        "/api/v1/documents",

+        headers=admin_headers,

+        json={

+            "document_number": "FC-1",

+            "title": "File control",

+            "classification": "DRAWING",

+            "site_id": site["id"],

+        },

+    ).json()

+    revision = client.post(

+        f"/api/v1/documents/{document['id']}/revisions",

+        headers=admin_headers,

+        json={"revision": "A"},

+    ).json()

+

+    def user(name, site_id=site["id"]):

+        return {"X-User-ID": name, "X-Roles": "designer", "X-Site-IDs": site_id}

+

+    return {

+        "document": document,

+        "revision": revision,

+        "alice": user("alice"),

+        "bob": user("bob"),

+        "outsider": user("eve", "OTHER-SITE"),

+    }

+

+

+def start_upload(client, headers, revision_id, file_name="part.step", content_type="model/step"):

+    return client.post(

+        f"/api/v1/document-revisions/{revision_id}/upload-sessions",

+        headers=headers,

+        json={

+            "file_name": file_name,

+            "expected_sha256": "b" * 64,

+            "expected_size_bytes": 4,

+            "content_type": content_type,

+        },

+    )

+

+

+def scan(client, upload, status, document_id, revision_id):

+    body = {"status": status, "observed_sha256": "b" * 64, "observed_size_bytes": 4}

+    if status == "CLEAN":

+        body["promoted_object_key"] = (

+            f"documents/{document_id}/{revision_id}/{upload['id']}/{upload['file_name']}"

+        )

+    else:

+        body["error"] = "EICAR-Test-Signature"

+    return client.post(

+        f"/api/v1/file-upload-sessions/{upload['id']}/scan-result", headers=SCANNER, json=body

+    )

+

+

+@pytest.mark.parametrize(

+    ("file_name", "content_type", "code"),

+    [

+        ("tool.exe", "application/octet-stream", "FILE_TYPE_NOT_ALLOWED"),

+        ("README", "text/plain", "FILE_TYPE_NOT_ALLOWED"),

+        (".pdf", "application/pdf", "FILE_TYPE_NOT_ALLOWED"),

+        ("drawing.exe.pdf", "application/pdf", "FILE_TYPE_NOT_ALLOWED"),

+        ("drawing.pdf", "image/png", "FILE_TYPE_MISMATCH"),

+        ("a\u202etxt.pdf", "application/pdf", "INVALID_FILE_NAME"),

+        ("a\nb.pdf", "application/pdf", "INVALID_FILE_NAME"),

+        ("a:b.pdf", "application/pdf", "INVALID_FILE_NAME"),

+        ("e\u0301.pdf", "application/pdf", "INVALID_FILE_NAME"),

+    ],

+)

+def test_upload_rejects_disallowed_or_disguised_types(

+    client, scoped, file_name, content_type, code

+):

+    response = start_upload(

+        client, scoped["alice"], scoped["revision"]["id"], file_name, content_type

+    )

+

+    assert response.status_code == 422

+    assert response.json()["code"] == code

+

+

+@pytest.mark.parametrize(

+    ("file_name", "content_type"),

+    [

+        ("spec.v2.PDF", "application/pdf"),

+        ("model.dwg", "application/octet-stream"),

+        ("notes.txt", "text/plain; charset=utf-8"),

+        ("acme.com.pdf", "application/pdf"),

+        ("run.sh.csv", "text/csv"),

+    ],

+)

+def test_upload_accepts_allowed_types(client, scoped, file_name, content_type):

+    response = start_upload(

+        client, scoped["alice"], scoped["revision"]["id"], file_name, content_type

+    )

+

+    assert response.status_code == 201, response.text

+

+

+def test_download_streams_clean_file_in_scope_and_audits(client, scoped, storage):

+    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]

+    upload = start_upload(client, scoped["alice"], revision_id, "도면 A.step").json()

+    file_version = scan(client, upload, "CLEAN", document_id, revision_id).json()["file_version"]

+    storage.objects[file_version["object_key"]] = b"STEP"

+    path = f"/api/v1/file-versions/{file_version['id']}/content"

+

+    response = client.get(path, headers=scoped["bob"])

+

+    assert response.status_code == 200

+    assert response.content == b"STEP"

+    assert response.headers["content-disposition"] == (

+        f"attachment; filename*=UTF-8''{quote('도면 A.step', safe='')}"

+    )

+    assert response.headers["x-content-type-options"] == "nosniff"

+    assert response.headers["content-security-policy"] == "sandbox; default-src 'none'"

+    assert client.get(path, headers=scoped["outsider"]).status_code == 404

+    assert (

+        client.get("/api/v1/file-versions/nope/content", headers=scoped["bob"]).status_code == 404

+    )

+    with SessionLocal() as db:

+        audit = db.scalar(select(AuditEvent).where(AuditEvent.action == "file_version.downloaded"))

+        assert audit.actor == "bob"

+        assert audit.entity_id == file_version["id"]

+

+

+def test_download_refuses_non_clean_file(client, scoped, storage):

+    with SessionLocal() as db:

+        version = FileVersion(

+            document_revision_id=scoped["revision"]["id"],

+            version=1,

+            file_name="bad.step",

+            object_key="quarantine/bad.step",

+            sha256="c" * 64,

+            size_bytes=4,

+            content_type="model/step",

+            scan_status="INFECTED",

+            created_by="legacy-import",

+        )

+        db.add(version)

+        db.commit()

+        version_id = version.id

+

+    response = client.get(f"/api/v1/file-versions/{version_id}/content", headers=scoped["alice"])

+

+    assert response.status_code == 409

+    assert response.json()["code"] == "FILE_NOT_CLEAN"

+

+

+def test_failed_upload_sessions_show_infected_error_and_expired_for_owner(client, scoped):

+    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]

+    infected = start_upload(client, scoped["alice"], revision_id).json()

+    scan(client, infected, "INFECTED", document_id, revision_id)

+    broken = start_upload(client, scoped["alice"], revision_id).json()

+    mismatch = client.post(

+        f"/api/v1/file-upload-sessions/{broken['id']}/scan-result",

+        headers=SCANNER,

+        json={

+            "status": "CLEAN",

+            "observed_sha256": "f" * 64,

+            "observed_size_bytes": 4,

+            "promoted_object_key": "documents/x",

+        },

+    )

+    assert mismatch.status_code == 422

+    stale = start_upload(client, scoped["alice"], revision_id).json()

+    start_upload(client, scoped["alice"], revision_id)  # 아직 유효한 세션은 실패 목록에 없다

+    with SessionLocal() as db:

+        db.get(FileUploadSession, stale["id"]).expires_at = utc_now() - timedelta(minutes=1)

+        db.commit()

+    path = f"/api/v1/document-revisions/{revision_id}/upload-sessions/failed"

+

+    owned = {item["id"]: item for item in client.get(path, headers=scoped["alice"]).json()}

+

+    assert {owned[infected["id"]]["status"], owned[broken["id"]]["status"]} == {

+        "INFECTED",

+        "ERROR",

+    }

+    assert owned[stale["id"]]["status"] == "EXPIRED"

+    assert len(owned) == 3

+    assert client.get(path, headers=scoped["bob"]).json() == []  # 남의 세션은 보이지 않음

+    assert client.get(path, headers=scoped["outsider"]).status_code == 404

+

+

+def test_checkout_blocks_other_uploaders_until_checkin(client, scoped):

+    revision_id = scoped["revision"]["id"]

+    base = f"/api/v1/document-revisions/{revision_id}"

+

+    held = client.post(f"{base}/checkout", headers=scoped["alice"])

+    assert held.status_code == 200, held.text

+    assert held.json()["held_by_me"] is True

+    viewed = client.get(f"{base}/checkout", headers=scoped["bob"]).json()

+    assert viewed["checked_out_by"] == "alice"

+    assert viewed["held_by_me"] is False

+    assert viewed["can_force_release"] is False

+

+    blocked = start_upload(client, scoped["bob"], revision_id)

+    assert blocked.status_code == 409

+    assert blocked.json()["code"] == "DOCUMENT_CHECKED_OUT"

+    assert client.post(f"{base}/checkout", headers=scoped["bob"]).status_code == 409

+    assert client.post(f"{base}/checkin", headers=scoped["bob"]).status_code == 409

+    assert start_upload(client, scoped["alice"], revision_id).status_code == 201

+

+    assert client.post(f"{base}/checkin", headers=scoped["alice"]).status_code == 200

+    assert start_upload(client, scoped["bob"], revision_id).status_code == 201

+    assert client.post(f"{base}/checkin", headers=scoped["alice"]).json()["code"] == (

+        "NOT_CHECKED_OUT"

+    )

+

+

+def test_checkout_blocks_content_put_for_existing_session(client, scoped, storage):

+    revision_id = scoped["revision"]["id"]

+    bob_upload = start_upload(client, scoped["bob"], revision_id).json()

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

+

+    response = client.put(

+        f"/api/v1/file-upload-sessions/{bob_upload['id']}/content",

+        headers=scoped["bob"],

+        content=b"STEP",

+    )

+

+    assert response.status_code == 409

+    assert response.json()["code"] == "DOCUMENT_CHECKED_OUT"

+

+

+def test_admin_force_release_requires_reason_and_is_audited(client, scoped, admin_headers):

+    base = f"/api/v1/document-revisions/{scoped['revision']['id']}"

+    client.post(f"{base}/checkout", headers=scoped["alice"])

+    assert client.get(f"{base}/checkout", headers=admin_headers).json()["can_force_release"]

+

+    denied = client.post(

+        f"{base}/checkout/force-release", headers=scoped["bob"], json={"reason": "need it"}

+    )

+    assert denied.status_code == 403

+    no_reason = client.post(f"{base}/checkout/force-release", headers=admin_headers, json={})

+    assert no_reason.status_code == 422

+    released = client.post(

+        f"{base}/checkout/force-release", headers=admin_headers, json={"reason": "alice on leave"}

+    )

+

+    assert released.status_code == 200

+    assert released.json()["checked_out_by"] is None

+    with SessionLocal() as db:

+        audit = db.scalar(

+            select(AuditEvent).where(

+                AuditEvent.action == "document_revision.checkout_force_released"

+            )

+        )

+        assert audit.reason == "alice on leave"

+        assert audit.before == {"checked_out_by": "alice"}

+

+

+def test_expired_checkout_no_longer_blocks(client, scoped):

+    revision_id = scoped["revision"]["id"]

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

+    with SessionLocal() as db:

+        db.get(DocumentRevision, revision_id).checkout_expires_at = utc_now() - timedelta(seconds=1)

+        db.commit()

+

+    assert start_upload(client, scoped["bob"], revision_id).status_code == 201

+    checkout = client.get(

+        f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["bob"]

+    ).json()

+    assert checkout["checked_out_by"] is None

+    assert client.post(

+        f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["bob"]

+    ).json()["held_by_me"]

+

+

+def test_transition_releases_checkout_and_only_inwork_can_be_checked_out(

+    client, scoped, admin_headers

+):

+    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]

+    base = f"/api/v1/document-revisions/{revision_id}"

+    upload = start_upload(client, scoped["alice"], revision_id).json()

+    scan(client, upload, "CLEAN", document_id, revision_id)

+    client.post(f"{base}/checkout", headers=scoped["alice"])

+

+    review = client.post(

+        f"{base}/transitions",

+        headers={**admin_headers, "If-Match": '"1"'},  # 잠금은 ETag를 바꾸지 않는다

+        json={"target_state": "Review", "reason": "ready for review"},

+    )

+

+    assert review.status_code == 200, review.text

+    assert client.get(f"{base}/checkout", headers=scoped["bob"]).json()["checked_out_by"] is None

+    not_inwork = client.post(f"{base}/checkout", headers=scoped["alice"])

+    assert not_inwork.status_code == 409

+    assert not_inwork.json()["code"] == "CHECKOUT_NOT_ALLOWED"

+

+

+def test_download_content_type_comes_from_extension_not_declared_value(client, scoped, storage):

+    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]

+    upload = start_upload(

+        client, scoped["alice"], revision_id, "spec.pdf", "application/octet-stream"

+    ).json()

+    version = scan(client, upload, "CLEAN", document_id, revision_id).json()["file_version"]

+    storage.objects[version["object_key"]] = b"<html>"

+

+    response = client.get(f"/api/v1/file-versions/{version['id']}/content", headers=scoped["bob"])

+

+    assert response.headers["content-type"].startswith("application/pdf")

+

+

+def test_failed_uploads_are_not_pushed_out_by_newer_sessions(client, scoped):

+    revision_id = scoped["revision"]["id"]

+    document_id = scoped["document"]["id"]

+    infected = start_upload(client, scoped["alice"], revision_id).json()

+    scan(client, infected, "INFECTED", document_id, revision_id)

+    with SessionLocal() as db:

+        for index in range(60):  # limit보다 많은 최근 진행 중 세션

+            db.add(

+                FileUploadSession(

+                    document_revision_id=revision_id,

+                    file_name=f"new-{index}.step",

+                    object_key=f"quarantine/new-{index}",

+                    expected_sha256="b" * 64,

+                    expected_size_bytes=4,

+                    content_type="model/step",

+                    status="AWAITING_UPLOAD",

+                    expires_at=utc_now() + timedelta(minutes=10),

+                    created_by="alice",

+                )

+            )

+        db.commit()

+

+    failed = client.get(

+        f"/api/v1/document-revisions/{revision_id}/upload-sessions/failed", headers=scoped["alice"]

+    ).json()

+

+    assert [item["id"] for item in failed] == [infected["id"]]

+

+

+def test_lock_taken_after_session_creation_blocks_finalize(client, scoped):

+    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]

+    upload = start_upload(client, scoped["bob"], revision_id).json()

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

+

+    response = scan(client, upload, "CLEAN", document_id, revision_id)

+

+    assert response.status_code == 409

+    assert response.json()["code"] == "DOCUMENT_CHECKED_OUT"

+    files = client.get(f"/api/v1/document-revisions/{revision_id}/files", headers=scoped["alice"])

+    assert files.json() == []

+    with SessionLocal() as db:

+        assert db.get(FileUploadSession, upload["id"]).status == "ERROR"

+

+

+def test_repeat_checkout_by_holder_does_not_extend_expiry(client, scoped):

+    revision_id = scoped["revision"]["id"]

+    path = f"/api/v1/document-revisions/{revision_id}/checkout"

+    first = client.post(path, headers=scoped["alice"]).json()["expires_at"]

+

+    second = client.post(path, headers=scoped["alice"])

+

+    assert second.status_code == 200

+    assert second.json()["expires_at"].rstrip("Z") == first.rstrip("Z")  # SQLite는 tz를 잃는다

+    with SessionLocal() as db:

+        actions = db.scalars(

+            select(AuditEvent.action).where(AuditEvent.action == "document_revision.checked_out")

+        ).all()

+        assert len(actions) == 1

+

+

+def test_force_release_respects_document_scope(client, scoped, admin_headers):

+    revision_id = scoped["revision"]["id"]

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

+

+    response = client.post(

+        f"/api/v1/document-revisions/{revision_id}/checkout/force-release",

+        headers=admin_headers,

+        json={"reason": "admin override"},

+    )

+

+    assert response.status_code == 200

+

+

+def test_scanner_waits_while_another_user_holds_the_lock_then_completes(client, scoped):

+    import hashlib

+

+    from axplm.file_scanner import ScanObservation, process_once

+

+    content = b"data"

+    digest = hashlib.sha256(content).hexdigest()

+    revision_id = scoped["revision"]["id"]

+    upload = client.post(

+        f"/api/v1/document-revisions/{revision_id}/upload-sessions",

+        headers=scoped["bob"],

+        json={

+            "file_name": "part.step",

+            "expected_sha256": digest,

+            "expected_size_bytes": len(content),

+            "content_type": "model/step",

+        },

+    ).json()

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

+

+    class Storage(MemoryStorage):

+        def __init__(self):

+            super().__init__()

+            self.objects = {upload["object_key"]: content}

+            self.copies = []

+

+        def copy_object(self, source_key, destination_key):

+            self.copies.append((source_key, destination_key))

+

+        def remove_object(self, object_key):

+            self.objects.pop(object_key)

+

+    class Scanner:

+        def scan(self, chunks):

+            return ScanObservation("CLEAN", digest, len(content))

+

+    storage = Storage()

+    assert process_once(storage, Scanner()) == (0, 0)

+    assert storage.copies == []  # 승격 복사 없음

+    assert upload["object_key"] in storage.objects  # 일시 잠금이므로 원본 유지

+    client.post(f"/api/v1/document-revisions/{revision_id}/checkin", headers=scoped["alice"])

+    assert process_once(storage, Scanner()) == (1, 0)  # 잠금 해제 뒤 재시도로 완료

+    assert len(storage.copies) == 1

+    with SessionLocal() as db:

+        assert db.get(FileUploadSession, upload["id"]).status == "CLEAN"

diff --git a/apps/api/tests/test_integration_reconciliation.py b/apps/api/tests/test_integration_reconciliation.py

new file mode 100644

index 0000000..77bdbae

--- /dev/null

+++ b/apps/api/tests/test_integration_reconciliation.py

@@ -0,0 +1,224 @@

+import copy

+

+import pytest

+from sqlalchemy import select

+from test_redline import add_line, make_part, release

+

+from axplm import integration_adapter

+from axplm.database import SessionLocal

+from axplm.models import AuditEvent, BomBaseline, IntegrationDelivery, OutboxEvent, PartRevision

+

+

+def released_event(client, headers):

+    """업무 API로 ECO를 릴리스해 만든 Outbox 릴리스 이벤트(CloudEvent)를 돌려준다."""

+    _, child = make_part(client, headers, "INT-CHILD")

+    _, asm = make_part(client, headers, "INT-ASM")

+    add_line(client, headers, asm, child, "0010")

+    release(client, headers, asm, "ECO-INT-1")

+    with SessionLocal() as db:

+        outbox = db.scalar(

+            select(OutboxEvent).where(OutboxEvent.event_type == integration_adapter.RELEASE_EVENT)

+        )

+        return dict(outbox.payload), asm["id"]

+

+

+def reconciliation(client, headers):

+    response = client.get("/api/v1/integrations/reconciliation", headers=headers)

+    assert response.status_code == 200, response.text

+    return response.json()

+

+

+def test_release_is_applied_to_both_targets_with_projection(client, admin_headers):

+    event, _ = released_event(client, admin_headers)

+

+    assert integration_adapter.apply_release(event) == 2

+    assert integration_adapter.apply_release(event) == 0  # 멱등

+

+    result = reconciliation(client, admin_headers)

+    assert result["event_count"] == 1  # Outbox 행이 별도 미수신 이벤트로 중복 집계되지 않는다

+    assert result["reconciled_count"] == 1

+    assert result["failed_count"] == 0

+    assert result["mismatch_count"] == 0

+    item = result["items"][0]

+    assert item["targets"] == {"ERP": "APPLIED", "MES": "APPLIED"}

+    assert item["target_details"]["ERP"]["attempts"] == 1

+

+

+def test_projection_failure_is_recorded_per_target_and_retried(client, admin_headers, monkeypatch):

+    event, _ = released_event(client, admin_headers)

+    monkeypatch.setattr(

+        integration_adapter,

+        "build_projection",

+        lambda db, payload: (_ for _ in ()).throw(ConnectionError("secret-host:5432 refused")),

+    )

+

+    with pytest.raises(RuntimeError):

+        integration_adapter.apply_release(event)

+

+    result = reconciliation(client, admin_headers)

+    item = result["items"][0]

+    assert item["targets"] == {"ERP": "FAILED", "MES": "FAILED"}

+    assert (

+        item["target_details"]["ERP"]["last_error"] == "ConnectionError"

+    )  # 원인 전문은 저장 안 함

+    assert "secret-host" not in str(result)

+    assert result["failed_count"] == 2

+    assert result["reconciled_count"] == 0

+

+    monkeypatch.undo()

+    assert integration_adapter.apply_release(event) == 2  # 재전달 시 FAILED를 다시 적용

+    again = reconciliation(client, admin_headers)

+    assert again["failed_count"] == 0

+    assert again["items"][0]["target_details"]["ERP"]["attempts"] == 2

+

+

+def test_db_error_during_projection_still_records_failed(client, admin_headers, monkeypatch):

+    event, _ = released_event(client, admin_headers)

+

+    def broken(db, payload):  # flush 단계 IntegrityError로 세션을 rollback 필요 상태로 만든다.

+        db.add(

+            IntegrationDelivery(

+                event_id=event["id"],

+                event_type=integration_adapter.RELEASE_EVENT,

+                target_system="ERP",

+                payload_hash="x",

+                payload={},

+            )

+        )

+        db.flush()

+

+    monkeypatch.setattr(integration_adapter, "build_projection", broken)

+    with pytest.raises(RuntimeError):

+        integration_adapter.apply_release(event)

+

+    item = reconciliation(client, admin_headers)["items"][0]

+    assert item["targets"] == {"ERP": "FAILED", "MES": "FAILED"}

+    assert item["target_details"]["ERP"]["last_error"] == "IntegrityError"

+

+

+def test_mismatches_are_reported_per_field(client, admin_headers):

+    event, revision_id = released_event(client, admin_headers)

+    integration_adapter.apply_release(event)

+    with SessionLocal() as db:

+        delivery = db.scalar(

+            select(IntegrationDelivery).where(IntegrationDelivery.target_system == "MES")

+        )

+        projection = copy.deepcopy(delivery.projection)

+        baseline_id = next(iter(projection["baselines"]))

+        projection["baselines"][baseline_id]["checksum"] = "tampered"

+        projection["revisions"][revision_id]["part_number"] = "OTHER"

+        projection["baselines"][baseline_id]["lines"]["0010"]["quantity"] = "99"

+        delivery.projection = projection

+        db.commit()

+

+    result = reconciliation(client, admin_headers)

+    found = {m["path"]: m for m in result["items"][0]["mismatches"]["MES"]}

+

+    assert result["mismatch_count"] == 3

+    assert result["items"][0]["mismatches"]["ERP"] == []

+    assert result["items"][0]["reconciled"] is False

+    assert found[f"baselines.{baseline_id}.checksum"]["expected"] == "tampered"

+    assert found[f"revisions.{revision_id}.part_number"]["expected"] == "OTHER"

+    assert found[f"baselines.{baseline_id}.lines.0010.quantity"]["expected"] == "99"

+

+

+def test_superseded_state_is_not_a_mismatch_but_other_states_are(client, admin_headers):

+    event, revision_id = released_event(client, admin_headers)

+    integration_adapter.apply_release(event)

+

+    with SessionLocal() as db:

+        db.get(PartRevision, revision_id).state = "Superseded"

+        db.commit()

+    assert reconciliation(client, admin_headers)["mismatch_count"] == 0

+

+    with SessionLocal() as db:

+        db.get(PartRevision, revision_id).state = "Draft"

+        db.commit()

+    result = reconciliation(client, admin_headers)

+    assert [m["path"] for m in result["items"][0]["mismatches"]["ERP"]] == [

+        f"revisions.{revision_id}.state"

+    ]

+

+

+def test_legacy_delivery_without_projection_is_unverified_not_mismatched(client, admin_headers):

+    event, _ = released_event(client, admin_headers)

+    integration_adapter.apply_release(event)

+    with SessionLocal() as db:

+        for delivery in db.scalars(select(IntegrationDelivery)):

+            delivery.projection = None

+        db.commit()

+

+    result = reconciliation(client, admin_headers)

+

+    assert result["mismatch_count"] == 0

+    assert result["items"][0]["mismatches"] == {"ERP": None, "MES": None}

+    assert result["items"][0]["reconciled"] is False  # 검증 전이라 완료로 세지 않음

+    assert result["reconciled_count"] == 0

+

+

+def test_manual_reprocess_resyncs_target_audits_and_is_admin_only(client, admin_headers):

+    event, _ = released_event(client, admin_headers)

+    integration_adapter.apply_release(event)

+    with SessionLocal() as db:

+        delivery = db.scalar(

+            select(IntegrationDelivery).where(IntegrationDelivery.target_system == "ERP")

+        )

+        delivery.status = "FAILED"

+        delivery.last_error = "TimeoutError"

+        projection = copy.deepcopy(delivery.projection)

+        baseline_id = next(iter(projection["baselines"]))

+        projection["baselines"][baseline_id]["checksum"] = "stale"

+        delivery.projection = projection

+        db.commit()

+    path = f"/api/v1/integrations/deliveries/{event['id']}/reprocess"

+

+    denied = client.post(

+        path,

+        headers={"X-User-ID": "auditor", "X-Roles": "auditor"},

+        json={"target_system": "ERP"},

+    )

+    assert denied.status_code == 403

+    invalid = client.post(path, headers=admin_headers, json={"target_system": "SAP"})

+    assert invalid.status_code == 422

+    unknown = client.post(

+        "/api/v1/integrations/deliveries/nope/reprocess",

+        headers=admin_headers,

+        json={"target_system": "ERP"},

+    )

+    assert unknown.status_code == 404

+

+    first = client.post(path, headers=admin_headers, json={"target_system": "ERP"})

+    second = client.post(path, headers=admin_headers, json={"target_system": "ERP"})

+

+    assert first.status_code == 200, first.text

+    assert first.json()["status"] == "APPLIED"

+    assert second.json()["status"] == "APPLIED"

+    result = reconciliation(client, admin_headers)

+    assert result["failed_count"] == 0

+    assert result["mismatch_count"] == 0

+    assert result["items"][0]["reconciled"] is True

+    with SessionLocal() as db:

+        actions = db.scalars(

+            select(AuditEvent.action).where(AuditEvent.action == "integration.reprocessed")

+        ).all()

+        assert len(actions) == 2

+        first_audit = db.scalar(

+            select(AuditEvent)

+            .where(AuditEvent.action == "integration.reprocessed")

+            .order_by(AuditEvent.created_at)

+        )

+        assert first_audit.before["status"] == "FAILED"

+        assert first_audit.before["mismatch_paths"] == [f"baselines.{baseline_id}.checksum"]

+        assert db.scalar(select(BomBaseline.id)) is not None

+

+

+def test_auditor_reads_company_wide_reconciliation_and_limit_bounds_window(client, admin_headers):

+    event, _ = released_event(client, admin_headers)

+    integration_adapter.apply_release(event)

+    auditor = {"X-User-ID": "aud", "X-Roles": "auditor", "X-Site-IDs": "SOME-OTHER-SITE"}

+

+    assert reconciliation(client, auditor)["event_count"] == 1  # 사업장과 무관하게 전사 조회

+    designer = {"X-User-ID": "d", "X-Roles": "designer"}

+    assert client.get("/api/v1/integrations/reconciliation", headers=designer).status_code == 403

+    bad = client.get("/api/v1/integrations/reconciliation?limit=0", headers=auditor)

+    assert bad.status_code == 422

diff --git a/apps/api/tests/test_nats_retry.py b/apps/api/tests/test_nats_retry.py

new file mode 100644

index 0000000..b1d98a0

--- /dev/null

+++ b/apps/api/tests/test_nats_retry.py

@@ -0,0 +1,26 @@

+import asyncio

+from types import SimpleNamespace

+

+from axplm.nats_retry import MAX_DELIVERIES, retry_or_terminate

+

+

+class FakeMessage:

+    def __init__(self, delivered):

+        self.metadata = SimpleNamespace(num_delivered=delivered)

+        self.calls = []

+

+    async def nak(self, delay=None):

+        self.calls.append(("nak", delay))

+

+    async def term(self):

+        self.calls.append(("term", None))

+

+

+def test_failed_message_is_retried_with_backoff_then_terminated():

+    first = FakeMessage(1)

+    assert asyncio.run(retry_or_terminate(first)) is False

+    assert first.calls == [("nak", 2)]

+    last = FakeMessage(MAX_DELIVERIES)

+    assert asyncio.run(retry_or_terminate(last)) is True

+    assert last.calls == [("term", None)]

+    assert asyncio.run(retry_or_terminate(FakeMessage(4))) is False

diff --git a/apps/api/tests/test_search.py b/apps/api/tests/test_search.py

index 1ce6f2f..97a5793 100644

--- a/apps/api/tests/test_search.py

+++ b/apps/api/tests/test_search.py

@@ -185,3 +185,222 @@ def test_part_creation_queues_search_projection_event(client, admin_headers, mon

         assert event is not None

         assert event.aggregate_id == response.json()["id"]

         assert event.payload["data"]["number"] == "INDEX-100"

+

+

+def _site(client, headers, code):

+    return client.post("/api/v1/sites", headers=headers, json={"code": code, "name": code}).json()

+

+

+def _part(client, headers, number, site_id, name="Filter sample", project_id=None):

+    response = client.post(

+        "/api/v1/parts",

+        headers=headers,

+        json={

+            "part_number": number,

+            "name": name,

+            "classification": "PCB",

+            "site_id": site_id,

+            "project_id": project_id,

+        },

+    )

+    assert response.status_code == 201, response.text

+    part = response.json()

+    revision = client.post(

+        f"/api/v1/parts/{part['id']}/revisions", headers=headers, json={"revision": "A"}

+    )

+    assert revision.status_code == 201, revision.text

+    return part

+

+

+def _set_revision(part_id, **values):

+    from axplm.models import PartRevision

+

+    with SessionLocal() as db:

+        revisions = select(PartRevision).where(PartRevision.part_master_id == part_id)

+        for revision in db.scalars(revisions):

+            for key, value in values.items():

+                setattr(revision, key, value)

+        db.commit()

+

+

+def test_search_filters_state_site_project_and_date(client, admin_headers):

+    from datetime import UTC, datetime

+

+    site_a = _site(client, admin_headers, "FA")

+    site_b = _site(client, admin_headers, "FB")

+    released = _part(client, admin_headers, "FLT-1", site_a["id"], project_id="PRJ-1")

+    _part(client, admin_headers, "FLT-2", site_b["id"])

+    _set_revision(released["id"], state="Released", updated_at=datetime(2026, 3, 10, tzinfo=UTC))

+

+    def numbers(query):

+        response = client.get(f"/api/v1/search?q=Filter&{query}", headers=admin_headers)

+        assert response.status_code == 200, response.text

+        return sorted(item["number"] for item in response.json()["items"])

+

+    assert numbers("") == ["FLT-1", "FLT-2"]

+    assert numbers("state=Released") == ["FLT-1"]

+    assert numbers("state=Review") == []

+    assert numbers(f"site_id={site_b['id']}") == ["FLT-2"]

+    assert numbers("project_id=PRJ-1") == ["FLT-1"]

+    assert numbers("updated_from=2026-03-10&updated_to=2026-03-10") == ["FLT-1"]

+    assert numbers("updated_from=2026-03-11&state=Released") == []

+    assert numbers("updated_to=2026-03-09&state=Released") == []

+    bogus = client.get("/api/v1/search?q=Filter&state=Bogus", headers=admin_headers)

+    assert bogus.status_code == 422

+    inverted = client.get(

+        "/api/v1/search?q=Filter&updated_from=2026-04-01&updated_to=2026-03-01",

+        headers=admin_headers,

+    )

+    assert inverted.status_code == 422

+

+

+def test_search_site_filter_cannot_widen_scope(client, admin_headers):

+    site_a = _site(client, admin_headers, "WA")

+    site_b = _site(client, admin_headers, "WB")

+    _part(client, admin_headers, "WIDE-A", site_a["id"])

+    _part(client, admin_headers, "WIDE-B", site_b["id"])

+    headers = {"X-User-ID": "wa", "X-Roles": "designer", "X-Site-IDs": site_a["id"]}

+    response = client.get(f"/api/v1/search?q=Filter&site_id={site_b['id']}", headers=headers)

+    assert response.status_code == 200

+    assert response.json()["items"] == []

+

+

+def test_search_opensearch_hits_are_post_filtered_by_state(client, admin_headers):

+    site = _site(client, admin_headers, "OS")

+    released = _part(client, admin_headers, "OSF-1", site["id"])

+    draft = _part(client, admin_headers, "OSF-2", site["id"])

+    _set_revision(released["id"], state="Released")

+

+    class FakeBackend:

+        def search(self, *args, **kwargs):

+            return [SearchHit("PartMaster", draft["id"]), SearchHit("PartMaster", released["id"])]

+

+    app.dependency_overrides[get_search_backend] = lambda: FakeBackend()

+    try:

+        response = client.get("/api/v1/search?q=Filter&state=Released", headers=admin_headers)

+    finally:

+        app.dependency_overrides.pop(get_search_backend, None)

+    assert [item["number"] for item in response.json()["items"]] == ["OSF-1"]

+

+

+def test_suggest_matches_prefix_within_scope(client, admin_headers):

+    site_a = _site(client, admin_headers, "SGA")

+    site_b = _site(client, admin_headers, "SGB")

+    _part(client, admin_headers, "SUG-100", site_a["id"], name="Power board")

+    _part(client, admin_headers, "SUG-200", site_b["id"], name="Power hidden")

+    _part(client, admin_headers, "XSUG-300", site_a["id"], name="Other")

+    client.post(

+        "/api/v1/documents",

+        headers=admin_headers,

+        json={

+            "document_number": "SUG-DOC",

+            "title": "Power spec",

+            "classification": "SPECIFICATION",

+            "site_id": site_a["id"],

+        },

+    )

+    headers = {"X-User-ID": "sga", "X-Roles": "designer", "X-Site-IDs": site_a["id"]}

+    response = client.get("/api/v1/search/suggest?q=SUG", headers=headers)

+    assert response.status_code == 200

+    assert [i["number"] for i in response.json()["items"]] == ["SUG-100", "SUG-DOC"]

+    by_title = client.get("/api/v1/search/suggest?q=Power", headers=headers).json()["items"]

+    assert [i["number"] for i in by_title] == ["SUG-100", "SUG-DOC"]

+    only_docs = client.get("/api/v1/search/suggest?q=SUG&object_type=Document", headers=headers)

+    assert [i["number"] for i in only_docs.json()["items"]] == ["SUG-DOC"]

+    assert client.get("/api/v1/search/suggest?q=S", headers=headers).status_code == 422

+    assert client.get("/api/v1/search/suggest?q=%25%25", headers=headers).json()["items"] == []

+    nosite = {"X-User-ID": "none", "X-Roles": "designer"}

+    assert client.get("/api/v1/search/suggest?q=SUG", headers=nosite).json()["items"] == []

+

+

+def test_saved_search_keeps_all_filters_and_rejects_invalid(client, admin_headers):

+    filters = {

+        "object_type": "Document",

+        "classification": "SPECIFICATION",

+        "state": "Released",

+        "site_id": "S1",

+        "project_id": "P1",

+        "updated_from": "2026-01-01",

+        "updated_to": "2026-02-01",

+        "ignored": "x",

+    }

+    created = client.post(

+        "/api/v1/search/saved",

+        headers=admin_headers,

+        json={"name": "all", "query": "spec", "filters": filters},

+    )

+    assert created.status_code == 201

+    saved = created.json()["filters"]

+    assert saved["state"] == "Released" and saved["updated_to"] == "2026-02-01"

+    assert "ignored" not in saved

+    for bad in ({"state": "Bogus"}, {"updated_from": "not-a-date"}, {"object_type": "X"}):

+        response = client.post(

+            "/api/v1/search/saved",

+            headers=admin_headers,

+            json={"name": "bad", "query": "spec", "filters": bad},

+        )

+        assert response.status_code == 422

+

+

+def test_state_filter_uses_latest_revision_only(client, admin_headers):

+    site = _site(client, admin_headers, "LR")

+    part = _part(client, admin_headers, "LATEST-1", site["id"])

+    second = client.post(

+        f"/api/v1/parts/{part['id']}/revisions", headers=admin_headers, json={"revision": "B"}

+    )

+    assert second.status_code == 201

+    from axplm.models import PartRevision

+

+    with SessionLocal() as db:

+        old = db.scalar(

+            select(PartRevision).where(

+                PartRevision.part_master_id == part["id"], PartRevision.revision == "A"

+            )

+        )

+        old.state = "Released"

+        db.commit()  # Rev B stays InWork and is the latest

+

+    def numbers(state):

+        response = client.get(f"/api/v1/search?q=Filter&state={state}", headers=admin_headers)

+        return [item["number"] for item in response.json()["items"]]

+

+    assert numbers("InWork") == ["LATEST-1"]

+    assert numbers("Released") == []

+

+

+def test_date_filter_uses_kst_day_boundaries(client, admin_headers):

+    from datetime import UTC, datetime

+

+    site = _site(client, admin_headers, "KS")

+    early = _part(client, admin_headers, "KST-EARLY", site["id"])

+    late = _part(client, admin_headers, "KST-LATE", site["id"])

+    # 03-09 16:00Z = 03-10 01:00 KST ; 03-10 15:30Z = 03-11 00:30 KST

+    _set_revision(early["id"], updated_at=datetime(2026, 3, 9, 16, 0, tzinfo=UTC))

+    _set_revision(late["id"], updated_at=datetime(2026, 3, 10, 15, 30, tzinfo=UTC))

+    response = client.get(

+        "/api/v1/search?q=Filter&updated_from=2026-03-10&updated_to=2026-03-10",

+        headers=admin_headers,

+    )

+    assert [i["number"] for i in response.json()["items"]] == ["KST-EARLY"]

+

+

+def test_saved_search_count_is_capped_per_user(client, admin_headers):

+    for index in range(50):

+        response = client.post(

+            "/api/v1/search/saved",

+            headers=admin_headers,

+            json={"name": f"s{index}", "query": "spec", "filters": {}},

+        )

+        assert response.status_code == 201

+    over = client.post(

+        "/api/v1/search/saved",

+        headers=admin_headers,

+        json={"name": "one-too-many", "query": "spec", "filters": {}},

+    )

+    assert over.status_code == 409

+    assert over.json()["code"] == "SAVED_SEARCH_LIMIT"

+    other = {"X-User-ID": "other-user", "X-Roles": "designer"}

+    created = client.post(

+        "/api/v1/search/saved", headers=other, json={"name": "mine", "query": "spec"}

+    )

+    assert created.status_code == 201

diff --git a/apps/web/src/WorkspaceApp.tsx b/apps/web/src/WorkspaceApp.tsx

index 2b2cc24..8e50f04 100644

--- a/apps/web/src/WorkspaceApp.tsx

+++ b/apps/web/src/WorkspaceApp.tsx

@@ -1,5 +1,5 @@

-import { useEffect, useState, type FormEvent } from 'react';

-import { searchRecords } from './api';

+import { useEffect, useState } from 'react';

+import { GlobalSearchBox } from './components/GlobalSearchBox';

 import { type AuthUser, initializeAuth, login, logout } from './auth';

 import { ChangesPage } from './pages/ChangesPage';

 import { ChangeWorkspace } from './pages/ChangeWorkspace';

@@ -8,6 +8,7 @@ import { IntegrationsPage } from './pages/IntegrationsPage';

 import { PartWorkspace } from './pages/PartWorkspace';

 import { ProductsPage } from './pages/ProductsPage';

 import { SearchPage } from './pages/SearchPage';

+import type { SearchFilters } from './types';

 

 const navigation = [

   { label: '홈', path: '/' }, { label: '제품', path: '/products' },

@@ -33,13 +34,22 @@ function PlaceholderPage({ title }: { title: string }) {

   return <><div className="page-heading"><div><p className="eyebrow">WORKSPACE</p><h1>{title}</h1><p>우선순위 백로그에 따라 이 작업공간을 단계적으로 연결하고 있습니다.</p></div></div><section className="panel empty-work-mode"><strong>{title} 작업공간</strong><p>권한·검색·관계 컨텍스트를 유지하는 공통 셸은 준비되었습니다.</p></section></>;

 }

 

+function filtersFromParams(params: URLSearchParams): SearchFilters {

+  return {

+    object_type: (params.get('object_type') as 'PartMaster' | 'Document' | null) ?? '',

+    classification: params.get('classification') ?? '',

+    state: params.get('state') ?? '',

+    site_id: params.get('site_id') ?? '',

+    project_id: params.get('project_id') ?? '',

+    updated_from: params.get('updated_from') ?? '',

+    updated_to: params.get('updated_to') ?? '',

+  };

+}

+

 export default function WorkspaceApp() {

   const { route, navigate } = useRoute();

   const [user, setUser] = useState<AuthUser | null | undefined>(undefined);

   const [authError, setAuthError] = useState<string | null>(null);

-  const [globalQuery, setGlobalQuery] = useState('');

-  const [suggestions, setSuggestions] = useState<Awaited<ReturnType<typeof searchRecords>>['items']>([]);

-  const [searchFocused, setSearchFocused] = useState(false);

   useEffect(() => {

     initializeAuth()

       .then((authenticatedUser) => {

@@ -51,16 +61,6 @@ export default function WorkspaceApp() {

         setUser(null);

       });

   }, []);

-  useEffect(() => {

-    if (globalQuery.trim().length < 2 || !user) { setSuggestions([]); return; }

-    const controller = new AbortController();

-    const timer = window.setTimeout(() => {

-      searchRecords(globalQuery.trim(), controller.signal)

-        .then((result) => setSuggestions(result.items.slice(0, 6)))

-        .catch(() => setSuggestions([]));

-    }, 220);

-    return () => { window.clearTimeout(timer); controller.abort(); };

-  }, [globalQuery, user]);

   if (user === undefined) return <main className="auth-screen"><div className="auth-card"><span className="brand__mark">AX</span><h1>AX-PLM</h1><p>인증 상태를 확인하는 중입니다.</p></div></main>;

   if (!user) return <main className="auth-screen"><div className="auth-card"><span className="brand__mark">AX</span><h1>AX-PLM</h1><p>제품 데이터에 접근하려면 사내 계정으로 로그인하세요.</p>{authError && <p className="auth-error">{authError}</p>}<button className="button button--primary" type="button" ON-CLICK={() => void login()}>Keycloak 로그인</button></div></main>;

 

@@ -73,10 +73,9 @@ export default function WorkspaceApp() {

   else if (changeMatch) page = <ChangeWorkspace changeId={changeMatch[1]} navigate={navigate} />;

   else if (pathname === '/products') page = <ProductsPage key={route} navigate={navigate} />;

   else if (pathname === '/changes') page = <ChangesPage navigate={navigate} />;

-  else if (pathname === '/search') { const params = new URLSearchParams(route.split('?')[1] ?? ''); page = <SearchPage key={route} query={params.get('q') ?? ''} filters={{ object_type: (params.get('object_type') as 'PartMaster' | 'Document' | null) ?? '', classification: params.get('classification') ?? '' }} navigate={navigate} />; }

+  else if (pathname === '/search') { const params = new URLSearchParams(route.split('?')[1] ?? ''); page = <SearchPage key={route} query={params.get('q') ?? ''} filters={filtersFromParams(params)} navigate={navigate} />; }

   else if (pathname === '/integrations') page = <IntegrationsPage />;

   else if (pathname === '/') page = <DashboardPage navigate={navigate} />;

   else page = <PlaceholderPage title={navigation.find((item) => item.path === activePath)?.label ?? '작업공간'} />;

-  const submitSearch = (event: FormEvent) => { event.preventDefault(); if (globalQuery.trim().length >= 2) navigate(`/search?q=${encodeURIComponent(globalQuery.trim())}`); };

-  return <div className="app-shell"><header className="topbar"><button className="brand brand-button" type="button" ON-CLICK={() => navigate('/')}><span className="brand__mark">AX</span><span>PLM</span></button><div className="global-search-wrap"><form className="global-search" ON-SUBMIT={submitSearch}><span aria-hidden="true">⌕</span><input aria-label="통합검색" value={globalQuery} ON-FOCUS={() => setSearchFocused(true)} ON-BLUR={() => window.setTimeout(() => setSearchFocused(false), 150)} ON-CHANGE={(event) => setGlobalQuery(event.target.value)} placeholder="품목번호, 명칭, 문서 검색" /><kbd>Enter</kbd></form>{searchFocused && suggestions.length > 0 && <div className="search-suggestions" role="listbox">{suggestions.map((item) => <button key={`${item.object_type}-${item.id}`} role="option" ON-MOUSEDOWN={() => { setGlobalQuery(item.number); setSuggestions([]); navigate(item.object_type === 'PartMaster' ? `/products/${item.id}` : `/search?q=${encodeURIComponent(item.number)}`); }}><span>{item.object_type === 'PartMaster' ? '품목' : '문서'}</span><strong>{item.number}</strong><small>{item.title}</small></button>)}</div>}</div><div className="context"><span>{user.siteIds[0] ?? (user.roles.includes('admin') ? '관리자 전사 보기' : '사업장 미지정')}</span><span className="context__divider">/</span><span>{user.projectIds[0] ?? '공통'}</span></div><button className="profile" type="button" title={`${user.name} · 로그아웃`} ON-CLICK={logout}>{user.name.slice(0, 2).toUpperCase()}</button></header><aside className="sidebar" aria-label="주 메뉴"><nav>{navigation.map((item) => <button key={item.path} className={activePath === item.path ? 'nav-item nav-item--active' : 'nav-item'} type="button" aria-current={activePath === item.path ? 'page' : undefined} ON-CLICK={() => navigate(item.path)}><span className="nav-item__icon" aria-hidden="true">{item.label.slice(0, 1)}</span>{item.label}</button>)}</nav><div className="system-status"><span className="system-status__dot" />API 연결 상태 확인</div></aside><main id="main-content" className="workspace">{page}</main></div>;

+  return <div className="app-shell"><header className="topbar"><button className="brand brand-button" type="button" ON-CLICK={() => navigate('/')}><span className="brand__mark">AX</span><span>PLM</span></button><GlobalSearchBox navigate={navigate} /><div className="context"><span>{user.siteIds[0] ?? (user.roles.includes('admin') ? '관리자 전사 보기' : '사업장 미지정')}</span><span className="context__divider">/</span><span>{user.projectIds[0] ?? '공통'}</span></div><button className="profile" type="button" title={`${user.name} · 로그아웃`} ON-CLICK={logout}>{user.name.slice(0, 2).toUpperCase()}</button></header><aside className="sidebar" aria-label="주 메뉴"><nav>{navigation.map((item) => <button key={item.path} className={activePath === item.path ? 'nav-item nav-item--active' : 'nav-item'} type="button" aria-current={activePath === item.path ? 'page' : undefined} ON-CLICK={() => navigate(item.path)}><span className="nav-item__icon" aria-hidden="true">{item.label.slice(0, 1)}</span>{item.label}</button>)}</nav><div className="system-status"><span className="system-status__dot" />API 연결 상태 확인</div></aside><main id="main-content" className="workspace">{page}</main></div>;

 }

diff --git a/apps/web/src/api.ts b/apps/web/src/api.ts

index b0b13d4..34d2450 100644

--- a/apps/web/src/api.ts

+++ b/apps/web/src/api.ts

@@ -7,14 +7,17 @@ import type {

   ChangeImpact,

   ChangePage,

   DigitalThread,

+  DocumentCheckout,

   DocumentFileVersion,

   FileUploadSession,

   IntegrationReconciliation,

+  IntegrationTarget,

   Part,

   PartPage,

   Revision,

   SearchResult,

   SearchFilters,

+  SuggestItem,

   SavedSearch,

   BomRedline,

   BomBaseline,

@@ -133,17 +136,61 @@ export function getUploadSession(sessionId: string, signal?: AbortSignal): Promi

   return request(`/api/v1/file-upload-sessions/${sessionId}`, { signal });

 }

 

+export function getFailedUploads(revisionId: string, signal?: AbortSignal): Promise<FileUploadSession[]> {

+  return request(`/api/v1/document-revisions/${revisionId}/upload-sessions/failed`, { signal });

+}

+

+export async function downloadFileVersion(fileVersionId: string): Promise<Blob> {

+  const response = await fetch(`${API_BASE_URL}/api/v1/file-versions/${encodeURIComponent(fileVersionId)}/content`, { headers: authHeaders() });

+  if (!response.ok) {

+    let message = '파일을 내려받지 못했습니다.';

+    try { const body = await response.json() as ApiError; message = body.message || message; } catch { /* Keep a safe fallback message. */ }

+    throw new AxPlmApiError(message, 'FILE_DOWNLOAD_FAILED', response.headers.get('X-Correlation-ID') ?? '');

+  }

+  return response.blob();

+}

+

+export function getDocumentCheckout(revisionId: string, signal?: AbortSignal): Promise<DocumentCheckout> {

+  return request(`/api/v1/document-revisions/${revisionId}/checkout`, { signal });

+}

+

+export function changeDocumentCheckout(revisionId: string, action: 'checkout' | 'checkin'): Promise<DocumentCheckout> {

+  return request(`/api/v1/document-revisions/${revisionId}/${action}`, { method: 'POST' });

+}

+

+export function forceReleaseCheckout(revisionId: string, reason: string): Promise<DocumentCheckout> {

+  return request(`/api/v1/document-revisions/${revisionId}/checkout/force-release`, {

+    method: 'POST',

+    headers: { 'Content-Type': 'application/json' },

+    body: JSON.stringify({ reason }),

+  });

+}

+

 export function getIntegrationReconciliation(signal?: AbortSignal): Promise<IntegrationReconciliation> {

   return request('/api/v1/integrations/reconciliation', { signal });

 }

 

+export function reprocessDelivery(eventId: string, targetSystem: IntegrationTarget): Promise<{ event_id: string; target_system: IntegrationTarget; status: string; attempts: number }> {

+  return request(`/api/v1/integrations/deliveries/${encodeURIComponent(eventId)}/reprocess`, {

+    method: 'POST',

+    headers: { 'Content-Type': 'application/json' },

+    body: JSON.stringify({ target_system: targetSystem }),

+  });

+}

+

+export const FILTER_KEYS = ['object_type', 'classification', 'state', 'site_id', 'project_id', 'updated_from', 'updated_to'] as const;

+

 export function searchRecords(query: string, signal?: AbortSignal, filters: SearchFilters = {}): Promise<SearchResult> {

   const params = new URLSearchParams({ q: query, limit: '100' });

   if (filters.object_type) params.set('object_type', filters.object_type);

-  if (filters.classification) params.set('classification', filters.classification);

+  for (const key of FILTER_KEYS) if (filters[key]) params.set(key, filters[key] as string);

   return request(`/api/v1/search?${params}`, { signal });

 }

 

+export function suggestRecords(query: string, signal?: AbortSignal): Promise<{ items: SuggestItem[] }> {

+  return request(`/api/v1/search/suggest?${new URLSearchParams({ q: query })}`, { signal });

+}

+

 export function getSavedSearches(signal?: AbortSignal): Promise<SavedSearch[]> {

   return request('/api/v1/search/saved', { signal });

 }

@@ -152,7 +199,7 @@ export function createSavedSearch(name: string, query: string, filters: SearchFi

   return request('/api/v1/search/saved', {

     method: 'POST',

     headers: { 'Content-Type': 'application/json' },

-    body: JSON.stringify({ name, query, filters: { object_type: filters.object_type || null, classification: filters.classification || null } }),

+    body: JSON.stringify({ name, query, filters: Object.fromEntries(FILTER_KEYS.map((key) => [key, filters[key] || null])) }),

   });

 }

 

diff --git a/apps/web/src/components/DocumentFileList.test.tsx b/apps/web/src/components/DocumentFileList.test.tsx

new file mode 100644

index 0000000..4fddd0d

--- /dev/null

+++ b/apps/web/src/components/DocumentFileList.test.tsx

@@ -0,0 +1,119 @@

+import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

+import { afterEach, describe, expect, it, vi } from 'vitest';

+import * as api from '../api';

+import { DocumentFileList } from './DocumentFileList';

+import type { DocumentCheckout, DocumentFileVersion, FileUploadSession } from '../types';

+

+afterEach(() => {

+  cleanup();

+  vi.restoreAllMocks();

+});

+

+const file = (over: Partial<DocumentFileVersion> = {}): DocumentFileVersion => ({

+  id: 'fv-1', document_revision_id: 'rev-1', upload_session_id: 's-1', version: 1, file_name: '도면.step',

+  object_key: 'documents/x', sha256: 'a'.repeat(64), size_bytes: 2048, content_type: 'model/step',

+  scan_status: 'CLEAN', created_at: '2026-12-09T00:00:00Z', created_by: 'alice', ...over,

+});

+const lock = (over: Partial<DocumentCheckout> = {}): DocumentCheckout => ({

+  revision_id: 'rev-1', state: 'InWork', checked_out_by: null, checked_out_at: null, expires_at: null,

+  held_by_me: false, can_force_release: false, ...over,

+});

+const failedUpload = (status: FileUploadSession['status'], error: string | null = null): FileUploadSession => ({

+  id: `up-${status}`, file_name: `bad-${status}.step`, status, error, expires_at: '2026-12-09T00:00:00Z',

+});

+

+function mockData(files: DocumentFileVersion[], failures: FileUploadSession[], checkout: DocumentCheckout) {

+  vi.spyOn(api, 'getDocumentFiles').mockResolvedValue(files);

+  vi.spyOn(api, 'getFailedUploads').mockResolvedValue(failures);

+  return vi.spyOn(api, 'getDocumentCheckout').mockResolvedValue(checkout);

+}

+

+describe('DocumentFileList', () => {

+  it('shows distinct failure states and offers re-upload', async () => {

+    mockData([file()], [failedUpload('INFECTED', 'EICAR'), failedUpload('ERROR'), failedUpload('EXPIRED')], lock());

+    render(<DocumentFileList revisionId="rev-1" />);

+

+    const list = await screen.findByLabelText('업로드 실패 내역');

+    expect(list.textContent).toContain('감염 격리');

+    expect(list.textContent).toContain('검사 오류');

+    expect(list.textContent).toContain('세션 만료');

+    expect(list.textContent).toContain('EICAR');

+    expect(screen.getAllByRole('button', { name: '재업로드' })).toHaveLength(3);

+  });

+

+  it('downloads only clean versions', async () => {

+    mockData([file(), file({ id: 'fv-2', scan_status: 'INFECTED', file_name: 'bad.step' })], [], lock());

+    const download = vi.spyOn(api, 'downloadFileVersion').mockResolvedValue(new Blob(['STEP']));

+    URL.createObjectURL = vi.fn(() => 'blob:x');

+    URL.revokeObjectURL = vi.fn();

+    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);

+    render(<DocumentFileList revisionId="rev-1" />);

+

+    const buttons = await screen.findAllByRole('button', { name: '다운로드' });

+    expect(buttons).toHaveLength(1);

+    fireEvent.click(buttons[0]);

+    await waitFor(() => expect(download).toHaveBeenCalledWith('fv-1'));

+  });

+

+  it('checks out, then checks in, and disables upload while another user holds the lock', async () => {

+    mockData([], [], lock());

+    const change = vi.spyOn(api, 'changeDocumentCheckout')

+      .mockResolvedValueOnce(lock({ checked_out_by: 'alice', held_by_me: true, expires_at: '2026-12-10T00:00:00Z' }))

+      .mockResolvedValueOnce(lock());

+    render(<DocumentFileList revisionId="rev-1" />);

+

+    fireEvent.click(await screen.findByRole('button', { name: '체크아웃' }));

+    fireEvent.click(await screen.findByRole('button', { name: '체크인' }));

+    await waitFor(() => expect(change).toHaveBeenNthCalledWith(2, 'rev-1', 'checkin'));

+    expect(change).toHaveBeenNthCalledWith(1, 'rev-1', 'checkout');

+  });

+

+  it('blocks upload for others and lets only admins force release with a reason', async () => {

+    mockData([], [], lock({ checked_out_by: 'bob', can_force_release: true, expires_at: '2026-12-10T00:00:00Z' }));

+    const force = vi.spyOn(api, 'forceReleaseCheckout').mockResolvedValue(lock());

+    vi.spyOn(window, 'prompt').mockReturnValue('  bob on leave ');

+    const { container } = render(<DocumentFileList revisionId="rev-1" />);

+

+    expect(await screen.findByText(/bob님이 체크아웃 중/)).toBeTruthy();

+    expect(container.querySelector('input[type="file"]')?.hasAttribute('disabled')).toBe(true);

+    expect(screen.queryByRole('button', { name: '체크아웃' })).toBeNull();

+    fireEvent.click(screen.getByRole('button', { name: '강제 해제' }));

+    await waitFor(() => expect(force).toHaveBeenCalledWith('rev-1', 'bob on leave'));

+  });

+

+  it('still lists files when the failure or lock lookups fail', async () => {

+    vi.spyOn(api, 'getDocumentFiles').mockResolvedValue([file()]);

+    vi.spyOn(api, 'getFailedUploads').mockRejectedValue(new Error('boom'));

+    vi.spyOn(api, 'getDocumentCheckout').mockRejectedValue(new Error('boom'));

+    render(<DocumentFileList revisionId="rev-1" />);

+

+    expect(await screen.findByText('도면.step')).toBeTruthy();

+    expect(screen.queryByText('파일 이력을 불러오지 못했습니다.')).toBeNull();

+  });

+

+  it('ignores a late response for a previous revision', async () => {

+    let resolveOld: (items: DocumentFileVersion[]) => void = () => undefined;

+    const files = vi.spyOn(api, 'getDocumentFiles')

+      .mockReturnValueOnce(new Promise((resolve) => { resolveOld = resolve; }))

+      .mockResolvedValueOnce([file({ id: 'fv-new', file_name: '새 리비전.step' })]);

+    vi.spyOn(api, 'getFailedUploads').mockResolvedValue([]);

+    vi.spyOn(api, 'getDocumentCheckout').mockResolvedValue(lock());

+    const { rerender } = render(<DocumentFileList revisionId="rev-old" />);

+    rerender(<DocumentFileList revisionId="rev-new" />);

+

+    expect(await screen.findByText('새 리비전.step')).toBeTruthy();

+    resolveOld([file({ file_name: '이전 리비전.step' })]);

+    await waitFor(() => expect(files).toHaveBeenCalledTimes(2));

+    expect(screen.queryByText('이전 리비전.step')).toBeNull();

+  });

+

+  it('hides force release from non-admins and shows the server message on conflict', async () => {

+    mockData([], [], lock());

+    vi.spyOn(api, 'changeDocumentCheckout').mockRejectedValue(new Error('Document revision is checked out by another user'));

+    render(<DocumentFileList revisionId="rev-1" />);

+

+    expect(screen.queryByRole('button', { name: '강제 해제' })).toBeNull();

+    fireEvent.click(await screen.findByRole('button', { name: '체크아웃' }));

+    expect(await screen.findByText(/checked out by another user/)).toBeTruthy();

+  });

+});

diff --git a/apps/web/src/components/DocumentFileList.tsx b/apps/web/src/components/DocumentFileList.tsx

index 4ade3f5..9f198ca 100644

--- a/apps/web/src/components/DocumentFileList.tsx

+++ b/apps/web/src/components/DocumentFileList.tsx

@@ -1,6 +1,9 @@

-import { useEffect, useState, type ChangeEvent } from 'react';

-import { createDocumentUpload, getDocumentFiles, getUploadSession, uploadDocumentContent } from '../api';

-import type { DocumentFileVersion } from '../types';

+import { useCallback, useEffect, useRef, useState, type ChangeEvent } from 'react';

+import {

+  changeDocumentCheckout, createDocumentUpload, downloadFileVersion, forceReleaseCheckout, getDocumentCheckout,

+  getDocumentFiles, getFailedUploads, getUploadSession, uploadDocumentContent,

+} from '../api';

+import type { DocumentCheckout, DocumentFileVersion, FileUploadSession } from '../types';

 

 const scanLabels: Record<DocumentFileVersion['scan_status'], string> = {

   CLEAN: '검사 통과',

@@ -8,6 +11,12 @@ const scanLabels: Record<DocumentFileVersion['scan_status'], string> = {

   ERROR: '검사 오류',

 };

 

+const failureLabels: Partial<Record<FileUploadSession['status'], string>> = {

+  INFECTED: '감염 격리',

+  ERROR: '검사 오류',

+  EXPIRED: '세션 만료',

+};

+

 function formatSize(bytes: number): string {

   if (bytes < 1024) return `${bytes} B`;

   if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

@@ -16,25 +25,36 @@ function formatSize(bytes: number): string {

 

 export function DocumentFileList({ revisionId }: { revisionId: string }) {

   const [files, setFiles] = useState<DocumentFileVersion[] | null>(null);

+  const [failures, setFailures] = useState<FileUploadSession[]>([]);

+  const [checkout, setCheckout] = useState<DocumentCheckout | null>(null);

   const [failed, setFailed] = useState(false);

   const [uploading, setUploading] = useState(false);

   const [message, setMessage] = useState('');

+  const fileInput = useRef<HTMLInputElement>(null);

 

-  const refresh = async () => {

-    const items = await getDocumentFiles(revisionId);

-    setFiles(items);

+  const currentRevision = useRef(revisionId);

+  currentRevision.current = revisionId;

+

+  const refresh = useCallback(async (signal?: AbortSignal) => {

+    // 파일 목록만 필수다. 실패 내역·잠금 조회가 실패해도 목록은 보여 준다.

+    const [items, failedUploads, lock] = await Promise.allSettled([

+      getDocumentFiles(revisionId, signal), getFailedUploads(revisionId, signal), getDocumentCheckout(revisionId, signal),

+    ]);

+    if (signal?.aborted || currentRevision.current !== revisionId) return; // 이전 리비전의 늦은 응답은 버린다.

+    if (items.status === 'rejected') throw items.reason;

+    setFiles(items.value);

+    if (failedUploads.status === 'fulfilled') setFailures(failedUploads.value);

+    if (lock.status === 'fulfilled') setCheckout(lock.value);

     setFailed(false);

-  };

+  }, [revisionId]);

 

   useEffect(() => {

     const controller = new AbortController();

-    getDocumentFiles(revisionId, controller.signal)

-      .then((items) => { setFiles(items); setFailed(false); })

-      .catch((error: unknown) => {

-        if (error instanceof Error && error.name !== 'AbortError') setFailed(true);

-      });

+    refresh(controller.signal).catch((error: unknown) => {

+      if (error instanceof Error && error.name !== 'AbortError') setFailed(true);

+    });

     return () => controller.abort();

-  }, [revisionId]);

+  }, [refresh]);

 

   const upload = async (event: ChangeEvent<HTMLInputElement>) => {

     const file = event.target.files?.[0];

@@ -60,26 +80,77 @@ export function DocumentFileList({ revisionId }: { revisionId: string }) {

           setMessage('파일 검사 통과, 문서에 등록했습니다.');

           return;

         }

-        if (status.status === 'INFECTED') { setMessage('악성코드가 감지되어 파일을 격리했습니다.'); return; }

-        if (status.status === 'ERROR') { setMessage(status.error || '파일 무결성 검사에 실패했습니다.'); return; }

-        if (status.status === 'EXPIRED') { setMessage('업로드 세션이 만료되었습니다. 다시 시도하세요.'); return; }

+        if (status.status === 'INFECTED' || status.status === 'ERROR' || status.status === 'EXPIRED') {

+          await refresh();

+          setMessage(status.status === 'INFECTED' ? '악성코드가 감지되어 파일을 격리했습니다.' : status.status === 'EXPIRED' ? '업로드 세션이 만료되었습니다. 다시 시도하세요.' : status.error || '파일 무결성 검사에 실패했습니다.');

+          return;

+        }

       }

       setMessage('검사가 진행 중입니다. 잠시 후 파일 이력을 새로고침하세요.');

     } catch (error) {

       setMessage(error instanceof Error ? error.message : '파일 업로드에 실패했습니다.');

+      await refresh().catch(() => undefined);

     } finally {

       setUploading(false);

     }

   };

 

+  const save = async (file: DocumentFileVersion) => {

+    try {

+      const url = URL.createObjectURL(await downloadFileVersion(file.id));

+      const link = document.createElement('a');

+      link.href = url;

+      link.download = file.file_name;

+      link.click();

+      window.setTimeout(() => URL.revokeObjectURL(url), 1000); // 즉시 해제하면 일부 브라우저가 저장을 취소한다.

+    } catch (error) {

+      setMessage(error instanceof Error ? error.message : '파일을 내려받지 못했습니다.');

+    }

+  };

+

+  const changeLock = async (action: () => Promise<DocumentCheckout>, done: string) => {

+    try {

+      setCheckout(await action());

+      setMessage(done);

+    } catch (error) {

+      setMessage(error instanceof Error ? error.message : '체크아웃 상태를 바꾸지 못했습니다.');

+      await refresh().catch(() => undefined);

+    }

+  };

+

+  const forceRelease = () => {

+    const reason = window.prompt('강제 해제 사유를 입력하세요(3자 이상).')?.trim();

+    if (reason) void changeLock(() => forceReleaseCheckout(revisionId, reason), '체크아웃을 강제로 해제했습니다.');

+  };

+

+  const lockedByOther = Boolean(checkout?.checked_out_by) && !checkout?.held_by_me;

+  const lockLabel = checkout?.checked_out_by

+    ? `${checkout.held_by_me ? '내가' : checkout.checked_out_by}${checkout.held_by_me ? '' : '님이'} 체크아웃 중${checkout.expires_at ? ` · ${new Date(checkout.expires_at).toLocaleString('ko-KR')}까지` : ''}`

+    : '체크아웃 없음';

+

   return <div className="document-files">

-    <div className="document-files-toolbar"><strong>파일 버전</strong><label className="button button--quiet">{uploading ? '업로드 중…' : '파일 업로드'}<input type="file" disabled={uploading} ON-CHANGE={(event) => void upload(event)} /></label><button className="button button--quiet" type="button" disabled={uploading} ON-CLICK={() => void refresh().catch(() => setFailed(true))}>새로고침</button></div>

+    <div className="document-files-toolbar">

+      <strong>파일 버전</strong>

+      <span className={`file-lock${checkout?.checked_out_by ? ' file-lock--held' : ''}`}>{lockLabel}</span>

+      {checkout && !checkout.checked_out_by && checkout.state === 'InWork' && <button className="button button--quiet" type="button" ON-CLICK={() => void changeLock(() => changeDocumentCheckout(revisionId, 'checkout'), '체크아웃했습니다. 다른 사용자는 업로드할 수 없습니다.')}>체크아웃</button>}

+      {checkout?.held_by_me && <button className="button button--quiet" type="button" ON-CLICK={() => void changeLock(() => changeDocumentCheckout(revisionId, 'checkin'), '체크인했습니다.')}>체크인</button>}

+      {checkout?.can_force_release && lockedByOther && <button className="button button--quiet" type="button" ON-CLICK={forceRelease}>강제 해제</button>}

+      <label className={`button button--quiet${lockedByOther ? ' is-disabled' : ''}`} aria-disabled={uploading || lockedByOther}>{uploading ? '업로드 중…' : '파일 업로드'}<input ref={fileInput} type="file" disabled={uploading || lockedByOther} ON-CHANGE={(event) => void upload(event)} /></label>

+      <button className="button button--quiet" type="button" disabled={uploading} ON-CLICK={() => void refresh().catch(() => setFailed(true))}>새로고침</button>

+    </div>

     {message && <p className="document-files-message" role="status">{message}</p>}

     {failed ? <span className="document-files-state">파일 이력을 불러오지 못했습니다.</span> : files === null ? <span className="document-files-state">파일 이력을 확인하는 중입니다.</span> : files.length === 0 ? <span className="document-files-state">등록된 파일이 없습니다.</span> : <ul className="document-file-list">{files.map((file) => <li key={file.id}>

       <strong>{file.file_name}</strong>

       <span>v{file.version} · {formatSize(file.size_bytes)}</span>

       <code title={file.sha256}>SHA-256 {file.sha256.slice(0, 12)}…</code>

       <span className={`file-scan file-scan--${file.scan_status.toLowerCase()}`}>{scanLabels[file.scan_status]}</span>

+      {file.scan_status === 'CLEAN' && <button className="button button--quiet" type="button" ON-CLICK={() => void save(file)}>다운로드</button>}

+    </li>)}</ul>}

+    {failures.length > 0 && <ul className="document-file-list document-file-failures" aria-label="업로드 실패 내역">{failures.map((item) => <li key={item.id}>

+      <strong>{item.file_name}</strong>

+      <span className={`file-scan file-scan--${item.status.toLowerCase()}`}>{failureLabels[item.status] ?? item.status}</span>

+      {item.error && <span className="file-failure-reason">{item.error}</span>}

+      <button className="button button--quiet" type="button" disabled={uploading || lockedByOther} ON-CLICK={() => fileInput.current?.click()}>재업로드</button>

     </li>)}</ul>}

   </div>;

 }

diff --git a/apps/web/src/components/GlobalSearchBox.test.tsx b/apps/web/src/components/GlobalSearchBox.test.tsx

new file mode 100644

index 0000000..c9fbb49

--- /dev/null

+++ b/apps/web/src/components/GlobalSearchBox.test.tsx

@@ -0,0 +1,79 @@

+import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

+import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

+import * as api from '../api';

+import { GlobalSearchBox } from './GlobalSearchBox';

+

+beforeEach(() => vi.useFakeTimers());

+afterEach(() => {

+  cleanup();

+  vi.useRealTimers();

+  vi.restoreAllMocks();

+});

+

+const items = [

+  { object_type: 'PartMaster' as const, id: 'p1', number: 'SUG-100', title: 'Power board' },

+  { object_type: 'Document' as const, id: 'd1', number: 'SUG-DOC', title: 'Power spec' },

+];

+

+async function typeQuery(value: string) {

+  const input = screen.getByLabelText('통합검색');

+  fireEvent.focus(input);

+  fireEvent.change(input, { target: { value } });

+  await act(async () => { await vi.advanceTimersByTimeAsync(300); });

+  return input;

+}

+

+describe('GlobalSearchBox', () => {

+  it('debounces, skips short input, and picks a suggestion with the keyboard', async () => {

+    const suggest = vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });

+    const navigate = vi.fn();

+    render(<GlobalSearchBox navigate={navigate} />);

+

+    await typeQuery('S');

+    expect(suggest).not.toHaveBeenCalled();

+

+    const input = await typeQuery('SUG');

+    expect(suggest).toHaveBeenCalledTimes(1);

+    expect(screen.getAllByRole('option')).toHaveLength(2);

+

+    fireEvent.keyDown(input, { key: 'ArrowDown' });

+    fireEvent.keyDown(input, { key: 'ArrowDown' });

+    expect(screen.getAllByRole('option')[1].getAttribute('aria-selected')).toBe('true');

+    fireEvent.submit(input.closest('form')!);

+    expect(navigate).toHaveBeenCalledWith('/search?q=SUG-DOC');

+    await act(async () => { await vi.advanceTimersByTimeAsync(300); });

+    expect(suggest).toHaveBeenCalledTimes(1);

+    expect(screen.queryAllByRole('option')).toHaveLength(0);

+  });

+

+  it('ArrowUp from no selection goes to the last suggestion', async () => {

+    vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });

+    render(<GlobalSearchBox navigate={vi.fn()} />);

+    const input = await typeQuery('SUG');

+    fireEvent.keyDown(input, { key: 'ArrowUp' });

+    expect(screen.getAllByRole('option')[1].getAttribute('aria-selected')).toBe('true');

+  });

+

+  it('opens a part directly and falls back to full search on Enter without selection', async () => {

+    vi.spyOn(api, 'suggestRecords').mockResolvedValue({ items });

+    const navigate = vi.fn();

+    render(<GlobalSearchBox navigate={navigate} />);

+

+    const input = await typeQuery('SUG');

+    fireEvent.mouseDown(screen.getAllByRole('option')[0]);

+    expect(navigate).toHaveBeenCalledWith('/products/p1');

+

+    await typeQuery('Power');

+    fireEvent.keyDown(input, { key: 'Escape' });

+    expect(screen.queryAllByRole('option')).toHaveLength(0);

+    fireEvent.submit(input.closest('form')!);

+    expect(navigate).toHaveBeenLastCalledWith('/search?q=Power');

+  });

+

+  it('hides suggestions when the request fails', async () => {

+    vi.spyOn(api, 'suggestRecords').mockRejectedValue(new Error('boom'));

+    render(<GlobalSearchBox navigate={vi.fn()} />);

+    await typeQuery('SUG');

+    expect(screen.queryAllByRole('option')).toHaveLength(0);

+  });

+});

diff --git a/apps/web/src/components/GlobalSearchBox.tsx b/apps/web/src/components/GlobalSearchBox.tsx

new file mode 100644

index 0000000..0e9962b

--- /dev/null

+++ b/apps/web/src/components/GlobalSearchBox.tsx

@@ -0,0 +1,52 @@

+import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';

+import { suggestRecords } from '../api';

+import type { SuggestItem } from '../types';

+

+export function GlobalSearchBox({ navigate }: { navigate: (path: string) => void }) {

+  const [query, setQuery] = useState('');

+  const [suggestions, setSuggestions] = useState<SuggestItem[]>([]);

+  const [focused, setFocused] = useState(false);

+  const [active, setActive] = useState(-1);

+  const skipFetch = useRef(false);

+  useEffect(() => {

+    setActive(-1);

+    if (skipFetch.current) { skipFetch.current = false; return; }

+    if (query.trim().length < 2) { setSuggestions([]); return; }

+    const controller = new AbortController();

+    const timer = window.setTimeout(() => {

+      suggestRecords(query.trim(), controller.signal)

+        .then((result) => setSuggestions(result.items))

+        .catch((reason: unknown) => {

+          if (!(reason instanceof Error && reason.name === 'AbortError')) setSuggestions([]);

+        });

+    }, 220);

+    return () => { window.clearTimeout(timer); controller.abort(); };

+  }, [query]);

+  const open = focused && suggestions.length > 0;

+  const choose = (item: SuggestItem) => {

+    skipFetch.current = true;

+    setQuery(item.number);

+    setSuggestions([]);

+    navigate(item.object_type === 'PartMaster' ? `/products/${item.id}` : `/search?q=${encodeURIComponent(item.number)}`);

+  };

+  const submit = (event: FormEvent) => {

+    event.preventDefault();

+    if (open && active >= 0) { choose(suggestions[active]); return; }

+    if (query.trim().length >= 2) navigate(`/search?q=${encodeURIComponent(query.trim())}`);

+  };

+  const ON-KEY-DOWN = (event: KeyboardEvent<HTMLInputElement>) => {

+    if (event.key === 'Escape') { setSuggestions([]); return; }

+    if (!open || (event.key !== 'ArrowDown' && event.key !== 'ArrowUp')) return;

+    event.preventDefault();

+    const step = event.key === 'ArrowDown' ? 1 : -1;

+    setActive((index) => (index < 0 ? (step > 0 ? 0 : suggestions.length - 1) : (index + step + suggestions.length) % suggestions.length));

+  };

+  return <div className="global-search-wrap">

+    <form className="global-search" ON-SUBMIT={submit}>

+      <span aria-hidden="true">⌕</span>

+      <input aria-label="통합검색" role="combobox" aria-expanded={open} aria-controls="global-search-list" aria-autocomplete="list" aria-activedescendant={open && active >= 0 ? `global-search-option-${active}` : undefined} value={query} ON-FOCUS={() => setFocused(true)} ON-BLUR={() => window.setTimeout(() => setFocused(false), 150)} ON-CHANGE={(event) => setQuery(event.target.value)} ON-KEY-DOWN={ON-KEY-DOWN} placeholder="품목번호, 명칭, 문서 검색" />

+      <kbd>Enter</kbd>

+    </form>

+    {open && <div className="search-suggestions" id="global-search-list" role="listbox">{suggestions.map((item, index) => <button key={`${item.object_type}-${item.id}`} id={`global-search-option-${index}`} type="button" role="option" aria-selected={index === active} className={index === active ? 'is-active' : undefined} ON-MOUSEDOWN={() => choose(item)}><span>{item.object_type === 'PartMaster' ? '품목' : '문서'}</span><strong>{item.number}</strong><small>{item.title}</small></button>)}</div>}

+  </div>;

+}

diff --git a/apps/web/src/pages/IntegrationsPage.test.tsx b/apps/web/src/pages/IntegrationsPage.test.tsx

new file mode 100644

index 0000000..eabf79b

--- /dev/null

+++ b/apps/web/src/pages/IntegrationsPage.test.tsx

@@ -0,0 +1,63 @@

+import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

+import { afterEach, describe, expect, it, vi } from 'vitest';

+import * as api from '../api';

+import { IntegrationsPage } from './IntegrationsPage';

+import type { IntegrationReconciliation } from '../types';

+

+afterEach(() => {

+  cleanup();

+  vi.restoreAllMocks();

+});

+

+const now = '2026-12-09T00:00:00+00:00';

+const pending: IntegrationReconciliation = {

+  delivery_count: 2,

+  event_count: 1,

+  reconciled_count: 0,

+  pending_count: 1,

+  failed_count: 1,

+  mismatch_count: 1,

+  items: [{

+    event_id: 'event-0001-abcdef',

+    event_type: 'com.axplm.product.released.v1',

+    payload_hash: 'a'.repeat(64),

+    targets: { ERP: 'APPLIED', MES: 'FAILED' },

+    target_details: { ERP: { attempts: 1, last_error: null, updated_at: now }, MES: { attempts: 2, last_error: 'TimeoutError', updated_at: now } },

+    mismatches: { ERP: [{ path: 'baselines.b1.checksum', expected: 'x', actual: 'y' }], MES: [] },

+    received_at: now,

+    reconciled: false,

+  }],

+};

+const done: IntegrationReconciliation = {

+  ...pending, reconciled_count: 1, pending_count: 0, failed_count: 0, mismatch_count: 0,

+  items: [{ ...pending.items[0], targets: { ERP: 'APPLIED', MES: 'APPLIED' }, mismatches: { ERP: [], MES: [] }, reconciled: true }],

+};

+

+describe('IntegrationsPage', () => {

+  it('shows failures and field mismatches, and reprocesses a target', async () => {

+    const load = vi.spyOn(api, 'getIntegrationReconciliation').mockResolvedValueOnce(pending).mockResolvedValueOnce(done);

+    const reprocess = vi.spyOn(api, 'reprocessDelivery').mockResolvedValue({ event_id: 'event-0001-abcdef', target_system: 'MES', status: 'APPLIED', attempts: 3 });

+    render(<IntegrationsPage />);

+

+    expect((await screen.findAllByText('실패')).length).toBe(2); // 지표 카드 + MES 배지

+    expect(screen.getByText(/TimeoutError/)).toBeTruthy();

+    expect(screen.getByText('baselines.b1.checksum')).toBeTruthy();

+    expect(screen.getByRole('button', { name: 'ERP 재처리' })).toBeTruthy();

+

+    fireEvent.click(screen.getByRole('button', { name: 'MES 재처리' }));

+    await waitFor(() => expect(reprocess).toHaveBeenCalledWith('event-0001-abcdef', 'MES'));

+    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));

+    await waitFor(() => expect(screen.getAllByText('완료').length).toBeGreaterThan(0));

+    expect(screen.queryByRole('button', { name: /재처리$/ })).toBeNull();

+  });

+

+  it('marks legacy deliveries as unverified and reports reprocess errors', async () => {

+    vi.spyOn(api, 'getIntegrationReconciliation').mockResolvedValue({ ...pending, items: [{ ...pending.items[0], mismatches: { ERP: null, MES: [] } }] });

+    vi.spyOn(api, 'reprocessDelivery').mockRejectedValue(new Error('403'));

+    render(<IntegrationsPage />);

+

+    expect(await screen.findByText(/필드 대사 미기록/)).toBeTruthy();

+    fireEvent.click(screen.getByRole('button', { name: 'MES 재처리' }));

+    expect(await screen.findByText(/MES 재처리에 실패했습니다/)).toBeTruthy();

+  });

+});

diff --git a/apps/web/src/pages/IntegrationsPage.tsx b/apps/web/src/pages/IntegrationsPage.tsx

index 2108e8e..01c8347 100644

--- a/apps/web/src/pages/IntegrationsPage.tsx

+++ b/apps/web/src/pages/IntegrationsPage.tsx

@@ -1,20 +1,47 @@

 import { useCallback, useEffect, useState } from 'react';

-import { getIntegrationReconciliation } from '../api';

+import { getIntegrationReconciliation, reprocessDelivery } from '../api';

 import { ErrorNotice } from '../components/ErrorNotice';

 import { MetricCard } from '../components/MetricCard';

 import { StatusBadge } from '../components/StatusBadge';

-import type { IntegrationReconciliation } from '../types';

+import type { IntegrationReconciliation, IntegrationReconciliationItem, IntegrationTarget } from '../types';

+

+const TARGETS: IntegrationTarget[] = ['ERP', 'MES'];

 

 function targetStatus(value: string | undefined) {

   if (value === 'APPLIED') return <StatusBadge label="반영 완료" tone="success" />;

   if (value === 'REJECTED') return <StatusBadge label="거부" tone="danger" />;

+  if (value === 'FAILED') return <StatusBadge label="실패" tone="danger" />;

   return <StatusBadge label="대기·미수신" tone="warning" />;

 }

 

+function needsReprocess(item: IntegrationReconciliationItem, target: IntegrationTarget): boolean {

+  const mismatches = item.mismatches?.[target];

+  // null은 0012 이전 기록: 재처리하면 필드 대사 기준을 새로 남길 수 있다.

+  return item.targets[target] !== 'APPLIED' || mismatches === null || Boolean(mismatches?.length);

+}

+

+function formatValue(value: unknown): string {

+  return value === null || value === undefined ? '없음' : typeof value === 'object' ? JSON.stringify(value) : String(value);

+}

+

+function TargetCell({ item, target, busy, onReprocess }: { item: IntegrationReconciliationItem; target: IntegrationTarget; busy: boolean; onReprocess: () => void }) {

+  const detail = item.target_details?.[target];

+  const mismatches = item.mismatches?.[target];

+  return <td>

+    {targetStatus(item.targets[target])}

+    {detail && detail.attempts > 1 && <small className="target-attempts"> 시도 {detail.attempts}</small>}

+    {detail?.last_error && <small className="target-error"> · {detail.last_error}</small>}

+    {mismatches === null && <small className="target-unverified"> · 필드 대사 미기록</small>}

+    {mismatches && mismatches.length > 0 && <ul className="mismatch-list" aria-label={`${target} 필드 불일치`}>{mismatches.map((mismatch) => <li key={mismatch.path}><code>{mismatch.path}</code> {formatValue(mismatch.expected)} → {formatValue(mismatch.actual)}</li>)}</ul>}

+    {needsReprocess(item, target) && <button type="button" className="button button--quiet" disabled={busy} ON-CLICK={onReprocess}>{busy ? '재처리 중…' : `${target} 재처리`}</button>}

+  </td>;

+}

+

 export function IntegrationsPage() {

   const [data, setData] = useState<IntegrationReconciliation | null>(null);

   const [error, setError] = useState<string | null>(null);

   const [loading, setLoading] = useState(false);

+  const [busyKey, setBusyKey] = useState<string | null>(null);

   const refresh = useCallback(async (signal?: AbortSignal) => {

     setLoading(true);

     try { setData(await getIntegrationReconciliation(signal)); setError(null); }

@@ -27,14 +54,26 @@ export function IntegrationsPage() {

     void refresh(controller.signal);

     return () => controller.abort();

   }, [refresh]);

+  const reprocess = async (eventId: string, target: IntegrationTarget) => {

+    setBusyKey(`${eventId}:${target}`);

+    try {

+      await reprocessDelivery(eventId, target);

+      await refresh();

+    } catch {

+      await refresh();

+      setError(`${target} 재처리에 실패했습니다. 관리자 권한과 이벤트 상태를 확인하세요.`);

+    } finally {

+      setBusyKey(null);

+    }

+  };

 

   return <>

-    <div className="page-heading"><div><p className="eyebrow">INTEGRATION RECONCILIATION</p><h1>연계 대사</h1><p>승인된 제품 릴리스 이벤트의 모의 ERP/MES 반영 상태를 확인합니다.</p></div><button className="button button--quiet" type="button" disabled={loading} ON-CLICK={() => void refresh()}>{loading ? '조회 중…' : '새로고침'}</button></div>

+    <div className="page-heading"><div><p className="eyebrow">INTEGRATION RECONCILIATION</p><h1>연계 대사</h1><p>승인된 제품 릴리스 이벤트의 모의 ERP/MES 반영 상태와 업무 필드 일치 여부를 확인합니다.</p></div><button className="button button--quiet" type="button" disabled={loading} ON-CLICK={() => void refresh()}>{loading ? '조회 중…' : '새로고침'}</button></div>

     {error && <ErrorNotice message={error} />}

     {data && <>

-      <div className="metrics"><MetricCard label="릴리스 이벤트" value={String(data.event_count)} detail="대사 대상" /><MetricCard label="대상 전달" value={String(data.delivery_count)} detail="ERP·MES 수신 기록" /><MetricCard label="대사 완료" value={String(data.reconciled_count)} detail="두 대상 모두 반영" /><MetricCard label="미완료" value={String(data.pending_count)} detail="미수신 또는 대상 누락" /></div>

-      <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RELEASE EVENTS</p><h2>제품 릴리스 이벤트</h2></div><span className="count-pill">{data.items.length}</span></div><div className="table-wrap"><table><thead><tr><th>발생 시각</th><th>이벤트 ID</th><th>ERP</th><th>MES</th><th>Payload SHA-256</th><th>대사</th></tr></thead><tbody>{data.items.length === 0 && <tr><td colSpan={6} className="table-state">대사할 제품 릴리스 이벤트가 없습니다.</td></tr>}{data.items.map((item) => <tr key={item.event_id}><td>{new Date(item.received_at).toLocaleString('ko-KR')}</td><td><code title={item.event_id}>{item.event_id.slice(0, 12)}…</code></td><td>{targetStatus(item.targets.ERP)}</td><td>{targetStatus(item.targets.MES)}</td><td><code title={item.payload_hash ?? '대상 미수신'}>{item.payload_hash ? `${item.payload_hash.slice(0, 16)}…` : '—'}</code></td><td><StatusBadge label={item.reconciled ? '완료' : '확인 필요'} tone={item.reconciled ? 'success' : 'warning'} /></td></tr>)}</tbody></table></div></section>

-      <p className="footnotes">현재 ERP·MES 상태는 개발용 모의 소비자의 전달 증거입니다. 실제 외부 시스템 반영이나 업무 데이터 대사를 의미하지 않습니다.</p>

+      <div className="metrics"><MetricCard label="릴리스 이벤트" value={String(data.event_count)} detail="대사 대상" /><MetricCard label="대사 완료" value={String(data.reconciled_count)} detail="두 대상 반영·필드 일치" /><MetricCard label="미완료" value={String(data.pending_count)} detail="미수신·실패·불일치" /><MetricCard label="실패" value={String(data.failed_count ?? 0)} detail="대상별 적용 실패" /><MetricCard label="필드 불일치" value={String(data.mismatch_count ?? 0)} detail="PLM 원본과 다른 필드" /></div>

+      <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RELEASE EVENTS</p><h2>제품 릴리스 이벤트</h2></div><span className="count-pill">{data.items.length}</span></div><div className="table-wrap"><table><thead><tr><th>발생 시각</th><th>이벤트 ID</th><th>ERP</th><th>MES</th><th>Payload SHA-256</th><th>대사</th></tr></thead><tbody>{data.items.length === 0 && <tr><td colSpan={6} className="table-state">대사할 제품 릴리스 이벤트가 없습니다.</td></tr>}{data.items.map((item) => <tr key={item.event_id}><td>{new Date(item.received_at).toLocaleString('ko-KR')}</td><td><code title={item.event_id}>{item.event_id.slice(0, 12)}…</code></td>{TARGETS.map((target) => <TargetCell key={target} item={item} target={target} busy={busyKey === `${item.event_id}:${target}`} onReprocess={() => void reprocess(item.event_id, target)} />)}<td><code title={item.payload_hash ?? '대상 미수신'}>{item.payload_hash ? `${item.payload_hash.slice(0, 16)}…` : '—'}</code></td><td><StatusBadge label={item.reconciled ? '완료' : '확인 필요'} tone={item.reconciled ? 'success' : 'warning'} /></td></tr>)}</tbody></table></div></section>

+      <p className="footnotes">ERP·MES 상태와 필드 대사는 개발용 모의 소비자가 적용 시점에 보관한 값과 현재 PLM 원본을 비교한 결과입니다. 실제 외부 시스템 반영을 의미하지 않습니다.</p>

     </>}

   </>;

 }

diff --git a/apps/web/src/pages/SearchPage.test.tsx b/apps/web/src/pages/SearchPage.test.tsx

new file mode 100644

index 0000000..b9aa6ba

--- /dev/null

+++ b/apps/web/src/pages/SearchPage.test.tsx

@@ -0,0 +1,58 @@

+import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

+import { afterEach, describe, expect, it, vi } from 'vitest';

+import * as api from '../api';

+import { SearchPage } from './SearchPage';

+import type { SavedSearch } from '../types';

+

+afterEach(() => {

+  cleanup();

+  vi.restoreAllMocks();

+});

+

+const empty = { items: [], mode: 'database' as const };

+

+describe('SearchPage filters', () => {

+  it('applies state, site, project and date filters to the URL and blocks an inverted range', async () => {

+    vi.spyOn(api, 'getSavedSearches').mockResolvedValue([]);

+    vi.spyOn(api, 'searchRecords').mockResolvedValue(empty);

+    const navigate = vi.fn();

+    render(<SearchPage query="power" filters={{}} navigate={navigate} />);

+

+    fireEvent.change(screen.getByLabelText('상태 필터'), { target: { value: 'Released' } });

+    fireEvent.change(screen.getByLabelText('사업장 필터'), { target: { value: 'S1' } });

+    fireEvent.change(screen.getByLabelText('프로젝트 필터'), { target: { value: 'P1' } });

+    fireEvent.change(screen.getByLabelText('수정일 시작'), { target: { value: '2026-03-01' } });

+    fireEvent.change(screen.getByLabelText('수정일 끝'), { target: { value: '2026-02-01' } });

+    expect(screen.getByRole('alert').textContent).toContain('늦습니다');

+    expect((screen.getByRole('button', { name: '필터 적용' }) as HTMLButtonElement).disabled).toBe(true);

+

+    fireEvent.change(screen.getByLabelText('수정일 끝'), { target: { value: '2026-03-31' } });

+    fireEvent.click(screen.getByRole('button', { name: '필터 적용' }));

+    const url = new URL(navigate.mock.calls[0][0], 'http://x');

+    expect(url.pathname).toBe('/search');

+    expect(Object.fromEntries(url.searchParams)).toEqual({

+      q: 'power', state: 'Released', site_id: 'S1', project_id: 'P1', updated_from: '2026-03-01', updated_to: '2026-03-31',

+    });

+  });

+

+  it('saves every filter and reopens a saved search with them', async () => {

+    const saved: SavedSearch = {

+      id: 's1', owner_id: 'u', name: '승인 문서', query: 'spec', created_at: '2026-01-01T00:00:00Z',

+      filters: { object_type: 'Document', state: 'Released', updated_from: '2026-01-01' },

+    };

+    vi.spyOn(api, 'getSavedSearches').mockResolvedValue([saved]);

+    vi.spyOn(api, 'searchRecords').mockResolvedValue(empty);

+    const create = vi.spyOn(api, 'createSavedSearch').mockResolvedValue({ ...saved, id: 's2', name: 'new' });

+    const navigate = vi.fn();

+    render(<SearchPage query="spec" filters={{ state: 'Review' }} navigate={navigate} />);

+

+    fireEvent.click(await screen.findByRole('button', { name: '승인 문서' }));

+    const url = new URL(navigate.mock.calls[0][0], 'http://x');

+    expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'spec', object_type: 'Document', state: 'Released', updated_from: '2026-01-01' });

+

+    fireEvent.change(screen.getByLabelText('저장 검색 이름'), { target: { value: 'new' } });

+    fireEvent.click(screen.getByRole('button', { name: '현재 검색 저장' }));

+    await waitFor(() => expect(create).toHaveBeenCalled());

+    expect(create.mock.calls[0][2]).toMatchObject({ state: 'Review' });

+  });

+});

diff --git a/apps/web/src/pages/SearchPage.tsx b/apps/web/src/pages/SearchPage.tsx

index 08a478d..0feb6e3 100644

--- a/apps/web/src/pages/SearchPage.tsx

+++ b/apps/web/src/pages/SearchPage.tsx

@@ -1,5 +1,5 @@

 import { useEffect, useState, type FormEvent } from 'react';

-import { createSavedSearch, deleteSavedSearch, getSavedSearches, searchRecords } from '../api';

+import { FILTER_KEYS, createSavedSearch, deleteSavedSearch, getSavedSearches, searchRecords } from '../api';

 import { ErrorNotice } from '../components/ErrorNotice';

 import type { SavedSearch, SearchFilters, SearchResult } from '../types';

 

@@ -9,8 +9,9 @@ export function SearchPage({ query, filters, navigate }: { query: string; filter

   const [saved, setSaved] = useState<SavedSearch[]>([]);

   const [saveName, setSaveName] = useState('');

   const [saving, setSaving] = useState(false);

-  const [objectType, setObjectType] = useState<SearchFilters['object_type']>(filters.object_type ?? '');

-  const [classification, setClassification] = useState(filters.classification ?? '');

+  const [draft, setDraft] = useState<SearchFilters>(filters);

+  const setField = (key: keyof SearchFilters, value: string) => setDraft((current) => ({ ...current, [key]: value }));

+  const invalidRange = Boolean(draft.updated_from && draft.updated_to && draft.updated_from > draft.updated_to);

   useEffect(() => {

     const controller = new AbortController();

     getSavedSearches(controller.signal).then(setSaved).catch((reason: unknown) => {

@@ -27,43 +28,41 @@ export function SearchPage({ query, filters, navigate }: { query: string; filter

         if (reason instanceof Error && reason.name !== 'AbortError') setError('통합검색 결과를 불러오지 못했습니다.');

       });

     return () => controller.abort();

-  }, [query, filters.object_type, filters.classification]);

+  }, [query, ...FILTER_KEYS.map((key) => filters[key] ?? '')]);

   const modeLabel = result?.mode === 'opensearch' ? 'OpenSearch' : result?.mode === 'degraded-database' ? 'DB 대체검색' : 'DB 검색';

   const save = async () => {

     if (saving || query.trim().length < 2 || !saveName.trim()) return;

     setSaving(true);

     try {

-      const selectedFilters = { object_type: objectType, classification };

-      const created = await createSavedSearch(saveName.trim(), query.trim(), selectedFilters);

+      const created = await createSavedSearch(saveName.trim(), query.trim(), draft);

       setSaved((items) => [created, ...items]);

       setSaveName('');

       setError(null);

-    } catch { setError('검색을 저장하지 못했습니다. 이름이 중복되는지 확인하세요.'); }

+    } catch { setError('검색을 저장하지 못했습니다. 이름 중복 또는 저장 한도(50개)를 확인하세요.'); }

     finally { setSaving(false); }

   };

   const remove = async (id: string) => {

     try { await deleteSavedSearch(id); setSaved((items) => items.filter((item) => item.id !== id)); setError(null); }

     catch { setError('저장 검색을 삭제하지 못했습니다.'); }

   };

-  const applyFilters = (event: FormEvent) => {

-    event.preventDefault();

-    const params = new URLSearchParams({ q: query.trim() });

-    if (objectType) params.set('object_type', objectType);

-    if (classification) params.set('classification', classification);

+  const go = (text: string, source: SearchFilters) => {

+    const params = new URLSearchParams({ q: text });

+    for (const key of FILTER_KEYS) if (source[key]) params.set(key, source[key] as string);

     navigate(`/search?${params.toString()}`);

   };

-  const openSavedSearch = (item: SavedSearch) => {

-    const params = new URLSearchParams({ q: item.query });

-    if (item.filters?.object_type) params.set('object_type', item.filters.object_type);

-    if (item.filters?.classification) params.set('classification', item.filters.classification);

-    navigate(`/search?${params.toString()}`);

+  const applyFilters = (event: FormEvent) => {

+    event.preventDefault();

+    if (!invalidRange) go(query.trim(), draft);

   };

+  const openSavedSearch = (item: SavedSearch) => go(item.query, item.filters ?? {});

+  const stateLabels: Record<string, string> = { InWork: '작업중', Review: '검토', Released: '승인', Superseded: '대체됨', Obsolete: '폐기' };

+  const summarize = (item: SavedSearch) => [item.query, item.filters?.object_type && (item.filters.object_type === 'PartMaster' ? '품목' : '문서'), item.filters?.classification, item.filters?.state && stateLabels[item.filters.state], item.filters?.site_id && `사업장 ${item.filters.site_id}`, item.filters?.project_id && `프로젝트 ${item.filters.project_id}`, (item.filters?.updated_from || item.filters?.updated_to) && `${item.filters.updated_from ?? ''}~${item.filters.updated_to ?? ''}`].filter(Boolean).join(' · ');

   return <>

     <div className="page-heading"><div><p className="eyebrow">ENTERPRISE SEARCH</p><h1>통합검색</h1><p>“{query}”에 대한 품목·문서 결과입니다.</p></div>{result && <span className={`search-mode search-mode--${result.mode}`}>{modeLabel}</span>}</div>

     {error && <ErrorNotice message={error} />}

     {result?.mode === 'degraded-database' && <div className="alert alert--warning"><strong>검색 기능 저하</strong><span>OpenSearch 장애로 PostgreSQL 메타데이터 검색을 사용하고 있습니다.</span></div>}

-    <section className="panel list-workspace" aria-label="검색 필터"><div className="panel__heading"><h2>검색 필터</h2></div><form className="search-filters" ON-SUBMIT={applyFilters}><label>유형<select aria-label="검색 유형" value={objectType} ON-CHANGE={(event) => setObjectType(event.target.value as SearchFilters['object_type'])}><option value="">전체</option><option value="PartMaster">품목</option><option value="Document">문서</option></select></label><label>분류<input aria-label="분류 필터" value={classification} ON-CHANGE={(event) => setClassification(event.target.value)} maxLength={50} placeholder="예: PCB, DRAWING" /></label><button className="button button--primary" type="submit" disabled={query.trim().length < 2}>필터 적용</button></form></section>

-    <section className="panel list-workspace" aria-label="저장 검색"><div className="panel__heading"><h2>내 저장 검색</h2></div><form className="saved-search-form" ON-SUBMIT={(event) => { event.preventDefault(); void save(); }}><input aria-label="저장 검색 이름" value={saveName} ON-CHANGE={(event) => setSaveName(event.target.value)} maxLength={100} placeholder="검색 이름" /><button className="button button--quiet" type="submit" disabled={saving || !saveName.trim() || query.trim().length < 2}>현재 검색 저장</button></form><ul className="saved-search-list">{saved.map((item) => <li key={item.id}><button className="table-link" type="button" ON-CLICK={() => openSavedSearch(item)}>{item.name}</button><span>{item.query}{item.filters?.object_type ? ` · ${item.filters.object_type === 'PartMaster' ? '품목' : '문서'}` : ''}{item.filters?.classification ? ` · ${item.filters.classification}` : ''}</span><button className="button button--quiet" type="button" aria-label={`${item.name} 삭제`} ON-CLICK={() => void remove(item.id)}>삭제</button></li>)}</ul></section>

+    <section className="panel list-workspace" aria-label="검색 필터"><div className="panel__heading"><h2>검색 필터</h2></div><form className="search-filters" ON-SUBMIT={applyFilters}><label>유형<select aria-label="검색 유형" value={draft.object_type ?? ''} ON-CHANGE={(event) => setField('object_type', event.target.value)}><option value="">전체</option><option value="PartMaster">품목</option><option value="Document">문서</option></select></label><label>상태<select aria-label="상태 필터" value={draft.state ?? ''} ON-CHANGE={(event) => setField('state', event.target.value)}><option value="">전체</option>{Object.entries(stateLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label>분류<input aria-label="분류 필터" value={draft.classification ?? ''} ON-CHANGE={(event) => setField('classification', event.target.value)} maxLength={50} placeholder="예: PCB, DRAWING" /></label><label>사업장<input aria-label="사업장 필터" value={draft.site_id ?? ''} ON-CHANGE={(event) => setField('site_id', event.target.value)} maxLength={36} placeholder="사업장 ID" /></label><label>프로젝트<input aria-label="프로젝트 필터" value={draft.project_id ?? ''} ON-CHANGE={(event) => setField('project_id', event.target.value)} maxLength={100} placeholder="프로젝트 ID" /></label><label>수정일 시작(KST)<input type="date" aria-label="수정일 시작" value={draft.updated_from ?? ''} ON-CHANGE={(event) => setField('updated_from', event.target.value)} /></label><label>수정일 끝(KST)<input type="date" aria-label="수정일 끝" value={draft.updated_to ?? ''} ON-CHANGE={(event) => setField('updated_to', event.target.value)} /></label><button className="button button--primary" type="submit" disabled={query.trim().length < 2 || invalidRange}>필터 적용</button>{invalidRange && <span role="alert" className="field-error">수정일 시작이 끝보다 늦습니다.</span>}<button className="button button--quiet" type="button" ON-CLICK={() => go(query.trim(), {})}>필터 초기화</button></form></section>

+    <section className="panel list-workspace" aria-label="저장 검색"><div className="panel__heading"><h2>내 저장 검색</h2></div><form className="saved-search-form" ON-SUBMIT={(event) => { event.preventDefault(); void save(); }}><input aria-label="저장 검색 이름" value={saveName} ON-CHANGE={(event) => setSaveName(event.target.value)} maxLength={100} placeholder="검색 이름" /><button className="button button--quiet" type="submit" disabled={saving || !saveName.trim() || query.trim().length < 2}>현재 검색 저장</button></form><ul className="saved-search-list">{saved.map((item) => <li key={item.id}><button className="table-link" type="button" ON-CLICK={() => openSavedSearch(item)}>{item.name}</button><span>{summarize(item)}</span><button className="button button--quiet" type="button" aria-label={`${item.name} 삭제`} ON-CLICK={() => void remove(item.id)}>삭제</button></li>)}</ul></section>

     <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RESULTS</p><h2>검색 결과</h2></div><span className="count-pill">{result?.items.length ?? 0}</span></div><div className="table-wrap"><table><thead><tr><th>유형</th><th>번호</th><th>명칭</th><th>분류</th><th>사업장</th><th>프로젝트</th></tr></thead><tbody>{result && result.items.length === 0 && <tr><td colSpan={6} className="table-state">권한 범위에서 일치하는 결과가 없습니다.</td></tr>}{result?.items.map((item) => <tr key={`${item.object_type}-${item.id}`}><td>{item.object_type === 'PartMaster' ? '품목' : '문서'}</td><td>{item.object_type === 'PartMaster' ? <button className="table-link" ON-CLICK={() => navigate(`/products/${item.id}`)}>{item.number}</button> : <strong>{item.number}</strong>}</td><td>{item.title}</td><td>{item.classification}</td><td>{item.site_id ?? '공통'}</td><td>{item.project_id ?? '공통'}</td></tr>)}</tbody></table></div></section>

   </>;

 }

diff --git a/apps/web/src/styles.css b/apps/web/src/styles.css

index 8c81a45..6bba477 100644

--- a/apps/web/src/styles.css

+++ b/apps/web/src/styles.css

@@ -329,13 +329,14 @@ tbody tr:hover { background: #f8faff; }

 .global-search-wrap { position: relative; min-width: 0; }

 .search-suggestions { position: absolute; z-index: 20; top: calc(100% + 6px); left: 0; right: 0; overflow: hidden; border: 1px solid var(--line); border-radius: 8px; background: white; box-shadow: 0 10px 24px #10182824; }

 .search-suggestions button { display: grid; width: 100%; grid-template-columns: 48px minmax(100px, auto) 1fr; gap: 10px; align-items: center; padding: 11px 13px; border: 0; border-bottom: 1px solid #edf0f4; background: white; text-align: left; }

-.search-suggestions button:hover, .search-suggestions button:focus { background: #f8faff; }

+.search-suggestions button:hover, .search-suggestions button:focus, .search-suggestions button.is-active { background: #f8faff; }

+.search-filters .field-error { color: #b42318; font-size: 12px; align-self: center; }

 .search-suggestions button span, .search-suggestions button small { color: var(--muted); font-size: 11px; }

 .search-suggestions button strong { color: var(--brand); font-size: 12px; }

 .saved-search-form { display: flex; gap: 8px; }

 .saved-search-form input { flex: 1; min-height: 38px; padding: 0 11px; border: 1px solid var(--line); border-radius: 7px; }

 .search-filters { display: flex; align-items: end; flex-wrap: wrap; gap: 12px; }

-.search-filters label { display: grid; min-width: 180px; gap: 6px; color: var(--muted); font-size: 12px; font-weight: 700; }

+.search-filters label { display: grid; min-width: 140px; gap: 6px; color: var(--muted); font-size: 12px; font-weight: 700; }

 .search-filters select, .search-filters input { min-height: 38px; padding: 0 10px; border: 1px solid var(--line); border-radius: 7px; background: white; color: var(--ink); }

 .search-filters input { min-width: 220px; }

 .saved-search-list { margin: 14px 0 0; padding: 0; list-style: none; }

@@ -363,6 +364,12 @@ tbody tr:hover { background: #f8faff; }

 .file-scan { padding: 3px 7px; border-radius: 999px; font-weight: 700; }

 .file-scan--clean { color: #067647 !important; background: #ecfdf3; }

 .file-scan--infected, .file-scan--error { color: #b42318 !important; background: #fef3f2; }

+.file-scan--expired { color: #93370d !important; background: #fffaeb; }

+.document-file-failures { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--line, #d0d5dd); }

+.file-failure-reason { color: var(--muted); font-size: 11px; }

+.file-lock { color: var(--muted); font-size: 11px; }

+.file-lock--held { color: #93370d; font-weight: 700; }

+.document-files-toolbar label.is-disabled { opacity: 0.5; cursor: not-allowed; }

 

 @media (max-width: 1080px) {

   .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }

diff --git a/apps/web/src/types.ts b/apps/web/src/types.ts

index 4d34b15..4a77e07 100644

--- a/apps/web/src/types.ts

+++ b/apps/web/src/types.ts

@@ -139,6 +139,17 @@ export interface FileUploadSession {

   status: 'AWAITING_UPLOAD' | 'CLEAN' | 'INFECTED' | 'ERROR' | 'EXPIRED';

   error: string | null;

   expires_at: string;

+  created_at?: string;

+}

+

+export interface DocumentCheckout {

+  revision_id: string;

+  state: string;

+  checked_out_by: string | null;

+  checked_out_at: string | null;

+  expires_at: string | null;

+  held_by_me: boolean;

+  can_force_release: boolean;

 }

 

 export interface AuditEvent {

@@ -185,6 +196,18 @@ export interface SavedSearch {

 export interface SearchFilters {

   object_type?: 'PartMaster' | 'Document' | '';

   classification?: string;

+  state?: string;

+  site_id?: string;

+  project_id?: string;

+  updated_from?: string;

+  updated_to?: string;

+}

+

+export interface SuggestItem {

+  object_type: 'PartMaster' | 'Document';

+  id: string;

+  number: string;

+  title: string;

 }

 

 export interface BomRedlineLine {

@@ -230,15 +253,28 @@ export interface IntegrationReconciliationItem {

   event_id: string;

   event_type: string;

   payload_hash: string | null;

-  targets: Partial<Record<'ERP' | 'MES', string>>;

+  targets: Partial<Record<IntegrationTarget, string>>;

+  target_details?: Partial<Record<IntegrationTarget, { attempts: number; last_error: string | null; updated_at: string }>>;

+  /** 대상별 필드 불일치. null은 0012 이전 기록이라 업무 필드를 대사하지 못한 상태. */

+  mismatches?: Partial<Record<IntegrationTarget, IntegrationMismatch[] | null>>;

   received_at: string;

   reconciled: boolean;

 }

 

+export type IntegrationTarget = 'ERP' | 'MES';

+

+export interface IntegrationMismatch {

+  path: string;

+  expected: unknown;

+  actual: unknown;

+}

+

 export interface IntegrationReconciliation {

   delivery_count: number;

   event_count: number;

   reconciled_count: number;

   pending_count: number;

+  failed_count?: number;

+  mismatch_count?: number;

   items: IntegrationReconciliationItem[];

 }

diff --git a/domains/core/checklist.md b/domains/core/checklist.md

index 317f70a..7f1ce50 100644

--- a/domains/core/checklist.md

+++ b/domains/core/checklist.md

@@ -150,3 +150,47 @@

 - [x] 보안 검토 반영: 범위 밖 하위 품목은 비교·CSV에서 제외(`filter_bom_scope`와 동일 정책), CSV 수식 주입 방어.

 - [x] 시험: API 37개(신규 6), Web 9개(신규 2), Chrome E2E 38개(신규 11). Ruff(변경 파일)·TypeScript·빌드 통과.

 - [x] 독립 reviewer 반영: 리비전 비교의 오래된 선택값(자기 자신 비교) 수정, build_redline 반복 하위품목·구 기준선 단위시험 2개 추가. 재검증 API 39개·Web 9개·Chrome E2E 38개 통과.

+

+## 2026-12-09 B-09 모의 ERP/MES 업무 필드 대사와 오류 재처리

+

+- [x] grill-me로 범위 확정: 수신 payload ↔ PLM 원본 대사(품번·리비전·상태, 기준선 체크섬·릴리스 시각, 라인 수량·단위), 대상별 실패 기록, 관리자 수동 재처리 API, 연계 화면 표시.

+- [x] `0012_integration_projection.sql`: 상태에 `FAILED` 추가, `projection`·`attempts`·`last_error`·`updated_at` 컬럼.

+- [x] 소비자: 적용 시점 projection 보관, 실패는 대상별 FAILED·예외 유형만 기록(원인 전문은 로그), 재전달 시 FAILED 재적용. DB 오류 후 rollback하고 FAILED 기록.

+- [x] 대사: Outbox `aggregate_id` 기준으로 맞춰 기존 이중 집계 결함 수정. Released↔Superseded는 불일치 아님. projection 없는 이전 기록은 "미검증"으로 완료에서 제외.

+- [x] `POST /api/v1/integrations/deliveries/{event_id}/reprocess`(admin): 감사 `integration.reprocessed`의 before에 이전 상태·payload 해시·불일치 경로 기록.

+- [x] Web 연계 화면: 실패·필드 불일치 지표, 대상별 시도 횟수·오류 유형·불일치 목록, 재처리 버튼.

+- [x] 시험: API 46개(신규 7), Web 11개(신규 2), Chrome E2E 38개. Ruff(변경 파일)·TypeScript·빌드 통과.

+- [x] reviewer·security-reviewer 반영: rollback 후 FAILED 기록, 감사 before 보강, Outbox 결정적 조회, 미검증 행 완료 제외, 재처리 실패 후 화면 갱신.

+

+## 2026-12-09 B-10 파일 통제 예외

+

+- [x] grill-me로 범위 확정: 통제된 다운로드, 확장자·형식 정책, 감염·오류·만료 처리, 체크아웃 잠금. MinIO 실연동은 B-PC Gate 01로 이월.

+- [x] `0013_document_checkout.sql`: 문서 리비전에 체크아웃 보유자·시각·만료. 잠금은 ETag(version)를 올리지 않는다.

+- [x] 다운로드: `GET /api/v1/file-versions/{id}/content`. 문서 범위 확인, CLEAN만 허용, API 스트리밍, 감사 `file_version.downloaded`. 응답 형식은 확장자로 서버가 정하고 `nosniff`·CSP sandbox를 붙인다.

+- [x] 형식 정책: 설정값 허용 확장자, 이중 확장자·실행 파일 위장·제어문자·비NFC 파일명, 확장자↔content-type 불일치를 422로 거부.

+- [x] 실패 처리: 실패 업로드 목록 API(감염·오류·만료, 비관리자는 본인 것만), 화면 배지·재업로드. 스캐너 사유에서 예외 원문 제거.

+- [x] 체크아웃: 체크아웃·체크인·관리자 강제 해제(사유 필수·감사), 24시간 만료, 상태 전이 시 자동 해제. 업로드 시작·본문 전송·검사 완료 때 타인 잠금이면 막는다.

+- [x] 시험: API 73개(신규 27), Web 18개(신규 7), Chrome E2E 50개(신규 12). Ruff(변경 파일)·TypeScript·빌드 통과.

+- [x] reviewer·security-reviewer 반영: 행 잠금, 재체크아웃 무연장, finalize 잠금 검사, 서버 고정 content-type, 실패 목록 SQL 필터, 화면 늦은 응답 무시·부분 실패 허용.

+

+## 2026-12-10 B-11 검색 필터·자동완성

+- [x] `/search` 필터: 상태·사업장·프로젝트·수정일 범위(권한 범위와 AND, 범위 확대 불가, 거꾸로 된 범위 422)

+- [x] `/search/suggest` 번호·이름 접두 제안(권한 범위, 최대 8건, DB 조회)

+- [x] 저장 검색에 모든 필터 저장(키 하얀리스트, 길이·상태·날짜 검증, 날짜 정규화)

+- [x] Web: 필터 UI·초기화, `GlobalSearchBox` 키보드 선택, 선택 후 재조회 방지

+- [x] 검증: API 78, Web 24, Chrome E2E 55, 리뷰어·보안 검토 반영

+- [ ] OpenSearch 실연동은 B-PC Gate 01에서 확인

+

+## 2026-12-10 시험 DB 분리 (A안)

+- [x] API 시험을 인메모리 SQLite(StaticPool)로 전환, 스키마는 세션당 1회, 시험 사이에는 데이터만 삭제

+- [x] 전체 API 시험 3분 55초 → 55초(78개 통과). 시험이 `test_axplm.db`를 쓰지 않아 파일 공유 충돌이 사라짐

+- [x] B안 검증 후 미채택: pytest-xdist를 A-PC에서 측정하니 -n 2는 2분 14초, -n 4는 1분 40초, -n 8은 3분 5초로 직렬(약 50초)보다 느렸다. 워커마다 앱 import 비용이 커서다. 직렬 유지, 의존성은 되돌렸다

+

+## 2026-12-10 B-12 B-09~B-11 후속 정리

+- [x] 검색 상태·수정일 필터는 최신 리비전(created_at, 동률은 id) 기준

+- [x] 수정일은 KST 하루 기준(UTC로 환산해 비교). OpenSearch 후처리는 유형별 일괄 조회

+- [x] 저장 검색 사용자당 50개(소프트 한도, 동시 요청 시 약간 초과 가능)

+- [x] auditor 대사 조회는 전사 허용(결정). 대사는 최근 200개 이벤트 창, 쌍 projection 1회 계산

+- [x] NATS 실패 메시지: 지연 재전달 후 5회에서 term. settle 실패는 로그만 남김

+- [x] 스캐너는 다른 사용자 잠금 중이면 승격 복사·삭제 없이 대기(세션 만료가 상한), 해제 뒤 완료

+- [ ] B-PC: 소비자 max_deliver·DLQ 설정, 대사 페이지 처리, 상태 필터 PostgreSQL 실행계획 확인

diff --git a/domains/core/context-notes.md b/domains/core/context-notes.md

index b9cfe0f..0f1df4b 100644

--- a/domains/core/context-notes.md

+++ b/domains/core/context-notes.md

@@ -354,3 +354,54 @@ CTF 지원팀(Codex)의 PLM G0 개발계획을 검토·승인했다. ADR·소유

 - CSV는 `=`, `+`, `-`, `@`, 탭, CR로 시작하는 셀 앞에 `'`를 붙인다. UTF-8 BOM을 포함한다. XLSX 내보내기는 후속이다.

 - UI는 `RedlinePanel` 컴포넌트로 추출해 품목 작업공간과 변경 상세가 공유한다. 변경 상세의 "Redline 열기"는 대상 리비전과 그보다 앞선 릴리스 리비전을 비교한다.

 - 푸시는 사용자 결정으로 보류 중이다. 필요 시 `PLM-08.md`로 정리해 GitHub 백업과 B-PC 전달을 한다.

+

+## 2026-12-09 B-09 모의 ERP/MES 업무 필드 대사와 오류 재처리

+

+- 대사 기준은 "모의 소비자가 적용 시점에 보관한 projection ↔ 현재 PLM 원본"이다. 실제 외부 ERP/MES 반영 확인이 아니다. 화면 각주에도 명시했다.

+- 이벤트 키는 CloudEvent `id` = ECO id = `OutboxEvent.aggregate_id`다. 기존 대사는 Outbox 행 id로 묶어 미수신 이벤트가 이중 집계됐고, 이번에 함께 고쳤다.

+- 수동 재처리는 현재 PLM 원본으로 projection을 다시 만든다. 그래서 불일치가 사라지므로 감사 before에 덮인 payload 해시와 불일치 경로(값 제외)를 남긴다.

+- 후속(미반영, 리뷰 지적):

+  - auditor 대사 조회에 site/project 스코프가 없다. `GET /audit-events`와 같은 기존 패턴이라 "auditor 전사 조회" 정책 확정이 필요하다.

+  - 영구 실패 메시지의 nak 무한 재전달: NATS `max_deliver`·backoff 또는 FAILED ack 후 수동 재처리 정책이 필요하다.

+  - 대사 조회는 delivery마다 원본을 다시 읽는다(N+1, 페이지 없음). 이력이 쌓이면 limit·캐시가 필요하다.

+  - 재처리 경로의 projection 실패·동시 생성 IntegrityError는 500이다. 행 잠금이 없다.

+  - auditor에게도 재처리 버튼이 보인다. 누르면 서버가 403으로 막는다.

+- 0012는 SQLite 테스트로만 검증했다. PostgreSQL 적용은 Gate 01(B-PC)에서 확인한다.

+

+## 2026-12-09 B-10 파일 통제 예외

+

+- 잠금은 권고형이다. 업로드 세션 생성, 본문 PUT, 스캔 결과 확정(finalize)에서만 타인 잠금을 막는다. 발급된 presigned PUT URL로 MinIO에 직접 쓰는 경로는 막지 못한다. 강제하려면 업로드 URL 발급 방식을 바꿔야 한다(결정 대기).

+- 체크아웃은 `revision.version`을 올리지 않는다. 그래서 잠금을 걸어도 상태 전이의 `If-Match`가 그대로 유효하다. 만료는 읽는 시점에 판정하며 별도 정리 작업이 없다. 같은 사용자의 재체크아웃은 만료를 연장하지 않는다.

+- 다운로드는 API가 저장소를 읽어 스트리밍한다. 응답 content-type은 사용자 신고값이 아니라 확장자로 정한다. 감사는 스트림 시작 전에 기록하므로 "다운로드 시작" 기록이며, 저장소 오류로 본문이 끊겨도 남는다.

+- 형식 정책은 확장자 허용 목록과 확장자↔content-type 대응만 본다. 내용(매직 바이트) 검사는 하지 않았고, 필요하면 스캐너 단계에 추가한다.

+- 후속(미반영): 업로드 세션 응답의 `object_key` 노출, 다운로드 동시성·속도 제한, 사용자별 체크아웃 상한, 파일명 오브젝트 키 분리. MinIO 다운로드 실연동과 PostgreSQL 0013 적용은 B-PC Gate 01에서 확인한다.

+- E2E는 MinIO 없이 돌리므로 감염 세션과 CLEAN 파일 버전을 SQLite에 직접 넣어 시드한다. 다운로드 본문은 API 시험의 메모리 저장소로만 확인했다.

+

+## 2026-12-10 B-11 검색 필터·자동완성

+

+- 결정: 필터는 상태·사업장·프로젝트·수정일, 자동완성은 접두 제안 API(DB), 저장 검색에 전체 필터 반영.

+- 상태·수정일은 리비전 기준이다. 조건을 모두 만족하는 리비전이 하나라도 있으면 일치한다(현재 상태가 아님). 날짜는 UTC 기준 일 경계다.

+- OpenSearch 경로는 색인에 상태·수정일이 없어 5배 더 가져와 DB로 후처리한다(`ponytail`). N+1이며 결과가 limit보다 적을 수 있다.

+- 후속: 상태를 "최신 리비전 기준"으로 바꿀지, 날짜 시간대(KST) 정책, 색인에 상태·수정일 추가, 저장 검색 개수 상한, suggest 부분일치 여부(현재 접두만), 검색 N+1 일괄 조회, 저장 시 적용되지 않은 draft 필터가 저장되는 동작.

+

+## 2026-12-10 B-12 후속 정리 결정

+

+- 상태 필터: 최신 리비전 기준(결정). 수정일 KST. 저장 검색 50개. auditor 대사 전사 조회. nak는 5회 후 term. 체크아웃은 발급·스캐너·확정 단계에서 차단.

+- 스캐너 잠금: 일시 상태라 파일을 지우지 않고 재시도한다(리뷰 지적 반영).

+- 후속: 소비자 `max_deliver`·`ack_wait` 명시와 DLQ(B-PC), 대사 창을 넘는 페이지 처리, 저장 한도 동시성 엄격화, 제안 부분일치 여부.

+

+## 2026-12-10 세션 인계 (B-12 커밋 이후)

+

+1. **완료**

+   - B-08~B-12와 시험 DB 인메모리 전환(API 시험 55초)을 커밋했다(미푸시). 검증: API 84, Web 24, Chrome E2E 55.

+   - pytest-xdist는 A-PC에서 더 느려 미채택.

+2. **남은 일(순서)**

+   1. Gate 01(PostgreSQL·Keycloak·MinIO·NATS·OpenSearch 실연동)은 B-PC에서. 0011~0013 마이그레이션, MinIO 다운로드, OpenSearch 필터 후처리, NATS 재전달 확인.

+   2. 위 B-12 후속 목록.

+3. **결정 대기**

+   - Gate 02 코드를 Gate 01보다 먼저 진행할지. PLM-09 인계 문서 작성 시점(GitHub 백업·B-PC 전달).

+4. **환경**

+   - A-PC에는 Docker가 없다. push는 사용자 결정으로 보류 중이다.

+5. **주의**

+   - `ruff format`은 변경 파일에만. `docs/reports/AX-PLM-development-progress-v1.3.0.html`·`v1.4.0.html`은 내 파일이 아니므로 커밋하지 않는다.

+   - 릴리스 이벤트 키는 ECO id(`OutboxEvent.aggregate_id`).

diff --git a/scripts/e2e-browser.mjs b/scripts/e2e-browser.mjs

index c82807d..576fc7d 100644

--- a/scripts/e2e-browser.mjs

+++ b/scripts/e2e-browser.mjs

@@ -310,7 +310,41 @@ async function main() {

   await jsonRequest(apiBase, `/api/v1/revisions/${rlRevB.id}/bom-lines`, 'POST', { child_revision_id: rlChild2.revision.id, find_number: '0025', quantity: '1' });

   await releaseRevision(rlRevB, rlEcoB);

 

-  mockOidc = await startMockOidcProvider(oidcPort, webBase);

+  // 파일 통제 시나리오: 검사 통과·감염 파일 버전과 다른 사용자의 체크아웃 잠금을 업무 API로 만든다.

+  const fcNumber = `E2E-FC-${runId}`;

+  const fcSite = await jsonRequest(apiBase, '/api/v1/sites', 'POST', { code: `FC${runId}`, name: 'File control site' });

+  const fcDoc = await jsonRequest(apiBase, '/api/v1/documents', 'POST', {

+    document_number: `E2E-DOC-${runId}`, title: 'E2E 파일 통제 도면', classification: 'DRAWING', site_id: fcSite.id,

+  });

+  const fcDocRev = await jsonRequest(apiBase, `/api/v1/documents/${fcDoc.id}/revisions`, 'POST', { revision: 'A' });

+  const fcPart = await partAndRevision(fcNumber, 'File control part');

+  await jsonRequest(apiBase, '/api/v1/object-relations', 'POST', {

+    source_type: 'PartRevision', source_id: fcPart.revision.id, target_type: 'DocumentRevision', target_id: fcDocRev.id, relation_type: 'Drawing',

+  });

+  // 업로드 세션 API는 MinIO(지역 조회)가 필요해 이 로컬 실행에서는 쓸 수 없다. 스캐너 결과와 같은 상태를 DB에 직접 둔다.

+  const seed = spawnSync(python, ['-I', '-c', `

+import sys

+from datetime import timedelta

+from axplm.database import SessionLocal

+from axplm.models import FileUploadSession, FileVersion, utc_now

+doc_id, rev_id = sys.argv[1:3]

+with SessionLocal() as db:

+    db.add(FileUploadSession(document_revision_id=rev_id, file_name='fc-infected.step', object_key=f'quarantine/{doc_id}/{rev_id}/infected',

+        expected_sha256='b' * 64, expected_size_bytes=4, content_type='model/step', status='INFECTED', error='EICAR-Test-Signature',

+        expires_at=utc_now() + timedelta(minutes=15), created_by='browser-e2e'))

+    db.add(FileVersion(document_revision_id=rev_id, version=1, file_name='fc-clean.step', object_key=f'documents/{doc_id}/{rev_id}/clean/fc-clean.step',

+        sha256='b' * 64, size_bytes=4, content_type='model/step', scan_status='CLEAN', created_by='browser-e2e'))

+    db.commit()

+`, fcDoc.id, fcDocRev.id], {

+    cwd: tempDir,

+    env: { ...process.env, PYTHONPATH: path.join(apiDir, 'src'), AXPLM_DATABASE_URL: 'sqlite:///./browser-e2e.db' },

+    encoding: 'utf-8',

+  });

+  assert.equal(seed.status, 0, `file control seed failed: ${seed.stderr}`);

+  const otherUser = { 'X-User-ID': 'e2e-other', 'X-Roles': 'designer', 'X-Site-IDs': fcSite.id };

+  await jsonRequest(apiBase, `/api/v1/document-revisions/${fcDocRev.id}/checkout`, 'POST', undefined, otherUser);

+

+  mockOidc =await startMockOidcProvider(oidcPort, webBase);

 

   start('web', process.execPath, [path.join(webDir, 'node_modules', 'vite', 'bin', 'vite.js'), '--config', path.join(webDir, 'vite.config.ts'), '--host', '127.0.0.1', '--port', String(webPort), '--strictPort'], {

     cwd: webDir,

@@ -356,11 +390,17 @@ async function main() {

 

   await cdp.evaluate(`document.querySelector('input[aria-label="통합검색"]').focus()`);

   await cdp.send('Input.insertText', { text: topNumber });

+  check('Autocomplete suggests part by number prefix', await browserWait('Autocomplete', `[...document.querySelectorAll('.search-suggestions [role="option"]')].some(el => el.innerText.includes(${JSON.stringify(topNumber)}))`));

   await cdp.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });

   await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });

   await cdp.evaluate(`document.querySelector('.global-search').requestSubmit()`);

   check('Search result shown', await browserWait('Search results', `location.pathname === '/search' && [...document.querySelectorAll('section table tbody tr')].some(row => row.innerText.includes(${JSON.stringify(topNumber)}))`));

   check('Search uses DB mode', await browserWait('Search DB mode', `document.querySelector('.search-mode')?.innerText.includes('DB 검색')`));

+  await cdp.evaluate(`(() => { const el = document.querySelector('select[aria-label="상태 필터"]'); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, 'Obsolete'); el.dispatchEvent(new Event('change', { bubbles: true })); })()`);

+  await clickByText('.search-filters button', '필터 적용');

+  check('State filter narrows search to none', await browserWait('State filter', `location.search.includes('state=Obsolete') && document.body.innerText.includes('권한 범위에서 일치하는 결과가 없습니다.')`));

+  await clickByText('.search-filters button', '필터 초기화');

+  check('Filter reset restores results', await browserWait('Filter reset', `!location.search.includes('state=') && [...document.querySelectorAll('section table tbody tr')].some(row => row.innerText.includes(${JSON.stringify(topNumber)}))`));

 

   await clickByText('.sidebar nav button', '변경');

   check('Change list rendered', await browserWait('Change list', `document.body.innerText.includes(${JSON.stringify(changeNumber)})`));

@@ -385,6 +425,24 @@ async function main() {

   await clickByText('.object-actions button', '리비전 비교');

   check('Part Redline shows moved find number', await browserWait('Part Redline', `document.querySelector('.redline-panel')?.innerText.includes('0020 → 0025')`));

 

+  await clickByText('.sidebar nav button', '제품');

+  await browserWait('File control part list', `document.body.innerText.includes(${JSON.stringify(fcNumber)})`);

+  await clickByText('.table-link', fcNumber);

+  await browserWait('File control part workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(fcNumber)})`);

+  await clickByText('.workspace-tabs button', '문서');

+  const toolbarHas = (text) => `document.querySelector('.document-files-toolbar')?.innerText.includes(${JSON.stringify(text)})`;

+  const uploadDisabled = `document.querySelector('.document-files-toolbar input[type="file"]')?.disabled`;

+  check('Failed upload shows infected state and reason', await browserWait('Failed uploads', `(() => { const t = document.querySelector('.document-file-failures')?.innerText ?? ''; return t.includes('감염 격리') && t.includes('EICAR-Test-Signature'); })()`));

+  check('Download offered for clean file only', await cdp.evaluate(`[...document.querySelectorAll('.document-file-list:not(.document-file-failures) button')].filter(el => el.textContent.includes('다운로드')).length === 1`));

+  check('Other user checkout lock shown', await browserWait('Checkout lock', toolbarHas('e2e-other님이 체크아웃 중')));

+  check('Upload disabled while locked by another user', await cdp.evaluate(uploadDisabled));

+  check('Admin sees force release', await cdp.evaluate(`[...document.querySelectorAll('.document-files-toolbar button')].some(el => el.textContent.includes('강제 해제'))`));

+  await jsonRequest(apiBase, `/api/v1/document-revisions/${fcDocRev.id}/checkout/force-release`, 'POST', { reason: 'e2e release' });

+  await clickByText('.document-files-toolbar button', '새로고침');

+  check('Force release re-enables upload and checkout', await browserWait('Lock released', `${toolbarHas('체크아웃 없음')} && !(${uploadDisabled})`));

+  await clickByText('.document-files-toolbar button', '체크아웃');

+  check('Own checkout shows check-in', await browserWait('Own checkout', `${toolbarHas('내가 체크아웃 중')} && [...document.querySelectorAll('.document-files-toolbar button')].some(el => el.textContent.trim() === '체크인')`));

+

   const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png' });

   writeFileSync(path.join(resultsDir, 'browser-e2e-change-impact.png'), Buffer.from(screenshot.data, 'base64'));

   await clickByText('.profile', 'PL');

````

