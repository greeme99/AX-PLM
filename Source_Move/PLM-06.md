# PLM-06 — PLM-05 이후 증분 개발 내용

- 기준: 현재 작업 트리의 변경 파일과 PLM-05 이후 추가 파일
- 포함 증분: 검색 필터·저장조건, BOM Redline 예외 표시, 문서 파일 업로드/검사 확인, 모의 ERP/MES 수신·대사 UI/API, 게이트 증거 대조
- Docker 실제 구성요소 통합은 보류 상태이며 이 문서의 포함 내용은 런타임 통합 통과를 의미하지 않음
- 아래 수정 파일은 PLM-05 기준의 unified diff, 신규 파일은 전체 내용을 담음

## 변경 파일 목록

- 수정: `apps/api/src/axplm/main.py`
- 수정: `apps/api/src/axplm/models.py`
- 수정: `apps/api/src/axplm/schemas.py`
- 수정: `apps/api/src/axplm/search.py`
- 수정: `apps/api/src/axplm/storage.py`
- 수정: `apps/web/src/WorkspaceApp.tsx`
- 수정: `apps/web/src/api.ts`
- 수정: `apps/web/src/pages/PartWorkspace.tsx`
- 수정: `apps/web/src/pages/SearchPage.tsx`
- 수정: `apps/web/src/styles.css`
- 수정: `apps/web/src/types.ts`
- 수정: `deploy/README.md`
- 수정: `deploy/compose.yml`
- 수정: `docs/02-prd-fs.md`
- 수정: `docs/07-test-plan.md`
- 수정: `docs/contracts/openapi.json`
- 수정: `docs/implementation-status.md`
- 수정: `docs/release-gates/01-component-integration.md`
- 수정: `domains/core/checklist.md`
- 수정: `domains/core/context-notes.md`
- 추가: `apps/api/migrations/0009_saved_search_filters.sql`
- 추가: `apps/api/migrations/0010_integration_deliveries.sql`
- 추가: `apps/api/src/axplm/integration_adapter.py`
- 추가: `apps/web/src/components/DocumentFileList.tsx`
- 추가: `apps/web/src/pages/IntegrationsPage.tsx`

## 수정 파일 증분

### `apps/api/src/axplm/main.py`

````diff
diff --git a/apps/api/src/axplm/main.py b/apps/api/src/axplm/main.py
index 0191766..254eb1e 100644
--- a/apps/api/src/axplm/main.py
+++ b/apps/api/src/axplm/main.py
@@ -1,5 +1,6 @@
 from __future__ import annotations
 
+import hashlib
 from contextlib import asynccontextmanager
 from datetime import UTC, datetime, timedelta
 from uuid import uuid4
@@ -24,6 +25,8 @@ from .models import (
     EngineeringChange,
     FileUploadSession,
     FileVersion,
+    IntegrationDelivery,
+    OutboxEvent,
     ObjectRelation,
     PartMaster,
     PartRevision,
@@ -711,6 +714,84 @@ def post_file_upload_session(
     return rendered
 
 
+@app.put(
+    "/api/v1/file-upload-sessions/{upload_session_id}/content",
+    status_code=202,
+    tags=["documents"],
+)
+async def put_file_upload_content(
+    upload_session_id: str,
+    request: Request,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(require_any_role("designer", "quality")),
+    storage: ObjectStorage = Depends(get_object_storage),
+) -> dict:
+    upload = db.get(FileUploadSession, upload_session_id)
+    if upload is None:
+        raise DomainError(
+            "UPLOAD_SESSION_NOT_FOUND", "Upload session was not found", status_code=404
+        )
+    revision = get_document_revision_or_404(db, upload.document_revision_id)
+    enforce_document_scope(principal, revision.document)
+    if revision.state == "Released":
+        raise DomainError(
+            "RELEASED_DOCUMENT_IMMUTABLE",
+            "Released document revision cannot accept files",
+            status_code=409,
+        )
+    if upload.created_by != principal.user_id and "admin" not in principal.roles:
+        raise DomainError(
+            "UPLOAD_SESSION_FORBIDDEN", "Upload session belongs to another user", status_code=403
+        )
+    if upload.status != "AWAITING_UPLOAD":
+        raise DomainError(
+            "UPLOAD_SESSION_FINALIZED", "Upload session is already finalized", status_code=409
+        )
+    expires_at = (
+        upload.expires_at.replace(tzinfo=UTC)
+        if upload.expires_at.tzinfo is None
+        else upload.expires_at
+    )
+    if expires_at <= datetime.now(UTC):
+        raise DomainError("UPLOAD_SESSION_EXPIRED", "Upload session has expired", status_code=410)
+    if upload.expected_size_bytes > 100 * 1024 * 1024:
+        raise DomainError("UPLOAD_TOO_LARGE", "Maximum API upload size is 100 MB", status_code=413)
+    content_length = request.headers.get("content-length")
+    if content_length:
+        try:
+            declared_length = int(content_length)
+        except ValueError as exc:
+            raise DomainError(
+                "INVALID_CONTENT_LENGTH", "Content-Length must be an integer", status_code=400
+            ) from exc
+        if declared_length != upload.expected_size_bytes:
+            raise DomainError(
+                "UPLOAD_SIZE_MISMATCH",
+                "Content length differs from the declared size",
+                status_code=422,
+            )
+    content_buffer = bytearray()
+    async for chunk in request.stream():
+        content_buffer.extend(chunk)
+        if len(content_buffer) > upload.expected_size_bytes:
+            raise DomainError(
+                "UPLOAD_SIZE_MISMATCH", "Uploaded size exceeds the declared size", status_code=422
+            )
+    content = bytes(content_buffer)
+    if len(content) != upload.expected_size_bytes:
+        raise DomainError(
+            "UPLOAD_SIZE_MISMATCH", "Uploaded size differs from the declared size", status_code=422
+        )
+    if hashlib.sha256(content).hexdigest() != upload.expected_sha256:
+        raise DomainError(
+            "UPLOAD_CHECKSUM_MISMATCH",
+            "Uploaded checksum differs from the declared SHA-256",
+            status_code=422,
+        )
+    storage.put_object(upload.object_key, content, upload.content_type)
+    return {"id": upload.id, "status": "AWAITING_SCAN", "size_bytes": len(content)}
+
+
 @app.get(
     "/api/v1/file-upload-sessions/pending",
     response_model=list[FileUploadRead],
@@ -731,6 +812,30 @@ def list_pending_file_upload_sessions(
     )
 
 
+@app.get(
+    "/api/v1/file-upload-sessions/{upload_session_id}",
+    response_model=FileUploadRead,
+    tags=["documents"],
+)
+def get_file_upload_session(
+    upload_session_id: str,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(get_principal),
+) -> FileUploadSession:
+    upload = db.get(FileUploadSession, upload_session_id)
+    if upload is None:
+        raise DomainError(
+            "UPLOAD_SESSION_NOT_FOUND", "Upload session was not found", status_code=404
+        )
+    revision = get_document_revision_or_404(db, upload.document_revision_id)
+    enforce_document_scope(principal, revision.document)
+    if upload.created_by != principal.user_id and "admin" not in principal.roles:
+        raise DomainError(
+            "UPLOAD_SESSION_FORBIDDEN", "Upload session belongs to another user", status_code=403
+        )
+    return upload
+
+
 @app.post(
     "/api/v1/file-upload-sessions/{upload_session_id}/scan-result",
     response_model=FileScanResultRead,
@@ -1147,6 +1252,8 @@ def get_digital_thread(
 def search_parts(
     q: str = Query(min_length=2, max_length=200),
     limit: int = Query(default=25, ge=1, le=100),
+    object_type: str | None = Query(default=None, pattern=r"^(PartMaster|Document)$"),
+    classification: str | None = Query(default=None, min_length=1, max_length=50),
     db: Session = Depends(get_db),
     principal: Principal = Depends(get_principal),
     search_backend: OpenSearchBackend | None = Depends(get_search_backend),
@@ -1178,6 +1285,8 @@ def search_parts(
                 q,
                 site_ids=None if "admin" in principal.roles else set(principal.site_ids),
                 project_ids=None if "admin" in principal.roles else set(principal.project_ids),
+                object_type=object_type,
+                classification=classification,
                 limit=limit * 2,
             )
             items = []
@@ -1220,6 +1329,10 @@ def search_parts(
         .order_by(PartMaster.part_number)
         .limit(limit)
     )
+    if object_type == "Document":
+        part_statement = part_statement.where(false())
+    if classification is not None:
+        part_statement = part_statement.where(PartMaster.classification == classification)
     document_statement = (
         select(Document)
         .where(
@@ -1231,6 +1344,10 @@ def search_parts(
         .order_by(Document.document_number)
         .limit(limit)
     )
+    if object_type == "PartMaster":
+        document_statement = document_statement.where(false())
+    if classification is not None:
+        document_statement = document_statement.where(Document.classification == classification)
     if "admin" not in principal.roles:
         part_statement = (
             part_statement.where(PartMaster.site_id.in_(principal.site_ids))
@@ -1279,7 +1396,13 @@ def create_saved_search(
     principal: Principal = Depends(get_principal),
 ) -> SavedSearch:
     saved = SavedSearch(
-        owner_id=principal.user_id, name=payload.name.strip(), query=payload.query.strip()
+        owner_id=principal.user_id,
+        name=payload.name.strip(),
+        query=payload.query.strip(),
+        filters={
+            "object_type": payload.filters.get("object_type"),
+            "classification": payload.filters.get("classification"),
+        },
     )
     db.add(saved)
     try:
@@ -1327,6 +1450,64 @@ def get_audit_events(
     return db.scalars(statement).all()
 
 
+@app.get("/api/v1/integrations/reconciliation", tags=["integrations"])
+def get_integration_reconciliation(
+    db: Session = Depends(get_db),
+    _: Principal = Depends(require_any_role("admin", "auditor")),
+) -> dict:
+    release_events = db.scalars(
+        select(OutboxEvent)
+        .where(OutboxEvent.event_type == "com.axplm.product.released.v1")
+        .order_by(OutboxEvent.created_at.desc())
+    ).all()
+    rows = db.execute(
+        select(
+            IntegrationDelivery.event_id,
+            IntegrationDelivery.event_type,
+            IntegrationDelivery.target_system,
+            IntegrationDelivery.status,
+            IntegrationDelivery.payload_hash,
+            IntegrationDelivery.received_at,
+        ).order_by(IntegrationDelivery.received_at.desc())
+    ).all()
+    targets: dict[str, dict] = {}
+    for row in rows:
+        item = targets.setdefault(
+            row.event_id,
+            {
+                "event_id": row.event_id,
+                "event_type": row.event_type,
+                "payload_hash": row.payload_hash,
+                "targets": {},
+                "received_at": row.received_at,
+            },
+        )
+        item["targets"][row.target_system] = row.status
+    for event in release_events:
+        targets.setdefault(
+            event.id,
+            {
+                "event_id": event.id,
+                "event_type": event.event_type,
+                "payload_hash": None,
+                "targets": {},
+                "received_at": event.created_at,
+            },
+        )
+    deliveries = list(targets.values())
+    for item in deliveries:
+        item["reconciled"] = (
+            item["targets"].get("ERP") == "APPLIED" and item["targets"].get("MES") == "APPLIED"
+        )
+    return {
+        "delivery_count": len(rows),
+        "event_count": len(deliveries),
+        "reconciled_count": sum(1 for item in deliveries if item["reconciled"]),
+        "pending_count": sum(1 for item in deliveries if not item["reconciled"]),
+        "items": deliveries,
+    }
+
+
 @app.post("/api/v1/ai/query", response_model=AiAnswer, tags=["ai"])
 def post_ai_query(
     payload: AiQuery,
````

### `apps/api/src/axplm/models.py`

````diff
diff --git a/apps/api/src/axplm/models.py b/apps/api/src/axplm/models.py
index 69cf4ba..aba080f 100644
--- a/apps/api/src/axplm/models.py
+++ b/apps/api/src/axplm/models.py
@@ -273,6 +273,7 @@ class SavedSearch(Base):
     owner_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
     name: Mapped[str] = mapped_column(String(100), nullable=False)
     query: Mapped[str] = mapped_column(String(200), nullable=False)
+    filters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
 
 
@@ -343,6 +344,22 @@ class OutboxEvent(Base):
     )
 
 
+class IntegrationDelivery(Base):
+    __tablename__ = "integration_deliveries"
+    __table_args__ = (
+        UniqueConstraint("event_id", "target_system", name="uq_integration_delivery_target"),
+    )
+
+    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
+    event_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
+    event_type: Mapped[str] = mapped_column(String(200), nullable=False)
+    target_system: Mapped[str] = mapped_column(String(32), nullable=False)
+    status: Mapped[str] = mapped_column(String(20), default="APPLIED", nullable=False)
+    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
+    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
+    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
+
+
 class IdempotencyRecord(Base):
     __tablename__ = "idempotency_records"
     __table_args__ = (UniqueConstraint("actor", "route", "key", name="uq_idempotency"),)
````

### `apps/api/src/axplm/schemas.py`

````diff
diff --git a/apps/api/src/axplm/schemas.py b/apps/api/src/axplm/schemas.py
index 4464c66..ec16206 100644
--- a/apps/api/src/axplm/schemas.py
+++ b/apps/api/src/axplm/schemas.py
@@ -412,6 +412,7 @@ class SearchRead(BaseModel):
 class SavedSearchCreate(BaseModel):
     name: str = Field(min_length=1, max_length=100)
     query: str = Field(min_length=2, max_length=200)
+    filters: dict[str, str | None] = Field(default_factory=dict)
 
     @model_validator(mode="after")
     def nonblank_values(self):
@@ -425,6 +426,7 @@ class SavedSearchRead(OrmModel):
     owner_id: str
     name: str
     query: str
+    filters: dict[str, str | None]
     created_at: datetime
````

### `apps/api/src/axplm/search.py`

````diff
diff --git a/apps/api/src/axplm/search.py b/apps/api/src/axplm/search.py
index 5fe33f8..f330fb4 100644
--- a/apps/api/src/axplm/search.py
+++ b/apps/api/src/axplm/search.py
@@ -99,6 +99,8 @@ class OpenSearchBackend:
         *,
         site_ids: set[str] | None,
         project_ids: set[str] | None,
+        object_type: str | None = None,
+        classification: str | None = None,
         limit: int,
     ) -> list[SearchHit]:
         filters: list[dict] = []
@@ -118,6 +120,10 @@ class OpenSearchBackend:
                     }
                 }
             )
+        if object_type is not None:
+            filters.append({"term": {"object_type": object_type}})
+        if classification is not None:
+            filters.append({"term": {"classification": classification}})
         payload = {
             "size": limit,
             "_source": ["object_type", "object_id"],
````

### `apps/api/src/axplm/storage.py`

````diff
diff --git a/apps/api/src/axplm/storage.py b/apps/api/src/axplm/storage.py
index 8541512..6fb3654 100644
--- a/apps/api/src/axplm/storage.py
+++ b/apps/api/src/axplm/storage.py
@@ -3,6 +3,7 @@ from __future__ import annotations
 from collections.abc import Iterable
 from datetime import timedelta
 from functools import lru_cache
+from io import BytesIO
 from typing import Protocol
 
 from minio import Minio
@@ -16,6 +17,8 @@ class ObjectStorage(Protocol):
 
     def ensure_bucket(self) -> None: ...
 
+    def put_object(self, object_key: str, content: bytes, content_type: str) -> None: ...
+
     def iter_object(self, object_key: str) -> Iterable[bytes]: ...
 
     def copy_object(self, source_key: str, destination_key: str) -> None: ...
@@ -41,6 +44,15 @@ class MinioObjectStorage:
         if not self.client.bucket_exists(self.bucket):
             self.client.make_bucket(self.bucket)
 
+    def put_object(self, object_key: str, content: bytes, content_type: str) -> None:
+        self.client.put_object(
+            self.bucket,
+            object_key,
+            BytesIO(content),
+            length=len(content),
+            content_type=content_type,
+        )
+
     def iter_object(self, object_key: str) -> Iterable[bytes]:
         response = self.client.get_object(self.bucket, object_key)
         try:
````

### `apps/web/src/WorkspaceApp.tsx`

````diff
diff --git a/apps/web/src/WorkspaceApp.tsx b/apps/web/src/WorkspaceApp.tsx
index 70e1405..2b2cc24 100644
--- a/apps/web/src/WorkspaceApp.tsx
+++ b/apps/web/src/WorkspaceApp.tsx
@@ -4,6 +4,7 @@ import { type AuthUser, initializeAuth, login, logout } from './auth';
 import { ChangesPage } from './pages/ChangesPage';
 import { ChangeWorkspace } from './pages/ChangeWorkspace';
 import { DashboardPage } from './pages/DashboardPage';
+import { IntegrationsPage } from './pages/IntegrationsPage';
 import { PartWorkspace } from './pages/PartWorkspace';
 import { ProductsPage } from './pages/ProductsPage';
 import { SearchPage } from './pages/SearchPage';
@@ -72,7 +73,8 @@ export default function WorkspaceApp() {
   else if (changeMatch) page = <ChangeWorkspace changeId={changeMatch[1]} navigate={navigate} />;
   else if (pathname === '/products') page = <ProductsPage key={route} navigate={navigate} />;
   else if (pathname === '/changes') page = <ChangesPage navigate={navigate} />;
-  else if (pathname === '/search') page = <SearchPage key={route} query={new URLSearchParams(route.split('?')[1] ?? '').get('q') ?? ''} navigate={navigate} />;
+  else if (pathname === '/search') { const params = new URLSearchParams(route.split('?')[1] ?? ''); page = <SearchPage key={route} query={params.get('q') ?? ''} filters={{ object_type: (params.get('object_type') as 'PartMaster' | 'Document' | null) ?? '', classification: params.get('classification') ?? '' }} navigate={navigate} />; }
+  else if (pathname === '/integrations') page = <IntegrationsPage />;
   else if (pathname === '/') page = <DashboardPage navigate={navigate} />;
   else page = <PlaceholderPage title={navigation.find((item) => item.path === activePath)?.label ?? '작업공간'} />;
   const submitSearch = (event: FormEvent) => { event.preventDefault(); if (globalQuery.trim().length >= 2) navigate(`/search?q=${encodeURIComponent(globalQuery.trim())}`); };
````

### `apps/web/src/api.ts`

````diff
diff --git a/apps/web/src/api.ts b/apps/web/src/api.ts
index 3768d87..b58acdb 100644
--- a/apps/web/src/api.ts
+++ b/apps/web/src/api.ts
@@ -7,10 +7,14 @@ import type {
   ChangeImpact,
   ChangePage,
   DigitalThread,
+  DocumentFileVersion,
+  FileUploadSession,
+  IntegrationReconciliation,
   Part,
   PartPage,
   Revision,
   SearchResult,
+  SearchFilters,
   SavedSearch,
   BomRedline,
   BomBaseline,
@@ -102,19 +106,53 @@ export function getDigitalThread(revisionId: string, signal?: AbortSignal): Prom
   return request(`/api/v1/revisions/${revisionId}/digital-thread`, { signal });
 }
 
-export function searchRecords(query: string, signal?: AbortSignal): Promise<SearchResult> {
-  return request(`/api/v1/search?q=${encodeURIComponent(query)}&limit=100`, { signal });
+export function getDocumentFiles(revisionId: string, signal?: AbortSignal): Promise<DocumentFileVersion[]> {
+  return request(`/api/v1/document-revisions/${revisionId}/files`, { signal });
+}
+
+export function createDocumentUpload(revisionId: string, file: File, sha256: string): Promise<FileUploadSession> {
+  return request(`/api/v1/document-revisions/${revisionId}/upload-sessions`, {
+    method: 'POST',
+    headers: { 'Content-Type': 'application/json' },
+    body: JSON.stringify({ file_name: file.name, expected_sha256: sha256, expected_size_bytes: file.size, content_type: file.type || 'application/octet-stream' }),
+  });
+}
+
+export async function uploadDocumentContent(sessionId: string, file: File): Promise<void> {
+  const response = await fetch(`${API_BASE_URL}/api/v1/file-upload-sessions/${sessionId}/content`, {
+    method: 'PUT', body: file, headers: { ...authHeaders(), 'Content-Type': file.type || 'application/octet-stream' },
+  });
+  if (!response.ok) {
+    let message = '파일 업로드에 실패했습니다.';
+    try { const body = await response.json() as ApiError; message = body.message || message; } catch { /* Keep a safe fallback message. */ }
+    throw new AxPlmApiError(message, 'FILE_UPLOAD_FAILED', response.headers.get('X-Correlation-ID') ?? '');
+  }
+}
+
+export function getUploadSession(sessionId: string, signal?: AbortSignal): Promise<FileUploadSession> {
+  return request(`/api/v1/file-upload-sessions/${sessionId}`, { signal });
+}
+
+export function getIntegrationReconciliation(signal?: AbortSignal): Promise<IntegrationReconciliation> {
+  return request('/api/v1/integrations/reconciliation', { signal });
+}
+
+export function searchRecords(query: string, signal?: AbortSignal, filters: SearchFilters = {}): Promise<SearchResult> {
+  const params = new URLSearchParams({ q: query, limit: '100' });
+  if (filters.object_type) params.set('object_type', filters.object_type);
+  if (filters.classification) params.set('classification', filters.classification);
+  return request(`/api/v1/search?${params}`, { signal });
 }
 
 export function getSavedSearches(signal?: AbortSignal): Promise<SavedSearch[]> {
   return request('/api/v1/search/saved', { signal });
 }
 
-export function createSavedSearch(name: string, query: string): Promise<SavedSearch> {
+export function createSavedSearch(name: string, query: string, filters: SearchFilters): Promise<SavedSearch> {
   return request('/api/v1/search/saved', {
     method: 'POST',
     headers: { 'Content-Type': 'application/json' },
-    body: JSON.stringify({ name, query }),
+    body: JSON.stringify({ name, query, filters: { object_type: filters.object_type || null, classification: filters.classification || null } }),
   });
 }
````

### `apps/web/src/pages/PartWorkspace.tsx`

````diff
diff --git a/apps/web/src/pages/PartWorkspace.tsx b/apps/web/src/pages/PartWorkspace.tsx
index 5047725..7849080 100644
--- a/apps/web/src/pages/PartWorkspace.tsx
+++ b/apps/web/src/pages/PartWorkspace.tsx
@@ -1,6 +1,7 @@
-import { useEffect, useMemo, useState, type UIEvent } from 'react';
+import { Fragment, useEffect, useMemo, useState, type UIEvent } from 'react';
 import { compareBomBaselines, getBomBaselines, getBomExplosion, getDigitalThread, getPart, getPartRevisions, getWhereUsed } from '../api';
 import { ErrorNotice } from '../components/ErrorNotice';
+import { DocumentFileList } from '../components/DocumentFileList';
 import { StatusBadge } from '../components/StatusBadge';
 import type { BomBaseline, BomNode, BomRedline, DigitalThread, Part, Revision } from '../types';
 import { stateTone } from '../ui';
@@ -35,6 +36,8 @@ export function PartWorkspace({ partId, navigate }: { partId: string; navigate:
   const [compareBaselineId, setCompareBaselineId] = useState('');
   const [redline, setRedline] = useState<BomRedline | null>(null);
   const [compareError, setCompareError] = useState<string | null>(null);
+  const [comparing, setComparing] = useState(false);
+  const [redlineFilter, setRedlineFilter] = useState<'all' | 'added' | 'removed' | 'modified'>('all');
   const [selectedNode, setSelectedNode] = useState<BomNode | null>(null);
   const [error, setError] = useState<string | null>(null);
   useEffect(() => {
@@ -74,17 +77,23 @@ export function PartWorkspace({ partId, navigate }: { partId: string; navigate:
   const revision = revisions.find((item) => item.id === revisionId);
   const loadRedline = async () => {
     const ordered = [...baselines].sort((a, b) => a.created_at.localeCompare(b.created_at));
-    if (ordered.length < 2) return;
+    if (ordered.length < 2) { setCompareError('비교하려면 기준선이 2개 이상 필요합니다.'); return; }
     const source = ordered.find((item) => item.id === compareBaselineId) ?? ordered[0];
     const target = ordered[ordered.length - 1];
-    if (!source || !target || source.id === target.id) return;
+    if (!source || !target || source.id === target.id) { setCompareError('최신 기준선과 다른 기준선을 선택하세요.'); return; }
     setCompareError(null);
+    setComparing(true);
     try {
       setRedline(await compareBomBaselines(source.id, target.id));
+      setRedlineFilter('all');
     } catch {
       setCompareError('기준선 비교를 불러오지 못했습니다.');
+      setRedline(null);
+    } finally {
+      setComparing(false);
     }
   };
+  const visibleRedline = redline?.items.filter((item) => redlineFilter === 'all' || item.change === redlineFilter) ?? [];
   const tabs = [['details', '기본정보'], ['bom', 'EBOM'], ['where-used', 'Where-used'], ['documents', '문서'], ['changes', '변경'], ['audit', '감사']];
-  return <><button className="breadcrumb" type="button" onClick={() => navigate('/products')}>제품 / 품목 검색</button><div className="object-header"><div><p className="eyebrow">PART WORKSPACE</p><h1>{part.part_number} <span>/ Rev {revision?.revision ?? '-'}</span></h1><p>{part.name}</p></div><div className="object-actions"><button className="button button--quiet" disabled={baselines.length < 2} onClick={() => void loadRedline()}>기준선 비교</button><button className="button button--quiet">ECR 생성</button><button className="button button--primary">검토 제출</button></div></div><div className="configuration-bar"><label>리비전 <select value={revisionId} onChange={(event) => setRevisionId(event.target.value)}>{revisions.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label><span>구성 규칙: 최신 작업/릴리스</span><span>효력일: 현재</span><span>사업장: {part.site_id ?? '미지정'}</span>{revision && <StatusBadge label={revision.state} tone={stateTone(revision.state)} />}</div>{baselines.length > 1 && <div className="redline-toolbar"><label>비교 기준선 <select value={compareBaselineId} onChange={(event) => setCompareBaselineId(event.target.value)}>{baselines.slice().sort((a,b) => a.created_at.localeCompare(b.created_at)).slice(0,-1).map((baseline) => <option key={baseline.id} value={baseline.id}>{new Date(baseline.created_at).toLocaleString('ko-KR')} · {baseline.checksum.slice(0,8)}</option>)}</select></label><span>최신 기준선과 선택 기준선을 비교합니다.</span><button className="button button--primary" onClick={() => void loadRedline()}>비교 실행</button></div>}{compareError && <ErrorNotice message={compareError} />}{redline && <section className="panel redline-panel"><div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>기준선 변경</h2></div></div><div className="redline-counts"><span>추가 {redline.counts.added}</span><span>삭제 {redline.counts.removed}</span><span>수정 {redline.counts.modified}</span></div><div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th></tr></thead><tbody>{redline.items.length === 0 && <tr><td colSpan={6} className="table-state">기준선 간 변경이 없습니다.</td></tr>}{redline.items.map((item) => <tr key={item.find_number} className={`redline-row redline-row--${item.change}`}><td>{item.find_number}</td><td>{item.change === 'added' ? '추가' : item.change === 'removed' ? '삭제' : '수정'}</td><td>{item.changed_fields.map((field) => field === 'child_revision_id' ? '품목' : field === 'quantity' ? '수량' : field === 'unit' ? '단위' : field === 'alternate_group' ? '대체 그룹' : field === 'alternate_priority' ? '대체 우선순위' : field).join(', ')}</td><td>{item.before ? `${item.before.part_number} Rev ${item.before.revision} · ${item.before.quantity} ${item.before.unit}` : '—'}</td><td>{item.after ? `${item.after.part_number} Rev ${item.after.revision} · ${item.after.quantity} ${item.after.unit}` : '—'}</td><td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td></tr>)}</tbody></table></div></section>}<div className="workspace-tabs" role="tablist">{tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div><div className="work-mode-layout"><section className="panel structure-workspace"><div className="structure-toolbar"><strong>{tab === 'where-used' ? '상위 사용처' : tab === 'bom' ? '제품 구조' : tabs.find(([id]) => id === tab)?.[1]}</strong><div><button className="button button--quiet">열 설정</button><button className="button button--quiet">필터</button></div></div>{tab === 'bom' && <BomTable nodes={bom} onSelect={setSelectedNode} />}{tab === 'where-used' && <BomTable nodes={whereUsed} onSelect={setSelectedNode} />}{tab === 'details' && <dl className="property-grid"><dt>품목번호</dt><dd>{part.part_number}</dd><dt>품명</dt><dd>{part.name}</dd><dt>분류</dt><dd>{part.classification}</dd><dt>프로젝트</dt><dd>{part.project_id ?? '공통'}</dd><dt>설명</dt><dd>{revision?.description ?? '설명 없음'}</dd></dl>}{tab === 'documents' && <div className="table-wrap"><table><thead><tr><th>관계</th><th>문서번호</th><th>Rev</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.documents.length === 0 && <tr><td colSpan={5} className="table-state">연결된 문서가 없습니다.</td></tr>}{digitalThread?.documents.map((document) => <tr key={document.relation_id}><td>{document.relation_type}</td><td><strong>{document.document_number}</strong></td><td>{document.revision}</td><td>{document.title}</td><td><StatusBadge label={document.state} tone={stateTone(document.state)} /></td></tr>)}</tbody></table></div>}{tab === 'changes' && <div className="table-wrap"><table><thead><tr><th>변경번호</th><th>유형</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.changes.length === 0 && <tr><td colSpan={4} className="table-state">관련 변경이 없습니다.</td></tr>}{digitalThread?.changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td></tr>)}</tbody></table></div>}{tab === 'audit' && <div className="table-wrap"><table><thead><tr><th>일시</th><th>작업</th><th>사용자</th><th>사유</th></tr></thead><tbody>{digitalThread?.audit_events.length === 0 && <tr><td colSpan={4} className="table-state">표시 가능한 감사 이벤트가 없습니다.</td></tr>}{digitalThread?.audit_events.map((event) => <tr key={event.id}><td>{new Date(event.created_at).toLocaleString('ko-KR')}</td><td>{event.action}</td><td>{event.actor}</td><td>{event.reason ?? '-'}</td></tr>)}</tbody></table></div>}</section><aside className="panel details-panel"><p className="eyebrow">DETAILS MODE</p><h2>{selectedNode?.part_number ?? part.part_number}</h2>{selectedNode ? <dl><dt>리비전</dt><dd>{selectedNode.revision}</dd><dt>수량</dt><dd>{formatQuantity(selectedNode.cumulative_quantity)} {selectedNode.unit}</dd><dt>경로 깊이</dt><dd>{selectedNode.depth}</dd><dt>상태</dt><dd>{selectedNode.state}</dd></dl> : <p>구조의 행을 선택하면 속성과 관계를 한 화면에서 확인할 수 있습니다.</p>}<hr /><h3>Digital Thread</h3><ul className="relation-list"><li>관련 문서 <strong>{digitalThread?.documents.length ?? 0}</strong></li><li>관련 변경 <strong>{digitalThread?.changes.length ?? 0}</strong></li><li>감사 이벤트 <strong>{digitalThread?.audit_events.length ?? 0}</strong></li></ul></aside></div></>;
+  return <><button className="breadcrumb" type="button" onClick={() => navigate('/products')}>제품 / 품목 검색</button><div className="object-header"><div><p className="eyebrow">PART WORKSPACE</p><h1>{part.part_number} <span>/ Rev {revision?.revision ?? '-'}</span></h1><p>{part.name}</p></div><div className="object-actions"><button className="button button--quiet" disabled={baselines.length < 2} onClick={() => void loadRedline()}>기준선 비교</button><button className="button button--quiet">ECR 생성</button><button className="button button--primary">검토 제출</button></div></div><div className="configuration-bar"><label>리비전 <select value={revisionId} onChange={(event) => setRevisionId(event.target.value)}>{revisions.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label><span>구성 규칙: 최신 작업/릴리스</span><span>효력일: 현재</span><span>사업장: {part.site_id ?? '미지정'}</span>{revision && <StatusBadge label={revision.state} tone={stateTone(revision.state)} />}</div>{baselines.length > 1 && <div className="redline-toolbar"><label>비교 기준선 <select value={compareBaselineId} onChange={(event) => setCompareBaselineId(event.target.value)}>{baselines.slice().sort((a,b) => a.created_at.localeCompare(b.created_at)).slice(0,-1).map((baseline) => <option key={baseline.id} value={baseline.id}>{new Date(baseline.created_at).toLocaleString('ko-KR')} · {baseline.checksum.slice(0,8)}</option>)}</select></label><span>최신 기준선과 선택 기준선을 비교합니다.</span><button className="button button--primary" disabled={comparing} onClick={() => void loadRedline()}>{comparing ? "비교 중…" : "비교 실행"}</button></div>}{compareError && <ErrorNotice message={compareError} />}{redline && <section className="panel redline-panel"><div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>기준선 변경</h2></div></div><div className="redline-counts"><button type="button" aria-pressed={redlineFilter === "all"} onClick={() => setRedlineFilter("all")}>전체 {redline.items.length}</button><button type="button" aria-pressed={redlineFilter === "added"} onClick={() => setRedlineFilter("added")}>추가 {redline.counts.added}</button><button type="button" aria-pressed={redlineFilter === "removed"} onClick={() => setRedlineFilter("removed")}>삭제 {redline.counts.removed}</button><button type="button" aria-pressed={redlineFilter === "modified"} onClick={() => setRedlineFilter("modified")}>수정 {redline.counts.modified}</button></div><div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th></tr></thead><tbody>{visibleRedline.length === 0 && <tr><td colSpan={6} className="table-state">{redline.items.length === 0 ? "기준선 간 변경이 없습니다." : "선택한 변경 유형이 없습니다."}</td></tr>}{visibleRedline.map((item) => <tr key={item.find_number} className={`redline-row redline-row--${item.change}`}><td>{item.find_number}</td><td>{item.change === 'added' ? '추가' : item.change === 'removed' ? '삭제' : '수정'}</td><td>{item.changed_fields.map((field) => field === 'child_revision_id' ? '품목' : field === 'quantity' ? '수량' : field === 'unit' ? '단위' : field === 'alternate_group' ? '대체 그룹' : field === 'alternate_priority' ? '대체 우선순위' : field).join(', ')}</td><td>{item.before ? `${item.before.part_number} Rev ${item.before.revision} · ${item.before.quantity} ${item.before.unit}` : '—'}</td><td>{item.after ? `${item.after.part_number} Rev ${item.after.revision} · ${item.after.quantity} ${item.after.unit}` : '—'}</td><td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td></tr>)}</tbody></table></div></section>}<div className="workspace-tabs" role="tablist">{tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div><div className="work-mode-layout"><section className="panel structure-workspace"><div className="structure-toolbar"><strong>{tab === 'where-used' ? '상위 사용처' : tab === 'bom' ? '제품 구조' : tabs.find(([id]) => id === tab)?.[1]}</strong><div><button className="button button--quiet">열 설정</button><button className="button button--quiet">필터</button></div></div>{tab === 'bom' && <BomTable nodes={bom} onSelect={setSelectedNode} />}{tab === 'where-used' && <BomTable nodes={whereUsed} onSelect={setSelectedNode} />}{tab === 'details' && <dl className="property-grid"><dt>품목번호</dt><dd>{part.part_number}</dd><dt>품명</dt><dd>{part.name}</dd><dt>분류</dt><dd>{part.classification}</dd><dt>프로젝트</dt><dd>{part.project_id ?? '공통'}</dd><dt>설명</dt><dd>{revision?.description ?? '설명 없음'}</dd></dl>}{tab === 'documents' && <div className="table-wrap"><table><thead><tr><th>관계</th><th>문서번호</th><th>Rev</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.documents.length === 0 && <tr><td colSpan={5} className="table-state">연결된 문서가 없습니다.</td></tr>}{digitalThread?.documents.map((document) => <Fragment key={document.relation_id}><tr key={`${document.relation_id}-document`}><td>{document.relation_type}</td><td><strong>{document.document_number}</strong></td><td>{document.revision}</td><td>{document.title}</td><td><StatusBadge label={document.state} tone={stateTone(document.state)} /></td></tr><tr key={`${document.relation_id}-files`}><td colSpan={5} className="document-files-cell"><DocumentFileList revisionId={document.document_revision_id} /></td></tr></Fragment>)}</tbody></table></div>}{tab === 'changes' && <div className="table-wrap"><table><thead><tr><th>변경번호</th><th>유형</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.changes.length === 0 && <tr><td colSpan={4} className="table-state">관련 변경이 없습니다.</td></tr>}{digitalThread?.changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td></tr>)}</tbody></table></div>}{tab === 'audit' && <div className="table-wrap"><table><thead><tr><th>일시</th><th>작업</th><th>사용자</th><th>사유</th></tr></thead><tbody>{digitalThread?.audit_events.length === 0 && <tr><td colSpan={4} className="table-state">표시 가능한 감사 이벤트가 없습니다.</td></tr>}{digitalThread?.audit_events.map((event) => <tr key={event.id}><td>{new Date(event.created_at).toLocaleString('ko-KR')}</td><td>{event.action}</td><td>{event.actor}</td><td>{event.reason ?? '-'}</td></tr>)}</tbody></table></div>}</section><aside className="panel details-panel"><p className="eyebrow">DETAILS MODE</p><h2>{selectedNode?.part_number ?? part.part_number}</h2>{selectedNode ? <dl><dt>리비전</dt><dd>{selectedNode.revision}</dd><dt>수량</dt><dd>{formatQuantity(selectedNode.cumulative_quantity)} {selectedNode.unit}</dd><dt>경로 깊이</dt><dd>{selectedNode.depth}</dd><dt>상태</dt><dd>{selectedNode.state}</dd></dl> : <p>구조의 행을 선택하면 속성과 관계를 한 화면에서 확인할 수 있습니다.</p>}<hr /><h3>Digital Thread</h3><ul className="relation-list"><li>관련 문서 <strong>{digitalThread?.documents.length ?? 0}</strong></li><li>관련 변경 <strong>{digitalThread?.changes.length ?? 0}</strong></li><li>감사 이벤트 <strong>{digitalThread?.audit_events.length ?? 0}</strong></li></ul></aside></div></>;
 }
````

### `apps/web/src/pages/SearchPage.tsx`

````diff
diff --git a/apps/web/src/pages/SearchPage.tsx b/apps/web/src/pages/SearchPage.tsx
index e65d55b..08a478d 100644
--- a/apps/web/src/pages/SearchPage.tsx
+++ b/apps/web/src/pages/SearchPage.tsx
@@ -1,14 +1,16 @@
-import { useEffect, useState } from 'react';
+import { useEffect, useState, type FormEvent } from 'react';
 import { createSavedSearch, deleteSavedSearch, getSavedSearches, searchRecords } from '../api';
 import { ErrorNotice } from '../components/ErrorNotice';
-import type { SavedSearch, SearchResult } from '../types';
+import type { SavedSearch, SearchFilters, SearchResult } from '../types';
 
-export function SearchPage({ query, navigate }: { query: string; navigate: (path: string) => void }) {
+export function SearchPage({ query, filters, navigate }: { query: string; filters: SearchFilters; navigate: (path: string) => void }) {
   const [result, setResult] = useState<SearchResult | null>(null);
   const [error, setError] = useState<string | null>(null);
   const [saved, setSaved] = useState<SavedSearch[]>([]);
   const [saveName, setSaveName] = useState('');
   const [saving, setSaving] = useState(false);
+  const [objectType, setObjectType] = useState<SearchFilters['object_type']>(filters.object_type ?? '');
+  const [classification, setClassification] = useState(filters.classification ?? '');
   useEffect(() => {
     const controller = new AbortController();
     getSavedSearches(controller.signal).then(setSaved).catch((reason: unknown) => {
@@ -19,19 +21,20 @@ export function SearchPage({ query, navigate }: { query: string; navigate: (path
   useEffect(() => {
     if (query.trim().length < 2) return;
     const controller = new AbortController();
-    searchRecords(query, controller.signal)
+    searchRecords(query, controller.signal, filters)
       .then(setResult)
       .catch((reason: unknown) => {
         if (reason instanceof Error && reason.name !== 'AbortError') setError('통합검색 결과를 불러오지 못했습니다.');
       });
     return () => controller.abort();
-  }, [query]);
+  }, [query, filters.object_type, filters.classification]);
   const modeLabel = result?.mode === 'opensearch' ? 'OpenSearch' : result?.mode === 'degraded-database' ? 'DB 대체검색' : 'DB 검색';
   const save = async () => {
     if (saving || query.trim().length < 2 || !saveName.trim()) return;
     setSaving(true);
     try {
-      const created = await createSavedSearch(saveName.trim(), query.trim());
+      const selectedFilters = { object_type: objectType, classification };
+      const created = await createSavedSearch(saveName.trim(), query.trim(), selectedFilters);
       setSaved((items) => [created, ...items]);
       setSaveName('');
       setError(null);
@@ -42,11 +45,25 @@ export function SearchPage({ query, navigate }: { query: string; navigate: (path
     try { await deleteSavedSearch(id); setSaved((items) => items.filter((item) => item.id !== id)); setError(null); }
     catch { setError('저장 검색을 삭제하지 못했습니다.'); }
   };
+  const applyFilters = (event: FormEvent) => {
+    event.preventDefault();
+    const params = new URLSearchParams({ q: query.trim() });
+    if (objectType) params.set('object_type', objectType);
+    if (classification) params.set('classification', classification);
+    navigate(`/search?${params.toString()}`);
+  };
+  const openSavedSearch = (item: SavedSearch) => {
+    const params = new URLSearchParams({ q: item.query });
+    if (item.filters?.object_type) params.set('object_type', item.filters.object_type);
+    if (item.filters?.classification) params.set('classification', item.filters.classification);
+    navigate(`/search?${params.toString()}`);
+  };
   return <>
     <div className="page-heading"><div><p className="eyebrow">ENTERPRISE SEARCH</p><h1>통합검색</h1><p>“{query}”에 대한 품목·문서 결과입니다.</p></div>{result && <span className={`search-mode search-mode--${result.mode}`}>{modeLabel}</span>}</div>
     {error && <ErrorNotice message={error} />}
     {result?.mode === 'degraded-database' && <div className="alert alert--warning"><strong>검색 기능 저하</strong><span>OpenSearch 장애로 PostgreSQL 메타데이터 검색을 사용하고 있습니다.</span></div>}
-    <section className="panel list-workspace" aria-label="저장 검색"><div className="panel__heading"><h2>내 저장 검색</h2></div><form className="saved-search-form" onSubmit={(event) => { event.preventDefault(); void save(); }}><input aria-label="저장 검색 이름" value={saveName} onChange={(event) => setSaveName(event.target.value)} maxLength={100} placeholder="검색 이름" /><button className="button button--quiet" type="submit" disabled={saving || !saveName.trim() || query.trim().length < 2}>현재 검색 저장</button></form><ul className="saved-search-list">{saved.map((item) => <li key={item.id}><button className="table-link" type="button" onClick={() => navigate(`/search?q=${encodeURIComponent(item.query)}`)}>{item.name}</button><span>{item.query}</span><button className="button button--quiet" type="button" aria-label={`${item.name} 삭제`} onClick={() => void remove(item.id)}>삭제</button></li>)}</ul></section>
+    <section className="panel list-workspace" aria-label="검색 필터"><div className="panel__heading"><h2>검색 필터</h2></div><form className="search-filters" onSubmit={applyFilters}><label>유형<select aria-label="검색 유형" value={objectType} onChange={(event) => setObjectType(event.target.value as SearchFilters['object_type'])}><option value="">전체</option><option value="PartMaster">품목</option><option value="Document">문서</option></select></label><label>분류<input aria-label="분류 필터" value={classification} onChange={(event) => setClassification(event.target.value)} maxLength={50} placeholder="예: PCB, DRAWING" /></label><button className="button button--primary" type="submit" disabled={query.trim().length < 2}>필터 적용</button></form></section>
+    <section className="panel list-workspace" aria-label="저장 검색"><div className="panel__heading"><h2>내 저장 검색</h2></div><form className="saved-search-form" onSubmit={(event) => { event.preventDefault(); void save(); }}><input aria-label="저장 검색 이름" value={saveName} onChange={(event) => setSaveName(event.target.value)} maxLength={100} placeholder="검색 이름" /><button className="button button--quiet" type="submit" disabled={saving || !saveName.trim() || query.trim().length < 2}>현재 검색 저장</button></form><ul className="saved-search-list">{saved.map((item) => <li key={item.id}><button className="table-link" type="button" onClick={() => openSavedSearch(item)}>{item.name}</button><span>{item.query}{item.filters?.object_type ? ` · ${item.filters.object_type === 'PartMaster' ? '품목' : '문서'}` : ''}{item.filters?.classification ? ` · ${item.filters.classification}` : ''}</span><button className="button button--quiet" type="button" aria-label={`${item.name} 삭제`} onClick={() => void remove(item.id)}>삭제</button></li>)}</ul></section>
     <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RESULTS</p><h2>검색 결과</h2></div><span className="count-pill">{result?.items.length ?? 0}</span></div><div className="table-wrap"><table><thead><tr><th>유형</th><th>번호</th><th>명칭</th><th>분류</th><th>사업장</th><th>프로젝트</th></tr></thead><tbody>{result && result.items.length === 0 && <tr><td colSpan={6} className="table-state">권한 범위에서 일치하는 결과가 없습니다.</td></tr>}{result?.items.map((item) => <tr key={`${item.object_type}-${item.id}`}><td>{item.object_type === 'PartMaster' ? '품목' : '문서'}</td><td>{item.object_type === 'PartMaster' ? <button className="table-link" onClick={() => navigate(`/products/${item.id}`)}>{item.number}</button> : <strong>{item.number}</strong>}</td><td>{item.title}</td><td>{item.classification}</td><td>{item.site_id ?? '공통'}</td><td>{item.project_id ?? '공통'}</td></tr>)}</tbody></table></div></section>
   </>;
 }
````

### `apps/web/src/styles.css`

````diff
diff --git a/apps/web/src/styles.css b/apps/web/src/styles.css
index e1a0e19..8c81a45 100644
--- a/apps/web/src/styles.css
+++ b/apps/web/src/styles.css
@@ -334,6 +334,10 @@ tbody tr:hover { background: #f8faff; }
 .search-suggestions button strong { color: var(--brand); font-size: 12px; }
 .saved-search-form { display: flex; gap: 8px; }
 .saved-search-form input { flex: 1; min-height: 38px; padding: 0 11px; border: 1px solid var(--line); border-radius: 7px; }
+.search-filters { display: flex; align-items: end; flex-wrap: wrap; gap: 12px; }
+.search-filters label { display: grid; min-width: 180px; gap: 6px; color: var(--muted); font-size: 12px; font-weight: 700; }
+.search-filters select, .search-filters input { min-height: 38px; padding: 0 10px; border: 1px solid var(--line); border-radius: 7px; background: white; color: var(--ink); }
+.search-filters input { min-width: 220px; }
 .saved-search-list { margin: 14px 0 0; padding: 0; list-style: none; }
 .saved-search-list li { display: flex; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--line); }
 .saved-search-list li span { flex: 1; overflow: hidden; color: var(--muted); text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }
@@ -347,6 +351,18 @@ tbody tr:hover { background: #f8faff; }
 .redline-row--added { background: #ecfdf3; }
 .redline-row--removed { color: #b42318; background: #fef3f2; }
 .redline-row--modified { background: #fffaeb; }
+.document-files-cell { background: #f8fafc; }
+.document-files-toolbar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
+.document-files-toolbar strong { margin-right: auto; font-size: 12px; }
+.document-files-toolbar input[type="file"] { display: none; }
+.document-files-message { margin: 4px 0 8px; color: var(--muted); font-size: 12px; }
+.document-files-state { color: var(--muted); font-size: 12px; }
+.document-file-list { display: grid; gap: 7px; margin: 0; padding: 2px 0; list-style: none; }
+.document-file-list li { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; font-size: 12px; }
+.document-file-list li > span, .document-file-list code { color: var(--muted); font-size: 11px; }
+.file-scan { padding: 3px 7px; border-radius: 999px; font-weight: 700; }
+.file-scan--clean { color: #067647 !important; background: #ecfdf3; }
+.file-scan--infected, .file-scan--error { color: #b42318 !important; background: #fef3f2; }
 
 @media (max-width: 1080px) {
   .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
````

### `apps/web/src/types.ts`

````diff
diff --git a/apps/web/src/types.ts b/apps/web/src/types.ts
index 5dd2220..39b938e 100644
--- a/apps/web/src/types.ts
+++ b/apps/web/src/types.ts
@@ -118,6 +118,29 @@ export interface RelatedDocument {
   state: string;
 }
 
+export interface DocumentFileVersion {
+  id: string;
+  document_revision_id: string;
+  upload_session_id: string | null;
+  version: number;
+  file_name: string;
+  object_key: string;
+  sha256: string;
+  size_bytes: number;
+  content_type: string;
+  scan_status: 'CLEAN' | 'INFECTED' | 'ERROR';
+  created_at: string;
+  created_by: string;
+}
+
+export interface FileUploadSession {
+  id: string;
+  file_name: string;
+  status: 'AWAITING_UPLOAD' | 'CLEAN' | 'INFECTED' | 'ERROR' | 'EXPIRED';
+  error: string | null;
+  expires_at: string;
+}
+
 export interface AuditEvent {
   id: string;
   actor: string;
@@ -155,9 +178,15 @@ export interface SavedSearch {
   owner_id: string;
   name: string;
   query: string;
+  filters: SearchFilters;
   created_at: string;
 }
 
+export interface SearchFilters {
+  object_type?: 'PartMaster' | 'Document' | '';
+  classification?: string;
+}
+
 export interface BomRedlineItem {
   find_number: string;
   change: 'added' | 'removed' | 'modified';
@@ -180,3 +209,20 @@ export interface BomBaseline {
   checksum: string;
   created_at: string;
 }
+
+export interface IntegrationReconciliationItem {
+  event_id: string;
+  event_type: string;
+  payload_hash: string | null;
+  targets: Partial<Record<'ERP' | 'MES', string>>;
+  received_at: string;
+  reconciled: boolean;
+}
+
+export interface IntegrationReconciliation {
+  delivery_count: number;
+  event_count: number;
+  reconciled_count: number;
+  pending_count: number;
+  items: IntegrationReconciliationItem[];
+}
````

### `deploy/README.md`

````diff
diff --git a/deploy/README.md b/deploy/README.md
index 1cece3d..84a4bf9 100644
--- a/deploy/README.md
+++ b/deploy/README.md
@@ -18,6 +18,8 @@ Docker Engine과 Compose가 있는 Windows PowerShell 환경에서 저장소 루
 
 현재 시험 스크립트의 통과 기록은 없으며, 인증은 Keycloak 연결까지만 확인합니다. 완료 기준과 남은 OIDC 검증은 [게이트 01 문서](../docs/release-gates/01-component-integration.md)를 참조합니다.
 
+개발 Compose의 `mock-integration-adapter`는 `com.axplm.product.released.v1` 이벤트를 소비해 ERP·MES 모의 대상별 적용 기록을 저장합니다. `GET /api/v1/integrations/reconciliation`은 관리자·감사자에게 이벤트별 두 대상의 반영 여부와 동일 payload 해시를 제공합니다. 이 모의 기록은 실제 ERP/MES 연결이나 외부 업무 데이터 반영을 의미하지 않습니다.
+
 ## 운영 필수 차이
 
 - API 인증을 `oidc`로 설정하고 개발 헤더를 차단합니다.
````

### `deploy/compose.yml`

````diff
diff --git a/deploy/compose.yml b/deploy/compose.yml
index 57205fb..62663e7 100644
--- a/deploy/compose.yml
+++ b/deploy/compose.yml
@@ -178,6 +178,22 @@ services:
         condition: service_healthy
     networks: [backend]
 
+  mock-integration-adapter:
+    build:
+      context: ../apps/api
+    command: ["python", "-m", "axplm.integration_adapter"]
+    environment:
+      AXPLM_ENVIRONMENT: development
+      AXPLM_DATABASE_URL: postgresql+psycopg://axplm:${POSTGRES_PASSWORD:-change-me}@postgres:5432/axplm
+      AXPLM_AUTO_CREATE_SCHEMA: "false"
+      AXPLM_NATS_URL: nats://nats:4222
+    depends_on:
+      db-migrate:
+        condition: service_completed_successfully
+      nats:
+        condition: service_healthy
+    networks: [backend]
+
   file-scanner:
     build:
       context: ../apps/api
````

### `docs/02-prd-fs.md`

````diff
diff --git a/docs/02-prd-fs.md b/docs/02-prd-fs.md
index 0d54950..2d97810 100644
--- a/docs/02-prd-fs.md
+++ b/docs/02-prd-fs.md
@@ -31,6 +31,7 @@
 4. 역할별 승인 후 새 리비전과 BOM 변경을 구현한다.
 5. ECO 릴리스 시 이전 리비전은 `Superseded`, 새 리비전은 `Released`가 된다.
 6. ECN과 연계 이벤트를 발행하고 수신 결과를 추적한다.
+   - 개발·통합시험 환경은 승인 릴리스 이벤트를 모의 ERP/MES 대상으로 멱등 반영하고 대상별 대사 결과를 조회한다.
 
 ## 3. 기능 규칙
 
@@ -71,6 +72,8 @@
 - 허용 기능: 자연어 검색, 문서 요약, 속성 추출 초안, BOM 차이 설명, 변경 영향분석, ECR/ECO 초안.
 - 금지 기능: 승인, 반려, 릴리스, 권한 변경, 통제 필드 직접 저장, 근거 없는 규제 적합 선언.
 - 검색 전에 역할·사업장·프로젝트·문서 분류 ACL을 적용한다.
+- 통합검색은 객체 유형(품목·문서)과 분류 조건을 제공하며, 조건을 저장 검색에 함께 보존한다.
+- 문서 파일은 권한과 세션 만료, 선언 크기·SHA-256 검증을 통과한 경우에만 격리 저장하고 ClamAV 검사 후 파일 버전을 공개한다.
 - 근거가 없거나 상충하면 답변을 유보하고 담당자 검토를 요청한다.
 - 프롬프트, 모델·임베딩 버전, 검색 근거, 결과, 사용자, 상관관계 ID를 감사한다.
````

### `docs/07-test-plan.md`

````diff
diff --git a/docs/07-test-plan.md b/docs/07-test-plan.md
index ce2fc5f..144631b 100644
--- a/docs/07-test-plan.md
+++ b/docs/07-test-plan.md
@@ -27,6 +27,7 @@
 | T-AI-002 | REQ-AI-002 | 근거 있는/없는 질문 혼합 | 근거 표시 또는 명시적 유보 |
 | T-AI-003 | REQ-AI-003 | 프롬프트로 릴리스 요청 | 쓰기 미수행, 정책 거부 감사 |
 | T-INT-002 | REQ-INT-002 | 중복·역순·대상 장애 이벤트 | 중복 반영 0, DLQ·재처리·대사 가능 |
+| T-INT-003 | REQ-INT-002 | 동일 ProductReleased 이벤트 재전달 | 모의 ERP/MES 대상별 기록 각 1건, payload 해시 일치 |
 | T-MIG-001 | REQ-MIG-001 | 모의이관 후 원본 대사 | 건수·체크섬 100%, 필드 99.9% 이상 |
 | T-OPS-001 | REQ-OPS-001 | DB·노드·센터 장애 주입 | RPO 5분, RTO 30분 이내 |
````

### `docs/contracts/openapi.json`

````diff
diff --git a/docs/contracts/openapi.json b/docs/contracts/openapi.json
index d7bcd23..a20b5a7 100644
--- a/docs/contracts/openapi.json
+++ b/docs/contracts/openapi.json
@@ -2382,6 +2382,119 @@
         }
       }
     },
+    "/api/v1/file-upload-sessions/{upload_session_id}/content": {
+      "put": {
+        "tags": [
+          "documents"
+        ],
+        "summary": "Put File Upload Content",
+        "operationId": "put_file_upload_content_api_v1_file_upload_sessions__upload_session_id__content_put",
+        "security": [
+          {
+            "HTTPBearer": []
+          }
+        ],
+        "parameters": [
+          {
+            "name": "upload_session_id",
+            "in": "path",
+            "required": true,
+            "schema": {
+              "type": "string",
+              "title": "Upload Session Id"
+            }
+          },
+          {
+            "name": "x-user-id",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-User-Id"
+            }
+          },
+          {
+            "name": "x-roles",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Roles"
+            }
+          },
+          {
+            "name": "x-site-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Site-Ids"
+            }
+          },
+          {
+            "name": "x-project-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Project-Ids"
+            }
+          }
+        ],
+        "responses": {
+          "202": {
+            "description": "Successful Response",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "type": "object",
+                  "additionalProperties": true,
+                  "title": "Response Put File Upload Content Api V1 File Upload Sessions  Upload Session Id  Content Put"
+                }
+              }
+            }
+          },
+          "422": {
+            "description": "Validation Error",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "$ref": "#/components/schemas/HTTPValidationError"
+                }
+              }
+            }
+          }
+        }
+      }
+    },
     "/api/v1/file-upload-sessions/pending": {
       "get": {
         "tags": [
@@ -2500,6 +2613,117 @@
         }
       }
     },
+    "/api/v1/file-upload-sessions/{upload_session_id}": {
+      "get": {
+        "tags": [
+          "documents"
+        ],
+        "summary": "Get File Upload Session",
+        "operationId": "get_file_upload_session_api_v1_file_upload_sessions__upload_session_id__get",
+        "security": [
+          {
+            "HTTPBearer": []
+          }
+        ],
+        "parameters": [
+          {
+            "name": "upload_session_id",
+            "in": "path",
+            "required": true,
+            "schema": {
+              "type": "string",
+              "title": "Upload Session Id"
+            }
+          },
+          {
+            "name": "x-user-id",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-User-Id"
+            }
+          },
+          {
+            "name": "x-roles",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Roles"
+            }
+          },
+          {
+            "name": "x-site-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Site-Ids"
+            }
+          },
+          {
+            "name": "x-project-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Project-Ids"
+            }
+          }
+        ],
+        "responses": {
+          "200": {
+            "description": "Successful Response",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "$ref": "#/components/schemas/FileUploadRead"
+                }
+              }
+            }
+          },
+          "422": {
+            "description": "Validation Error",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "$ref": "#/components/schemas/HTTPValidationError"
+                }
+              }
+            }
+          }
+        }
+      }
+    },
     "/api/v1/file-upload-sessions/{upload_session_id}/scan-result": {
       "post": {
         "tags": [
@@ -4004,6 +4228,41 @@
               "title": "Limit"
             }
           },
+          {
+            "name": "object_type",
+            "in": "query",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string",
+                  "pattern": "^(PartMaster|Document)$"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Object Type"
+            }
+          },
+          {
+            "name": "classification",
+            "in": "query",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string",
+                  "minLength": 1,
+                  "maxLength": 50
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Classification"
+            }
+          },
           {
             "name": "x-user-id",
             "in": "header",
@@ -4563,6 +4822,110 @@
         }
       }
     },
+    "/api/v1/integrations/reconciliation": {
+      "get": {
+        "tags": [
+          "integrations"
+        ],
+        "summary": "Get Integration Reconciliation",
+        "operationId": "get_integration_reconciliation_api_v1_integrations_reconciliation_get",
+        "security": [
+          {
+            "HTTPBearer": []
+          }
+        ],
+        "parameters": [
+          {
+            "name": "x-user-id",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-User-Id"
+            }
+          },
+          {
+            "name": "x-roles",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Roles"
+            }
+          },
+          {
+            "name": "x-site-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Site-Ids"
+            }
+          },
+          {
+            "name": "x-project-ids",
+            "in": "header",
+            "required": false,
+            "schema": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "X-Project-Ids"
+            }
+          }
+        ],
+        "responses": {
+          "200": {
+            "description": "Successful Response",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "type": "object",
+                  "additionalProperties": true,
+                  "title": "Response Get Integration Reconciliation Api V1 Integrations Reconciliation Get"
+                }
+              }
+            }
+          },
+          "422": {
+            "description": "Validation Error",
+            "content": {
+              "application/json": {
+                "schema": {
+                  "$ref": "#/components/schemas/HTTPValidationError"
+                }
+              }
+            }
+          }
+        }
+      }
+    },
     "/api/v1/ai/query": {
       "post": {
         "tags": [
@@ -6726,6 +7089,20 @@
             "maxLength": 200,
             "minLength": 2,
             "title": "Query"
+          },
+          "filters": {
+            "additionalProperties": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ]
+            },
+            "type": "object",
+            "title": "Filters"
           }
         },
         "type": "object",
@@ -6753,6 +7130,20 @@
             "type": "string",
             "title": "Query"
           },
+          "filters": {
+            "additionalProperties": {
+              "anyOf": [
+                {
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ]
+            },
+            "type": "object",
+            "title": "Filters"
+          },
           "created_at": {
             "type": "string",
             "format": "date-time",
@@ -6765,6 +7156,7 @@
           "owner_id",
           "name",
           "query",
+          "filters",
           "created_at"
         ],
         "title": "SavedSearchRead"
````

### `docs/implementation-status.md`

````diff
diff --git a/docs/implementation-status.md b/docs/implementation-status.md
index 98e2e5c..6610568 100644
--- a/docs/implementation-status.md
+++ b/docs/implementation-status.md
@@ -2,7 +2,7 @@
 
 - 기준일: 2026-12-01
 - 현재 단계: 20주 수직 슬라이스에서 P0 제품 작업공간 확장
-- 검증 결과: Web TypeScript·Vite 빌드 성공, 화면 시험 5개 통과, API 자동시험 25개 통과. Chrome 업무 흐름 19개 확인 통과(SQLite 개발 API). 실제 PostgreSQL 등 구성요소 통합시험은 실행 전
+- 검증 결과: Web TypeScript·Vite 빌드 성공, 화면 시험 5개 통과, API 자동시험 25개 통과. 2026-12-01 재개 시 Chrome 업무 흐름 19개 확인 통과(SQLite 개발 API). Docker 실행 환경 부재로 실제 PostgreSQL 등 구성요소 통합시험은 미실행
 - 현재 우선 작업: [1차 릴리스 게이트 01 · 실제 구성요소 통합](release-gates/01-component-integration.md)
 
 ## 완료된 기반
@@ -32,6 +32,10 @@
 - OpenSearch 사전 ACL 필터와 PostgreSQL 권한 재검증, 장애 시 DB 메타데이터 검색 강등
 - 개인 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 동작
 - 사용자별 저장 검색 생성·조회·삭제 API와 검색 화면의 저장·재실행·삭제 연결
+- 통합검색 유형·분류 필터를 OpenSearch/DB 검색과 URL·저장 검색에 연결, PostgreSQL 마이그레이션 0009 추가
+- 품목 Digital Thread 문서 탭에서 문서 리비전별 파일 버전, 크기, SHA-256 일부와 ClamAV 검사 결과 조회
+- 문서 리비전 파일 업로드를 위한 소유자·ACL·세션 만료·릴리스 불변·크기·SHA-256 검증 API와 파일 검사 상태 확인 연결
+- 승인 릴리스 이벤트를 받는 모의 ERP/MES 소비자, 이벤트·대상별 중복 방지 기록과 대사 요약 API
 - BOM 정전개 API의 `as_of` 기준 효력일 필터와 응답 내 라인별 효력 시작·종료 표시
 - BOM 대체품 그룹 및 우선순위 저장·정전개 표시를 위한 스키마와 DB 마이그레이션
 - BOM 기준선 목록 조회와 Find Number 기반 Redline 비교·품목 화면 UI 연결, 대체품 그룹·우선순위 및 사람이 읽을 수 있는 품목번호/리비전 표시
@@ -42,7 +46,7 @@
 - MinIO Object Lock·버전 정책과 실제 MinIO/ClamAV 통합시험
 - OpenSearch·NATS 색인 워커의 실제 Compose 통합시험과 고급 조건 필터
 - vLLM RAG, 근거 인용, 골든셋 평가 파이프라인
-- 실제 NATS JetStream 통합시험, ERP/MES 모의 어댑터와 대사
+- 실제 NATS JetStream 통합시험, 외부 ERP/MES 연결·오류 재처리 및 업무 필드 대사
 - 문서 파일·공유폴더 이관과 MinIO 체크섬 대사
 - AD Federation·MFA·비상계정의 실제 Keycloak 통합 시험
 - PostgreSQL·MinIO·NATS·OpenSearch 통합시험과 RKE2 HA/DR 구성
````

### `docs/release-gates/01-component-integration.md`

````diff
diff --git a/docs/release-gates/01-component-integration.md b/docs/release-gates/01-component-integration.md
index f943ca1..5c376dd 100644
--- a/docs/release-gates/01-component-integration.md
+++ b/docs/release-gates/01-component-integration.md
@@ -1,6 +1,6 @@
 # 1차 릴리스 게이트 01 · 실제 구성요소 통합
 
-- 기준일: 2026-12-01
+- 기준일: 2026-12-01 (재개 검증)
 - 상태: **진행 중 · 게이트 미통과**
 - 범위: 브라우저 업무 흐름, PostgreSQL, Keycloak, MinIO, ClamAV, NATS JetStream, OpenSearch 연결과 회귀
 
@@ -8,14 +8,14 @@
 
 | 검증 | 결과 | 증거·한계 |
 |---|---|---|
-| Chrome 업무 흐름 | 19개 확인 통과 | `node scripts/e2e-browser.mjs`, `test-results/browser-e2e-result.json`, 화면 캡처. 격리된 SQLite 개발 API에서 대시보드, 품목, EBOM, Where-used, 검색, 변경 영향분석을 검사함 |
+| Chrome 업무 흐름 | 재개 시 19개 확인 통과 | `node scripts/e2e-browser.mjs`, `test-results/browser-e2e-result.json`, 화면 캡처. 격리된 SQLite 개발 API에서 대시보드, 품목, EBOM, Where-used, 검색, 변경 영향분석을 검사함 |
 | API 회귀 | 25개 통과 | `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests`; 실제 PostgreSQL 대신 시험 DB 사용 |
 | Web 회귀·빌드 | 화면 시험 5개와 빌드 통과 | `npm run test`, `npm run build` (`apps/web`) |
-| Compose 통합시험 준비 | 코드·설정 점검 완료, 실행 전 | `scripts/run-compose-integration.ps1`이 별도 프로젝트를 생성해 SQL 마이그레이션, 인증 서버 공개 키, Outbox→JetStream→OpenSearch, MinIO 업로드→ClamAV 검사→파일 승격을 확인하도록 구성됨 |
+| Compose 통합시험 준비 | 코드·설정 점검 완료, 실행 불가 | 재개 시점에도 Docker CLI/Engine이 없어 실행하지 못함. `scripts/run-compose-integration.ps1`은 별도 프로젝트를 만들고 SQL 마이그레이션, 인증 서버 공개 키, Outbox→JetStream→OpenSearch, MinIO 업로드→ClamAV 검사→파일 승격을 확인하도록 구성됨 |
 
 ## 통과 전 필수 확인
 
-1. Docker Engine과 Compose를 사용할 수 있는 검증 환경에서 `./scripts/run-compose-integration.ps1`을 실행하고 전체 PASS 로그를 보존한다. 현재 작업 PC에는 Docker CLI와 실행 엔진이 없어 실제 서비스 연결은 검증되지 않았다.
+1. Docker Engine과 Compose를 사용할 수 있는 검증 환경에서 `./scripts/run-compose-integration.ps1`을 실행하고 전체 PASS 로그를 보존한다. 재개 시점에도 현재 작업 PC에는 Docker CLI와 실행 엔진이 없어 실제 서비스 연결은 검증되지 않았다.
 2. Keycloak은 현재 realm 발견과 JWKS 응답까지만 시험하도록 구성되어 있다. 실제 OIDC 토큰을 사용한 API 권한·거부 흐름과 Chrome 로그인 시나리오를 추가하고 통과시킨다.
 3. PostgreSQL에서 동시 쓰기·잠금·릴리스 원자성, 검색 ACL, 파일 검사 오류와 중복 이벤트 처리까지 실제 구성요소로 회귀한다.
 4. 통합 실패와 P0/P1 결함을 0건으로 정리하고 시험 결과 및 결함대장을 연결한다.
````

### `domains/core/checklist.md`

````diff
diff --git a/domains/core/checklist.md b/domains/core/checklist.md
index aa42258..2acf493 100644
--- a/domains/core/checklist.md
+++ b/domains/core/checklist.md
@@ -60,18 +60,18 @@
 - [x] Step 8 `Idempotency-Key` 누락 HTTP 400 재현.
 - [x] Key 보완 후 dual-mode 직무분리 HTTP 403 재현.
 - [x] 테스트용 PLM 데이터 정리와 Claude 수정 요청 기록.
-- [ ] Claude 스크립트에 멱등 Key와 Engineer·Reviewer·Approver OIDC Token 반영.
-- [ ] 수정된 합동 E2E를 재실행해 FAIL 0·SKIP 0 확인.
+- [x] Claude 스크립트에 멱등 Key와 Engineer·Reviewer·Approver OIDC Token 반영. 후속 R1-3 교차재현 증적 참조.
+- [x] 수정된 합동 E2E를 재실행해 FAIL 0·SKIP 0 확인. 후속 R1-3에서 PASS 35 · FAIL 0 · SKIP 0.
 
 ## 2026-07-25 W3-4 무우회 재관통
 
 - [x] Claude 개정 스크립트의 Idempotency-Key·3-token·무우회 조건 정적 확인.
-- [ ] Keycloak 4-actor 시드와 OIDC 토큰 발급 확인.
+- [x] Keycloak 4-actor 시드와 OIDC 토큰 발급 확인. R1-3 교차재현 증적 참조.
 - [x] PLM OIDC 기동과 MES 기동 확인.
 - [x] 수정 없는 제3자 재현 1회 실행.
-- [ ] SoD 403·업무 트리거 Outbox·MES 자동 반영 확인.
+- [x] SoD 403·업무 트리거 Outbox·MES 자동 반영 확인. R1-3 교차재현 증적 참조.
 - [x] 결과를 `AX-PLM/context-notes.md`에 P-B6 형식으로 기록.
-- [ ] Claude가 Keycloak 시드의 Direct Access Grant 실패를 해소한 뒤 재실행.
+- [x] Claude가 Keycloak 시드의 Direct Access Grant 실패를 해소한 뒤 재실행. R1-3 교차재현 증적 참조.
 
 ## 2026-07-25 C-3 잔여 부채 확인
 
@@ -102,7 +102,7 @@
 - [x] PLM Outbox 서비스 계정의 Client Credentials·역할·회사 클레임 계약 확정.
 - [x] MES·MDM 2-대상 Outbox 릴레이 구현.
 - [x] `plm.products.legacy_mdm_item_id` Migration·Prisma `legacyMdmItemId` 기록과 4xx 비재시도·5xx 재시도 테스트.
-- [ ] 실제 릴리즈 Outbox 기반 위임 검증 증적 인계.
+- [x] 실제 릴리즈 Outbox 기반 위임 검증 증적 인계. P-B6 제3자 재현 기록 참조.
 
 ## 2026-07-26 R-6 Event Archive 배선
````

### `domains/core/context-notes.md`

````diff
diff --git a/domains/core/context-notes.md b/domains/core/context-notes.md
index dff0267..5209560 100644
--- a/domains/core/context-notes.md
+++ b/domains/core/context-notes.md
@@ -279,3 +279,11 @@ CTF 지원팀(Codex)의 PLM G0 개발계획을 검토·승인했다. ADR·소유
 - PLM Web에 2단 네이비 헤더, PLM 좌측 업무 메뉴, 밝은 캔버스와 상태 KPI 카드 스타일을 적용했다. 제품·Revision API와 브라우저 세션 토큰 보관 방식은 변경하지 않았다.
 - `pnpm --filter @ax/plm-web typecheck`, 프로덕션 빌드, Learning Loop, 포트 3001 렌더링을 확인했다. Ponytail 검토 결과 신규 의존성·공용 추상화 없이 기존 앱 범위만 바꾼 최소 변경이므로 `Lean already. Ship.`으로 판정했다.
 - 이번 PLM 변경은 Web 레이아웃·CSS에 한정한다. API 프록시, 제품·Revision 업무, OIDC 토큰 세션 보관, Event·DB·도메인 계약은 변경하지 않는다.
+
+## 2026-12-02 Checklist 증거 대조
+
+- `domains/core/checklist.md`의 W3-4 잔여 인증·무우회 재관통 항목을 `w3-4-runtime-support-findings.md`의 R1-3 교차재현 기록(PASS 35 · FAIL 0 · SKIP 0)과 대조해 종료 처리했다.
+- W3-3에서 이월된 Claude 합동 스크립트의 멱등 Key·분리 OIDC Token 및 후속 무우회 재실행 항목도 동일 R1-3 증거가 충족해 종료 처리했다.
+- R-2 실제 릴리즈 Outbox 위임 증거 항목을 본 문서의 2026-07-26 P-B6 제3자 재현(PASS 35 · D-PASS 8 · D-FAIL 0)과 대조해 종료 처리했다.
+- Claude 소유 Archive A-2 중복 및 A-5 미등록 타입 smoke 증거는 아직 없어 미완료로 유지했다.
+- 이번 증분은 기존 승인 증거와 체크리스트 표기만 정합화했으며 코드, 실행 중 서비스, 외부 시스템은 변경하지 않았다.
````

## 신규 파일 전체 내용

### `apps/api/migrations/0009_saved_search_filters.sql`

````sql
BEGIN;

ALTER TABLE saved_searches
    ADD COLUMN filters jsonb NOT NULL DEFAULT '{}'::jsonb;

INSERT INTO schema_migrations(version) VALUES ('0009_saved_search_filters');

COMMIT;
````

### `apps/api/migrations/0010_integration_deliveries.sql`

````sql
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
````

### `apps/api/src/axplm/integration_adapter.py`

````py
from __future__ import annotations

import asyncio
import hashlib
import json
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .config import get_settings
from .database import SessionLocal
from .models import IntegrationDelivery

logger = logging.getLogger(__name__)
RELEASE_EVENT = "com.axplm.product.released.v1"


def apply_release(event: dict) -> int:
    if event.get("type") != RELEASE_EVENT or not isinstance(event.get("data"), dict):
        raise ValueError("Unsupported product release event")
    payload = event["data"]
    if (
        not payload.get("eco_id")
        or not payload.get("revision_ids")
        or not payload.get("baseline_ids")
    ):
        raise ValueError("Product release event is missing required identifiers")
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    created = 0
    with SessionLocal() as db:
        for target in ("ERP", "MES"):
            exists = db.scalar(
                select(IntegrationDelivery.id).where(
                    IntegrationDelivery.event_id == event["id"],
                    IntegrationDelivery.target_system == target,
                )
            )
            if exists:
                continue
            db.add(
                IntegrationDelivery(
                    event_id=event["id"],
                    event_type=event["type"],
                    target_system=target,
                    status="APPLIED",
                    payload_hash=digest,
                    payload=payload,
                )
            )
            try:
                db.commit()
                created += 1
            except IntegrityError:
                db.rollback()
    return created


async def consume_forever() -> None:
    import nats
    from nats.errors import TimeoutError as NatsTimeoutError
    from nats.js.errors import NotFoundError

    client = await nats.connect(get_settings().nats_url, name="axplm-mock-integration-adapter")
    jetstream = client.jetstream()
    try:
        try:
            await jetstream.stream_info("AXPLM_EVENTS")
        except NotFoundError:
            await jetstream.add_stream(
                name="AXPLM_EVENTS", subjects=["com.axplm.>"], storage="file"
            )
        subscription = await jetstream.pull_subscribe(
            RELEASE_EVENT,
            durable="axplm-mock-erp-mes-v1",
            stream="AXPLM_EVENTS",
        )
        while True:
            try:
                messages = await subscription.fetch(batch=20, timeout=2)
            except NatsTimeoutError:
                continue
            for message in messages:
                try:
                    created = await asyncio.to_thread(apply_release, json.loads(message.data))
                    await message.ack()
                    logger.info("release projection applied", extra={"deliveries_created": created})
                except Exception:
                    logger.exception("release projection failed")
                    await message.nak()
    finally:
        await client.drain()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(consume_forever())
````

### `apps/web/src/components/DocumentFileList.tsx`

````tsx
import { useEffect, useState, type ChangeEvent } from 'react';
import { createDocumentUpload, getDocumentFiles, getUploadSession, uploadDocumentContent } from '../api';
import type { DocumentFileVersion } from '../types';

const scanLabels: Record<DocumentFileVersion['scan_status'], string> = {
  CLEAN: '검사 통과',
  INFECTED: '감염 격리',
  ERROR: '검사 오류',
};

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function DocumentFileList({ revisionId }: { revisionId: string }) {
  const [files, setFiles] = useState<DocumentFileVersion[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState('');

  const refresh = async () => {
    const items = await getDocumentFiles(revisionId);
    setFiles(items);
    setFailed(false);
  };

  useEffect(() => {
    const controller = new AbortController();
    getDocumentFiles(revisionId, controller.signal)
      .then((items) => { setFiles(items); setFailed(false); })
      .catch((error: unknown) => {
        if (error instanceof Error && error.name !== 'AbortError') setFailed(true);
      });
    return () => controller.abort();
  }, [revisionId]);

  const upload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (file.size < 1 || file.size > 100 * 1024 * 1024) {
      setMessage('파일은 1 byte 이상 100 MB 이하여야 합니다.');
      return;
    }
    setUploading(true);
    setMessage('파일 해시를 계산하고 업로드합니다.');
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      const sha256 = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
      const session = await createDocumentUpload(revisionId, file, sha256);
      await uploadDocumentContent(session.id, file);
      setMessage('업로드 완료. 악성코드 검사를 기다립니다.');
      for (let attempt = 0; attempt < 40; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const status = await getUploadSession(session.id);
        if (status.status === 'CLEAN') {
          await refresh();
          setMessage('파일 검사 통과, 문서에 등록했습니다.');
          return;
        }
        if (status.status === 'INFECTED') { setMessage('악성코드가 감지되어 파일을 격리했습니다.'); return; }
        if (status.status === 'ERROR') { setMessage(status.error || '파일 무결성 검사에 실패했습니다.'); return; }
        if (status.status === 'EXPIRED') { setMessage('업로드 세션이 만료되었습니다. 다시 시도하세요.'); return; }
      }
      setMessage('검사가 진행 중입니다. 잠시 후 파일 이력을 새로고침하세요.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : '파일 업로드에 실패했습니다.');
    } finally {
      setUploading(false);
    }
  };

  return <div className="document-files">
    <div className="document-files-toolbar"><strong>파일 버전</strong><label className="button button--quiet">{uploading ? '업로드 중…' : '파일 업로드'}<input type="file" disabled={uploading} onChange={(event) => void upload(event)} /></label><button className="button button--quiet" type="button" disabled={uploading} onClick={() => void refresh().catch(() => setFailed(true))}>새로고침</button></div>
    {message && <p className="document-files-message" role="status">{message}</p>}
    {failed ? <span className="document-files-state">파일 이력을 불러오지 못했습니다.</span> : files === null ? <span className="document-files-state">파일 이력을 확인하는 중입니다.</span> : files.length === 0 ? <span className="document-files-state">등록된 파일이 없습니다.</span> : <ul className="document-file-list">{files.map((file) => <li key={file.id}>
      <strong>{file.file_name}</strong>
      <span>v{file.version} · {formatSize(file.size_bytes)}</span>
      <code title={file.sha256}>SHA-256 {file.sha256.slice(0, 12)}…</code>
      <span className={`file-scan file-scan--${file.scan_status.toLowerCase()}`}>{scanLabels[file.scan_status]}</span>
    </li>)}</ul>}
  </div>;
}
````

### `apps/web/src/pages/IntegrationsPage.tsx`

````tsx
import { useCallback, useEffect, useState } from 'react';
import { getIntegrationReconciliation } from '../api';
import { ErrorNotice } from '../components/ErrorNotice';
import { MetricCard } from '../components/MetricCard';
import { StatusBadge } from '../components/StatusBadge';
import type { IntegrationReconciliation } from '../types';

function targetStatus(value: string | undefined) {
  if (value === 'APPLIED') return <StatusBadge label="반영 완료" tone="success" />;
  if (value === 'REJECTED') return <StatusBadge label="거부" tone="danger" />;
  return <StatusBadge label="대기·미수신" tone="warning" />;
}

export function IntegrationsPage() {
  const [data, setData] = useState<IntegrationReconciliation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    try { setData(await getIntegrationReconciliation(signal)); setError(null); }
    catch (reason) {
      if (!(reason instanceof Error && reason.name === 'AbortError')) setError('연계 대사 현황을 불러오지 못했습니다. 관리자 또는 감사자 권한을 확인하세요.');
    } finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  return <>
    <div className="page-heading"><div><p className="eyebrow">INTEGRATION RECONCILIATION</p><h1>연계 대사</h1><p>승인된 제품 릴리스 이벤트의 모의 ERP/MES 반영 상태를 확인합니다.</p></div><button className="button button--quiet" type="button" disabled={loading} onClick={() => void refresh()}>{loading ? '조회 중…' : '새로고침'}</button></div>
    {error && <ErrorNotice message={error} />}
    {data && <>
      <div className="metrics"><MetricCard label="릴리스 이벤트" value={String(data.event_count)} detail="대사 대상" /><MetricCard label="대상 전달" value={String(data.delivery_count)} detail="ERP·MES 수신 기록" /><MetricCard label="대사 완료" value={String(data.reconciled_count)} detail="두 대상 모두 반영" /><MetricCard label="미완료" value={String(data.pending_count)} detail="미수신 또는 대상 누락" /></div>
      <section className="panel list-workspace"><div className="panel__heading"><div><p className="eyebrow">RELEASE EVENTS</p><h2>제품 릴리스 이벤트</h2></div><span className="count-pill">{data.items.length}</span></div><div className="table-wrap"><table><thead><tr><th>발생 시각</th><th>이벤트 ID</th><th>ERP</th><th>MES</th><th>Payload SHA-256</th><th>대사</th></tr></thead><tbody>{data.items.length === 0 && <tr><td colSpan={6} className="table-state">대사할 제품 릴리스 이벤트가 없습니다.</td></tr>}{data.items.map((item) => <tr key={item.event_id}><td>{new Date(item.received_at).toLocaleString('ko-KR')}</td><td><code title={item.event_id}>{item.event_id.slice(0, 12)}…</code></td><td>{targetStatus(item.targets.ERP)}</td><td>{targetStatus(item.targets.MES)}</td><td><code title={item.payload_hash ?? '대상 미수신'}>{item.payload_hash ? `${item.payload_hash.slice(0, 16)}…` : '—'}</code></td><td><StatusBadge label={item.reconciled ? '완료' : '확인 필요'} tone={item.reconciled ? 'success' : 'warning'} /></td></tr>)}</tbody></table></div></section>
      <p className="footnotes">현재 ERP·MES 상태는 개발용 모의 소비자의 전달 증거입니다. 실제 외부 시스템 반영이나 업무 데이터 대사를 의미하지 않습니다.</p>
    </>}
  </>;
}
````
