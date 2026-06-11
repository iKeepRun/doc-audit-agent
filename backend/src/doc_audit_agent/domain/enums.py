"""Backwards-compat shim — enums live in `domain/__init__.py`.

This module re-exports the shared enums so test fixtures and downstream
imports (`from doc_audit_agent.domain.enums import Severity`) keep working
without forcing callers to know about the package-level layout.

Mirrors `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` §8.1–§8.7.
"""

from . import (
    AgentStepStatus,
    AgentStepType,
    AuditTraceStatus,
    AuditTraceType,
    BatchStatus,
    DocumentStatus,
    DocumentUploadType,
    ExportFormat,
    ExportStatus,
    NotificationRefType,
    NotificationStatus,
    NotificationType,
    ParseStepStatus,
    ParseTriggerReason,
    PlaybookStatus,
    R7Result,
    ReviewAbortReason,
    ReviewActionType,
    ReviewerPersona,
    ReviewerStatus,
    ReviewStatus,
    RiskItemStatus,
    ScannerType,
    SecurityResult,
    Severity,
    SignatureMethod,
    ThreatCategory,
    VirusResult,
)

__all__ = [
    "AgentStepStatus",
    "AgentStepType",
    "AuditTraceStatus",
    "AuditTraceType",
    "BatchStatus",
    "DocumentStatus",
    "DocumentUploadType",
    "ExportFormat",
    "ExportStatus",
    "NotificationRefType",
    "NotificationStatus",
    "NotificationType",
    "ParseStepStatus",
    "ParseTriggerReason",
    "PlaybookStatus",
    "R7Result",
    "ReviewAbortReason",
    "ReviewActionType",
    "ReviewerPersona",
    "ReviewerStatus",
    "ReviewStatus",
    "RiskItemStatus",
    "ScannerType",
    "SecurityResult",
    "Severity",
    "SignatureMethod",
    "ThreatCategory",
    "VirusResult",
]
