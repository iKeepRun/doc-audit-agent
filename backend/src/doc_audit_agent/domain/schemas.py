"""Pydantic request/response DTOs.

All IDs are serialized as strings (api_spec §1.4) to avoid JS Number precision
loss. All timestamps are ISO 8601 UTC.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_serializer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

T = TypeVar("T")


def str_id(v: int | str | None) -> str:
    """Coerce an ID to its string form per api_spec §1.4."""
    if v is None:
        return ""
    return str(v)


class _IdMixin(BaseModel):
    """Mixin that serializes `id` as a string."""

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="json")
    def _serialize_ids(self, v: Any) -> Any:
        return v


# ---------------------------------------------------------------------------
# Auth (AUTH-1..4)
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    expires_in: int
    token_type: str = "Bearer"


class ReviewerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    persona_role: str
    display_name: str
    email: str
    role: str
    status: str
    tenant_id: str


class ReviewerMe(ReviewerOut):
    pass


# ---------------------------------------------------------------------------
# Documents (S1)
# ---------------------------------------------------------------------------

class DocumentCreateRequest(BaseModel):
    original_filename: str
    mime_type: str
    byte_size: int
    sha256: str = Field(..., min_length=64, max_length=64)
    object_key: str
    playbook_version_id: Optional[str] = None
    language: str = "zh-CN"
    opt_in_train: bool = False
    opt_in_train_approver_id: Optional[str] = None


class DocumentCreatedResponse(BaseModel):
    document_id: str
    status: str
    upload_id: str
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    sha256: str
    original_filename: str
    mime_type: str
    byte_size: int
    page_count: Optional[int] = None
    uploaded_by: int
    playbook_version_id: Optional[int] = None
    confidence_avg: Optional[float] = None
    language: str
    opt_in_train: bool
    created_at: datetime
    updated_at: datetime

    @field_serializer("id", "uploaded_by", "playbook_version_id", when_used="json")
    def _ids_to_str(self, v: int | None) -> str | None:
        return str_id(v) if v is not None else None


class DocumentBatchCreateRequest(BaseModel):
    documents: List[DocumentCreateRequest] = Field(..., min_length=1, max_length=100)


class DocumentBatchResponse(BaseModel):
    batch_id: str
    document_ids: List[str]
    status: str = "active"


# ---------------------------------------------------------------------------
# Security (S2)
# ---------------------------------------------------------------------------

class SecurityScanRequest(BaseModel):
    content: Optional[str] = None
    document_id: Optional[str] = None
    scanner_type: str  # 'r7_injection' | 'r7_jailbreak' | 'virus'


class SecurityScanResponse(BaseModel):
    result: str
    threat_category: Optional[str] = None
    threat_hash: Optional[str] = None
    scanner_version: str


class SecurityScanReportOut(BaseModel):
    document_id: str
    r7_result: str
    virus_result: str
    threat_category: Optional[str] = None
    scanner_version: str
    scan_latency_ms: int
    scanned_at: datetime


# ---------------------------------------------------------------------------
# Parse (S3)
# ---------------------------------------------------------------------------

class ParseStepEvent(BaseModel):
    step: int
    step_name: str
    status: str
    percent: int
    current_page: Optional[int] = None
    total_pages: Optional[int] = None


class ParseStatusEvent(BaseModel):
    document_id: str
    status: str
    confidence_avg: Optional[str] = None
    error_code: Optional[str] = None


class ParseRetryRequest(BaseModel):
    trigger_reason: str = "user_manual"  # initial | retry | manual


class ParseRetryResponse(BaseModel):
    parse_attempt_id: str
    attempt_no: int


class ClauseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clause_index: int
    page_num: Optional[int] = None
    offset_start: int
    offset_end: int
    text_excerpt: str
    confidence: float
    clause_type: Optional[str] = None
    risk_item_count: int = 0
    latest_risk_item_id: Optional[int] = None

    @field_serializer("id", "latest_risk_item_id", when_used="json")
    def _ids_to_str(self, v: int | None) -> str | None:
        return str_id(v) if v is not None else None


# ---------------------------------------------------------------------------
# Reviews (S4)
# ---------------------------------------------------------------------------

class ReviewCreateRequest(BaseModel):
    document_id: str
    playbook_version_id: str
    sla_hours: int = 24


class ReviewCreatedResponse(BaseModel):
    id: str
    thread_id: str
    status: str
    sla_expires_at: Optional[datetime] = None
    created_at: datetime


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    playbook_version_id: int
    status: str
    current_reviewer_id: Optional[int] = None
    thread_id: str
    sla_expires_at: Optional[datetime] = None
    abort_reason: Optional[str] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_serializer("id", "document_id", "playbook_version_id", "current_reviewer_id", when_used="json")
    def _ids(self, v: int | None) -> str | None:
        return str_id(v) if v is not None else None


class ReviewListItem(BaseModel):
    id: str
    document_id: str
    document_filename: Optional[str] = None
    status: str
    issue_count: dict[str, int] = Field(default_factory=dict)
    sla_remaining_hours: Optional[int] = None


class ReviewRetryRequest(BaseModel):
    trigger_reason: str = "user_manual"


# ---------------------------------------------------------------------------
# Trace (S5)
# ---------------------------------------------------------------------------

class AgentStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step_id: str
    step_type: str
    status: str
    model_version: str
    latency_ms: int
    token_count: int
    langsmith_trace_id: str
    started_at: datetime
    ended_at: Optional[datetime] = None


class TraceTreeOut(BaseModel):
    trace_id: str
    review_id: str
    type: str
    status: str
    span_count: int
    langsmith_root_run_id: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    agents: List[AgentStepOut] = Field(default_factory=list)


class AuditSummaryOut(BaseModel):
    review_id: str
    issue_total: int
    by_status: dict[str, int]
    by_severity: dict[str, int]
    agent_steps_count: int
    diff_summary: str


# ---------------------------------------------------------------------------
# Notifications (S6)
# ---------------------------------------------------------------------------

class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    recipient_id: int
    ref_type: str
    ref_id: int
    payload: dict
    read_at: Optional[datetime] = None
    status: str
    created_at: datetime

    @field_serializer("id", "recipient_id", "ref_id", when_used="json")
    def _ids(self, v: int) -> str:
        return str_id(v)


class NotificationReadAllResponse(BaseModel):
    updated_count: int


# ---------------------------------------------------------------------------
# Risk Items (S7)
# ---------------------------------------------------------------------------

class RiskItemListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    review_id: int
    clause_id: int
    clause_index: int
    rule_id: int
    rule_title: Optional[str] = None
    risk_type_id: int
    risk_type_label: Optional[str] = None
    severity: str
    status: str
    summary: str
    suggestion: Optional[str] = None
    agent_confidence: Optional[float] = None
    viewed_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    citation_count: int = 0

    @field_serializer(
        "id", "review_id", "clause_id", "rule_id", "risk_type_id", when_used="json"
    )
    def _ids(self, v: int) -> str:
        return str_id(v)


class RiskItemDetail(RiskItemListItem):
    signature: Optional[str] = None
    disclaimer_ack: Optional[str] = None
    reclassify_from: Optional[str] = None
    reclassify_to: Optional[str] = None
    reclassify_reason: Optional[str] = None
    reviewed_by: Optional[int] = None

    @field_serializer("reviewed_by", when_used="json")
    def _id(self, v: int | None) -> str | None:
        return str_id(v) if v is not None else None


class ReviewActionRequest(BaseModel):
    """5 action variants in one envelope (api_spec §S7-4)."""

    type: str  # accept | edit | reject | comment
    signature: str
    disclaimer_ack: bool
    rule_logic_snapshot_hash: Optional[str] = None
    edited_text: Optional[str] = None
    annotation: Optional[str] = None
    diff_hash: Optional[str] = None
    reason: Optional[str] = None
    text: Optional[str] = None


class ReviewActionResponse(BaseModel):
    review_action_id: str
    risk_item_id: str
    type: str
    reviewer_id: str
    created_at: datetime
    undo_window_expires_at: datetime


class ReclassifyRequest(BaseModel):
    from_severity: str
    to_severity: str
    reason: str = Field(..., min_length=10)


class ReclassifyResponse(BaseModel):
    risk_item_id: str
    old_severity: str
    new_severity: str
    reclassify_at: datetime


class UndoRequest(BaseModel):
    reason: str = "user_undo"


# ---------------------------------------------------------------------------
# Rule Logic (S8)
# ---------------------------------------------------------------------------

class RuleLogicOut(BaseModel):
    rule_id: str
    citations: List[dict]
    playbook_entry_ref: str
    reasoning_path: List[dict]
    law_references: List[dict] = Field(default_factory=list)
    template_version: str
    confidence_explanation: Optional[str] = None


# ---------------------------------------------------------------------------
# Sign (S9)
# ---------------------------------------------------------------------------

class SignRequest(BaseModel):
    method: str  # platform_digital | third_party_ca
    signature_blob: str
    hash_of_document: str = Field(..., min_length=64, max_length=64)
    disclaimer_ack: bool
    co_signers: List[dict] = Field(default_factory=list)


class SignResponse(BaseModel):
    signature_id: str
    review_id: str
    method: str
    hash_of_document: str
    signed_at: datetime
    disclaimer_ack: bool
    triggered_exports: List[str] = Field(default_factory=list)


class CoSignRequest(BaseModel):
    method: str
    signature_blob: str


# ---------------------------------------------------------------------------
# Exports (S10)
# ---------------------------------------------------------------------------

class ExportCreateRequest(BaseModel):
    document_id: str
    formats: List[str] = Field(..., min_length=1, max_length=4)


class ExportCreatedResponse(BaseModel):
    export_task_ids: List[str]
    status: str = "queued"


class ExportTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    format: str
    status: str
    file_url: Optional[str] = None
    file_size: Optional[int] = None
    file_hash_sha256: Optional[str] = None
    expires_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_code: Optional[str] = None

    @field_serializer("id", "document_id", when_used="json")
    def _ids(self, v: int) -> str:
        return str_id(v)


# ---------------------------------------------------------------------------
# Playbooks (S11)
# ---------------------------------------------------------------------------

class PlaybookCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class PlaybookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None
    status: str
    current_version_id: Optional[int] = None
    current_version_no: Optional[int] = None
    hit_count: int = 0
    last_hit_at: Optional[datetime] = None

    @field_serializer("id", "current_version_id", when_used="json")
    def _ids(self, v: int | None) -> str | None:
        return str_id(v) if v is not None else None


class PlaybookVersionSummary(BaseModel):
    id: str
    version_no: int
    status: str
    published_at: Optional[datetime] = None
    deprecated_at: Optional[datetime] = None


class PlaybookDetailOut(PlaybookOut):
    versions: List[PlaybookVersionSummary] = Field(default_factory=list)


class PlaybookVersionCreateRequest(BaseModel):
    change_note: str


class PlaybookVersionPublishResponse(BaseModel):
    playbook_version_id: str
    locked: bool
    published_at: datetime


class PlaybookRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    title: str
    severity_default: str
    risk_type_id: int
    logic_id: int
    is_active: bool

    @field_serializer("id", "risk_type_id", "logic_id", when_used="json")
    def _ids(self, v: int) -> str:
        return str_id(v)


class RiskTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name_cn: str
    name_en: Optional[str] = None
    category: str
    icon: Optional[str] = None

    @field_serializer("id", when_used="json")
    def _id(self, v: int) -> str:
        return str_id(v)


# ---------------------------------------------------------------------------
# Batches (S12)
# ---------------------------------------------------------------------------

class BatchCreateRequest(DocumentBatchCreateRequest):
    batch_name: Optional[str] = None


class BatchCreatedResponse(BaseModel):
    id: str
    status: str = "active"
    total: int


class BatchDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_name: Optional[str] = None
    owner_id: int
    total: int
    completed: int
    partial: int
    failed: int
    status: str
    sla_deadline: Optional[datetime] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    @field_serializer("id", "owner_id", when_used="json")
    def _ids(self, v: int) -> str:
        return str_id(v)


class BatchAbortRequest(BaseModel):
    reason: str = "user_abort"


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PageParams(BaseModel):
    page: int = 1
    page_size: int = 20

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Pagination(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool


# ---------------------------------------------------------------------------
# Response envelope
# ---------------------------------------------------------------------------

class ResponseEnvelope(BaseModel, Generic[T]):
    data: T
    request_id: str
    ts: datetime


class PaginatedEnvelope(BaseModel, Generic[T]):
    data: List[T]
    pagination: Pagination
    request_id: str
    ts: datetime


# ---------------------------------------------------------------------------
# Tenant context (used by services & infra)
# ---------------------------------------------------------------------------

class TenantContext(BaseModel):
    """Authenticated caller's identity, populated by `infra.auth.get_current_reviewer`."""

    reviewer_id: str
    tenant_id: str
    persona: str
    raw_token: Optional[str] = None
