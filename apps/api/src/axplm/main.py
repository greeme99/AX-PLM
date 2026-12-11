from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import deque
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, time, timedelta, timezone
from urllib.parse import quote
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, exists, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from .auth import Principal, get_principal, require_any_role, require_service_role
from .config import get_settings
from .database import Base, engine, get_db
from .errors import DomainError, domain_error_handler
from .file_policy import allowed_extensions, served_content_type, validate_file_type
from .integration_adapter import build_reconciliation, reprocess_delivery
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
    CheckoutForceRelease,
    CheckoutRead,
    DeliveryReprocess,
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
    SuggestRead,
    TransitionRequest,
)
from .search import OpenSearchBackend, SearchUnavailable, get_search_backend
from .services import (
    active_checkout,
    add_audit,
    add_bom_line,
    analyze_change_impact,
    as_etag,
    checkout_document_revision,
    create_change,
    create_document,
    create_document_revision,
    create_file_upload_session,
    create_object_relation,
    create_part,
    create_revision,
    create_site,
    decide_approval,
    ensure_upload_allowed_by_checkout,
    explode_bom,
    finalize_file_upload_session,
    find_idempotent_response,
    release_document_checkout,
    remember_idempotent_response,
    transition_change,
    transition_document_revision,
    transition_revision,
    where_used,
)
from .storage import ObjectStorage, get_object_storage

settings = get_settings()


KST = timezone(timedelta(hours=9))
SAVED_SEARCH_LIMIT = 50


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


CSV_COLUMNS = ("find_number", "previous_find_number", "change", "changed_fields", "before", "after")


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _child_in_scope(principal: Principal, db: Session, line) -> bool:
    """범위 밖 하위 품목은 filter_bom_scope와 같이 비교에서 제외한다."""
    try:
        enforce_part_scope(principal, get_revision_or_404(db, line.child_revision_id).part_master)
    except DomainError:
        return False
    return True


def _redline_line(db: Session, line, *, spec_recorded: bool) -> dict:
    child = db.get(PartRevision, line.child_revision_id)
    data = {
        "child_revision_id": line.child_revision_id,
        "quantity": str(line.quantity),
        "unit": line.unit,
        "alternate_group": line.alternate_group,
        "alternate_priority": line.alternate_priority,
        "part_number": child.part_master.part_number,
        "revision": child.revision,
    }
    if spec_recorded:
        data["reference_designators"] = line.reference_designators
        data["effective_from"] = _iso(line.effective_from)
        data["effective_to"] = _iso(line.effective_to)
    return data


def build_redline(before: dict[str, dict], after: dict[str, dict]) -> dict:
    """Find Number 기준 비교. 같은 하위 리비전이 번호만 바뀌면 moved로 합친다."""
    added = {key: after[key] for key in after.keys() - before.keys()}
    removed = {key: before[key] for key in before.keys() - after.keys()}
    removed_by_child: dict[str, deque[str]] = {}
    for old_key in sorted(removed):
        removed_by_child.setdefault(removed[old_key]["child_revision_id"], deque()).append(old_key)
    moves: dict[str, str] = {}
    for new_key in sorted(added):
        candidates = removed_by_child.get(added[new_key]["child_revision_id"])
        if candidates:
            old_key = candidates.popleft()
            moves[new_key] = old_key
            del removed[old_key]
    moved_sources = set(moves.values())
    redline = []
    for find_number in sorted(before.keys() | after.keys()):
        old, new = before.get(find_number), after.get(find_number)
        previous = moves.get(find_number)
        if find_number in moved_sources:
            continue
        if previous is not None:
            old, change = before[previous], "moved"
        elif find_number in added:
            change = "added"
        elif find_number in removed:
            change = "removed"
        elif old == new:
            continue
        else:
            change = "modified"
        if change in ("added", "removed"):
            fields = sorted(set(old or {}) | set(new or {}))
        else:
            # 한쪽이 참조지정자·효력일을 기록하지 않았으면 그 필드는 비교하지 않는다.
            fields = sorted(key for key in old if key in new and old[key] != new[key])
            if change == "moved":
                fields = sorted([*fields, "find_number"])
            elif not fields:
                continue
        redline.append(
            {
                "find_number": find_number,
                "previous_find_number": previous,
                "change": change,
                "changed_fields": fields,
                "before": old,
                "after": new,
            }
        )
    counts = {
        name: sum(1 for item in redline if item["change"] == name)
        for name in ("added", "removed", "modified", "moved")
    }
    return {"items": redline, "counts": counts}


def _csv_cell(value) -> str:
    text = "" if value is None else str(value)
    # 스프레드시트 수식 주입 방지
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def redline_csv(redline: dict) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for item in redline["items"]:
        writer.writerow(
            [
                _csv_cell(item["find_number"]),
                _csv_cell(item["previous_find_number"]),
                _csv_cell(item["change"]),
                _csv_cell(",".join(item["changed_fields"])),
                _csv_cell(json.dumps(item["before"], ensure_ascii=False) if item["before"] else ""),
                _csv_cell(json.dumps(item["after"], ensure_ascii=False) if item["after"] else ""),
            ]
        )
    return Response(
        content="﻿" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="bom-redline.csv"'},
    )


def baseline_redline(
    db: Session, principal: Principal, baseline_id: str, comparison_baseline_id: str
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
            line.find_number: _redline_line(db, line, spec_recorded=line.spec_recorded)
            for line in lines
            if _child_in_scope(principal, db, line)
        }

    result = build_redline(keyed(baseline), keyed(comparison))
    return {"baseline_id": baseline.id, "comparison_baseline_id": comparison.id, **result}


def revision_redline(
    db: Session, principal: Principal, revision_id: str, comparison_revision_id: str
) -> dict:
    revisions = [get_revision_or_404(db, item) for item in (revision_id, comparison_revision_id)]
    for revision in revisions:
        enforce_part_scope(principal, revision.part_master)
    for revision in revisions:
        if revision.state not in ("Released", "Superseded"):
            raise DomainError(
                "REVISION_NOT_RELEASED",
                "Only released revisions can be compared",
                status_code=409,
            )

    def keyed(revision: PartRevision) -> dict[str, dict]:
        lines = db.scalars(
            select(BomLine)
            .where(BomLine.parent_revision_id == revision.id)
            .order_by(BomLine.find_number)
        ).all()
        return {
            line.find_number: _redline_line(db, line, spec_recorded=True)
            for line in lines
            if _child_in_scope(principal, db, line)
        }

    result = build_redline(keyed(revisions[0]), keyed(revisions[1]))
    return {"revision_id": revisions[0].id, "comparison_revision_id": revisions[1].id, **result}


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
    return baseline_redline(db, principal, baseline_id, comparison_baseline_id)


@app.get(
    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}/export.csv",
    tags=["bom"],
)
def export_bom_baseline_redline(
    baseline_id: str,
    comparison_baseline_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Response:
    return redline_csv(baseline_redline(db, principal, baseline_id, comparison_baseline_id))


@app.get(
    "/api/v1/revisions/{revision_id}/compare/{comparison_revision_id}",
    response_model=BomRedlineRead,
    tags=["bom"],
)
def compare_revisions(
    revision_id: str,
    comparison_revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    return revision_redline(db, principal, revision_id, comparison_revision_id)


@app.get(
    "/api/v1/revisions/{revision_id}/compare/{comparison_revision_id}/export.csv",
    tags=["bom"],
)
def export_revision_redline(
    revision_id: str,
    comparison_revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Response:
    return redline_csv(revision_redline(db, principal, revision_id, comparison_revision_id))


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


@app.get("/api/v1/documents", tags=["documents"])
def list_documents(
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = None,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    statement = select(Document).order_by(Document.id).limit(limit + 1)
    if cursor:
        statement = statement.where(Document.id > cursor)
    if "admin" not in principal.roles:
        statement = (
            statement.where(Document.site_id.in_(principal.site_ids))
            if principal.site_ids
            else statement.where(false())
        )
        if principal.project_ids:
            statement = statement.where(
                (Document.project_id.is_(None)) | (Document.project_id.in_(principal.project_ids))
            )
        else:
            statement = statement.where(Document.project_id.is_(None))
    documents = list(db.scalars(statement).all())
    has_more = len(documents) > limit
    items = documents[:limit]
    return {
        "items": [DocumentRead.model_validate(item).model_dump(mode="json") for item in items],
        "next_cursor": items[-1].id if has_more else None,
    }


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


@app.get(
    "/api/v1/documents/{document_id}/revisions",
    response_model=list[DocumentRevisionRead],
    tags=["documents"],
)
def list_document_revisions(
    document_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[DocumentRevision]:
    document = get_document_or_404(db, document_id)
    enforce_document_scope(principal, document)
    return list(
        db.scalars(
            select(DocumentRevision)
            .where(DocumentRevision.document_id == document_id)
            .order_by(DocumentRevision.created_at.desc())
        ).all()
    )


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
    allowed = allowed_extensions(settings.allowed_file_extensions)
    validate_file_type(payload.file_name, payload.content_type, allowed)
    ensure_upload_allowed_by_checkout(revision, principal.user_id)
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


@app.put(
    "/api/v1/file-upload-sessions/{upload_session_id}/content",
    status_code=202,
    tags=["documents"],
)
async def put_file_upload_content(
    upload_session_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
    storage: ObjectStorage = Depends(get_object_storage),
) -> dict:
    upload = db.get(FileUploadSession, upload_session_id)
    if upload is None:
        raise DomainError(
            "UPLOAD_SESSION_NOT_FOUND", "Upload session was not found", status_code=404
        )
    revision = get_document_revision_or_404(db, upload.document_revision_id)
    enforce_document_scope(principal, revision.document)
    if revision.state == "Released":
        raise DomainError(
            "RELEASED_DOCUMENT_IMMUTABLE",
            "Released document revision cannot accept files",
            status_code=409,
        )
    if upload.created_by != principal.user_id and "admin" not in principal.roles:
        raise DomainError(
            "UPLOAD_SESSION_FORBIDDEN", "Upload session belongs to another user", status_code=403
        )
    ensure_upload_allowed_by_checkout(revision, principal.user_id)
    if upload.status != "AWAITING_UPLOAD":
        raise DomainError(
            "UPLOAD_SESSION_FINALIZED", "Upload session is already finalized", status_code=409
        )
    expires_at = (
        upload.expires_at.replace(tzinfo=UTC)
        if upload.expires_at.tzinfo is None
        else upload.expires_at
    )
    if expires_at <= datetime.now(UTC):
        raise DomainError("UPLOAD_SESSION_EXPIRED", "Upload session has expired", status_code=410)
    if upload.expected_size_bytes > 100 * 1024 * 1024:
        raise DomainError("UPLOAD_TOO_LARGE", "Maximum API upload size is 100 MB", status_code=413)
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            declared_length = int(content_length)
        except ValueError as exc:
            raise DomainError(
                "INVALID_CONTENT_LENGTH", "Content-Length must be an integer", status_code=400
            ) from exc
        if declared_length != upload.expected_size_bytes:
            raise DomainError(
                "UPLOAD_SIZE_MISMATCH",
                "Content length differs from the declared size",
                status_code=422,
            )
    content_buffer = bytearray()
    async for chunk in request.stream():
        content_buffer.extend(chunk)
        if len(content_buffer) > upload.expected_size_bytes:
            raise DomainError(
                "UPLOAD_SIZE_MISMATCH", "Uploaded size exceeds the declared size", status_code=422
            )
    content = bytes(content_buffer)
    if len(content) != upload.expected_size_bytes:
        raise DomainError(
            "UPLOAD_SIZE_MISMATCH", "Uploaded size differs from the declared size", status_code=422
        )
    if hashlib.sha256(content).hexdigest() != upload.expected_sha256:
        raise DomainError(
            "UPLOAD_CHECKSUM_MISMATCH",
            "Uploaded checksum differs from the declared SHA-256",
            status_code=422,
        )
    storage.put_object(upload.object_key, content, upload.content_type)
    return {"id": upload.id, "status": "AWAITING_SCAN", "size_bytes": len(content)}


@app.get(
    "/api/v1/document-revisions/{revision_id}/files/{file_id}/content",
    tags=["documents"],
)
def download_document_file(
    revision_id: str,
    file_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
    storage: ObjectStorage = Depends(get_object_storage),
) -> Response:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    file_version = db.scalar(
        select(FileVersion).where(
            FileVersion.id == file_id,
            FileVersion.document_revision_id == revision_id,
        )
    )
    if file_version is None:
        raise DomainError("FILE_NOT_FOUND", "Document file version not found", status_code=404)
    if file_version.scan_status != "CLEAN":
        raise DomainError(
            "FILE_NOT_CLEAN",
            "Only CLEAN scanned files can be previewed or downloaded",
            status_code=409,
        )
    content = b"".join(storage.iter_object(file_version.object_key))
    db.add(
        AuditEvent(
            actor=principal.user_id,
            action="FILE_DOWNLOADED",
            entity_type="FileVersion",
            entity_id=file_version.id,
            reason=file_version.file_name,
            correlation_id=correlation_id(request),
        )
    )
    db.commit()
    safe_name = file_version.file_name.replace('"', "")
    return Response(
        content=content,
        media_type=file_version.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )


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


@app.get(
    "/api/v1/file-upload-sessions/{upload_session_id}",
    response_model=FileUploadRead,
    tags=["documents"],
)
def get_file_upload_session(
    upload_session_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> FileUploadSession:
    upload = db.get(FileUploadSession, upload_session_id)
    if upload is None:
        raise DomainError(
            "UPLOAD_SESSION_NOT_FOUND", "Upload session was not found", status_code=404
        )
    revision = get_document_revision_or_404(db, upload.document_revision_id)
    enforce_document_scope(principal, revision.document)
    if upload.created_by != principal.user_id and "admin" not in principal.roles:
        raise DomainError(
            "UPLOAD_SESSION_FORBIDDEN", "Upload session belongs to another user", status_code=403
        )
    return upload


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


FAILED_UPLOAD_STATES = {"INFECTED", "ERROR", "EXPIRED"}


@app.get(
    "/api/v1/document-revisions/{revision_id}/upload-sessions/failed",
    response_model=list[FileUploadRead],
    tags=["documents"],
)
def list_failed_upload_sessions(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> list[dict]:
    """감염·오류·만료 세션. 세션 단건 조회와 같이 비관리자는 본인 세션만 본다."""
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    now = datetime.now(UTC)
    # 실패 조건을 SQL에서 먼저 걸러야 최근 성공 세션이 많아도 오래된 실패가 limit에 밀려나지 않는다.
    query = select(FileUploadSession).where(
        FileUploadSession.document_revision_id == revision_id,
        or_(
            FileUploadSession.status.in_(FAILED_UPLOAD_STATES),
            (FileUploadSession.status == "AWAITING_UPLOAD") & (FileUploadSession.expires_at <= now),
        ),
    )
    if "admin" not in principal.roles:
        query = query.where(FileUploadSession.created_by == principal.user_id)
    failed = []
    for upload in db.scalars(query.order_by(FileUploadSession.created_at.desc()).limit(20)):
        rendered = FileUploadRead.model_validate(upload).model_dump(mode="json")
        if upload.status == "AWAITING_UPLOAD":
            rendered["status"] = "EXPIRED"  # 스캐너가 아직 정리하지 않은 만료 세션
        failed.append(rendered)
    return failed


@app.get("/api/v1/file-versions/{file_version_id}/content", tags=["documents"])
def download_file_version(
    file_version_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
    storage: ObjectStorage = Depends(get_object_storage),
) -> StreamingResponse:
    file_version = db.get(FileVersion, file_version_id)
    if file_version is None:
        raise DomainError("FILE_VERSION_NOT_FOUND", "File version was not found", status_code=404)
    enforce_document_scope(principal, file_version.document_revision.document)
    if file_version.scan_status != "CLEAN" or not file_version.object_key.startswith("documents/"):
        raise DomainError(
            "FILE_NOT_CLEAN", "Only clean controlled files can be downloaded", status_code=409
        )
    add_audit(
        db,
        actor=principal.user_id,
        action="file_version.downloaded",
        entity_type="FileVersion",
        entity_id=file_version.id,
        after={"sha256": file_version.sha256, "version": file_version.version},
        correlation_id=correlation_id(request),
    )
    db.commit()
    return StreamingResponse(
        storage.iter_object(file_version.object_key),
        media_type=served_content_type(file_version.file_name),
        headers={
            "Content-Disposition": (
                f"attachment; filename*=UTF-8''{quote(file_version.file_name, safe='')}"
            ),
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


def _checkout_view(revision: DocumentRevision, principal: Principal) -> dict:
    holder = active_checkout(revision)
    return {
        "revision_id": revision.id,
        "state": revision.state,
        "checked_out_by": holder,
        "checked_out_at": revision.checked_out_at if holder else None,
        "expires_at": revision.checkout_expires_at if holder else None,
        "held_by_me": holder is not None and holder == principal.user_id,
        "can_force_release": holder is not None and "admin" in principal.roles,
    }


@app.get(
    "/api/v1/document-revisions/{revision_id}/checkout",
    response_model=CheckoutRead,
    tags=["documents"],
)
def get_document_checkout(
    revision_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    return _checkout_view(revision, principal)


@app.post(
    "/api/v1/document-revisions/{revision_id}/checkout",
    response_model=CheckoutRead,
    tags=["documents"],
)
def post_document_checkout(
    revision_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
) -> dict:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    checkout_document_revision(
        db, revision, actor=principal.user_id, correlation_id=correlation_id(request)
    )
    return _checkout_view(revision, principal)


@app.post(
    "/api/v1/document-revisions/{revision_id}/checkin",
    response_model=CheckoutRead,
    tags=["documents"],
)
def post_document_checkin(
    revision_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("designer", "quality")),
) -> dict:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    release_document_checkout(
        db, revision, actor=principal.user_id, correlation_id=correlation_id(request)
    )
    return _checkout_view(revision, principal)


@app.post(
    "/api/v1/document-revisions/{revision_id}/checkout/force-release",
    response_model=CheckoutRead,
    tags=["documents"],
)
def post_document_checkout_force_release(
    revision_id: str,
    payload: CheckoutForceRelease,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("admin")),
) -> dict:
    revision = get_document_revision_or_404(db, revision_id)
    enforce_document_scope(principal, revision.document)
    release_document_checkout(
        db,
        revision,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
        force_reason=payload.reason,
    )
    return _checkout_view(revision, principal)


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
    object_type: str | None = Query(default=None, pattern=r"^(PartMaster|Document)$"),
    classification: str | None = Query(default=None, min_length=1, max_length=50),
    state: str | None = Query(
        default=None, pattern=r"^(InWork|Review|Released|Superseded|Obsolete)$"
    ),
    site_id: str | None = Query(default=None, min_length=1, max_length=36),
    project_id: str | None = Query(default=None, min_length=1, max_length=100),
    updated_from: date | None = Query(default=None),
    updated_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
    search_backend: OpenSearchBackend | None = Depends(get_search_backend),
) -> dict:
    if updated_from and updated_to and updated_from > updated_to:
        raise DomainError(
            "INVALID_DATE_RANGE", "updated_from must not be after updated_to", status_code=422
        )
    # 수정일은 KST(+09:00) 하루 기준이다. DB 비교는 UTC로 환산해 한다.
    start = (
        datetime.combine(updated_from, time.min, tzinfo=KST).astimezone(UTC)
        if updated_from
        else None
    )
    end = (
        datetime.combine(updated_to, time.max, tzinfo=KST).astimezone(UTC) if updated_to else None
    )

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

    def revision_filter(model, revision_model, fk):
        """State and update date apply to the latest revision (by created_at)."""
        if state is None and start is None and end is None:
            return None
        newer = aliased(revision_model)
        conditions = [
            fk == model.id,
            ~exists()
            .where(
                getattr(newer, fk.key) == model.id,
                or_(
                    newer.created_at > revision_model.created_at,
                    and_(
                        newer.created_at == revision_model.created_at,
                        newer.id > revision_model.id,
                    ),
                ),
            )
            .correlate(model, revision_model),
        ]
        if state is not None:
            conditions.append(revision_model.state == state)
        if start is not None:
            conditions.append(revision_model.updated_at >= start)
        if end is not None:
            conditions.append(revision_model.updated_at <= end)
        return exists().where(*conditions)

    def passing_ids(model, revision_model, fk, ids: list[str]) -> set[str]:
        """One query per type: ids whose records satisfy the revision filter."""
        clause = revision_filter(model, revision_model, fk)
        if clause is None or not ids:
            return set(ids)
        return set(db.scalars(select(model.id).where(model.id.in_(ids), clause)).all())

    has_extra = any(v is not None for v in (state, site_id, project_id, start, end))
    if search_backend is not None:
        try:
            is_admin = "admin" in principal.roles
            site_scope = None if is_admin else set(principal.site_ids)
            if site_id is not None:
                site_scope = {site_id} if site_scope is None else site_scope & {site_id}
            # ponytail: state/date/project post-filtered in DB (wider fetch); index to push down
            hits = search_backend.search(
                q,
                site_ids=site_scope,
                project_ids=None if is_admin else set(principal.project_ids),
                object_type=object_type,
                classification=classification,
                limit=limit * (5 if has_extra else 2),
            )
            part_ids = [h.object_id for h in hits if h.object_type == "PartMaster"]
            document_ids = [h.object_id for h in hits if h.object_type == "Document"]
            parts = {
                r.id: r for r in db.scalars(select(PartMaster).where(PartMaster.id.in_(part_ids)))
            }
            documents = {
                r.id: r for r in db.scalars(select(Document).where(Document.id.in_(document_ids)))
            }
            in_scope: dict[str, PartMaster | Document] = {}
            for hit in hits:
                record = (parts if hit.object_type == "PartMaster" else documents).get(
                    hit.object_id
                )
                if record is None:
                    continue
                if site_id is not None and record.site_id != site_id:
                    continue
                if project_id is not None and record.project_id != project_id:
                    continue
                try:
                    if isinstance(record, PartMaster):
                        enforce_part_scope(principal, record)
                    else:
                        enforce_document_scope(principal, record)
                except DomainError:
                    continue
                in_scope[record.id] = record
            if has_extra:
                allowed = passing_ids(
                    PartMaster,
                    PartRevision,
                    PartRevision.part_master_id,
                    [i for i in in_scope if i in parts],
                ) | passing_ids(
                    Document,
                    DocumentRevision,
                    DocumentRevision.document_id,
                    [i for i in in_scope if i in documents],
                )
            else:
                allowed = set(in_scope)
            items = []
            for hit in hits:
                if hit.object_id in allowed and len(items) < limit:
                    items.append(render(in_scope[hit.object_id]))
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
    if object_type == "Document":
        part_statement = part_statement.where(false())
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
    if object_type == "PartMaster":
        document_statement = document_statement.where(false())
    if classification is not None:
        part_statement = part_statement.where(PartMaster.classification == classification)
        document_statement = document_statement.where(Document.classification == classification)
    if site_id is not None:
        part_statement = part_statement.where(PartMaster.site_id == site_id)
        document_statement = document_statement.where(Document.site_id == site_id)
    if project_id is not None:
        part_statement = part_statement.where(PartMaster.project_id == project_id)
        document_statement = document_statement.where(Document.project_id == project_id)
    part_clause = revision_filter(PartMaster, PartRevision, PartRevision.part_master_id)
    if part_clause is not None:
        part_statement = part_statement.where(part_clause)
    document_clause = revision_filter(Document, DocumentRevision, DocumentRevision.document_id)
    if document_clause is not None:
        document_statement = document_statement.where(document_clause)
    part_statement = scope_statement(part_statement, PartMaster, principal)
    document_statement = scope_statement(document_statement, Document, principal)
    records = [*db.scalars(part_statement).all(), *db.scalars(document_statement).all()]
    return {"items": [render(record) for record in records[:limit]], "mode": search_mode}


def scope_statement(statement, model, principal: Principal):
    """Restrict a PartMaster/Document query to the principal's site/project scope."""
    if "admin" in principal.roles:
        return statement
    if not principal.site_ids:
        return statement.where(false())
    statement = statement.where(model.site_id.in_(principal.site_ids))
    if principal.project_ids:
        return statement.where(
            or_(model.project_id.is_(None), model.project_id.in_(principal.project_ids))
        )
    return statement.where(model.project_id.is_(None))


@app.get("/api/v1/search/suggest", response_model=SuggestRead, tags=["search"])
def suggest_records(
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=8, ge=1, le=20),
    object_type: str | None = Query(default=None, pattern=r"^(PartMaster|Document)$"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> dict:
    # ponytail: DB prefix match on number/title; swap to OpenSearch completion suggester at volume
    if len(q.strip()) < 2:
        raise DomainError("QUERY_TOO_SHORT", "q must have at least 2 characters", status_code=422)
    escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    prefix = f"{escaped}%"
    items: list[dict] = []
    for model, number_col, title_col, kind in (
        (PartMaster, PartMaster.part_number, PartMaster.name, "PartMaster"),
        (Document, Document.document_number, Document.title, "Document"),
    ):
        if object_type not in (None, kind):
            continue
        statement = (
            select(model)
            .where(
                or_(
                    number_col.ilike(prefix, escape="\\"),
                    title_col.ilike(prefix, escape="\\"),
                )
            )
            .order_by(number_col)
            .limit(limit)
        )
        for record in db.scalars(scope_statement(statement, model, principal)).all():
            number = record.part_number if kind == "PartMaster" else record.document_number
            title = record.name if kind == "PartMaster" else record.title
            items.append({"object_type": kind, "id": record.id, "number": number, "title": title})
    items.sort(key=lambda item: item["number"])
    return {"items": items[:limit]}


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
    # ponytail: 동시 요청이면 한도를 약간 넘을 수 있다(소프트 한도). 엄격히 하려면 사용자 행 잠금.
    owned = db.scalar(
        select(func.count()).where(SavedSearch.owner_id == principal.user_id)
    )
    if owned >= SAVED_SEARCH_LIMIT:
        raise DomainError(
            "SAVED_SEARCH_LIMIT",
            f"At most {SAVED_SEARCH_LIMIT} saved searches are allowed",
            status_code=409,
        )
    saved = SavedSearch(
        owner_id=principal.user_id,
        name=payload.name.strip(),
        query=payload.query.strip(),
        filters=payload.filters,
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


@app.get("/api/v1/integrations/reconciliation", tags=["integrations"])
def get_integration_reconciliation(
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: Principal = Depends(require_any_role("admin", "auditor")),
) -> dict:
    # auditor는 감사 목적상 사업장 범위 없이 전사 대사 결과를 읽기 전용으로 본다(결정 2026-12-10).
    return build_reconciliation(db, limit)


@app.post("/api/v1/integrations/deliveries/{event_id}/reprocess", tags=["integrations"])
def post_integration_reprocess(
    event_id: str,
    payload: DeliveryReprocess,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_role("admin")),
) -> dict:
    delivery = reprocess_delivery(
        db,
        event_id,
        payload.target_system,
        actor=principal.user_id,
        correlation_id=correlation_id(request),
    )
    return {
        "event_id": delivery.event_id,
        "target_system": delivery.target_system,
        "status": delivery.status,
        "attempts": delivery.attempts,
    }


@app.post("/api/v1/ai/query", response_model=AiAnswer, tags=["ai"])
def post_ai_query(
    payload: AiQuery,
    request: Request,
    db: Session = Depends(get_db),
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

    tokens = [tok.strip() for tok in payload.question.split() if len(tok.strip()) >= 2][:4]
    citations: list[dict] = []
    if tokens:
        scoped_principal = Principal(
            user_id=principal.user_id,
            roles=principal.roles,
            site_ids=sorted(requested_sites) if requested_sites else principal.site_ids,
            project_ids=sorted(requested_projects) if requested_projects else principal.project_ids,
        )
        seen: set[tuple[str, str]] = set()
        for token in tokens:
            pattern = f"%{token}%"
            part_stmt = select(PartMaster).where(
                (PartMaster.part_number.ilike(pattern))
                | (PartMaster.name.ilike(pattern))
                | (PartMaster.classification.ilike(pattern))
            )
            doc_stmt = select(Document).where(
                (Document.document_number.ilike(pattern))
                | (Document.title.ilike(pattern))
                | (Document.classification.ilike(pattern))
            )
            if "admin" not in scoped_principal.roles:
                part_stmt = (
                    part_stmt.where(PartMaster.site_id.in_(scoped_principal.site_ids))
                    if scoped_principal.site_ids
                    else part_stmt.where(false())
                )
                doc_stmt = (
                    doc_stmt.where(Document.site_id.in_(scoped_principal.site_ids))
                    if scoped_principal.site_ids
                    else doc_stmt.where(false())
                )
                if scoped_principal.project_ids:
                    part_stmt = part_stmt.where(
                        (PartMaster.project_id.is_(None))
                        | (PartMaster.project_id.in_(scoped_principal.project_ids))
                    )
                    doc_stmt = doc_stmt.where(
                        (Document.project_id.is_(None))
                        | (Document.project_id.in_(scoped_principal.project_ids))
                    )
                else:
                    part_stmt = part_stmt.where(PartMaster.project_id.is_(None))
                    doc_stmt = doc_stmt.where(Document.project_id.is_(None))
            for part in db.scalars(part_stmt.limit(5)).all():
                key = ("PartMaster", part.id)
                if key not in seen:
                    seen.add(key)
                    citations.append(
                        {
                            "object_type": "PartMaster",
                            "id": part.id,
                            "number": part.part_number,
                            "title": part.name,
                            "classification": part.classification,
                        }
                    )
            for doc in db.scalars(doc_stmt.limit(5)).all():
                key = ("Document", doc.id)
                if key not in seen:
                    seen.add(key)
                    citations.append(
                        {
                            "object_type": "Document",
                            "id": doc.id,
                            "number": doc.document_number,
                            "title": doc.title,
                            "classification": doc.classification,
                        }
                    )

    if not citations:
        return AiAnswer(
            answer="권한 범위 내에서 근거 레코드를 찾지 못해 답변을 유보했습니다.",
            status="withheld",
            confidence=0,
            model_version=settings.ai_model,
            citations=[],
            correlation_id=correlation_id(request),
        )
    summary_items = ", ".join(f"{c['number']}({c['title']})" for c in citations[:5])
    return AiAnswer(
        answer=(
            f"권한 범위 내 근거 {len(citations)}건을 확인했습니다: {summary_items}. "
            "본 결과는 온프레미스 검색 근거 기반 초안이며 "
            "승인·릴리스·데이터 변경을 수행하지 않습니다."
        ),
        status="answered",
        confidence=0.85,
        model_version=settings.ai_model,
        citations=citations[:10],
        correlation_id=correlation_id(request),
    )
