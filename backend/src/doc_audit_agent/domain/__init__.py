"""Domain layer: shared enums used across models, schemas, and services.

Mirrors `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` §8.1–§8.7
and `docs/06_系统架构设计/data_model_spec-v1.0.md` §4.
"""

from enum import Enum


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PARSING = "parsing"
    PARSED = "parsed"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    REJECTED = "rejected"
    INJECTION_DETECTED = "injection_detected"  # terminal
    QUARANTINED = "quarantined"                # terminal
    PARSING_FAILED = "parsing_failed"          # retryable -> pending
    CANCELLED = "cancelled"                    # terminal


class DocumentUploadType(str, Enum):
    DRAG = "drag"
    CLICK = "click"
    EMAIL = "email"
    API = "api"
    WORD_ADDIN = "word_addin"


class R7Result(str, Enum):
    CLEAN = "clean"
    SUSPICIOUS = "suspicious"
    INJECTION_DETECTED = "injection_detected"
    TIMEOUT = "timeout"


class VirusResult(str, Enum):
    CLEAN = "clean"
    SUSPICIOUS = "suspicious"
    QUARANTINED = "quarantined"
    TIMEOUT = "timeout"


class ParseStepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class ParseTriggerReason(str, Enum):
    INITIAL = "initial"
    RETRY = "retry"
    MANUAL = "manual"


class ReviewStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    AWAITING_HUMAN = "awaiting_human"
    COMPLETED = "completed"
    ABORTED = "aborted"
    REVOKED = "revoked"  # terminal


class ReviewAbortReason(str, Enum):
    LAWYER_OFFLINE_24H_48H = "lawyer_offline_24h_48h"
    AGENT_FAILED = "agent_failed"
    USER_CANCELLED = "user_cancelled"
    TENANT_OFFBOARDED = "tenant_offboarded"


class RiskItemStatus(str, Enum):
    OPEN = "open"
    VIEWED = "viewed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EDITED = "edited"
    RECLASSIFIED = "reclassified"
    COMMENTED = "commented"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ReviewActionType(str, Enum):
    ACCEPT = "accept"
    EDIT = "edit"
    REJECT = "reject"
    COMMENT = "comment"
    RECLASSIFY = "reclassify"


class AgentStepType(str, Enum):
    PARSE_OCR = "parse_ocr"
    PARSE_SEGMENT = "parse_segment"
    PARSE_TABLE = "parse_table"
    PARSE_META = "parse_meta"
    REVIEW_RULE_MATCH = "review_rule_match"
    REVIEW_RISK_SCORE = "review_risk_score"
    REDLINE = "redline"
    CITE = "cite"
    VERDICT = "verdict"
    SAFETY_VIOLATION = "safety_violation"
    RESCORE = "rescore"


class AgentStepStatus(str, Enum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class AuditTraceType(str, Enum):
    REVIEW = "review"
    SIGN = "sign"
    UNDO = "undo"
    RECLASSIFY = "reclassify"


class AuditTraceStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class PlaybookStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"


class ExportFormat(str, Enum):
    PDF = "pdf"
    WORD = "word"
    EXCEL = "excel"
    JSON = "json"


class ExportStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    EXPIRED = "expired"


class NotificationType(str, Enum):
    HITL_TRIGGERED = "hitl_triggered"
    PARSE_COMPLETED = "parse_completed"
    PARSE_FAILED = "parse_failed"
    SIGN_COMPLETED = "sign_completed"
    SLA_WARNING = "sla_warning"


class NotificationStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    READ = "read"
    EXPIRED = "expired"


class NotificationRefType(str, Enum):
    DOCUMENT = "document"
    REVIEW_QUEUE = "review_queue"
    BATCH = "batch"


class SignatureMethod(str, Enum):
    PLATFORM_DIGITAL = "platform_digital"
    THIRD_PARTY_CA = "third_party_ca"


class ReviewerPersona(str, Enum):
    P_A = "p_a"  # 法务总监
    P_B = "p_b"  # 一线法务
    P_C = "p_c"  # 业务 owner
    P_D = "p_d"  # 合规 / 审计


class ReviewerStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    OFFBOARDED = "offboarded"


class ScannerType(str, Enum):
    R7_INJECTION = "r7_injection"
    R7_JAILBREAK = "r7_jailbreak"
    VIRUS = "virus"


class SecurityResult(str, Enum):
    CLEAN = "clean"
    SUSPICIOUS = "suspicious"
    INJECTION_DETECTED = "injection_detected"
    TIMEOUT = "timeout"


class ThreatCategory(str, Enum):
    JAILBREAK = "jailbreak"
    PROMPT_INJECTION = "prompt_injection"
    MALWARE_SIGN = "malware_sign"


class BatchStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABORTED = "aborted"
