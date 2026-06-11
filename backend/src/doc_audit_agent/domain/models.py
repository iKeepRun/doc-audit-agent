"""SQLAlchemy ORM models.

Mirrors `docs/06_系统架构设计/data_model_spec-v1.0.md` §5 DDL (22 tables).
This is a faithful 1:1 transcription, adapted to SQLAlchemy 2.x typed Mapped[].

Notes:
- All primary keys are `BIGINT UNSIGNED`; we use SQLAlchemy `BigInteger` with
  `Integer` + `Identity()` so SQLite/Postgres both work.
- All `status` columns are `String(32)` (we enforce values at the application
  layer via `enums.py`, not via MySQL CHECK — SQLite ignores CHECK anyway).
- Multi-tenant tables carry a `tenant_id` column; queries in `services/`
  always add `WHERE tenant_id = :tenant`.
- Append-only tables (per R-3) are commented accordingly; the service layer
  refuses UPDATE/DELETE on them.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ---------------------------------------------------------------------------
# BigInteger SQLite shim
# ---------------------------------------------------------------------------
# SQLite's INTEGER PRIMARY KEY is the ROWID alias (auto-increment).
# BigInteger PRIMARY KEY in SQLite is NOT auto-increment, so inserts fail
# with "NOT NULL constraint failed: <table>.id". Production uses Postgres
# (true BigInteger) — see data_model_spec §1 D-1. We rebind BigInteger to
# its with_variant(Integer, "sqlite") form so the schema works on SQLite.
BigInteger = BigInteger().with_variant(Integer(), "sqlite")


class Base(DeclarativeBase):
    pass


# ===========================================================================
# Tier 1 — no FK dependencies
# ===========================================================================

class Reviewer(Base):
    __tablename__ = "reviewer"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    persona_role: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    __table_args__ = (
        UniqueConstraint("email", name="uk_email"),
        UniqueConstraint("tenant_id", "email", name="uk_tenant_email"),
        Index("idx_reviewer_status", "status"),
        Index("idx_persona", "persona_role"),
    )


class RiskType(Base):
    __tablename__ = "risk_type"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name_cn: Mapped[str] = mapped_column(String(128), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    icon: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Document(Base):
    __tablename__ = "document"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    uploaded_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    playbook_version_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    confidence_avg: Mapped[Optional[float]] = mapped_column(Numeric(4, 3), nullable=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="zh-CN")
    opt_in_train: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_in_train_approver_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index("idx_status_created", "status", "created_at"),
        Index("idx_uploaded_by", "uploaded_by", "created_at"),
    )


class Playbook(Base):
    __tablename__ = "playbook"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    current_version_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    hit_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_hit_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uk_tenant_name"),
        Index("idx_status", "tenant_id", "status"),
    )


class Batch(Base):
    __tablename__ = "batch"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    batch_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    owner_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    partial: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    playbook_version_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    sla_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# ===========================================================================
# Tier 2 — FK to Tier 1
# ===========================================================================

class DocumentUpload(Base):  # append-only
    __tablename__ = "document_upload"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    uploaded_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    entry_meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    client_ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    email_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    api_key_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    word_addin_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class SecurityScanReport(Base):  # append-only, 1:1 with document
    __tablename__ = "security_scan_report"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False, unique=True)
    r7_result: Mapped[str] = mapped_column(String(32), nullable=False)
    virus_result: Mapped[str] = mapped_column(String(32), nullable=False, default="clean")
    threat_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    threat_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scanner_version: Mapped[str] = mapped_column(String(32), nullable=False)
    scan_started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    scan_completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    scan_latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_signal_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class ParseAttempt(Base):  # append-only
    __tablename__ = "parse_attempt"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    step1_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    step2_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    step3_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    step4_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    step1_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    step2_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    step3_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    step4_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    trigger_reason: Mapped[str] = mapped_column(String(32), nullable=False, default="initial")
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("document_id", "attempt_no", name="uk_doc_attempt"),
    )


class Clause(Base):
    __tablename__ = "clause"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False)
    parse_attempt_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("parse_attempt.id"), nullable=False)
    clause_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_num: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    offset_start: Mapped[int] = mapped_column(Integer, nullable=False)
    offset_end: Mapped[int] = mapped_column(Integer, nullable=False)
    text_excerpt: Mapped[str] = mapped_column(String(1024), nullable=False)
    confidence: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False)
    clause_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="zh-CN")
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    risk_item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_risk_item_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    citation_anchors: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("document_id", "parse_attempt_id", "clause_index", name="uk_doc_attempt_index"),
        Index("idx_doc_current", "document_id", "is_current"),
        Index("idx_confidence_low", "document_id", "confidence"),
    )


class PlaybookVersion(Base):
    __tablename__ = "playbook_version"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    playbook_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("playbook.id"), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_playbook_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    change_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deprecated_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    deprecated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        UniqueConstraint("playbook_id", "version_no", name="uk_playbook_version"),
    )


class ReviewQueue(Base):
    __tablename__ = "review_queue"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    enqueued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    batch_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("batch.id"), nullable=True)
    assigned_to: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    sla_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    risk_predicted: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# ===========================================================================
# Tier 3
# ===========================================================================

class Rule(Base):
    __tablename__ = "rule"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    playbook_version_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("playbook_version.id"), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity_default: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    risk_type_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("risk_type.id"), nullable=False)
    logic_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    trigger_condition: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        UniqueConstraint("playbook_version_id", "rule_code", name="uk_version_code"),
    )


class RuleLogic(Base):
    __tablename__ = "rule_logic"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("rule.id"), nullable=False, unique=True)
    citations: Mapped[dict] = mapped_column(JSON, nullable=False)
    playbook_entry_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    reasoning_path: Mapped[dict] = mapped_column(JSON, nullable=False)
    law_references: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    precedent_references: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    confidence_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    template_version: Mapped[str] = mapped_column(String(32), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# ===========================================================================
# Tier 4
# ===========================================================================

class Review(Base):
    __tablename__ = "review"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False)
    playbook_version_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("playbook_version.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    current_reviewer_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("reviewer.id"), nullable=True)
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    sla_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    abort_reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class RiskItem(Base):
    __tablename__ = "risk_item"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("review.id"), nullable=False)
    clause_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("clause.id"), nullable=False)
    rule_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("rule.id"), nullable=False)
    risk_type_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("risk_type.id"), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    summary: Mapped[str] = mapped_column(String(256), nullable=False)
    suggestion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    agent_confidence: Mapped[Optional[float]] = mapped_column(Numeric(5, 4), nullable=True)
    signature: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    disclaimer_ack: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    reclassify_from: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    reclassify_to: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    reclassify_reason: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    reviewed_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_by_agent_step_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    viewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# ===========================================================================
# Tier 5
# ===========================================================================

class Citation(Base):
    __tablename__ = "citation"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    risk_item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("risk_item.id"), nullable=False)
    clause_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("clause.id"), nullable=False)
    offset_start: Mapped[int] = mapped_column(Integer, nullable=False)
    offset_length: Mapped[int] = mapped_column(Integer, nullable=False)
    context_before: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    context_after: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    highlight_color: Mapped[str] = mapped_column(String(16), nullable=False)
    snippet: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class AuditTrace(Base):  # append-only
    __tablename__ = "audit_trace"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("review.id"), nullable=False, unique=True)
    root_trace_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    span_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    langsmith_root_run_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class ReviewAction(Base):  # append-only
    __tablename__ = "review_action"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("review.id"), nullable=False)
    risk_item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("risk_item.id"), nullable=False)
    reviewer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reviewer.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    signature: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    disclaimer_ack: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    undo_window_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    reverted_from: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    payload_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    rule_logic_snapshot_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("review_id", "risk_item_id", "type", name="uk_review_risk_accept"),
    )


class SignatureRecord(Base):  # append-only
    __tablename__ = "signature_record"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    review_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("review.id"), nullable=False)
    reviewer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reviewer.id"), nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    signature_blob: Mapped[str] = mapped_column(Text, nullable=False)
    hash_of_document: Mapped[str] = mapped_column(String(64), nullable=False)
    hash_of_risk_items: Mapped[str] = mapped_column(String(64), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    disclaimer_ack: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("review_id", "reviewer_id", name="uk_review_reviewer"),
    )


class AgentStep(Base):  # append-only
    __tablename__ = "agent_step"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    audit_trace_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("audit_trace.id"), nullable=False)
    step_type: Mapped[str] = mapped_column(String(32), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    langsmith_trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payload_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class ExportTask(Base):
    __tablename__ = "export_task"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("document.id"), nullable=False)
    format: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    requested_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    file_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    file_size: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    file_hash_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Notification(Base):
    __tablename__ = "notification"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reviewer.id"), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    ref_type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    channel_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    channel_sms: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    channel_inapp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    channel_im: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


# Append-only marker — used by services to refuse UPDATE/DELETE
APPEND_ONLY_TABLES: frozenset[str] = frozenset({
    "document_upload",
    "security_scan_report",
    "parse_attempt",
    "review_action",
    "signature_record",
    "audit_trace",
    "agent_step",
})
