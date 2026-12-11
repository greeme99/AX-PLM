from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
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
        holder = active_checkout(revision)
        if holder is not None and holder != upload_session.created_by:
            # 업로드 시작 뒤에 다른 사용자가 체크아웃했다면 새 파일 버전을 만들지 않는다.
            upload_session.status = "ERROR"
            upload_session.error = "Document revision was checked out by another user"
            db.commit()
            raise DomainError(
                "DOCUMENT_CHECKED_OUT",
                "Document revision is checked out by another user",
                status_code=409,
            )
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
    before = {
        "state": revision.state,
        "version": revision.version,
        "checked_out_by": active_checkout(revision),
    }
    revision.state = target
    revision.version += 1
    revision.updated_at = utc_now()
    revision.updated_by = actor
    _clear_checkout(revision)  # 상태가 바뀌면 작업 중 잠금은 의미가 없으므로 자동 해제한다.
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


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def active_checkout(revision: DocumentRevision) -> str | None:
    """만료되지 않은 체크아웃 보유자. 만료 잠금은 별도 작업 없이 읽는 시점에 무시한다."""
    if not revision.checked_out_by or revision.checkout_expires_at is None:
        return None
    if _aware(revision.checkout_expires_at) <= utc_now():
        return None
    return revision.checked_out_by


def _clear_checkout(revision: DocumentRevision) -> None:
    revision.checked_out_by = None
    revision.checked_out_at = None
    revision.checkout_expires_at = None


def ensure_upload_allowed_by_checkout(revision: DocumentRevision, user_id: str) -> None:
    holder = active_checkout(revision)
    if holder is not None and holder != user_id:
        raise DomainError(
            "DOCUMENT_CHECKED_OUT",
            "Document revision is checked out by another user",
            status_code=409,
        )


def checkout_document_revision(
    db: Session, revision: DocumentRevision, *, actor: str, correlation_id: str
) -> DocumentRevision:
    if revision.state != "InWork":
        raise DomainError(
            "CHECKOUT_NOT_ALLOWED",
            "Only InWork document revisions can be checked out",
            status_code=409,
        )
    db.refresh(revision, with_for_update=True)  # 동시 체크아웃 경합을 행 잠금으로 직렬화한다.
    ensure_upload_allowed_by_checkout(revision, actor)
    if active_checkout(revision) == actor:
        return revision  # 이미 본인 잠금이면 만료를 연장하지 않는다(잠금 독점 방지).
    now = utc_now()
    revision.checked_out_by = actor
    revision.checked_out_at = now
    revision.checkout_expires_at = now + timedelta(hours=get_settings().checkout_hours)
    add_audit(
        db,
        actor=actor,
        action="document_revision.checked_out",
        entity_type="DocumentRevision",
        entity_id=revision.id,
        after={"checkout_expires_at": revision.checkout_expires_at.isoformat()},
        correlation_id=correlation_id,
    )
    db.commit()
    return revision


def release_document_checkout(
    db: Session,
    revision: DocumentRevision,
    *,
    actor: str,
    correlation_id: str,
    force_reason: str | None = None,
) -> DocumentRevision:
    """본인 체크인, 또는 force_reason을 준 관리자 강제 해제(역할 확인은 라우트에서)."""
    db.refresh(revision, with_for_update=True)
    holder = active_checkout(revision)
    if holder is None:
        raise DomainError(
            "NOT_CHECKED_OUT", "Document revision is not checked out", status_code=409
        )
    if force_reason is None and holder != actor:
        raise DomainError(
            "DOCUMENT_CHECKED_OUT",
            "Document revision is checked out by another user",
            status_code=409,
        )
    _clear_checkout(revision)
    add_audit(
        db,
        actor=actor,
        action=(
            "document_revision.checkout_force_released"
            if force_reason is not None
            else "document_revision.checked_in"
        ),
        entity_type="DocumentRevision",
        entity_id=revision.id,
        before={"checked_out_by": holder},
        reason=force_reason,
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
                "reference_designators": line.reference_designators,
                "effective_from": line.effective_from.isoformat() if line.effective_from else None,
                "effective_to": line.effective_to.isoformat() if line.effective_to else None,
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
                reference_designators=line.reference_designators,
                effective_from=line.effective_from,
                effective_to=line.effective_to,
                spec_recorded=True,
            )
            for item, line in zip(snapshot, lines, strict=True)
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
