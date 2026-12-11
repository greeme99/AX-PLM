from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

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
    previous_find_number: str | None = None
    changed_fields: list[str] = Field(default_factory=list)
    before: dict | None = None
    after: dict | None = None


class BomRedlineRead(BaseModel):
    baseline_id: str | None = None
    comparison_baseline_id: str | None = None
    revision_id: str | None = None
    comparison_revision_id: str | None = None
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


class CheckoutRead(BaseModel):
    revision_id: str
    state: str
    checked_out_by: str | None
    checked_out_at: datetime | None
    expires_at: datetime | None
    held_by_me: bool
    can_force_release: bool


class CheckoutForceRelease(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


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


class SuggestItem(BaseModel):
    object_type: str
    id: str
    number: str
    title: str


class SuggestRead(BaseModel):
    items: list[SuggestItem]


SAVED_SEARCH_FILTER_KEYS = (
    "object_type",
    "classification",
    "state",
    "site_id",
    "project_id",
    "updated_from",
    "updated_to",
)


FILTER_MAX_LENGTH = {"classification": 50, "site_id": 36}
FILTER_MAX_LENGTH = {k: FILTER_MAX_LENGTH.get(k, 100) for k in SAVED_SEARCH_FILTER_KEYS}


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    query: str = Field(min_length=2, max_length=200)
    filters: dict[str, str | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def nonblank_values(self):
        if not self.name.strip() or len(self.query.strip()) < 2:
            raise ValueError("name and query must contain nonblank text")
        clean: dict[str, str | None] = {}
        for key in SAVED_SEARCH_FILTER_KEYS:
            value = (self.filters.get(key) or "").strip() or None
            if value is not None:
                if len(value) > FILTER_MAX_LENGTH[key]:
                    raise ValueError(f"filter {key} is too long")
                if key == "object_type" and value not in {"PartMaster", "Document"}:
                    raise ValueError("invalid object_type filter")
                if key == "state" and value not in {s.value for s in PartState}:
                    raise ValueError("invalid state filter")
                if key in {"updated_from", "updated_to"}:
                    value = date.fromisoformat(value).isoformat()
            clean[key] = value
        start, stop = clean["updated_from"], clean["updated_to"]
        if start and stop and start > stop:
            raise ValueError("updated_from must not be after updated_to")
        self.filters = clean
        return self


class SavedSearchRead(OrmModel):
    id: str
    owner_id: str
    name: str
    query: str
    filters: dict[str, str | None]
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


class DeliveryReprocess(BaseModel):
    target_system: Literal["ERP", "MES"]
