# PLM-01 — API 서버와 업무 도메인

> 소스 코드 묶음입니다. 원본 경로를 각 파일 제목에 보존했습니다. 환경별 비밀값, DB·캐시·빌드 결과와 생성물은 제외했습니다.

## 포함 파일

- `apps/api\pyproject.toml`
- `apps/api\README.md`
- `apps/api\src\axplm\auth.py`
- `apps/api\src\axplm\config.py`
- `apps/api\src\axplm\database.py`
- `apps/api\src\axplm\db_migrate.py`
- `apps/api\src\axplm\errors.py`
- `apps/api\src\axplm\file_scanner.py`
- `apps/api\src\axplm\main.py`
- `apps/api\src\axplm\migration.py`
- `apps/api\src\axplm\models.py`
- `apps/api\src\axplm\outbox.py`
- `apps/api\src\axplm\schemas.py`
- `apps/api\src\axplm\search.py`
- `apps/api\src\axplm\search_indexer.py`
- `apps/api\src\axplm\services.py`
- `apps/api\src\axplm\storage.py`
- `apps/api\src\axplm\__init__.py`

## 파일 내용

### `apps/api\pyproject.toml`

````toml
[build-system]
requires = ["hatchling>=1.27"]
build-backend = "hatchling.build"

[project]
name = "axplm-api"
version = "0.1.0"
description = "AX-PLM core API"
requires-python = ">=3.12"
dependencies = [
  "fastapi>=0.116,<1.0",
  "uvicorn[standard]>=0.35,<1.0",
  "sqlalchemy>=2.0.41,<3.0",
  "pydantic-settings>=2.10,<3.0",
  "psycopg[binary]>=3.2.9,<4.0",
  "PyJWT[crypto]>=2.10,<3.0",
  "nats-py>=2.11,<3.0",
  "openpyxl>=3.1,<4.0",
  "minio>=7.2,<8.0",
]

[project.scripts]
axplm-migrate = "axplm.migration:main"
axplm-db-migrate = "axplm.db_migrate:main"
axplm-search-indexer = "axplm.search_indexer:main"

[project.optional-dependencies]
dev = [
  "httpx>=0.28,<1.0",
  "pytest>=8.4,<9.0",
  "pytest-cov>=6.2,<7.0",
  "ruff>=0.12,<1.0",
  "PyYAML>=6.0,<7.0",
]

[tool.hatch.build.targets.wheel]
packages = ["src/axplm"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q --disable-warnings"
filterwarnings = [
  "ignore::starlette.exceptions.StarletteDeprecationWarning",
]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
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

### `apps/api\src\axplm\auth.py`

````py
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings
from .errors import DomainError


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: frozenset[str]
    site_ids: frozenset[str]
    project_ids: frozenset[str]


bearer = HTTPBearer(auto_error=False)


def _split_header(value: str | None) -> frozenset[str]:
    return frozenset(item.strip() for item in (value or "").split(",") if item.strip())


def get_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    x_user_id: str | None = Header(default=None),
    x_roles: str | None = Header(default=None),
    x_site_ids: str | None = Header(default=None),
    x_project_ids: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if settings.auth_mode == "development":
        return Principal(
            user_id=x_user_id or "developer",
            roles=_split_header(x_roles) or frozenset({"admin"}),
            site_ids=_split_header(x_site_ids),
            project_ids=_split_header(x_project_ids),
        )

    if settings.auth_mode != "oidc" or credentials is None:
        raise DomainError("AUTHENTICATION_REQUIRED", "Bearer token required", status_code=401)

    try:
        jwks_client = jwt.PyJWKClient(f"{settings.keycloak_issuer}/protocol/openid-connect/certs")
        signing_key = jwks_client.get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.keycloak_audience,
            issuer=settings.keycloak_issuer,
        )
    except jwt.PyJWTError as exc:
        raise DomainError("INVALID_ACCESS_TOKEN", "Invalid access token", status_code=401) from exc

    realm_roles = claims.get("realm_access", {}).get("roles", [])
    client_roles = (
        claims.get("resource_access", {}).get(settings.keycloak_audience, {}).get("roles", [])
    )
    return Principal(
        user_id=claims["sub"],
        roles=frozenset(realm_roles + client_roles),
        site_ids=frozenset(claims.get("site_ids", [])),
        project_ids=frozenset(claims.get("project_ids", [])),
    )


def require_any_role(*allowed: str):
    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if "admin" not in principal.roles and principal.roles.isdisjoint(allowed):
            raise DomainError("INSUFFICIENT_ROLE", "Insufficient role", status_code=403)
        return principal

    return dependency


def require_service_role(required: str):
    def dependency(principal: Principal = Depends(get_principal)) -> Principal:
        if required not in principal.roles:
            raise DomainError("SERVICE_ROLE_REQUIRED", "Service role required", status_code=403)
        return principal

    return dependency
````

### `apps/api\src\axplm\config.py`

````py
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AXPLM_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./axplm.db"
    auth_mode: str = "development"
    keycloak_issuer: str = "http://localhost:8080/realms/axplm"
    keycloak_audience: str = "axplm-api"
    ai_enabled: bool = False
    ai_base_url: str = "http://localhost:8001/v1"
    ai_model: str = "qualified-onprem-model"
    nats_url: str = "nats://localhost:4222"
    search_enabled: bool = False
    opensearch_url: str = "http://localhost:9200"
    opensearch_index: str = "axplm-records-v1"
    opensearch_timeout_seconds: float = 2.0
    opensearch_username: str = ""
    opensearch_password: str = ""
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "axplm"
    minio_secret_key: str = "change-me-now"
    minio_bucket: str = "axplm-files"
    minio_secure: bool = False
    upload_session_minutes: int = 15
    clamav_host: str = "localhost"
    clamav_port: int = 3310
    file_scanner_poll_seconds: float = 2.0
    auto_create_schema: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
````

### `apps/api\src\axplm\database.py`

````py
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
````

### `apps/api\src\axplm\db_migrate.py`

````py
from __future__ import annotations

import argparse
import re
from pathlib import Path

import psycopg

from .config import get_settings

VERSION_PATTERN = re.compile(r"^(\d{4}_[a-z0-9_]+)\.sql$")


def discover_migrations(directory: Path) -> list[tuple[str, Path]]:
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = VERSION_PATTERN.match(path.name)
        if not match:
            raise ValueError(f"Invalid migration filename: {path.name}")
        migrations.append((match.group(1), path))
    if not migrations:
        raise ValueError(f"No migration files found in {directory}")
    return migrations


def plan_migrations(
    migrations: list[tuple[str, Path]], applied_versions: set[str]
) -> list[tuple[str, Path]]:
    known = {version for version, _ in migrations}
    unknown = sorted(applied_versions - known)
    if unknown:
        raise ValueError("Database contains unknown migration versions: " + ", ".join(unknown))
    pending_started = False
    pending = []
    for version, path in migrations:
        if version in applied_versions:
            if pending_started:
                raise ValueError(f"Migration history has a gap before applied version {version}")
            continue
        pending_started = True
        pending.append((version, path))
    return pending


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    if database_url.startswith(("postgresql://", "postgres://")):
        return database_url
    raise ValueError("Database migration runner requires a PostgreSQL URL")


def read_applied_versions(connection: psycopg.Connection) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass('public.schema_migrations')")
        if cursor.fetchone()[0] is None:
            return set()
        cursor.execute("SELECT version FROM schema_migrations ORDER BY version")
        return {row[0] for row in cursor.fetchall()}


def apply_migrations(database_url: str, directory: Path, *, dry_run: bool = False) -> list[str]:
    migrations = discover_migrations(directory)
    with psycopg.connect(normalize_database_url(database_url), autocommit=True) as connection:
        pending = plan_migrations(migrations, read_applied_versions(connection))
        if dry_run:
            return [version for version, _ in pending]
        applied = []
        for version, path in pending:
            sql = path.read_text(encoding="utf-8")
            with connection.cursor() as cursor:
                cursor.execute(sql, prepare=False)
            recorded = read_applied_versions(connection)
            if version not in recorded:
                raise RuntimeError(f"Migration {version} did not record itself")
            applied.append(version)
        return applied


def build_parser() -> argparse.ArgumentParser:
    default_directory = Path(__file__).resolve().parents[2] / "migrations"
    parser = argparse.ArgumentParser(description="Apply pending AX-PLM PostgreSQL migrations")
    parser.add_argument(
        "--database-url", default=get_settings().database_url, help="target PostgreSQL URL"
    )
    parser.add_argument("--directory", type=Path, default=default_directory)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        applied = apply_migrations(args.database_url, args.directory, dry_run=args.dry_run)
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        print(f"migration failed: {exc}")
        return 2
    action = "pending" if args.dry_run else "applied"
    print(f"{action} migrations: {', '.join(applied) if applied else 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
````

### `apps/api\src\axplm\errors.py`

````py
from fastapi import Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    def __init__(
        self, code: str, message: str, *, status_code: int = 400, details: dict | None = None
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
            "correlation_id": correlation_id,
        },
        headers={"X-Correlation-ID": correlation_id},
    )
````

### `apps/api\src\axplm\file_scanner.py`

````py
from __future__ import annotations

import hashlib
import socket
import struct
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select

from .config import get_settings
from .database import SessionLocal
from .models import FileUploadSession, utc_now
from .schemas import FileScanResult
from .services import finalize_file_upload_session
from .storage import ObjectStorage, get_object_storage


@dataclass(frozen=True)
class ScanObservation:
    status: str
    sha256: str
    size_bytes: int
    detail: str | None = None


class MalwareScanner(Protocol):
    def scan(self, chunks: Iterable[bytes]) -> ScanObservation: ...


class ClamAvMalwareScanner:
    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port

    def scan(self, chunks: Iterable[bytes]) -> ScanObservation:
        digest = hashlib.sha256()
        size_bytes = 0
        with socket.create_connection((self.host, self.port), timeout=30) as connection:
            connection.sendall(b"zINSTREAM\0")
            for chunk in chunks:
                digest.update(chunk)
                size_bytes += len(chunk)
                connection.sendall(struct.pack("!I", len(chunk)))
                connection.sendall(chunk)
            connection.sendall(struct.pack("!I", 0))
            response = bytearray()
            while not response.endswith(b"\0"):
                packet = connection.recv(4096)
                if not packet:
                    break
                response.extend(packet)
        detail = response.rstrip(b"\0").decode("utf-8", errors="replace")
        if detail.endswith(" OK"):
            status = "CLEAN"
            error = None
        elif " FOUND" in detail:
            status = "INFECTED"
            error = detail
        else:
            status = "ERROR"
            error = detail or "ClamAV returned an empty response"
        return ScanObservation(status, digest.hexdigest(), size_bytes, error)


def process_once(
    storage: ObjectStorage, scanner: MalwareScanner, limit: int = 25
) -> tuple[int, int]:
    processed = 0
    failed = 0
    with SessionLocal() as db:
        sessions = list(
            db.scalars(
                select(FileUploadSession)
                .where(FileUploadSession.status == "AWAITING_UPLOAD")
                .order_by(FileUploadSession.created_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            ).all()
        )
        for upload_session in sessions:
            expires_at = upload_session.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=utc_now().tzinfo)
            if expires_at <= utc_now():
                upload_session.status = "EXPIRED"
                upload_session.completed_at = utc_now()
                db.commit()
                processed += 1
                continue
            try:
                observation = scanner.scan(storage.iter_object(upload_session.object_key))
                status = observation.status
                detail = observation.detail
                if (
                    observation.sha256 != upload_session.expected_sha256
                    or observation.size_bytes != upload_session.expected_size_bytes
                ):
                    status = "ERROR"
                    detail = "Observed file size or SHA-256 differs from the upload declaration"
                promoted_object_key = None
                if status == "CLEAN":
                    revision = upload_session.document_revision
                    promoted_object_key = (
                        f"documents/{revision.document_id}/{revision.id}/"
                        f"{upload_session.id}/{upload_session.file_name}"
                    )
                    storage.copy_object(upload_session.object_key, promoted_object_key)
                finalize_file_upload_session(
                    db,
                    upload_session.id,
                    FileScanResult(
                        status=status,
                        observed_sha256=observation.sha256,
                        observed_size_bytes=observation.size_bytes,
                        error=detail,
                        promoted_object_key=promoted_object_key,
                    ),
                    actor="file-scanner",
                    correlation_id=f"file-scan:{upload_session.id}",
                )
                storage.remove_object(upload_session.object_key)
                processed += 1
            except Exception as exc:  # retry transient storage, scanner, and database failures
                db.rollback()
                upload_session.error = str(exc)[:2000]
                db.commit()
                failed += 1
    return processed, failed


def run_forever() -> None:
    settings = get_settings()
    storage = get_object_storage()
    storage.ensure_bucket()
    scanner = ClamAvMalwareScanner(settings.clamav_host, settings.clamav_port)
    while True:
        processed, _ = process_once(storage, scanner)
        if processed == 0:
            time.sleep(settings.file_scanner_poll_seconds)


if __name__ == "__main__":
    run_forever()
````

### `apps/api\src\axplm\main.py`

````py
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from sqlalchemy import false, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import Principal, get_principal, require_any_role, require_service_role
from .config import get_settings
from .database import Base, engine, get_db
from .errors import DomainError, domain_error_handler
from .models import (
    Approval,
    AuditEvent,
    BomBaseline,
    BomBaselineLine,
    BomLine,
    Document,
    DocumentRevision,
    EngineeringChange,
    FileUploadSession,
    FileVersion,
    ObjectRelation,
    PartMaster,
    PartRevision,
    SavedSearch,
    Site,
    new_id,
)
from .schemas import (
    AiAnswer,
    AiQuery,
    ApprovalDecisionRequest,
    ApprovalInboxItem,
    ApprovalRead,
    AuditRead,
    BomBaselineRead,
    BomLineCreate,
    BomLineRead,
    BomNode,
    BomRedlineRead,
    ChangeCreate,
    ChangeImpactRead,
    ChangeRead,
    DigitalThreadRead,
    DocumentCreate,
    DocumentRead,
    DocumentRevisionCreate,
    DocumentRevisionRead,
    ErrorBody,
    FileScanResult,
    FileScanResultRead,
    FileUploadCreate,
    FileUploadRead,
    FileVersionRead,
    ObjectRelationCreate,
    ObjectRelationRead,
    PartCreate,
    PartRead,
    RevisionCreate,
    RevisionRead,
    SavedSearchCreate,
    SavedSearchRead,
    SearchRead,
    SiteCreate,
    SiteRead,
    TransitionRequest,
)
from .search import OpenSearchBackend, SearchUnavailable, get_search_backend
from .services import (
    add_bom_line,
    analyze_change_impact,
    as_etag,
    create_change,
    create_document,
    create_document_revision,
    create_file_upload_session,
    create_object_relation,
    create_part,
    create_revision,
    create_site,
    decide_approval,
    explode_bom,
    finalize_file_upload_session,
    find_idempotent_response,
    remember_idempotent_response,
    transition_change,
    transition_document_revision,
    transition_revision,
    where_used,
)
from .storage import ObjectStorage, get_object_storage

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_create_schema:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AX-PLM API",
    version="0.1.0",
    description="On-premise product lifecycle management core API",
    lifespan=lifespan,
)
app.add_exception_handler(DomainError, domain_error_handler)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID") or str(uuid4())
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    return response


def correlation_id(request: Request) -> str:
    return request.state.correlation_id


def get_part_or_404(db: Session, part_id: str) -> PartMaster:
    part = db.get(PartMaster, part_id)
    if part is None:
        raise DomainError("PART_NOT_FOUND", "Part was not found", status_code=404)
    return part


def get_revision_or_404(db: Session, revision_id: str) -> PartRevision:
    revision = db.get(PartRevision, revision_id)
    if revision is None:
        raise DomainError("REVISION_NOT_FOUND", "Part revision was not found", status_code=404)
    return revision


def get_change_or_404(db: Session, change_id: str) -> EngineeringChange:
    change = db.get(EngineeringChange, change_id)
    if change is None:
        raise DomainError("CHANGE_NOT_FOUND", "Engineering change was not found", status_code=404)
    return change


def get_document_or_404(db: Session, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise DomainError("DOCUMENT_NOT_FOUND", "Document was not found", status_code=404)
    return document


def get_document_revision_or_404(db: Session, revision_id: str) -> DocumentRevision:
    revision = db.get(DocumentRevision, revision_id)
    if revision is None:
        raise DomainError(
            "DOCUMENT_REVISION_NOT_FOUND", "Document revision was not found", status_code=404
        )
    return revision


def get_approval_or_404(db: Session, approval_id: str) -> Approval:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise DomainError("APPROVAL_NOT_FOUND", "Approval task was not found", status_code=404)
    return approval


def enforce_part_scope(principal: Principal, part: PartMaster) -> None:
    if "admin" in principal.roles:
        return
    if not principal.site_ids or not part.site_id or part.site_id not in principal.site_ids:
        raise DomainError("PART_NOT_FOUND", "Part was not found", status_code=404)
    if part.project_id and (
        not principal.project_ids or part.project_id not in principal.project_ids
    ):
        raise DomainError("PART_NOT_FOUND", "Part was not found", status_code=404)


def enforce_document_scope(principal: Principal, document: Document) -> None:
    if "admin" in principal.roles:
        return
    if not principal.site_ids or not document.site_id or document.site_id not in principal.site_ids:
        raise DomainError("DOCUMENT_NOT_FOUND", "Document was not found", status_code=404)
    if document.project_id and (
        not principal.project_ids or document.project_id not in principal.project_ids
    ):
        raise DomainError("DOCUMENT_NOT_FOUND", "Document was not found", status_code=404)


def enforce_requested_scope(
    principal: Principal, site_id: str | None, project_id: str | None
) -> None:
    if "admin" in principal.roles:
        return
    if not site_id or not principal.site_ids or site_id not in principal.site_ids:
        raise DomainError(
            "SITE_SCOPE_DENIED", "Requested site scope is not allowed", status_code=403
        )
    if project_id and project_id not in principal.project_ids:
        raise DomainError(
            "PROJECT_SCOPE_DENIED", "Requested project scope is not allowed", status_code=403
        )


def enforce_change_scope(principal: Principal, db: Session, change: EngineeringChange) -> None:
    for revision_id in change.affected_revision_ids:
        revision = get_revision_or_404(db, revision_id)
        enforce_part_scope(principal, revision.part_master)


def filter_bom_scope(principal: Principal, db: Session, nodes: list[dict]) -> list[dict]:
    if "admin" in principal.roles:
        return nodes
    visible: list[dict] = []
    for node in nodes:
        try:
            for revision_id in node["path"]:
                revision = get_revision_or_404(db, revision_id)
                enforce_part_scope(principal, revision.part_master)
        except DomainError:
            continue
        visible.append(node)
    return visible


def enrich_bom_nodes(db: Session, nodes: list[dict], *, direction: str) -> list[dict]:
    enriched = []
    for node in nodes:
        display_revision_id = (
            node["child_revision_id"] if direction == "downstream" else node["parent_revision_id"]
        )
        revision = get_revision_or_404(db, display_revision_id)
        enriched.append(
            {
                **node,
                "display_revision_id": display_revision_id,
                "part_number": revision.part_master.part_number,
                "revision": revision.revision,
                "part_name": revision.part_master.name,
                "state": revision.state,
            }
        )
    return enriched


@app.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "service": "axplm-api", "version": app.version}


@app.post("/api/v1/sites", response_model=SiteRead, status_code=201, tags=["administration"])
def post_site(
    payload: SiteCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("admin")),
) -> Site:
    return create_site(db, payload, actor=principal.user_id, correlation_id=correlation_id(request))


@app.get("/api/v1/sites", response_model=list[SiteRead], tags=["administration"])
def list_sites(
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[Site]:
    statement = select(Site).order_by(Site.code)
    if "admin" not in principal.roles:
        statement = (
            statement.where(Site.id.in_(principal.site_ids))
            if principal.site_ids
            else statement.where(false())
        )
    return list(db.scalars(statement).all())


@app.post(
    "/api/v1/parts",
    response_model=PartRead,
    status_code=201,
    tags=["parts"],
    responses={409: {"model": ErrorBody}},
)
def post_part(
    payload: PartCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager")),
) -> PartMaster:
    enforce_requested_scope(principal, payload.site_id, payload.project_id)
    return create_part(db, payload, actor=principal.user_id, correlation_id=correlation_id(request))


@app.get("/api/v1/parts", tags=["parts"])
def list_parts(
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = None,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    statement = select(PartMaster).order_by(PartMaster.id).limit(limit + 1)
    if cursor:
        statement = statement.where(PartMaster.id > cursor)
    if "admin" not in principal.roles:
        statement = (
            statement.where(PartMaster.site_id.in_(principal.site_ids))
            if principal.site_ids
            else statement.where(false())
        )
        if principal.project_ids:
            statement = statement.where(PartMaster.project_id.in_(principal.project_ids))
    parts = list(db.scalars(statement).all())
    has_more = len(parts) > limit
    items = parts[:limit]
    return {
        "items": [PartRead.model_validate(item).model_dump(mode="json") for item in items],
        "next_cursor": items[-1].id if has_more else None,
    }


@app.get("/api/v1/parts/{part_id}", response_model=PartRead, tags=["parts"])
def get_part(
    part_id: str,
    response: Response,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> PartMaster:
    part = get_part_or_404(db, part_id)
    enforce_part_scope(principal, part)
    response.headers["ETag"] = as_etag(part.version)
    return part


@app.post(
    "/api/v1/parts/{part_id}/revisions",
    response_model=RevisionRead,
    status_code=201,
    tags=["parts"],
)
def post_revision(
    part_id: str,
    payload: RevisionCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager")),
) -> PartRevision:
    part = get_part_or_404(db, part_id)
    enforce_part_scope(principal, part)
    return create_revision(
        db, part, payload, actor=principal.user_id, correlation_id=correlation_id(request)
    )


@app.get(
    "/api/v1/parts/{part_id}/revisions",
    response_model=list[RevisionRead],
    tags=["parts"],
)
def list_part_revisions(
    part_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[PartRevision]:
    part = get_part_or_404(db, part_id)
    enforce_part_scope(principal, part)
    return list(
        db.scalars(
            select(PartRevision)
            .where(PartRevision.part_master_id == part_id)
            .order_by(PartRevision.created_at.desc())
        ).all()
    )


@app.get("/api/v1/revisions/{revision_id}", response_model=RevisionRead, tags=["parts"])
def get_revision(
    revision_id: str,
    response: Response,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> PartRevision:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    response.headers["ETag"] = as_etag(revision.version)
    return revision


@app.post(
    "/api/v1/revisions/{revision_id}/transitions",
    response_model=RevisionRead,
    tags=["parts"],
)
def post_revision_transition(
    revision_id: str,
    payload: TransitionRequest,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager", "approver")),
) -> PartRevision:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    changed = transition_revision(
        db,
        revision,
        payload.target_state,
        payload.reason,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
        if_match=if_match,
    )
    response.headers["ETag"] = as_etag(changed.version)
    return changed


@app.post(
    "/api/v1/revisions/{revision_id}/bom-lines",
    response_model=BomLineRead,
    status_code=201,
    tags=["bom"],
)
def post_bom_line(
    revision_id: str,
    payload: BomLineCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager")),
):
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    child_revision = get_revision_or_404(db, payload.child_revision_id)
    enforce_part_scope(principal, child_revision.part_master)
    return add_bom_line(
        db,
        revision,
        payload,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
    )


@app.get(
    "/api/v1/revisions/{revision_id}/bom-lines",
    response_model=list[BomLineRead],
    tags=["bom"],
)
def list_bom_lines(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    nodes = filter_bom_scope(principal, db, explode_bom(db, revision_id))
    visible_line_ids = {node["line_id"] for node in nodes if node["depth"] == 1}
    return list(
        db.scalars(
            select(BomLine)
            .where(
                BomLine.parent_revision_id == revision_id,
                BomLine.id.in_(visible_line_ids),
            )
            .order_by(BomLine.find_number)
        ).all()
    )


@app.get(
    "/api/v1/revisions/{revision_id}/bom/explosion",
    response_model=list[BomNode],
    tags=["bom"],
)
def get_bom_explosion(
    revision_id: str,
    as_of: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[dict]:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    nodes = filter_bom_scope(principal, db, explode_bom(db, revision_id, as_of=as_of))
    return enrich_bom_nodes(db, nodes, direction="downstream")


@app.get(
    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}",
    response_model=BomRedlineRead,
    tags=["bom"],
)
def compare_bom_baselines(
    baseline_id: str,
    comparison_baseline_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    baseline = db.get(BomBaseline, baseline_id)
    comparison = db.get(BomBaseline, comparison_baseline_id)
    if baseline is None or comparison is None:
        raise DomainError("BASELINE_NOT_FOUND", "BOM baseline was not found", status_code=404)
    first_revision = get_revision_or_404(db, baseline.revision_id)
    second_revision = get_revision_or_404(db, comparison.revision_id)
    enforce_part_scope(principal, first_revision.part_master)
    enforce_part_scope(principal, second_revision.part_master)

    def keyed(item: BomBaseline) -> dict[str, dict]:
        lines = db.scalars(
            select(BomBaselineLine)
            .where(BomBaselineLine.baseline_id == item.id)
            .order_by(BomBaselineLine.find_number)
        ).all()
        return {
            line.find_number: {
                "child_revision_id": line.child_revision_id,
                "quantity": str(line.quantity),
                "unit": line.unit,
                "alternate_group": line.alternate_group,
                "alternate_priority": line.alternate_priority,
                "part_number": db.get(PartRevision, line.child_revision_id).part_master.part_number,
                "revision": db.get(PartRevision, line.child_revision_id).revision,
            }
            for line in lines
        }

    before = keyed(baseline)
    after = keyed(comparison)
    redline = []
    for find_number in sorted(before.keys() | after.keys()):
        old, new = before.get(find_number), after.get(find_number)
        if old == new:
            continue
        change = "added" if old is None else "removed" if new is None else "modified"
        fields = (
            sorted(set(old or {}) | set(new or {}))
            if old is None or new is None
            else sorted(key for key in old if old[key] != new[key])
        )
        redline.append(
            {
                "find_number": find_number,
                "change": change,
                "changed_fields": fields,
                "before": old,
                "after": new,
            }
        )
    counts = {
        name: sum(1 for item in redline if item["change"] == name)
        for name in ("added", "removed", "modified")
    }
    return {
        "baseline_id": baseline.id,
        "comparison_baseline_id": comparison.id,
        "items": redline,
        "counts": counts,
    }


@app.get(
    "/api/v1/revisions/{revision_id}/bom-baselines",
    response_model=list[BomBaselineRead],
    tags=["bom"],
)
def list_bom_baselines(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[BomBaseline]:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    return list(
        db.scalars(
            select(BomBaseline)
            .where(BomBaseline.revision_id == revision_id)
            .order_by(BomBaseline.created_at.desc())
        ).all()
    )


@app.get(
    "/api/v1/revisions/{revision_id}/bom/where-used",
    response_model=list[BomNode],
    tags=["bom"],
)
def get_where_used(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[dict]:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    nodes = filter_bom_scope(principal, db, where_used(db, revision_id))
    return enrich_bom_nodes(db, nodes, direction="upstream")


@app.post(
    "/api/v1/documents",
    response_model=DocumentRead,
    status_code=201,
    tags=["documents"],
)
def post_document(
    payload: DocumentCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
) -> Document:
    enforce_requested_scope(principal, payload.site_id, payload.project_id)
    return create_document(
        db, payload, actor=principal.user_id, correlation_id=correlation_id(request)
    )


@app.get("/api/v1/documents/{document_id}", response_model=DocumentRead, tags=["documents"])
def get_document(
    document_id: str,
    response: Response,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Document:
    document = get_document_or_404(db, document_id)
    enforce_document_scope(principal, document)
    response.headers["ETag"] = as_etag(document.version)
    return document


@app.post(
    "/api/v1/documents/{document_id}/revisions",
    response_model=DocumentRevisionRead,
    status_code=201,
    tags=["documents"],
)
def post_document_revision(
    document_id: str,
    payload: DocumentRevisionCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
) -> DocumentRevision:
    document = get_document_or_404(db, document_id)
    enforce_document_scope(principal, document)
    return create_document_revision(
        db, document, payload, actor=principal.user_id, correlation_id=correlation_id(request)
    )


@app.get(
    "/api/v1/document-revisions/{revision_id}",
    response_model=DocumentRevisionRead,
    tags=["documents"],
)
def get_document_revision(
    revision_id: str,
    response: Response,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> DocumentRevision:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    response.headers["ETag"] = as_etag(revision.version)
    return revision


@app.post(
    "/api/v1/document-revisions/{revision_id}/upload-sessions",
    response_model=FileUploadRead,
    status_code=201,
    tags=["documents"],
)
def post_file_upload_session(
    revision_id: str,
    payload: FileUploadCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
    storage: ObjectStorage = Depends(get_object_storage),
) -> dict:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    if revision.state == "Released":
        raise DomainError(
            "RELEASED_DOCUMENT_IMMUTABLE",
            "Released document revision cannot accept new files",
            status_code=409,
        )
    if payload.file_name != payload.file_name.strip() or any(
        marker in payload.file_name for marker in ("/", "\\", "\x00")
    ):
        raise DomainError("INVALID_FILE_NAME", "File name must not contain a path", status_code=422)
    session_id = new_id()
    object_key = f"quarantine/{revision.document_id}/{revision.id}/{session_id}/{payload.file_name}"
    expires_delta = timedelta(minutes=settings.upload_session_minutes)
    upload_url = storage.presigned_put(object_key, expires_delta)
    upload_session = create_file_upload_session(
        db,
        revision,
        payload,
        session_id=session_id,
        object_key=object_key,
        expires_at=datetime.now(UTC) + expires_delta,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
    )
    rendered = FileUploadRead.model_validate(upload_session).model_dump(mode="json")
    rendered["upload_url"] = upload_url
    return rendered


@app.get(
    "/api/v1/file-upload-sessions/pending",
    response_model=list[FileUploadRead],
    tags=["documents"],
)
def list_pending_file_upload_sessions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: Principal = Depends(require_service_role("file_scanner")),
) -> list[FileUploadSession]:
    return list(
        db.scalars(
            select(FileUploadSession)
            .where(FileUploadSession.status == "AWAITING_UPLOAD")
            .order_by(FileUploadSession.created_at)
            .limit(limit)
        ).all()
    )


@app.post(
    "/api/v1/file-upload-sessions/{upload_session_id}/scan-result",
    response_model=FileScanResultRead,
    tags=["documents"],
)
def post_file_scan_result(
    upload_session_id: str,
    payload: FileScanResult,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_service_role("file_scanner")),
) -> dict:
    upload_session, file_version = finalize_file_upload_session(
        db,
        upload_session_id,
        payload,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
    )
    return {"upload_session": upload_session, "file_version": file_version}


@app.get(
    "/api/v1/document-revisions/{revision_id}/files",
    response_model=list[FileVersionRead],
    tags=["documents"],
)
def list_file_versions(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[FileVersion]:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    return list(
        db.scalars(
            select(FileVersion)
            .where(FileVersion.document_revision_id == revision_id)
            .order_by(FileVersion.version)
        ).all()
    )


@app.post(
    "/api/v1/document-revisions/{revision_id}/transitions",
    response_model=DocumentRevisionRead,
    tags=["documents"],
)
def post_document_transition(
    revision_id: str,
    payload: TransitionRequest,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality", "approver")),
) -> DocumentRevision:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    changed = transition_document_revision(
        db,
        revision,
        payload.target_state,
        payload.reason,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
        if_match=if_match,
    )
    response.headers["ETag"] = as_etag(changed.version)
    return changed


@app.post(
    "/api/v1/changes",
    response_model=ChangeRead,
    status_code=201,
    tags=["changes"],
)
def post_change(
    payload: ChangeCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager", "quality")),
) -> EngineeringChange:
    return create_change(
        db, payload, actor=principal.user_id, correlation_id=correlation_id(request)
    )


@app.get("/api/v1/changes", tags=["changes"])
def list_changes(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    candidates = db.scalars(
        select(EngineeringChange).order_by(EngineeringChange.updated_at.desc()).limit(limit * 3)
    ).all()
    visible = []
    for change in candidates:
        try:
            enforce_change_scope(principal, db, change)
        except DomainError:
            continue
        visible.append(ChangeRead.model_validate(change).model_dump(mode="json"))
        if len(visible) == limit:
            break
    return {"items": visible}


@app.get("/api/v1/changes/{change_id}", response_model=ChangeRead, tags=["changes"])
def get_change(
    change_id: str,
    response: Response,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> EngineeringChange:
    change = get_change_or_404(db, change_id)
    enforce_change_scope(principal, db, change)
    response.headers["ETag"] = as_etag(change.version)
    return change


@app.get(
    "/api/v1/changes/{change_id}/impact",
    response_model=ChangeImpactRead,
    tags=["changes"],
)
def get_change_impact(
    change_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    change = get_change_or_404(db, change_id)
    enforce_change_scope(principal, db, change)
    items = []
    hidden = False
    for impact in analyze_change_impact(db, change):
        revision = get_revision_or_404(db, impact["revision_id"])
        try:
            enforce_part_scope(principal, revision.part_master)
        except DomainError:
            hidden = True
            continue
        items.append(
            {
                **impact,
                "part_id": revision.part_master.id,
                "part_number": revision.part_master.part_number,
                "revision": revision.revision,
            }
        )
    counts = {
        relation: sum(1 for item in items if item["relation"] == relation)
        for relation in ("affected", "upstream", "downstream")
    }
    return {
        "change_id": change.id,
        "change_number": change.change_number,
        "items": items,
        "counts": counts,
        "warnings": ["Some impacted items are hidden by access policy"] if hidden else [],
    }


@app.post(
    "/api/v1/changes/{change_id}/transitions",
    response_model=ChangeRead,
    tags=["changes"],
)
def post_change_transition(
    change_id: str,
    payload: TransitionRequest,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("change_manager", "approver", "quality")),
):
    if not idempotency_key:
        raise DomainError(
            "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required", status_code=428
        )
    route = f"/api/v1/changes/{change_id}/transitions"
    body = payload.model_dump(mode="json")
    existing = find_idempotent_response(
        db, actor=principal.user_id, route=route, key=idempotency_key, payload=body
    )
    if existing is not None:
        response.headers["Idempotency-Replayed"] = "true"
        response.headers["ETag"] = as_etag(existing["version"])
        return existing

    change = get_change_or_404(db, change_id)
    enforce_change_scope(principal, db, change)
    changed = transition_change(
        db,
        change,
        payload.target_state,
        payload.reason,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
        if_match=if_match,
        commit=False,
    )
    rendered = ChangeRead.model_validate(changed).model_dump(mode="json")
    remember_idempotent_response(
        db,
        actor=principal.user_id,
        route=route,
        key=idempotency_key,
        payload=body,
        response=rendered,
    )
    response.headers["ETag"] = as_etag(changed.version)
    return rendered


@app.get("/api/v1/approvals/inbox", response_model=list[ApprovalInboxItem], tags=["approvals"])
def get_approval_inbox(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[dict]:
    statement = (
        select(Approval)
        .where(Approval.status == "Pending")
        .order_by(Approval.created_at)
        .limit(limit * 3)
    )
    approvals = db.scalars(statement).all()
    visible = []
    for approval in approvals:
        if "admin" not in principal.roles and approval.assignee_role not in principal.roles:
            if approval.assignee_id != principal.user_id:
                continue
        change = get_change_or_404(db, approval.change_id)
        try:
            enforce_change_scope(principal, db, change)
        except DomainError:
            continue
        visible.append(
            {
                **ApprovalRead.model_validate(approval).model_dump(mode="json"),
                "change_number": change.change_number,
                "change_type": change.change_type,
                "change_title": change.title,
                "change_state": change.state,
            }
        )
        if len(visible) == limit:
            break
    return visible


@app.post(
    "/api/v1/approvals/{approval_id}/decisions",
    response_model=ApprovalRead,
    tags=["approvals"],
)
def post_approval_decision(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("approver", "quality", "admin")),
):
    if not idempotency_key:
        raise DomainError(
            "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required", status_code=428
        )
    route = f"/api/v1/approvals/{approval_id}/decisions"
    body = payload.model_dump(mode="json")
    existing = find_idempotent_response(
        db, actor=principal.user_id, route=route, key=idempotency_key, payload=body
    )
    if existing is not None:
        response.headers["Idempotency-Replayed"] = "true"
        response.headers["ETag"] = as_etag(existing["version"])
        return existing
    approval = get_approval_or_404(db, approval_id)
    change = get_change_or_404(db, approval.change_id)
    enforce_change_scope(principal, db, change)
    if "admin" not in principal.roles:
        assigned_to_user = approval.assignee_id == principal.user_id
        assigned_to_role = (
            approval.assignee_id is None and approval.assignee_role in principal.roles
        )
        if not assigned_to_user and not assigned_to_role:
            raise DomainError(
                "APPROVAL_ASSIGNEE_DENIED",
                "Approval is assigned to another user or role",
                status_code=403,
            )
    decided = decide_approval(
        db,
        approval,
        payload,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
        if_match=if_match,
    )
    rendered = ApprovalRead.model_validate(decided).model_dump(mode="json")
    remember_idempotent_response(
        db,
        actor=principal.user_id,
        route=route,
        key=idempotency_key,
        payload=body,
        response=rendered,
    )
    response.headers["ETag"] = as_etag(decided.version)
    return rendered


@app.post(
    "/api/v1/object-relations",
    response_model=ObjectRelationRead,
    status_code=201,
    tags=["digital-thread"],
)
def post_object_relation(
    payload: ObjectRelationCreate,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "change_manager", "quality")),
) -> ObjectRelation:
    objects = ((payload.source_type, payload.source_id), (payload.target_type, payload.target_id))
    for object_type, object_id in objects:
        if object_type == "PartRevision":
            revision = get_revision_or_404(db, object_id)
            enforce_part_scope(principal, revision.part_master)
        else:
            document_revision = get_document_revision_or_404(db, object_id)
            enforce_document_scope(principal, document_revision.document)
    return create_object_relation(
        db, payload, actor=principal.user_id, correlation_id=correlation_id(request)
    )


@app.get(
    "/api/v1/revisions/{revision_id}/digital-thread",
    response_model=DigitalThreadRead,
    tags=["digital-thread"],
)
def get_digital_thread(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    revision = get_revision_or_404(db, revision_id)
    enforce_part_scope(principal, revision.part_master)
    relations = db.scalars(
        select(ObjectRelation).where(
            or_(
                (ObjectRelation.source_type == "PartRevision")
                & (ObjectRelation.source_id == revision_id),
                (ObjectRelation.target_type == "PartRevision")
                & (ObjectRelation.target_id == revision_id),
            )
        )
    ).all()
    documents = []
    for relation in relations:
        document_revision_id = (
            relation.target_id if relation.target_type == "DocumentRevision" else relation.source_id
        )
        document_revision = get_document_revision_or_404(db, document_revision_id)
        try:
            enforce_document_scope(principal, document_revision.document)
        except DomainError:
            continue
        document = document_revision.document
        documents.append(
            {
                "relation_id": relation.id,
                "relation_type": relation.relation_type,
                "document_id": document.id,
                "document_number": document.document_number,
                "title": document.title,
                "document_revision_id": document_revision.id,
                "revision": document_revision.revision,
                "state": document_revision.state,
            }
        )
    changes = []
    for change in db.scalars(
        select(EngineeringChange).order_by(EngineeringChange.updated_at.desc())
    ):
        if revision_id in change.affected_revision_ids:
            changes.append(ChangeRead.model_validate(change).model_dump(mode="json"))
    audit_events = []
    if principal.roles.intersection({"admin", "auditor", "quality"}):
        events = db.scalars(
            select(AuditEvent)
            .where(AuditEvent.entity_type == "PartRevision", AuditEvent.entity_id == revision_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(100)
        ).all()
        audit_events = [AuditRead.model_validate(event).model_dump(mode="json") for event in events]
    return {
        "revision_id": revision_id,
        "documents": documents,
        "changes": changes,
        "audit_events": audit_events,
    }


@app.get("/api/v1/search", response_model=SearchRead, tags=["search"])
def search_parts(
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
    search_backend: OpenSearchBackend | None = Depends(get_search_backend),
) -> dict:
    def render(record: PartMaster | Document) -> dict:
        if isinstance(record, PartMaster):
            return {
                "object_type": "PartMaster",
                "id": record.id,
                "number": record.part_number,
                "title": record.name,
                "classification": record.classification,
                "site_id": record.site_id,
                "project_id": record.project_id,
            }
        return {
            "object_type": "Document",
            "id": record.id,
            "number": record.document_number,
            "title": record.title,
            "classification": record.classification,
            "site_id": record.site_id,
            "project_id": record.project_id,
        }

    if search_backend is not None:
        try:
            hits = search_backend.search(
                q,
                site_ids=None if "admin" in principal.roles else set(principal.site_ids),
                project_ids=None if "admin" in principal.roles else set(principal.project_ids),
                limit=limit * 2,
            )
            items = []
            for hit in hits:
                record = (
                    db.get(PartMaster, hit.object_id)
                    if hit.object_type == "PartMaster"
                    else db.get(Document, hit.object_id)
                    if hit.object_type == "Document"
                    else None
                )
                if record is None:
                    continue
                try:
                    if isinstance(record, PartMaster):
                        enforce_part_scope(principal, record)
                    else:
                        enforce_document_scope(principal, record)
                except DomainError:
                    continue
                items.append(render(record))
                if len(items) == limit:
                    break
            return {"items": items, "mode": "opensearch"}
        except SearchUnavailable:
            search_mode = "degraded-database"
    else:
        search_mode = "database"

    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    part_statement = (
        select(PartMaster)
        .where(
            or_(
                PartMaster.part_number.ilike(pattern, escape="\\"),
                PartMaster.name.ilike(pattern, escape="\\"),
            )
        )
        .order_by(PartMaster.part_number)
        .limit(limit)
    )
    document_statement = (
        select(Document)
        .where(
            or_(
                Document.document_number.ilike(pattern, escape="\\"),
                Document.title.ilike(pattern, escape="\\"),
            )
        )
        .order_by(Document.document_number)
        .limit(limit)
    )
    if "admin" not in principal.roles:
        part_statement = (
            part_statement.where(PartMaster.site_id.in_(principal.site_ids))
            if principal.site_ids
            else part_statement.where(false())
        )
        document_statement = (
            document_statement.where(Document.site_id.in_(principal.site_ids))
            if principal.site_ids
            else document_statement.where(false())
        )
        if principal.project_ids:
            part_statement = part_statement.where(
                or_(
                    PartMaster.project_id.is_(None),
                    PartMaster.project_id.in_(principal.project_ids),
                )
            )
            document_statement = document_statement.where(
                or_(
                    Document.project_id.is_(None),
                    Document.project_id.in_(principal.project_ids),
                )
            )
    records = [*db.scalars(part_statement).all(), *db.scalars(document_statement).all()]
    return {"items": [render(record) for record in records[:limit]], "mode": search_mode}


@app.get("/api/v1/search/saved", response_model=list[SavedSearchRead], tags=["search"])
def list_saved_searches(
    db: Session = Depends(get_db), principal: Principal = Depends(get_principal)
) -> list[SavedSearch]:
    return list(
        db.scalars(
            select(SavedSearch)
            .where(SavedSearch.owner_id == principal.user_id)
            .order_by(SavedSearch.created_at.desc())
        ).all()
    )


@app.post("/api/v1/search/saved", response_model=SavedSearchRead, status_code=201, tags=["search"])
def create_saved_search(
    payload: SavedSearchCreate,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> SavedSearch:
    saved = SavedSearch(
        owner_id=principal.user_id, name=payload.name.strip(), query=payload.query.strip()
    )
    db.add(saved)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "SAVED_SEARCH_EXISTS", "A saved search with this name already exists", status_code=409
        ) from exc
    db.refresh(saved)
    return saved


@app.delete("/api/v1/search/saved/{saved_search_id}", status_code=204, tags=["search"])
def delete_saved_search(
    saved_search_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Response:
    saved = db.scalar(
        select(SavedSearch).where(
            SavedSearch.id == saved_search_id, SavedSearch.owner_id == principal.user_id
        )
    )
    if saved is None:
        raise DomainError("SAVED_SEARCH_NOT_FOUND", "Saved search was not found", status_code=404)
    db.delete(saved)
    db.commit()
    return Response(status_code=204)


@app.get("/api/v1/audit-events", response_model=list[AuditRead], tags=["audit"])
def get_audit_events(
    entity_type: str | None = None,
    entity_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: Principal = Depends(require_any_role("auditor", "quality")),
):
    statement = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit)
    if entity_type:
        statement = statement.where(AuditEvent.entity_type == entity_type)
    if entity_id:
        statement = statement.where(AuditEvent.entity_id == entity_id)
    return db.scalars(statement).all()


@app.post("/api/v1/ai/query", response_model=AiAnswer, tags=["ai"])
def post_ai_query(
    payload: AiQuery,
    request: Request,
    principal: Principal = Depends(get_principal),
) -> AiAnswer:
    requested_sites = set(payload.site_ids)
    requested_projects = set(payload.project_ids)
    if "admin" not in principal.roles:
        if not principal.site_ids:
            raise DomainError(
                "AI_SCOPE_DENIED", "No authorized site scope is present", status_code=403
            )
        if not requested_sites:
            requested_sites = set(principal.site_ids)
        if requested_sites - set(principal.site_ids):
            raise DomainError(
                "AI_SCOPE_DENIED", "Requested site scope is not allowed", status_code=403
            )
        if requested_projects - set(principal.project_ids):
            raise DomainError(
                "AI_SCOPE_DENIED", "Requested project scope is not allowed", status_code=403
            )
    if not settings.ai_enabled:
        return AiAnswer(
            answer="On-premise AI is disabled. No external service was contacted.",
            status="disabled",
            confidence=0,
            model_version=settings.ai_model,
            citations=[],
            correlation_id=correlation_id(request),
        )
    return AiAnswer(
        answer="No qualified evidence was found; answer withheld.",
        status="withheld",
        confidence=0,
        model_version=settings.ai_model,
        citations=[],
        correlation_id=correlation_id(request),
    )
````

### `apps/api\src\axplm\migration.py`

````py
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import BomLine, PartMaster, PartRevision, Site, new_id
from .services import add_audit

PART_REQUIRED = {"part_number", "name", "classification", "revision"}
BOM_REQUIRED = {
    "parent_part_number",
    "parent_revision",
    "child_part_number",
    "child_revision",
    "find_number",
    "quantity",
}


class MigrationValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("Migration source validation failed")
        self.errors = errors


def _clean_row(row: dict[str, Any]) -> dict[str, str]:
    return {
        str(key).strip().lower(): "" if value is None else str(value).strip()
        for key, value in row.items()
        if key is not None
    }


def read_rows(path: Path, sheet_name: str) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            return [_clean_row(row) for row in csv.DictReader(stream)]
    if suffix == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - dependency is present in packaged runtime
            raise RuntimeError("XLSX support requires the openpyxl package") from exc
        workbook = load_workbook(path, read_only=True, data_only=True)
        worksheet = workbook[sheet_name] if sheet_name in workbook.sheetnames else workbook.active
        rows = worksheet.iter_rows(values_only=True)
        try:
            headers = ["" if value is None else str(value) for value in next(rows)]
        except StopIteration:
            return []
        return [_clean_row(dict(zip(headers, values, strict=False))) for values in rows]
    raise ValueError(f"Unsupported migration file type: {path.suffix}")


def _require_columns(rows: list[dict[str, str]], required: set[str], source: str) -> list[str]:
    if not rows:
        return [f"{source}: no data rows"]
    missing = sorted(required - set(rows[0]))
    return [f"{source}: missing columns: {', '.join(missing)}"] if missing else []


def _source_checksum(parts: list[dict[str, str]], bom: list[dict[str, str]]) -> str:
    canonical = json.dumps(
        {"parts": parts, "bom": bom}, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _parse_attributes(value: str, row_number: int, errors: list[str]) -> dict:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        errors.append(f"parts row {row_number}: attributes_json is invalid JSON: {exc.msg}")
        return {}
    if not isinstance(parsed, dict):
        errors.append(f"parts row {row_number}: attributes_json must be a JSON object")
        return {}
    return parsed


def _assert_acyclic(adjacency: dict[str, set[str]], errors: list[str]) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in visiting:
            cycle_start = path.index(node)
            errors.append("BOM cycle: " + " -> ".join([*path[cycle_start:], node]))
            return
        if node in visited:
            return
        visiting.add(node)
        for child in sorted(adjacency.get(node, set())):
            visit(child, [*path, child])
        visiting.remove(node)
        visited.add(node)

    for candidate in sorted(adjacency):
        visit(candidate, [candidate])


def import_data(
    db: Session,
    parts_rows: list[dict[str, str]],
    bom_rows: list[dict[str, str]],
    *,
    actor: str,
    dry_run: bool = False,
) -> dict:
    errors = [
        *_require_columns(parts_rows, PART_REQUIRED, "parts"),
        *_require_columns(bom_rows, BOM_REQUIRED, "bom"),
    ]
    sites = {site.code.upper(): site for site in db.scalars(select(Site)).all()}
    existing_parts = {
        part.part_number.upper(): part for part in db.scalars(select(PartMaster)).all()
    }
    existing_revisions = {
        (revision.part_master.part_number.upper(), revision.revision.upper()): revision
        for revision in db.scalars(select(PartRevision)).all()
    }
    part_definitions: dict[str, tuple[str, str, str | None, str | None]] = {}
    revision_rows: dict[tuple[str, str], tuple[str | None, dict]] = {}

    for row_number, row in enumerate(parts_rows, start=2):
        part_number = row.get("part_number", "").upper()
        revision_code = row.get("revision", "").upper()
        if not part_number or not revision_code:
            errors.append(f"parts row {row_number}: part_number and revision are required")
            continue
        if not row.get("name", "").strip() or not row.get("classification", "").strip():
            errors.append(f"parts row {row_number}: name and classification are required")
        state = row.get("state", "InWork") or "InWork"
        if state != "InWork":
            errors.append(
                f"parts row {row_number}: only InWork may be imported; release requires workflow"
            )
        site_code = row.get("site_code", "").upper() or None
        if site_code and site_code not in sites:
            errors.append(f"parts row {row_number}: unknown site_code {site_code}")
        definition = (
            row.get("name", "").strip(),
            row.get("classification", "").upper(),
            sites[site_code].id if site_code in sites else None,
            row.get("project_id", "") or None,
        )
        if part_number in part_definitions and part_definitions[part_number] != definition:
            errors.append(f"parts row {row_number}: conflicting definition for {part_number}")
        part_definitions[part_number] = definition
        key = (part_number, revision_code)
        value = (
            row.get("description", "") or None,
            _parse_attributes(row.get("attributes_json", ""), row_number, errors),
        )
        if key in revision_rows and revision_rows[key] != value:
            errors.append(
                f"parts row {row_number}: conflicting revision {part_number}/{revision_code}"
            )
        revision_rows[key] = value

    for part_number, definition in part_definitions.items():
        existing = existing_parts.get(part_number)
        if (
            existing
            and (
                existing.name,
                existing.classification,
                existing.site_id,
                existing.project_id,
            )
            != definition
        ):
            errors.append(f"parts: existing master differs from source for {part_number}")

    revision_lookup = dict(existing_revisions)
    new_parts: list[PartMaster] = []
    new_revisions: list[PartRevision] = []
    for part_number, definition in sorted(part_definitions.items()):
        part = existing_parts.get(part_number)
        if part is None:
            part = PartMaster(
                id=new_id(),
                part_number=part_number,
                name=definition[0],
                classification=definition[1],
                site_id=definition[2],
                project_id=definition[3],
                created_by=actor,
            )
            existing_parts[part_number] = part
            new_parts.append(part)
        for key, revision_data in sorted(revision_rows.items()):
            if key[0] != part_number or key in revision_lookup:
                continue
            revision = PartRevision(
                id=new_id(),
                part_master_id=part.id,
                revision=key[1],
                state="InWork",
                description=revision_data[0],
                attributes=revision_data[1],
                created_by=actor,
                updated_by=actor,
            )
            revision_lookup[key] = revision
            new_revisions.append(revision)

    existing_lines = list(db.scalars(select(BomLine)).all())
    line_lookup = {(line.parent_revision_id, line.find_number): line for line in existing_lines}
    new_lines: list[BomLine] = []
    seen_source_lines: set[tuple[str, str]] = set()
    for row_number, row in enumerate(bom_rows, start=2):
        parent_key = (
            row.get("parent_part_number", "").upper(),
            row.get("parent_revision", "").upper(),
        )
        child_key = (
            row.get("child_part_number", "").upper(),
            row.get("child_revision", "").upper(),
        )
        parent = revision_lookup.get(parent_key)
        child = revision_lookup.get(child_key)
        if parent is None:
            errors.append(f"bom row {row_number}: unknown parent {parent_key[0]}/{parent_key[1]}")
        if child is None:
            errors.append(f"bom row {row_number}: unknown child {child_key[0]}/{child_key[1]}")
        find_number = row.get("find_number", "")
        if not find_number:
            errors.append(f"bom row {row_number}: find_number is required")
        try:
            quantity = Decimal(row.get("quantity", ""))
            if quantity <= 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors.append(f"bom row {row_number}: quantity must be greater than zero")
            continue
        if parent is None or child is None or not find_number:
            continue
        source_key = (parent.id, find_number)
        if source_key in seen_source_lines:
            errors.append(f"bom row {row_number}: duplicate find number {find_number} for parent")
            continue
        seen_source_lines.add(source_key)
        unit = row.get("unit", "EA").upper() or "EA"
        existing = line_lookup.get(source_key)
        if existing:
            if (
                existing.child_revision_id != child.id
                or Decimal(existing.quantity) != quantity
                or existing.unit != unit
            ):
                errors.append(f"bom row {row_number}: existing BOM line differs from source")
            continue
        line = BomLine(
            id=new_id(),
            parent_revision_id=parent.id,
            child_revision_id=child.id,
            find_number=find_number,
            quantity=quantity,
            unit=unit,
            reference_designators=row.get("reference_designators", "") or None,
            created_by=actor,
        )
        new_lines.append(line)
        line_lookup[source_key] = line

    adjacency: dict[str, set[str]] = defaultdict(set)
    for line in [*existing_lines, *new_lines]:
        adjacency[line.parent_revision_id].add(line.child_revision_id)
    _assert_acyclic(adjacency, errors)
    if errors:
        raise MigrationValidationError(sorted(set(errors)))

    report = {
        "status": "validated" if dry_run else "committed",
        "generated_at": datetime.now(UTC).isoformat(),
        "source_checksum_sha256": _source_checksum(parts_rows, bom_rows),
        "source": {"part_revision_rows": len(parts_rows), "bom_rows": len(bom_rows)},
        "created": {
            "part_masters": len(new_parts),
            "part_revisions": len(new_revisions),
            "bom_lines": len(new_lines),
        },
        "reused": {
            "part_masters": len(part_definitions) - len(new_parts),
            "part_revisions": len(revision_rows) - len(new_revisions),
            "bom_lines": len(bom_rows) - len(new_lines),
        },
    }
    if dry_run:
        return report

    try:
        db.add_all([*new_parts, *new_revisions, *new_lines])
        for entity_type, entities in (
            ("PartMaster", new_parts),
            ("PartRevision", new_revisions),
            ("BomLine", new_lines),
        ):
            for entity in entities:
                add_audit(
                    db,
                    actor=actor,
                    action="migration.created",
                    entity_type=entity_type,
                    entity_id=entity.id,
                    after={"source_checksum_sha256": report["source_checksum_sha256"]},
                    reason="Controlled data migration",
                    correlation_id=f"migration:{report['source_checksum_sha256'][:16]}",
                )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and import AX-PLM Part/BOM data")
    parser.add_argument("--parts", type=Path, required=True, help="parts CSV or XLSX")
    parser.add_argument("--bom", type=Path, required=True, help="BOM CSV or XLSX")
    parser.add_argument("--actor", required=True, help="account recorded in the audit trail")
    parser.add_argument("--report", type=Path, required=True, help="reconciliation JSON output")
    parser.add_argument("--dry-run", action="store_true", help="validate without writing data")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        parts_rows = read_rows(args.parts, "parts")
        bom_rows = read_rows(args.bom, "bom")
        with SessionLocal() as db:
            report = import_data(db, parts_rows, bom_rows, actor=args.actor, dry_run=args.dry_run)
        exit_code = 0
    except (MigrationValidationError, OSError, RuntimeError, SQLAlchemyError, ValueError) as exc:
        report = {
            "status": "failed",
            "generated_at": datetime.now(UTC).isoformat(),
            "errors": getattr(exc, "errors", [str(exc)]),
        }
        exit_code = 2
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
````

### `apps/api\src\axplm\models.py`

````py
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def new_id() -> str:
    generator = getattr(uuid, "uuid7", uuid.uuid4)
    return str(generator())


def utc_now() -> datetime:
    return datetime.now(UTC)


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PartMaster(Base):
    __tablename__ = "part_masters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    part_number: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"), nullable=True)
    project_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)

    revisions: Mapped[list[PartRevision]] = relationship(
        back_populates="part_master", cascade="all, delete-orphan"
    )


class PartRevision(Base):
    __tablename__ = "part_revisions"
    __table_args__ = (UniqueConstraint("part_master_id", "revision", name="uq_part_revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    part_master_id: Mapped[str] = mapped_column(ForeignKey("part_masters.id"), index=True)
    revision: Mapped[str] = mapped_column(String(20), nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="InWork", nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    attributes: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_by: Mapped[str] = mapped_column(String(200), nullable=False)

    part_master: Mapped[PartMaster] = relationship(back_populates="revisions")
    children: Mapped[list[BomLine]] = relationship(
        foreign_keys="BomLine.parent_revision_id",
        back_populates="parent_revision",
        cascade="all, delete-orphan",
    )


class BomLine(Base):
    __tablename__ = "bom_lines"
    __table_args__ = (
        UniqueConstraint("parent_revision_id", "find_number", name="uq_bom_find_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_revision_id: Mapped[str] = mapped_column(
        ForeignKey("part_revisions.id"), index=True, nullable=False
    )
    child_revision_id: Mapped[str] = mapped_column(
        ForeignKey("part_revisions.id"), index=True, nullable=False
    )
    find_number: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    unit: Mapped[str] = mapped_column(String(16), default="EA", nullable=False)
    reference_designators: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alternate_group: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    alternate_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)

    parent_revision: Mapped[PartRevision] = relationship(
        foreign_keys=[parent_revision_id], back_populates="children"
    )
    child_revision: Mapped[PartRevision] = relationship(foreign_keys=[child_revision_id])


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_number: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    classification: Mapped[str] = mapped_column(String(50), nullable=False)
    site_id: Mapped[str | None] = mapped_column(ForeignKey("sites.id"), nullable=True)
    project_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)

    revisions: Mapped[list[DocumentRevision]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class DocumentRevision(Base):
    __tablename__ = "document_revisions"
    __table_args__ = (UniqueConstraint("document_id", "revision", name="uq_document_revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    revision: Mapped[str] = mapped_column(String(20), nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="InWork", nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_by: Mapped[str] = mapped_column(String(200), nullable=False)

    document: Mapped[Document] = relationship(back_populates="revisions")
    files: Mapped[list[FileVersion]] = relationship(
        back_populates="document_revision", cascade="all, delete-orphan"
    )
    upload_sessions: Mapped[list[FileUploadSession]] = relationship(
        back_populates="document_revision", cascade="all, delete-orphan"
    )


class FileUploadSession(Base):
    __tablename__ = "file_upload_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_revision_id: Mapped[str] = mapped_column(
        ForeignKey("document_revisions.id"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(300), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    expected_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="AWAITING_UPLOAD", nullable=False, index=True
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    document_revision: Mapped[DocumentRevision] = relationship(back_populates="upload_sessions")
    file_version: Mapped[FileVersion | None] = relationship(back_populates="upload_session")


class FileVersion(Base):
    __tablename__ = "file_versions"
    __table_args__ = (
        UniqueConstraint("document_revision_id", "version", name="uq_file_version"),
        UniqueConstraint("object_key", name="uq_file_object_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_revision_id: Mapped[str] = mapped_column(
        ForeignKey("document_revisions.id"), index=True
    )
    upload_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("file_upload_sessions.id"), unique=True, nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    file_name: Mapped[str] = mapped_column(String(300), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[str] = mapped_column(String(200), nullable=False)
    scan_status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)

    document_revision: Mapped[DocumentRevision] = relationship(back_populates="files")
    upload_session: Mapped[FileUploadSession | None] = relationship(back_populates="file_version")


class EngineeringChange(Base):
    __tablename__ = "engineering_changes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    change_number: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    change_type: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="Draft", nullable=False)
    affected_revision_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_by: Mapped[str] = mapped_column(String(200), nullable=False)


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (UniqueConstraint("change_id", "stage", name="uq_approval_change_stage"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    change_id: Mapped[str] = mapped_column(
        ForeignKey("engineering_changes.id"), index=True, nullable=False
    )
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    assignee_role: Mapped[str] = mapped_column(String(50), default="approver", nullable=False)
    assignee_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(200), nullable=True)


class ObjectRelation(Base):
    __tablename__ = "object_relations"
    __table_args__ = (
        UniqueConstraint(
            "source_type",
            "source_id",
            "target_type",
            "target_id",
            "relation_type",
            name="uq_object_relation",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    source_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    relation_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)


class SavedSearch(Base):
    __tablename__ = "saved_searches"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_saved_search_owner_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    query: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BomBaseline(Base):
    __tablename__ = "bom_baselines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    revision_id: Mapped[str] = mapped_column(ForeignKey("part_revisions.id"), index=True)
    eco_id: Mapped[str] = mapped_column(ForeignKey("engineering_changes.id"), index=True)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    lines: Mapped[list[BomBaselineLine]] = relationship(
        back_populates="baseline", cascade="all, delete-orphan"
    )

    @staticmethod
    def calculate_checksum(lines: list[dict]) -> str:
        encoded = json.dumps(lines, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()


class BomBaselineLine(Base):
    __tablename__ = "bom_baseline_lines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("bom_baselines.id"), index=True)
    child_revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    find_number: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    alternate_group: Mapped[str | None] = mapped_column(String(100), nullable=True)
    alternate_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    baseline: Mapped[BomBaseline] = relationship(back_populates="lines")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor: Mapped[str] = mapped_column(String(200), index=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    entity_type: Mapped[str] = mapped_column(String(100), index=True)
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    event_type: Mapped[str] = mapped_column(String(200), index=True)
    aggregate_type: Mapped[str] = mapped_column(String(100))
    aggregate_id: Mapped[str] = mapped_column(String(36), index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    dead_lettered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("actor", "route", "key", name="uq_idempotency"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor: Mapped[str] = mapped_column(String(200), nullable=False)
    route: Mapped[str] = mapped_column(String(300), nullable=False)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
````

### `apps/api\src\axplm\outbox.py`

````py
from __future__ import annotations

import asyncio
import json
import logging
from datetime import timedelta
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings
from .database import SessionLocal
from .models import OutboxEvent, utc_now

logger = logging.getLogger(__name__)


class EventPublisher(Protocol):
    async def publish(self, subject: str, payload: dict, message_id: str) -> None: ...


class NatsJetStreamPublisher:
    def __init__(self, url: str) -> None:
        self.url = url
        self._client = None
        self._jetstream = None

    async def connect(self) -> None:
        import nats
        from nats.js.errors import NotFoundError

        self._client = await nats.connect(self.url, name="axplm-outbox")
        self._jetstream = self._client.jetstream()
        try:
            await self._jetstream.stream_info("AXPLM_EVENTS")
        except NotFoundError:
            await self._jetstream.add_stream(
                name="AXPLM_EVENTS",
                subjects=["com.axplm.>"],
                storage="file",
            )

    async def publish(self, subject: str, payload: dict, message_id: str) -> None:
        if self._jetstream is None:
            await self.connect()
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        await self._jetstream.publish(
            subject,
            encoded,
            headers={"Nats-Msg-Id": message_id, "Content-Type": "application/cloudevents+json"},
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.drain()


def _eligible_events(db: Session, limit: int) -> list[OutboxEvent]:
    now = utc_now()
    statement = (
        select(OutboxEvent)
        .where(
            OutboxEvent.published_at.is_(None),
            OutboxEvent.dead_lettered_at.is_(None),
            or_(OutboxEvent.next_attempt_at.is_(None), OutboxEvent.next_attempt_at <= now),
        )
        .order_by(OutboxEvent.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return list(db.scalars(statement).all())


async def dispatch_once(
    publisher: EventPublisher,
    *,
    session_factory: sessionmaker = SessionLocal,
    batch_size: int = 100,
    max_attempts: int = 8,
) -> tuple[int, int]:
    published = 0
    failed = 0
    with session_factory() as db:
        events = _eligible_events(db, batch_size)
        for event in events:
            try:
                await publisher.publish(event.event_type, event.payload, event.id)
                event.published_at = utc_now()
                event.last_error = None
                event.next_attempt_at = None
                published += 1
            except Exception as exc:  # worker boundary: record and continue
                failed += 1
                event.attempt_count += 1
                event.last_error = f"{type(exc).__name__}: {exc}"[:2000]
                if event.attempt_count >= max_attempts:
                    event.dead_lettered_at = utc_now()
                    event.next_attempt_at = None
                else:
                    delay_seconds = min(300, 2**event.attempt_count)
                    event.next_attempt_at = utc_now() + timedelta(seconds=delay_seconds)
            db.commit()
    return published, failed


async def run_forever(poll_interval_seconds: float = 1.0) -> None:
    settings = get_settings()
    publisher = NatsJetStreamPublisher(settings.nats_url)
    try:
        while True:
            published, failed = await dispatch_once(publisher)
            if published or failed:
                logger.info(
                    "outbox batch complete", extra={"published": published, "failed": failed}
                )
            await asyncio.sleep(poll_interval_seconds)
    finally:
        await publisher.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_forever())
````

### `apps/api\src\axplm\schemas.py`

````py
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PartClassification(StrEnum):
    MECHANICAL = "MECHANICAL"
    ELECTRONIC = "ELECTRONIC"
    PCB = "PCB"
    PACKAGING = "PACKAGING"
    ASSEMBLY = "ASSEMBLY"
    OTHER = "OTHER"


class PartState(StrEnum):
    IN_WORK = "InWork"
    REVIEW = "Review"
    RELEASED = "Released"
    SUPERSEDED = "Superseded"
    OBSOLETE = "Obsolete"


class ChangeType(StrEnum):
    ECR = "ECR"
    ECO = "ECO"
    ECN = "ECN"


class ApprovalDecision(StrEnum):
    APPROVE = "Approve"
    REJECT = "Reject"


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SiteCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=200)


class SiteRead(OrmModel):
    id: str
    code: str
    name: str
    created_at: datetime


class PartCreate(BaseModel):
    part_number: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=300)
    classification: PartClassification
    site_id: str | None = None
    project_id: str | None = Field(default=None, max_length=100)


class PartRead(OrmModel):
    id: str
    part_number: str
    name: str
    classification: str
    site_id: str | None
    project_id: str | None
    version: int
    created_at: datetime
    created_by: str


class RevisionCreate(BaseModel):
    revision: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9._-]+$")
    description: str | None = None
    attributes: dict = Field(default_factory=dict)


class RevisionRead(OrmModel):
    id: str
    part_master_id: str
    revision: str
    state: str
    description: str | None
    attributes: dict
    version: int
    created_at: datetime
    created_by: str
    updated_at: datetime
    updated_by: str


class TransitionRequest(BaseModel):
    target_state: str = Field(min_length=1, max_length=32)
    reason: str = Field(min_length=3, max_length=2000)


class BomLineCreate(BaseModel):
    child_revision_id: str
    find_number: str = Field(min_length=1, max_length=32)
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    unit: str = Field(default="EA", min_length=1, max_length=16)
    reference_designators: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    alternate_group: str | None = Field(default=None, min_length=1, max_length=100)
    alternate_priority: int = Field(default=0, ge=0, le=1000)

    @model_validator(mode="after")
    def validate_effectivity(self):
        if self.effective_from and self.effective_to and self.effective_from >= self.effective_to:
            raise ValueError("effective_from must be earlier than effective_to")
        return self


class BomLineRead(OrmModel):
    id: str
    parent_revision_id: str
    child_revision_id: str
    find_number: str
    quantity: Decimal
    unit: str
    reference_designators: str | None
    effective_from: datetime | None
    effective_to: datetime | None
    alternate_group: str | None
    alternate_priority: int


class BomNode(BaseModel):
    line_id: str
    parent_revision_id: str
    child_revision_id: str
    find_number: str
    depth: int
    path: list[str]
    quantity: Decimal
    cumulative_quantity: Decimal
    unit: str
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    alternate_group: str | None = None
    alternate_priority: int = 0
    display_revision_id: str | None = None
    part_number: str | None = None
    revision: str | None = None
    part_name: str | None = None
    state: str | None = None


class BomRedlineItem(BaseModel):
    find_number: str
    change: str
    changed_fields: list[str] = Field(default_factory=list)
    before: dict | None = None
    after: dict | None = None


class BomRedlineRead(BaseModel):
    baseline_id: str
    comparison_baseline_id: str
    items: list[BomRedlineItem]
    counts: dict[str, int]


class BomBaselineRead(BaseModel):
    id: str
    revision_id: str
    eco_id: str
    checksum: str
    created_at: datetime


class DocumentCreate(BaseModel):
    document_number: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    title: str = Field(min_length=1, max_length=300)
    classification: str = Field(min_length=1, max_length=50)
    site_id: str | None = None
    project_id: str | None = Field(default=None, max_length=100)


class DocumentRead(OrmModel):
    id: str
    document_number: str
    title: str
    classification: str
    site_id: str | None
    project_id: str | None
    version: int
    created_at: datetime
    created_by: str


class DocumentRevisionCreate(BaseModel):
    revision: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9._-]+$")
    description: str | None = None


class DocumentRevisionRead(OrmModel):
    id: str
    document_id: str
    revision: str
    state: str
    description: str | None
    version: int
    created_at: datetime
    created_by: str
    updated_at: datetime
    updated_by: str


class FileUploadCreate(BaseModel):
    file_name: str = Field(min_length=1, max_length=300)
    expected_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    expected_size_bytes: int = Field(gt=0)
    content_type: str = Field(min_length=1, max_length=200)


class FileUploadRead(OrmModel):
    id: str
    document_revision_id: str
    file_name: str
    object_key: str
    expected_sha256: str
    expected_size_bytes: int
    content_type: str
    status: str
    error: str | None
    expires_at: datetime
    created_at: datetime
    created_by: str
    completed_at: datetime | None
    upload_url: str | None = None


class FileScanResult(BaseModel):
    status: str = Field(pattern=r"^(CLEAN|INFECTED|ERROR)$")
    observed_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    observed_size_bytes: int = Field(gt=0)
    error: str | None = Field(default=None, max_length=2000)
    promoted_object_key: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_promotion(self):
        if self.status == "CLEAN" and not self.promoted_object_key:
            raise ValueError("promoted_object_key is required for CLEAN scan results")
        if self.status != "CLEAN" and self.promoted_object_key:
            raise ValueError("promoted_object_key is only allowed for CLEAN scan results")
        return self


class FileVersionRegister(BaseModel):
    file_name: str = Field(min_length=1, max_length=300)
    object_key: str = Field(min_length=1, max_length=500)
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    size_bytes: int = Field(gt=0)
    content_type: str = Field(min_length=1, max_length=200)
    scan_status: str = Field(pattern=r"^(CLEAN|INFECTED|ERROR)$")


class FileVersionRead(OrmModel):
    id: str
    document_revision_id: str
    upload_session_id: str | None
    version: int
    file_name: str
    object_key: str
    sha256: str
    size_bytes: int
    content_type: str
    scan_status: str
    created_at: datetime
    created_by: str


class FileScanResultRead(BaseModel):
    upload_session: FileUploadRead
    file_version: FileVersionRead | None = None


class ChangeCreate(BaseModel):
    change_number: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    change_type: ChangeType
    title: str = Field(min_length=1, max_length=300)
    reason: str = Field(min_length=3, max_length=5000)
    affected_revision_ids: list[str] = Field(min_length=1)


class ChangeRead(OrmModel):
    id: str
    change_number: str
    change_type: str
    title: str
    reason: str
    state: str
    affected_revision_ids: list[str]
    version: int
    created_at: datetime
    created_by: str
    updated_at: datetime
    updated_by: str


class ApprovalRead(OrmModel):
    id: str
    change_id: str
    stage: str
    status: str
    assignee_role: str
    assignee_id: str | None
    version: int
    decision_reason: str | None
    created_at: datetime
    decided_at: datetime | None
    decided_by: str | None


class ApprovalInboxItem(ApprovalRead):
    change_number: str
    change_type: str
    change_title: str
    change_state: str


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecision
    reason: str = Field(min_length=3, max_length=2000)


class ObjectRelationCreate(BaseModel):
    source_type: str = Field(pattern=r"^(PartRevision|DocumentRevision)$")
    source_id: str
    target_type: str = Field(pattern=r"^(PartRevision|DocumentRevision)$")
    target_id: str
    relation_type: str = Field(pattern=r"^(Specification|Drawing|Reference)$")


class ObjectRelationRead(OrmModel):
    id: str
    source_type: str
    source_id: str
    target_type: str
    target_id: str
    relation_type: str
    created_at: datetime
    created_by: str


class ChangeImpactItem(BaseModel):
    revision_id: str
    part_id: str
    part_number: str
    revision: str
    relation: str
    depth: int
    source_revision_id: str


class ChangeImpactRead(BaseModel):
    change_id: str
    change_number: str
    items: list[ChangeImpactItem]
    counts: dict[str, int]
    warnings: list[str]


class AuditRead(OrmModel):
    id: str
    actor: str
    action: str
    entity_type: str
    entity_id: str
    before: dict | None
    after: dict | None
    reason: str | None
    correlation_id: str
    created_at: datetime


class RelatedDocument(BaseModel):
    relation_id: str
    relation_type: str
    document_id: str
    document_number: str
    title: str
    document_revision_id: str
    revision: str
    state: str


class DigitalThreadRead(BaseModel):
    revision_id: str
    documents: list[RelatedDocument]
    changes: list[ChangeRead]
    audit_events: list[AuditRead]


class SearchItem(BaseModel):
    object_type: str
    id: str
    number: str
    title: str
    classification: str
    site_id: str | None
    project_id: str | None


class SearchRead(BaseModel):
    items: list[SearchItem]
    mode: str


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    query: str = Field(min_length=2, max_length=200)

    @model_validator(mode="after")
    def nonblank_values(self):
        if not self.name.strip() or len(self.query.strip()) < 2:
            raise ValueError("name and query must contain nonblank text")
        return self


class SavedSearchRead(OrmModel):
    id: str
    owner_id: str
    name: str
    query: str
    created_at: datetime


class Citation(BaseModel):
    entity_type: str
    entity_id: str
    revision: str | None = None
    location: str


class AiQuery(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    site_ids: list[str] = Field(default_factory=list)
    project_ids: list[str] = Field(default_factory=list)


class AiAnswer(BaseModel):
    answer: str
    status: str
    confidence: float = Field(ge=0, le=1)
    model_version: str
    citations: list[Citation]
    correlation_id: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict = Field(default_factory=dict)
    correlation_id: str
````

### `apps/api\src\axplm\search.py`

````py
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import Settings, get_settings


class SearchUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class SearchHit:
    object_type: str
    object_id: str


INDEX_MAPPING = {
    "settings": {
        "analysis": {
            "tokenizer": {"axplm_nori": {"type": "nori_tokenizer", "decompound_mode": "mixed"}},
            "analyzer": {
                "axplm_korean": {
                    "type": "custom",
                    "tokenizer": "axplm_nori",
                    "filter": ["lowercase", "nori_readingform"],
                }
            },
        }
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "object_type": {"type": "keyword"},
            "object_id": {"type": "keyword"},
            "number": {
                "type": "text",
                "analyzer": "axplm_korean",
                "fields": {"keyword": {"type": "keyword"}},
            },
            "title": {"type": "text", "analyzer": "axplm_korean"},
            "classification": {"type": "keyword"},
            "site_id": {"type": "keyword"},
            "project_id": {"type": "keyword"},
            "content": {"type": "text", "analyzer": "axplm_korean"},
            "updated_at": {"type": "date"},
        },
    },
}


class OpenSearchBackend:
    def __init__(self, settings: Settings | None = None) -> None:
        configured = settings or get_settings()
        self.base_url = configured.opensearch_url.rstrip("/")
        self.index_name = configured.opensearch_index
        self.timeout = configured.opensearch_timeout_seconds
        self.username = configured.opensearch_username
        self.password = configured.opensearch_password

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        if self.username:
            token = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        request = Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise SearchUnavailable(f"OpenSearch HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, URLError, OSError) as exc:
            raise SearchUnavailable(f"OpenSearch unavailable: {exc}") from exc

    def ensure_index(self) -> None:
        try:
            self._request("HEAD", f"/{self.index_name}")
        except SearchUnavailable as exc:
            if "HTTP 404" not in str(exc):
                raise
            self._request("PUT", f"/{self.index_name}", INDEX_MAPPING)

    def index_record(self, record: dict) -> None:
        self._request("PUT", f"/{self.index_name}/_doc/{record['object_id']}", record)

    def search(
        self,
        query: str,
        *,
        site_ids: set[str] | None,
        project_ids: set[str] | None,
        limit: int,
    ) -> list[SearchHit]:
        filters: list[dict] = []
        if site_ids is not None:
            if not site_ids:
                return []
            filters.append({"terms": {"site_id": sorted(site_ids)}})
        if project_ids is not None:
            filters.append(
                {
                    "bool": {
                        "should": [
                            {"bool": {"must_not": {"exists": {"field": "project_id"}}}},
                            {"terms": {"project_id": sorted(project_ids)}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            )
        payload = {
            "size": limit,
            "_source": ["object_type", "object_id"],
            "query": {
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["number^4", "title^2", "content"],
                                "type": "best_fields",
                            }
                        }
                    ],
                    "filter": filters,
                }
            },
        }
        result = self._request("POST", f"/{self.index_name}/_search", payload)
        return [
            SearchHit(hit["_source"]["object_type"], hit["_source"]["object_id"])
            for hit in result.get("hits", {}).get("hits", [])
        ]


def get_search_backend() -> OpenSearchBackend | None:
    settings = get_settings()
    return OpenSearchBackend(settings) if settings.search_enabled else None
````

### `apps/api\src\axplm\search_indexer.py`

````py
from __future__ import annotations

import argparse
import asyncio
import json
import logging

from sqlalchemy import select

from .config import get_settings
from .database import SessionLocal
from .models import Document, PartMaster
from .search import OpenSearchBackend

logger = logging.getLogger(__name__)


def part_record(part: PartMaster) -> dict:
    return {
        "object_type": "PartMaster",
        "object_id": part.id,
        "number": part.part_number,
        "title": part.name,
        "classification": part.classification,
        "site_id": part.site_id,
        "project_id": part.project_id,
        "content": "",
        "updated_at": part.created_at.isoformat(),
    }


def document_record(document: Document) -> dict:
    return {
        "object_type": "Document",
        "object_id": document.id,
        "number": document.document_number,
        "title": document.title,
        "classification": document.classification,
        "site_id": document.site_id,
        "project_id": document.project_id,
        "content": "",
        "updated_at": document.created_at.isoformat(),
    }


def reindex_all(backend: OpenSearchBackend) -> int:
    backend.ensure_index()
    indexed = 0
    with SessionLocal() as db:
        for part in db.scalars(select(PartMaster).order_by(PartMaster.id)):
            backend.index_record(part_record(part))
            indexed += 1
        for document in db.scalars(select(Document).order_by(Document.id)):
            backend.index_record(document_record(document))
            indexed += 1
    return indexed


async def consume_forever(backend: OpenSearchBackend) -> None:
    import nats
    from nats.errors import TimeoutError as NatsTimeoutError
    from nats.js.errors import NotFoundError

    settings = get_settings()
    await asyncio.to_thread(backend.ensure_index)
    client = await nats.connect(settings.nats_url, name="axplm-search-indexer")
    jetstream = client.jetstream()
    try:
        await jetstream.stream_info("AXPLM_EVENTS")
    except NotFoundError:
        await jetstream.add_stream(name="AXPLM_EVENTS", subjects=["com.axplm.>"], storage="file")
    subscription = await jetstream.pull_subscribe(
        "com.axplm.search.record.upsert.v1",
        durable="axplm-search-indexer-v1",
        stream="AXPLM_EVENTS",
    )
    try:
        while True:
            try:
                messages = await subscription.fetch(batch=50, timeout=2)
            except NatsTimeoutError:
                continue
            for message in messages:
                try:
                    event = json.loads(message.data)
                    await asyncio.to_thread(backend.index_record, event["data"])
                    await message.ack()
                except Exception:
                    logger.exception("search indexing failed")
                    await message.nak()
    finally:
        await client.drain()


def main() -> int:
    parser = argparse.ArgumentParser(description="AX-PLM OpenSearch projection worker")
    parser.add_argument("--reindex", action="store_true", help="rebuild all current records")
    args = parser.parse_args()
    backend = OpenSearchBackend()
    if args.reindex:
        print(f"indexed records: {reindex_all(backend)}")
        return 0
    asyncio.run(consume_forever(backend))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
````

### `apps/api\src\axplm\services.py`

````py
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .errors import DomainError
from .models import (
    Approval,
    AuditEvent,
    BomBaseline,
    BomBaselineLine,
    BomLine,
    Document,
    DocumentRevision,
    EngineeringChange,
    FileUploadSession,
    FileVersion,
    IdempotencyRecord,
    ObjectRelation,
    OutboxEvent,
    PartMaster,
    PartRevision,
    Site,
    new_id,
    utc_now,
)
from .schemas import (
    ApprovalDecisionRequest,
    BomLineCreate,
    ChangeCreate,
    DocumentCreate,
    DocumentRevisionCreate,
    FileScanResult,
    FileUploadCreate,
    FileVersionRegister,
    ObjectRelationCreate,
    PartCreate,
    RevisionCreate,
    SiteCreate,
)

PART_TRANSITIONS = {
    "InWork": {"Review"},
    "Review": {"InWork", "Released"},
    "Released": {"Superseded", "Obsolete"},
    "Superseded": {"Obsolete"},
    "Obsolete": set(),
}

CHANGE_TRANSITIONS = {
    "ECR": {
        "Draft": {"Submitted", "Rejected"},
        "Submitted": {"Review", "Rejected"},
        "Review": {"Approved", "Rejected"},
        "Approved": set(),
        "Rejected": set(),
    },
    "ECO": {
        "Draft": {"ImpactAnalysis", "Cancelled"},
        "ImpactAnalysis": {"Approval", "Cancelled"},
        "Approval": {"Scheduled", "Cancelled"},
        "Scheduled": {"Implemented", "Cancelled"},
        "Implemented": {"Released", "Cancelled"},
        "Released": set(),
        "Cancelled": set(),
    },
    "ECN": {"Draft": {"Published"}, "Published": {"Archived"}, "Archived": set()},
}


def queue_search_record(
    db: Session,
    *,
    object_type: str,
    object_id: str,
    number: str,
    title: str,
    classification: str,
    site_id: str | None,
    project_id: str | None,
    content: str = "",
) -> None:
    if not get_settings().search_enabled:
        return
    event_id = new_id()
    db.add(
        OutboxEvent(
            id=event_id,
            event_type="com.axplm.search.record.upsert.v1",
            aggregate_type=object_type,
            aggregate_id=object_id,
            payload={
                "specversion": "1.0",
                "type": "com.axplm.search.record.upsert.v1",
                "source": "/axplm/search-index",
                "id": event_id,
                "time": utc_now().isoformat(),
                "subject": object_id,
                "data": {
                    "object_type": object_type,
                    "object_id": object_id,
                    "number": number,
                    "title": title,
                    "classification": classification,
                    "site_id": site_id,
                    "project_id": project_id,
                    "content": content,
                    "updated_at": utc_now().isoformat(),
                },
            },
        )
    )


def as_etag(version: int) -> str:
    return f'"{version}"'


def require_version(if_match: str | None, current_version: int) -> None:
    if if_match is None:
        raise DomainError("PRECONDITION_REQUIRED", "If-Match header is required", status_code=428)
    if if_match.strip() not in {str(current_version), as_etag(current_version)}:
        raise DomainError(
            "VERSION_MISMATCH",
            "The resource changed after it was read",
            status_code=412,
            details={"current_etag": as_etag(current_version)},
        )


def add_audit(
    db: Session,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    correlation_id: str,
    before: dict | None = None,
    after: dict | None = None,
    reason: str | None = None,
) -> None:
    db.add(
        AuditEvent(
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before=before,
            after=after,
            reason=reason,
            correlation_id=correlation_id,
        )
    )


def create_site(db: Session, payload: SiteCreate, *, actor: str, correlation_id: str) -> Site:
    site = Site(code=payload.code.upper(), name=payload.name.strip())
    db.add(site)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("SITE_CODE_EXISTS", "Site code already exists", status_code=409) from exc
    add_audit(
        db,
        actor=actor,
        action="site.created",
        entity_type="Site",
        entity_id=site.id,
        after={"code": site.code, "name": site.name},
        correlation_id=correlation_id,
    )
    db.commit()
    return site


def create_part(db: Session, payload: PartCreate, *, actor: str, correlation_id: str) -> PartMaster:
    part = PartMaster(
        part_number=payload.part_number.upper(),
        name=payload.name.strip(),
        classification=payload.classification.value,
        site_id=payload.site_id,
        project_id=payload.project_id,
        created_by=actor,
    )
    db.add(part)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "PART_NUMBER_EXISTS", "Part number already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="part.created",
        entity_type="PartMaster",
        entity_id=part.id,
        after={"part_number": part.part_number, "name": part.name},
        correlation_id=correlation_id,
    )
    queue_search_record(
        db,
        object_type="PartMaster",
        object_id=part.id,
        number=part.part_number,
        title=part.name,
        classification=part.classification,
        site_id=part.site_id,
        project_id=part.project_id,
    )
    db.commit()
    return part


def create_revision(
    db: Session,
    part: PartMaster,
    payload: RevisionCreate,
    *,
    actor: str,
    correlation_id: str,
) -> PartRevision:
    revision = PartRevision(
        part_master_id=part.id,
        revision=payload.revision.upper(),
        description=payload.description,
        attributes=payload.attributes,
        created_by=actor,
        updated_by=actor,
    )
    db.add(revision)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("REVISION_EXISTS", "Revision already exists", status_code=409) from exc
    add_audit(
        db,
        actor=actor,
        action="revision.created",
        entity_type="PartRevision",
        entity_id=revision.id,
        after={"revision": revision.revision, "state": revision.state},
        correlation_id=correlation_id,
    )
    db.commit()
    return revision


def transition_revision(
    db: Session,
    revision: PartRevision,
    target: str,
    reason: str,
    *,
    actor: str,
    correlation_id: str,
    if_match: str | None,
) -> PartRevision:
    require_version(if_match, revision.version)
    if target not in PART_TRANSITIONS.get(revision.state, set()):
        raise DomainError(
            "INVALID_STATE_TRANSITION",
            f"Cannot transition PartRevision from {revision.state} to {target}",
            status_code=409,
        )
    before = {"state": revision.state, "version": revision.version}
    revision.state = target
    revision.version += 1
    revision.updated_at = utc_now()
    revision.updated_by = actor
    add_audit(
        db,
        actor=actor,
        action="revision.transitioned",
        entity_type="PartRevision",
        entity_id=revision.id,
        before=before,
        after={"state": revision.state, "version": revision.version},
        reason=reason,
        correlation_id=correlation_id,
    )
    db.commit()
    return revision


def _reachable(db: Session, start_revision_id: str, target_revision_id: str) -> list[str] | None:
    stack: list[tuple[str, list[str]]] = [(start_revision_id, [start_revision_id])]
    visited: set[str] = set()
    while stack:
        current, path = stack.pop()
        if current == target_revision_id:
            return path
        if current in visited:
            continue
        visited.add(current)
        child_ids = db.scalars(
            select(BomLine.child_revision_id).where(BomLine.parent_revision_id == current)
        ).all()
        stack.extend((child_id, [*path, child_id]) for child_id in child_ids)
    return None


def add_bom_line(
    db: Session,
    parent: PartRevision,
    payload: BomLineCreate,
    *,
    actor: str,
    correlation_id: str,
) -> BomLine:
    if parent.state == "Released":
        raise DomainError(
            "RELEASED_REVISION_IMMUTABLE",
            "Released revision BOM cannot be modified",
            status_code=409,
        )
    child = db.get(PartRevision, payload.child_revision_id)
    if child is None:
        raise DomainError(
            "CHILD_REVISION_NOT_FOUND", "Child revision was not found", status_code=404
        )
    cycle_path = _reachable(db, child.id, parent.id)
    if cycle_path is not None:
        raise DomainError(
            "BOM_CYCLE",
            "BOM line would create a cycle",
            status_code=409,
            details={"path": [parent.id, *cycle_path]},
        )
    line = BomLine(
        parent_revision_id=parent.id,
        child_revision_id=child.id,
        find_number=payload.find_number,
        quantity=payload.quantity,
        unit=payload.unit.upper(),
        reference_designators=payload.reference_designators,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        alternate_group=payload.alternate_group.strip() if payload.alternate_group else None,
        alternate_priority=payload.alternate_priority,
        created_by=actor,
    )
    db.add(line)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "BOM_FIND_NUMBER_EXISTS",
            "Find number already exists for this revision",
            status_code=409,
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="bom_line.created",
        entity_type="BomLine",
        entity_id=line.id,
        after={
            "parent_revision_id": parent.id,
            "child_revision_id": child.id,
            "find_number": line.find_number,
            "quantity": str(line.quantity),
            "alternate_group": line.alternate_group,
            "alternate_priority": line.alternate_priority,
        },
        correlation_id=correlation_id,
    )
    db.commit()
    return line


def explode_bom(
    db: Session, revision_id: str, *, as_of: datetime | None = None
) -> list[dict]:
    result: list[dict] = []
    stack: list[tuple[str, int, list[str], Decimal]] = [(revision_id, 1, [revision_id], Decimal(1))]
    while stack:
        parent_id, depth, path, cumulative = stack.pop()
        statement = select(BomLine).where(BomLine.parent_revision_id == parent_id)
        if as_of is not None:
            statement = statement.where(
                or_(BomLine.effective_from.is_(None), BomLine.effective_from <= as_of),
                or_(BomLine.effective_to.is_(None), BomLine.effective_to > as_of),
            )
        lines = db.scalars(statement.order_by(BomLine.find_number)).all()
        for line in reversed(lines):
            line_quantity = Decimal(line.quantity)
            total = cumulative * line_quantity
            child_path = [*path, line.child_revision_id]
            result.append(
                {
                    "line_id": line.id,
                    "parent_revision_id": line.parent_revision_id,
                    "child_revision_id": line.child_revision_id,
                    "find_number": line.find_number,
                    "depth": depth,
                    "path": child_path,
                    "quantity": line_quantity,
                    "cumulative_quantity": total,
                    "unit": line.unit,
                    "effective_from": line.effective_from,
                    "effective_to": line.effective_to,
                    "alternate_group": line.alternate_group,
                    "alternate_priority": line.alternate_priority,
                }
            )
            stack.append((line.child_revision_id, depth + 1, child_path, total))
    return result


def where_used(db: Session, revision_id: str) -> list[dict]:
    result: list[dict] = []
    stack: list[tuple[str, int, list[str]]] = [(revision_id, 1, [revision_id])]
    visited_edges: set[str] = set()
    while stack:
        child_id, depth, path = stack.pop()
        lines = db.scalars(select(BomLine).where(BomLine.child_revision_id == child_id)).all()
        for line in lines:
            if line.id in visited_edges:
                continue
            visited_edges.add(line.id)
            parent_path = [*path, line.parent_revision_id]
            result.append(
                {
                    "line_id": line.id,
                    "parent_revision_id": line.parent_revision_id,
                    "child_revision_id": line.child_revision_id,
                    "find_number": line.find_number,
                    "depth": depth,
                    "path": parent_path,
                    "quantity": Decimal(line.quantity),
                    "cumulative_quantity": Decimal(line.quantity),
                    "unit": line.unit,
                }
            )
            stack.append((line.parent_revision_id, depth + 1, parent_path))
    return result


def analyze_change_impact(db: Session, change: EngineeringChange) -> list[dict]:
    """Return deterministic direct, upstream, and downstream revision impacts."""
    impacts: dict[tuple[str, str, str], dict] = {}
    for source_revision_id in sorted(set(change.affected_revision_ids)):
        direct_key = (source_revision_id, "affected", source_revision_id)
        impacts[direct_key] = {
            "revision_id": source_revision_id,
            "relation": "affected",
            "depth": 0,
            "source_revision_id": source_revision_id,
        }
        for relation, rows, revision_field in (
            ("downstream", explode_bom(db, source_revision_id), "child_revision_id"),
            ("upstream", where_used(db, source_revision_id), "parent_revision_id"),
        ):
            for row in rows:
                impacted_revision_id = row[revision_field]
                key = (impacted_revision_id, relation, source_revision_id)
                current = impacts.get(key)
                if current is None or row["depth"] < current["depth"]:
                    impacts[key] = {
                        "revision_id": impacted_revision_id,
                        "relation": relation,
                        "depth": row["depth"],
                        "source_revision_id": source_revision_id,
                    }
    return sorted(
        impacts.values(),
        key=lambda item: (
            item["source_revision_id"],
            item["relation"],
            item["depth"],
            item["revision_id"],
        ),
    )


def create_document(
    db: Session, payload: DocumentCreate, *, actor: str, correlation_id: str
) -> Document:
    document = Document(
        document_number=payload.document_number.upper(),
        title=payload.title.strip(),
        classification=payload.classification.upper(),
        site_id=payload.site_id,
        project_id=payload.project_id,
        created_by=actor,
    )
    db.add(document)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "DOCUMENT_NUMBER_EXISTS", "Document number already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="document.created",
        entity_type="Document",
        entity_id=document.id,
        after={"document_number": document.document_number, "title": document.title},
        correlation_id=correlation_id,
    )
    queue_search_record(
        db,
        object_type="Document",
        object_id=document.id,
        number=document.document_number,
        title=document.title,
        classification=document.classification,
        site_id=document.site_id,
        project_id=document.project_id,
    )
    db.commit()
    return document


def create_document_revision(
    db: Session,
    document: Document,
    payload: DocumentRevisionCreate,
    *,
    actor: str,
    correlation_id: str,
) -> DocumentRevision:
    revision = DocumentRevision(
        document_id=document.id,
        revision=payload.revision.upper(),
        description=payload.description,
        created_by=actor,
        updated_by=actor,
    )
    db.add(revision)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "DOCUMENT_REVISION_EXISTS", "Document revision already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="document_revision.created",
        entity_type="DocumentRevision",
        entity_id=revision.id,
        after={"revision": revision.revision, "state": revision.state},
        correlation_id=correlation_id,
    )
    db.commit()
    return revision


def register_file_version(
    db: Session,
    revision: DocumentRevision,
    payload: FileVersionRegister,
    *,
    actor: str,
    correlation_id: str,
) -> FileVersion:
    if revision.state == "Released":
        raise DomainError(
            "RELEASED_DOCUMENT_IMMUTABLE",
            "Released document revision cannot accept new files",
            status_code=409,
        )
    if payload.scan_status != "CLEAN":
        raise DomainError(
            "FILE_NOT_CLEAN",
            "Only files with a CLEAN malware scan result can be registered",
            status_code=422,
        )
    current_version = db.scalar(
        select(func.max(FileVersion.version)).where(FileVersion.document_revision_id == revision.id)
    )
    file_version = FileVersion(
        document_revision_id=revision.id,
        version=(current_version or 0) + 1,
        file_name=payload.file_name,
        object_key=payload.object_key,
        sha256=payload.sha256.lower(),
        size_bytes=payload.size_bytes,
        content_type=payload.content_type,
        scan_status=payload.scan_status,
        created_by=actor,
    )
    db.add(file_version)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "FILE_VERSION_CONFLICT", "File object key or version already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="file_version.registered",
        entity_type="FileVersion",
        entity_id=file_version.id,
        after={
            "document_revision_id": revision.id,
            "version": file_version.version,
            "sha256": file_version.sha256,
            "scan_status": file_version.scan_status,
        },
        correlation_id=correlation_id,
    )
    db.commit()
    return file_version


def create_file_upload_session(
    db: Session,
    revision: DocumentRevision,
    payload: FileUploadCreate,
    *,
    session_id: str,
    object_key: str,
    expires_at: datetime,
    actor: str,
    correlation_id: str,
) -> FileUploadSession:
    if revision.state == "Released":
        raise DomainError(
            "RELEASED_DOCUMENT_IMMUTABLE",
            "Released document revision cannot accept new files",
            status_code=409,
        )
    if payload.file_name != payload.file_name.strip() or any(
        marker in payload.file_name for marker in ("/", "\\", "\x00")
    ):
        raise DomainError("INVALID_FILE_NAME", "File name must not contain a path", status_code=422)
    upload_session = FileUploadSession(
        id=session_id,
        document_revision_id=revision.id,
        file_name=payload.file_name,
        object_key=object_key,
        expected_sha256=payload.expected_sha256.lower(),
        expected_size_bytes=payload.expected_size_bytes,
        content_type=payload.content_type,
        status="AWAITING_UPLOAD",
        expires_at=expires_at,
        created_by=actor,
    )
    db.add(upload_session)
    add_audit(
        db,
        actor=actor,
        action="file_upload_session.created",
        entity_type="FileUploadSession",
        entity_id=upload_session.id,
        after={
            "document_revision_id": revision.id,
            "object_key": object_key,
            "expected_sha256": upload_session.expected_sha256,
            "expected_size_bytes": upload_session.expected_size_bytes,
        },
        correlation_id=correlation_id,
    )
    db.commit()
    return upload_session


def finalize_file_upload_session(
    db: Session,
    upload_session_id: str,
    payload: FileScanResult,
    *,
    actor: str,
    correlation_id: str,
) -> tuple[FileUploadSession, FileVersion | None]:
    upload_session = db.scalar(
        select(FileUploadSession).where(FileUploadSession.id == upload_session_id).with_for_update()
    )
    if upload_session is None:
        raise DomainError(
            "UPLOAD_SESSION_NOT_FOUND", "Upload session was not found", status_code=404
        )
    if upload_session.status == "CLEAN":
        file_version = db.scalar(
            select(FileVersion).where(FileVersion.upload_session_id == upload_session.id)
        )
        return upload_session, file_version
    if upload_session.status != "AWAITING_UPLOAD":
        raise DomainError(
            "UPLOAD_SESSION_FINALIZED",
            "Upload session already has a terminal scan result",
            status_code=409,
        )
    expires_at = upload_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= utc_now():
        upload_session.status = "EXPIRED"
        upload_session.completed_at = utc_now()
        db.commit()
        raise DomainError("UPLOAD_SESSION_EXPIRED", "Upload session has expired", status_code=410)

    observed_sha256 = payload.observed_sha256.lower()
    if (
        observed_sha256 != upload_session.expected_sha256
        or payload.observed_size_bytes != upload_session.expected_size_bytes
    ):
        upload_session.status = "ERROR"
        upload_session.error = "Observed file size or SHA-256 differs from the upload declaration"
        upload_session.completed_at = utc_now()
        add_audit(
            db,
            actor=actor,
            action="file_upload_session.integrity_failed",
            entity_type="FileUploadSession",
            entity_id=upload_session.id,
            after={
                "observed_sha256": observed_sha256,
                "observed_size_bytes": payload.observed_size_bytes,
            },
            correlation_id=correlation_id,
        )
        db.commit()
        raise DomainError(
            "FILE_INTEGRITY_MISMATCH",
            "Uploaded file does not match its declared size and SHA-256",
            status_code=422,
        )

    upload_session.status = payload.status
    upload_session.error = payload.error
    upload_session.completed_at = utc_now()
    file_version = None
    if payload.status == "CLEAN":
        revision = upload_session.document_revision
        if revision.state == "Released":
            raise DomainError(
                "RELEASED_DOCUMENT_IMMUTABLE",
                "Released document revision cannot accept new files",
                status_code=409,
            )
        expected_promoted_key = (
            f"documents/{revision.document_id}/{revision.id}/"
            f"{upload_session.id}/{upload_session.file_name}"
        )
        if payload.promoted_object_key != expected_promoted_key:
            upload_session.status = "ERROR"
            upload_session.error = "Promoted object key is outside the controlled document prefix"
            db.commit()
            raise DomainError(
                "INVALID_PROMOTED_OBJECT_KEY",
                "Promoted object key is outside the controlled document prefix",
                status_code=422,
            )
        current_version = db.scalar(
            select(func.max(FileVersion.version)).where(
                FileVersion.document_revision_id == revision.id
            )
        )
        file_version = FileVersion(
            document_revision_id=revision.id,
            upload_session_id=upload_session.id,
            version=(current_version or 0) + 1,
            file_name=upload_session.file_name,
            object_key=payload.promoted_object_key,
            sha256=observed_sha256,
            size_bytes=payload.observed_size_bytes,
            content_type=upload_session.content_type,
            scan_status="CLEAN",
            created_by=actor,
        )
        db.add(file_version)
    add_audit(
        db,
        actor=actor,
        action=f"file_upload_session.{payload.status.lower()}",
        entity_type="FileUploadSession",
        entity_id=upload_session.id,
        after={
            "status": payload.status,
            "observed_sha256": observed_sha256,
            "observed_size_bytes": payload.observed_size_bytes,
        },
        reason=payload.error,
        correlation_id=correlation_id,
    )
    db.commit()
    return upload_session, file_version


def transition_document_revision(
    db: Session,
    revision: DocumentRevision,
    target: str,
    reason: str,
    *,
    actor: str,
    correlation_id: str,
    if_match: str | None,
) -> DocumentRevision:
    require_version(if_match, revision.version)
    if target not in PART_TRANSITIONS.get(revision.state, set()):
        raise DomainError(
            "INVALID_STATE_TRANSITION",
            f"Cannot transition DocumentRevision from {revision.state} to {target}",
            status_code=409,
        )
    if target in {"Review", "Released"}:
        clean_file_count = db.scalar(
            select(func.count(FileVersion.id)).where(
                FileVersion.document_revision_id == revision.id,
                FileVersion.scan_status == "CLEAN",
            )
        )
        if not clean_file_count:
            raise DomainError(
                "DOCUMENT_FILE_REQUIRED",
                "A clean file version is required before review or release",
                status_code=409,
            )
    if target == "Released":
        previous_releases = db.scalars(
            select(DocumentRevision).where(
                DocumentRevision.document_id == revision.document_id,
                DocumentRevision.state == "Released",
                DocumentRevision.id != revision.id,
            )
        ).all()
        for previous in previous_releases:
            previous.state = "Superseded"
            previous.version += 1
            previous.updated_at = utc_now()
            previous.updated_by = actor
    before = {"state": revision.state, "version": revision.version}
    revision.state = target
    revision.version += 1
    revision.updated_at = utc_now()
    revision.updated_by = actor
    add_audit(
        db,
        actor=actor,
        action="document_revision.transitioned",
        entity_type="DocumentRevision",
        entity_id=revision.id,
        before=before,
        after={"state": revision.state, "version": revision.version},
        reason=reason,
        correlation_id=correlation_id,
    )
    db.commit()
    return revision


def create_change(
    db: Session, payload: ChangeCreate, *, actor: str, correlation_id: str
) -> EngineeringChange:
    missing = [item for item in payload.affected_revision_ids if db.get(PartRevision, item) is None]
    if missing:
        raise DomainError(
            "AFFECTED_REVISION_NOT_FOUND",
            "One or more affected revisions do not exist",
            status_code=422,
            details={"revision_ids": missing},
        )
    change = EngineeringChange(
        change_number=payload.change_number.upper(),
        change_type=payload.change_type.value,
        title=payload.title,
        reason=payload.reason,
        affected_revision_ids=list(dict.fromkeys(payload.affected_revision_ids)),
        created_by=actor,
        updated_by=actor,
    )
    db.add(change)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "CHANGE_NUMBER_EXISTS", "Change number already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="change.created",
        entity_type=change.change_type,
        entity_id=change.id,
        after={"change_number": change.change_number, "state": change.state},
        correlation_id=correlation_id,
    )
    db.commit()
    return change


def transition_change(
    db: Session,
    change: EngineeringChange,
    target: str,
    reason: str,
    *,
    actor: str,
    correlation_id: str,
    if_match: str | None,
    commit: bool = True,
) -> EngineeringChange:
    require_version(if_match, change.version)
    allowed = CHANGE_TRANSITIONS.get(change.change_type, {}).get(change.state, set())
    if target not in allowed:
        raise DomainError(
            "INVALID_STATE_TRANSITION",
            f"Cannot transition {change.change_type} from {change.state} to {target}",
            status_code=409,
        )
    required_approval_stage = None
    if change.change_type == "ECR" and change.state == "Review" and target == "Approved":
        required_approval_stage = "Review"
    if change.change_type == "ECO" and change.state == "Approval" and target == "Scheduled":
        required_approval_stage = "Approval"
    if required_approval_stage:
        approval = db.scalar(
            select(Approval).where(
                Approval.change_id == change.id,
                Approval.stage == required_approval_stage,
            )
        )
        if approval is None or approval.status != "Approved":
            raise DomainError(
                "APPROVAL_REQUIRED",
                "An approved workflow task is required before this transition",
                status_code=409,
            )
    if change.change_type == "ECO" and target == "Released":
        _release_eco(db, change, actor=actor, correlation_id=correlation_id)

    before = {"state": change.state, "version": change.version}
    change.state = target
    change.version += 1
    change.updated_at = utc_now()
    change.updated_by = actor
    if target in {"Rejected", "Cancelled"}:
        pending_approvals = db.scalars(
            select(Approval).where(
                Approval.change_id == change.id,
                Approval.status == "Pending",
            )
        ).all()
        for pending in pending_approvals:
            pending.status = "Cancelled"
            pending.version += 1
            pending.decision_reason = reason
            pending.decided_at = utc_now()
            pending.decided_by = actor
    add_audit(
        db,
        actor=actor,
        action="change.transitioned",
        entity_type=change.change_type,
        entity_id=change.id,
        before=before,
        after={"state": change.state, "version": change.version},
        reason=reason,
        correlation_id=correlation_id,
    )
    approval_stage = None
    if change.change_type == "ECR" and target == "Review":
        approval_stage = "Review"
    if change.change_type == "ECO" and target == "Approval":
        approval_stage = "Approval"
    if approval_stage:
        existing_approval = db.scalar(
            select(Approval).where(
                Approval.change_id == change.id,
                Approval.stage == approval_stage,
            )
        )
        if existing_approval is None:
            db.add(
                Approval(
                    change_id=change.id,
                    stage=approval_stage,
                    assignee_role="approver",
                )
            )
    if commit:
        db.commit()
    else:
        db.flush()
    return change


def decide_approval(
    db: Session,
    approval: Approval,
    payload: ApprovalDecisionRequest,
    *,
    actor: str,
    correlation_id: str,
    if_match: str | None,
) -> Approval:
    require_version(if_match, approval.version)
    if approval.status != "Pending":
        raise DomainError(
            "APPROVAL_ALREADY_DECIDED", "Approval task already has a decision", status_code=409
        )
    before = {"status": approval.status, "version": approval.version}
    approval.status = "Approved" if payload.decision.value == "Approve" else "Rejected"
    approval.version += 1
    approval.decision_reason = payload.reason
    approval.decided_at = utc_now()
    approval.decided_by = actor
    add_audit(
        db,
        actor=actor,
        action="approval.decided",
        entity_type="Approval",
        entity_id=approval.id,
        before=before,
        after={"status": approval.status, "version": approval.version},
        reason=payload.reason,
        correlation_id=correlation_id,
    )
    db.commit()
    return approval


def create_object_relation(
    db: Session,
    payload: ObjectRelationCreate,
    *,
    actor: str,
    correlation_id: str,
) -> ObjectRelation:
    if payload.source_type == payload.target_type:
        raise DomainError(
            "RELATION_TYPE_INVALID",
            "Initial release supports PartRevision to DocumentRevision relations only",
            status_code=422,
        )
    relation_data = payload.model_dump()
    if payload.source_type == "DocumentRevision":
        relation_data = {
            **relation_data,
            "source_type": payload.target_type,
            "source_id": payload.target_id,
            "target_type": payload.source_type,
            "target_id": payload.source_id,
        }
    relation = ObjectRelation(**relation_data, created_by=actor)
    db.add(relation)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(
            "RELATION_EXISTS", "The same object relation already exists", status_code=409
        ) from exc
    add_audit(
        db,
        actor=actor,
        action="relation.created",
        entity_type="ObjectRelation",
        entity_id=relation.id,
        after=relation_data,
        correlation_id=correlation_id,
    )
    db.commit()
    return relation


def _release_eco(
    db: Session, change: EngineeringChange, *, actor: str, correlation_id: str
) -> None:
    revisions = [db.get(PartRevision, revision_id) for revision_id in change.affected_revision_ids]
    invalid = [
        revision.id for revision in revisions if revision is not None and revision.state != "Review"
    ]
    if any(revision is None for revision in revisions) or invalid:
        raise DomainError(
            "ECO_RELEASE_PRECONDITION_FAILED",
            "All affected revisions must exist and be in Review",
            status_code=409,
            details={"invalid_revision_ids": invalid},
        )

    baseline_ids: list[str] = []
    for revision in revisions:
        assert revision is not None
        current_released = db.scalars(
            select(PartRevision).where(
                PartRevision.part_master_id == revision.part_master_id,
                PartRevision.state == "Released",
                PartRevision.id != revision.id,
            )
        ).all()
        for previous in current_released:
            previous.state = "Superseded"
            previous.version += 1
            previous.updated_at = utc_now()
            previous.updated_by = actor

        lines = db.scalars(
            select(BomLine)
            .where(BomLine.parent_revision_id == revision.id)
            .order_by(BomLine.find_number)
        ).all()
        snapshot = [
            {
                "child_revision_id": line.child_revision_id,
                "find_number": line.find_number,
                "quantity": str(line.quantity),
                "unit": line.unit,
                "alternate_group": line.alternate_group,
                "alternate_priority": line.alternate_priority,
            }
            for line in lines
        ]
        baseline = BomBaseline(
            revision_id=revision.id,
            eco_id=change.id,
            checksum=BomBaseline.calculate_checksum(snapshot),
        )
        baseline.lines = [
            BomBaselineLine(
                child_revision_id=item["child_revision_id"],
                find_number=item["find_number"],
                quantity=Decimal(item["quantity"]),
                unit=item["unit"],
                alternate_group=item["alternate_group"],
                alternate_priority=item["alternate_priority"],
            )
            for item in snapshot
        ]
        db.add(baseline)
        db.flush()
        baseline_ids.append(baseline.id)
        revision.state = "Released"
        revision.version += 1
        revision.updated_at = utc_now()
        revision.updated_by = actor
        add_audit(
            db,
            actor=actor,
            action="revision.released",
            entity_type="PartRevision",
            entity_id=revision.id,
            after={"state": "Released", "baseline_id": baseline.id},
            reason=f"Released by {change.change_number}",
            correlation_id=correlation_id,
        )

    db.add(
        OutboxEvent(
            event_type="com.axplm.product.released.v1",
            aggregate_type="ECO",
            aggregate_id=change.id,
            payload={
                "specversion": "1.0",
                "type": "com.axplm.product.released.v1",
                "source": "/axplm/changes",
                "id": change.id,
                "time": utc_now().isoformat(),
                "subject": change.change_number,
                "data": {
                    "eco_id": change.id,
                    "eco_number": change.change_number,
                    "revision_ids": change.affected_revision_ids,
                    "baseline_ids": baseline_ids,
                },
            },
        )
    )


def request_hash(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def find_idempotent_response(
    db: Session, *, actor: str, route: str, key: str, payload: dict
) -> dict | None:
    record = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.actor == actor,
            IdempotencyRecord.route == route,
            IdempotencyRecord.key == key,
        )
    )
    if record is None:
        return None
    if record.request_hash != request_hash(payload):
        raise DomainError(
            "IDEMPOTENCY_KEY_REUSED",
            "Idempotency key was already used with a different request",
            status_code=409,
        )
    return record.response_body


def remember_idempotent_response(
    db: Session,
    *,
    actor: str,
    route: str,
    key: str,
    payload: dict,
    response: dict,
    status: int = 200,
) -> None:
    db.add(
        IdempotencyRecord(
            actor=actor,
            route=route,
            key=key,
            request_hash=request_hash(payload),
            response_status=status,
            response_body=response,
        )
    )
    db.commit()
````

### `apps/api\src\axplm\storage.py`

````py
from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
from functools import lru_cache
from typing import Protocol

from minio import Minio
from minio.commonconfig import CopySource

from .config import get_settings


class ObjectStorage(Protocol):
    def presigned_put(self, object_key: str, expires: timedelta) -> str: ...

    def ensure_bucket(self) -> None: ...

    def iter_object(self, object_key: str) -> Iterable[bytes]: ...

    def copy_object(self, source_key: str, destination_key: str) -> None: ...

    def remove_object(self, object_key: str) -> None: ...


class MinioObjectStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.bucket = settings.minio_bucket
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )

    def presigned_put(self, object_key: str, expires: timedelta) -> str:
        return self.client.presigned_put_object(self.bucket, object_key, expires=expires)

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def iter_object(self, object_key: str) -> Iterable[bytes]:
        response = self.client.get_object(self.bucket, object_key)
        try:
            while chunk := response.read(1024 * 1024):
                yield chunk
        finally:
            response.close()
            response.release_conn()

    def copy_object(self, source_key: str, destination_key: str) -> None:
        self.client.copy_object(self.bucket, destination_key, CopySource(self.bucket, source_key))

    def remove_object(self, object_key: str) -> None:
        self.client.remove_object(self.bucket, object_key)


@lru_cache
def get_object_storage() -> ObjectStorage:
    return MinioObjectStorage()
````

### `apps/api\src\axplm\__init__.py`

````py
"""AX-PLM API package."""

__version__ = "0.1.0"
````

## AX-EP 공통 기준선 정합화 부록

- 현재 구현은 `FastAPI + SQLAlchemy` 기반의 독립 수직 슬라이스이며, AX-EP 표준 `NestJS + Prisma 6 + PostgreSQL 도메인 스키마 분리`와의 차이는 단계적 전환 항목이다.
- 현재 API의 기능·오류·권한·멱등성 동작은 보존하고, 전환 시 `/api/v1/`, OpenAPI 3.1, RFC 9457, 쓰기 `Idempotency-Key`, OIDC/Keycloak 기준으로 계약을 먼저 고정한다.
- 개발용 `X-User-ID`·`X-Roles` 헤더는 개발 시험 전용 deviation이며 운영 기준으로 승격하지 않는다. 운영 경로는 OIDC 토큰과 `@ax/auth` 연계를 사용한다.
- 전환 순서는 API 계약 추출·검증 → NestJS/Prisma 어댑터와 도메인 경계 확정 → 데이터 이관·대사 → 기존 수직 슬라이스 회귀시험이다. 이 문서의 코드 블록을 기술 스택 표준으로 오인해 임의 변환하지 않는다.
- 추가 검증 게이트는 OpenAPI 계약 비교, RFC 9457 오류 응답, 멱등 재호출, 권한 범위 누출 방지, PostgreSQL 트랜잭션 및 Outbox 원자성 시험이다.
