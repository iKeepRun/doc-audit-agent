"""30+ business error codes per `docs/08_API规范/api_spec-v1.0.md` §4.

Each code carries:
  - code:        business error code (string), stable across versions
  - http_status: HTTP status code (4xx/5xx)
  - message:     human-readable explanation (Chinese, shown to the user)
  - internal_code: optional vendor / library code (for support / debugging)
"""

from __future__ import annotations

from typing import Any


class DocAuditError(Exception):
    """Base class for all domain errors.

    Renders to the unified error envelope (see api/shared.py).
    """

    code: str = "E_INTERNAL_UNKNOWN"
    http_status: int = 500
    internal_code: str = ""

    def __init__(
        self,
        message: str | None = None,
        *,
        internal_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.__class__.__doc__ or self.code
        if internal_code is not None:
            self.internal_code = internal_code
        self.details = details or {}
        super().__init__(self.message)

    def to_envelope(self, request_id: str, timestamp: str) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "http_status": self.http_status,
                "message": self.message,
                "internal_code": self.internal_code or self.code.lower(),
                "request_id": request_id,
                "timestamp": timestamp,
                "details": self.details,
            }
        }


# ---------------------------------------------------------------------------
# 4.1 Client input errors (HTTP 4xx)
# ---------------------------------------------------------------------------

class EFileTooLarge(DocAuditError):
    code = "E_FILE_TOO_LARGE"
    http_status = 413

    def __init__(self, byte_size: int, max_bytes: int) -> None:
        super().__init__(
            f"文件大小 {byte_size} 字节超过 {max_bytes} 字节（50 MB）限制",
            details={"byte_size": byte_size, "max_bytes": max_bytes},
        )


class EFormatUnsupported(DocAuditError):
    code = "E_FORMAT_UNSUPPORTED"
    http_status = 415

    def __init__(self, mime_type: str, allowed: list[str]) -> None:
        super().__init__(
            f"文件类型 {mime_type!r} 不在白名单内",
            details={"mime_type": mime_type, "allowed": allowed},
        )


class EUploadInterrupted(DocAuditError):
    code = "E_UPLOAD_INTERRUPTED"
    http_status = 408

    def __init__(self, document_id: str | None = None) -> None:
        super().__init__("上传中断，可断点续传", details={"document_id": document_id})


class EOCRConfidenceTooLow(DocAuditError):
    code = "E_OCR_CONFIDENCE_TOO_LOW"
    http_status = 422

    def __init__(self, confidence: float, threshold: float = 0.6) -> None:
        super().__init__(
            f"OCR 置信度 {confidence:.2f} 低于阈值 {threshold:.2f}，请确认是否继续",
            details={"confidence": confidence, "threshold": threshold},
        )


class EDuplicateSha256(DocAuditError):
    code = "E_DUPLICATE_SHA256"
    http_status = 409

    def __init__(self, sha256: str, existing_document_id: str) -> None:
        super().__init__(
            "文件 SHA-256 已存在；可复用或新建",
            details={"sha256": sha256, "existing_document_id": existing_document_id},
        )


class EBatchPartialFailure(DocAuditError):
    code = "E_BATCH_PARTIAL_FAILURE"
    http_status = 207

    def __init__(self, batch_id: str, succeeded: int, failed: int) -> None:
        super().__init__(
            f"批量任务 {batch_id} 部分失败：成功 {succeeded}，失败 {failed}",
            details={"batch_id": batch_id, "succeeded": succeeded, "failed": failed},
        )


class EValidationRequired(DocAuditError):
    code = "E_VALIDATION_REQUIRED"
    http_status = 422

    def __init__(self, fields: list[str]) -> None:
        super().__init__(
            f"必填字段缺失：{', '.join(fields)}",
            details={"fields": fields},
        )


class EValidationIncomplete(DocAuditError):
    code = "E_VALIDATION_INCOMPLETE"
    http_status = 422

    def __init__(self, entity: str, missing: list[str]) -> None:
        super().__init__(
            f"{entity} 规则未填完整：{', '.join(missing)}",
            details={"entity": entity, "missing": missing},
        )


class EReclassifyReasonTooShort(DocAuditError):
    code = "E_RECLASSIFY_REASON_TOO_SHORT"
    http_status = 422

    def __init__(self, actual_length: int, min_length: int = 10) -> None:
        super().__init__(
            f"Reclassify 理由过短（{actual_length} 字），至少需 {min_length} 字",
            details={"actual_length": actual_length, "min_length": min_length},
        )


# ---------------------------------------------------------------------------
# 4.2 Permission errors
# ---------------------------------------------------------------------------

class EPermTenantMismatch(DocAuditError):
    code = "E_PERM_TENANT_MISMATCH"
    http_status = 401

    def __init__(self, jwt_tenant: str | None = None, header_tenant: str | None = None) -> None:
        super().__init__(
            "X-Tenant-Id 与 JWT 中的租户不匹配",
            details={"jwt_tenant": jwt_tenant, "header_tenant": header_tenant},
        )


class EPermPlaybookLocked(DocAuditError):
    code = "E_PERM_PLAYBOOK_LOCKED"
    http_status = 422

    def __init__(self, playbook_version_id: str) -> None:
        super().__init__(
            f"Playbook 版本 {playbook_version_id} 已发布（locked=true），不可再编辑",
            details={"playbook_version_id": playbook_version_id},
        )


class EPermRoleInsufficient(DocAuditError):
    code = "E_PERM_ROLE_INSUFFICIENT"
    http_status = 403

    def __init__(self, required: list[str], actual: str | None) -> None:
        super().__init__(
            f"权限不足：需要 {', '.join(required)}，当前 {actual}",
            details={"required": required, "actual": actual},
        )


# ---------------------------------------------------------------------------
# 4.3 State machine illegal transitions
# ---------------------------------------------------------------------------

class EStateHitlRequired(DocAuditError):
    code = "E_STATE_HITL_REQUIRED"
    http_status = 409

    def __init__(self, severity: str) -> None:
        super().__init__(
            f"严重度 {severity} 必须先经过人工复核 (HITL) 才能 Accept",
            details={"severity": severity},
        )


class EHitlRequired(DocAuditError):
    """Per api_spec §4.6: E_HITL_REQUIRED (422) — R-9 semantic guard.

    Distinct from EStateHitlRequired (409, state machine) — this is the
    semantic guard raised before state-machine check, by validators and
    test fixtures.
    """
    code = "E_HITL_REQUIRED"
    http_status = 422

    def __init__(self, severity: str) -> None:
        super().__init__(
            f"severity={severity} 的 RiskItem 必须先经过人工审核 (HITL)，不可自动 accept",
            details={"severity": severity},
        )


class EStateNotViewed(DocAuditError):
    code = "E_STATE_NOT_VIEWED"
    http_status = 409

    def __init__(self, risk_item_id: str) -> None:
        super().__init__(
            f"RiskItem {risk_item_id} 尚未 viewed，Accept 前必须先查看",
            details={"risk_item_id": risk_item_id},
        )


class EStateParseNotFailed(DocAuditError):
    code = "E_STATE_PARSE_NOT_FAILED"
    http_status = 409

    def __init__(self, current_status: str) -> None:
        super().__init__(
            f"当前状态 {current_status} 不是 parsing_failed，无法重试",
            details={"current_status": current_status},
        )


class EAlreadyAccepted(DocAuditError):
    code = "E_ALREADY_ACCEPTED"
    http_status = 409

    def __init__(self, review_id: str, risk_item_id: str) -> None:
        super().__init__(
            f"RiskItem {risk_item_id} 在 Review {review_id} 中已 Accept，不能重复",
            details={"review_id": review_id, "risk_item_id": risk_item_id},
        )


class ESignAlreadyExists(DocAuditError):
    code = "E_SIGN_ALREADY_EXISTS"
    http_status = 409

    def __init__(self, review_id: str) -> None:
        super().__init__(
            f"Review {review_id} 已存在签章记录（C-SIG-4 防双签）",
            details={"review_id": review_id},
        )


class EReviewNotAwaitingHuman(DocAuditError):
    code = "E_REVIEW_NOT_AWAITING_HUMAN"
    http_status = 409

    def __init__(self, current_status: str) -> None:
        super().__init__(
            f"Review 当前状态 {current_status}，终签必须在 awaiting_human 状态进行",
            details={"current_status": current_status},
        )


# ---------------------------------------------------------------------------
# 4.4 Resource not found
# ---------------------------------------------------------------------------

class ENotFoundDocument(DocAuditError):
    code = "E_NOT_FOUND_DOCUMENT"
    http_status = 404

    def __init__(self, document_id: str) -> None:
        super().__init__(f"文档 {document_id} 不存在", details={"document_id": document_id})


class ENotFoundReview(DocAuditError):
    code = "E_NOT_FOUND_REVIEW"
    http_status = 404

    def __init__(self, review_id: str) -> None:
        super().__init__(f"Review {review_id} 不存在", details={"review_id": review_id})


class ENotFoundRiskItem(DocAuditError):
    code = "E_NOT_FOUND_RISK_ITEM"
    http_status = 404

    def __init__(self, risk_item_id: str) -> None:
        super().__init__(f"RiskItem {risk_item_id} 不存在", details={"risk_item_id": risk_item_id})


class ENotFoundPlaybook(DocAuditError):
    code = "E_NOT_FOUND_PLAYBOOK"
    http_status = 404

    def __init__(self, playbook_id: str) -> None:
        super().__init__(f"Playbook {playbook_id} 不存在", details={"playbook_id": playbook_id})


class ENotFoundUser(DocAuditError):
    code = "E_NOT_FOUND_USER"
    http_status = 404

    def __init__(self, reviewer_id: str) -> None:
        super().__init__(f"Reviewer {reviewer_id} 不存在", details={"reviewer_id": reviewer_id})


# ---------------------------------------------------------------------------
# 4.5 Recoverable business errors (HTTP 5xx)
# ---------------------------------------------------------------------------

class ELLMTimeout(DocAuditError):
    code = "E_LLM_TIMEOUT"
    http_status = 500

    def __init__(self, attempts: int = 3, timeout_s: int = 60) -> None:
        super().__init__(
            f"LLM 服务响应超时（连续 {attempts} 次，每次 {timeout_s}s）",
            details={"attempts": attempts, "timeout_s": timeout_s},
        )


class EToolFailed(DocAuditError):
    code = "E_TOOL_FAILED"
    http_status = 500

    def __init__(self, tool: str, internal_code: str = "") -> None:
        super().__init__(
            f"工具 {tool} 调用失败",
            details={"tool": tool},
            internal_code=internal_code,
        )


class EParseAgentSecondaryFailed(DocAuditError):
    code = "E_PARSE_AGENT_SECONDARY_FAILED"
    http_status = 500
    internal_code = "parse_agent_secondary"


class EParseOCRUnreadable(DocAuditError):
    code = "E_PARSE_OCR_UNREADABLE"
    http_status = 500
    internal_code = "parse_ocr_unreadable"


class EParseTableCorrupted(DocAuditError):
    code = "E_PARSE_TABLE_CORRUPTED"
    http_status = 500
    internal_code = "parse_table_corrupted"


class EParseTimeout(DocAuditError):
    code = "E_PARSE_TIMEOUT"
    http_status = 500
    internal_code = "parse_timeout"

    def __init__(self, elapsed_s: int, max_s: int = 600) -> None:
        super().__init__(
            f"解析耗时 {elapsed_s}s 超过上限 {max_s}s",
            details={"elapsed_s": elapsed_s, "max_s": max_s},
        )


class ENetwork3rdParty(DocAuditError):
    code = "E_NETWORK_3RD_PARTY"
    http_status = 502
    internal_code = "upstream_5xx"

    def __init__(self, provider: str) -> None:
        super().__init__(f"第三方服务 {provider} 不可达", details={"provider": provider})


class EDataInconsistent(DocAuditError):
    code = "E_DATA_INCONSISTENT"
    http_status = 409

    def __init__(self, entity: str, field: str) -> None:
        super().__init__(
            f"{entity}.{field} 与已存储值不一致",
            details={"entity": entity, "field": field},
        )


class EQuotaExhausted(DocAuditError):
    code = "E_QUOTA_EXHAUSTED"
    http_status = 429

    def __init__(self, resource: str) -> None:
        super().__init__(f"配额已用尽：{resource}", details={"resource": resource})


class EUserCancelled(DocAuditError):
    code = "E_USER_CANCELLED"
    http_status = 499


class ELawyerHITLTimeout(DocAuditError):
    code = "E_LAWYER_HITL_TIMEOUT"
    http_status = 503

    def __init__(self, review_id: str, hours: int) -> None:
        super().__init__(
            f"Review {review_id} 律师 {hours}h 未响应，已自动 aborted",
            details={"review_id": review_id, "hours": hours},
        )


# ---------------------------------------------------------------------------
# 4.6 Unrecoverable business errors (HTTP 422)
# ---------------------------------------------------------------------------

class EPromptInjectionDetected(DocAuditError):
    code = "E_PROMPT_INJECTION_DETECTED"
    http_status = 422

    def __init__(self, threat_hash: str | None = None) -> None:
        super().__init__(
            "检测到 Prompt Injection 攻击；只存威胁指纹，不存原文（R-7）",
            details={"threat_hash": threat_hash},
        )


class EVirusDetected(DocAuditError):
    code = "E_VIRUS_DETECTED"
    http_status = 422

    def __init__(self, threat_hash: str | None = None) -> None:
        super().__init__(
            "检测到病毒特征，文件已隔离",
            details={"threat_hash": threat_hash},
        )


class ECitationRequired(DocAuditError):
    code = "E_CITATION_REQUIRED"
    http_status = 422

    def __init__(self, risk_item_id: str) -> None:
        super().__init__(
            f"RiskItem {risk_item_id} 缺少 Citation（R-1 强制引用）",
            details={"risk_item_id": risk_item_id},
        )


class EDisclaimerRequired(DocAuditError):
    code = "E_DISCLAIMER_REQUIRED"
    http_status = 422


class ESignatureRequired(DocAuditError):
    code = "E_SIGNATURE_REQUIRED"
    http_status = 422


class EHashMismatch(DocAuditError):
    code = "E_HASH_MISMATCH"
    http_status = 422

    def __init__(self, expected: str, actual: str) -> None:
        super().__init__(
            "终签时文档 hash 与上传时不一致（EX-9 防御）",
            details={"expected": expected, "actual": actual},
        )


# ---------------------------------------------------------------------------
# 4.7 State machine errors (HTTP 4xx)
# ---------------------------------------------------------------------------

class EIncompleteRiskItems(DocAuditError):
    code = "E_INCOMPLETE_RISK_ITEMS"
    http_status = 409

    def __init__(self, open_count: int) -> None:
        super().__init__(
            f"还有 {open_count} 个 RiskItem 未 closed，无法终签",
            details={"open_count": open_count},
        )


class EFinalSignDisagreement(DocAuditError):
    code = "E_FINAL_SIGN_DISAGREEMENT"
    http_status = 409


class EReclassifyInvalid(DocAuditError):
    code = "E_RECLASSIFY_INVALID"
    http_status = 409

    def __init__(self, from_sev: str, to_sev: str) -> None:
        super().__init__(
            f"严重度变更非法：{from_sev} -> {to_sev}",
            details={"from": from_sev, "to": to_sev},
        )


class EUndoWindowExpired(DocAuditError):
    code = "E_UNDO_WINDOW_EXPIRED"
    http_status = 409

    def __init__(self, expired_seconds: int) -> None:
        super().__init__(
            f"撤销窗已过期 {expired_seconds}s（EX-2 撤销窗 30s）",
            details={"expired_seconds": expired_seconds},
        )


# ---------------------------------------------------------------------------
# 4.8 Server-side internal errors
# ---------------------------------------------------------------------------

class EInternalTraceWriteFailed(DocAuditError):
    code = "E_INTERNAL_TRACE_WRITE_FAILED"
    http_status = 500


class EInternalDBError(DocAuditError):
    code = "E_INTERNAL_DB_ERROR"
    http_status = 500


class EInternalUpstreamError(DocAuditError):
    code = "E_INTERNAL_UPSTREAM_ERROR"
    http_status = 502


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ERROR_REGISTRY: dict[str, type[DocAuditError]] = {
    cls.code: cls
    for cls in (
        # 4.1
        EFileTooLarge, EFormatUnsupported, EUploadInterrupted,
        EOCRConfidenceTooLow, EDuplicateSha256, EBatchPartialFailure,
        EValidationRequired, EValidationIncomplete, EReclassifyReasonTooShort,
        # 4.2
        EPermTenantMismatch, EPermPlaybookLocked, EPermRoleInsufficient,
        # 4.3
        EStateHitlRequired, EStateNotViewed, EStateParseNotFailed,
        EAlreadyAccepted, ESignAlreadyExists, EReviewNotAwaitingHuman,
        # 4.4
        ENotFoundDocument, ENotFoundReview, ENotFoundRiskItem,
        ENotFoundPlaybook, ENotFoundUser,
        # 4.5
        ELLMTimeout, EToolFailed, EParseAgentSecondaryFailed,
        EParseOCRUnreadable, EParseTableCorrupted, EParseTimeout,
        ENetwork3rdParty, EDataInconsistent, EQuotaExhausted,
        EUserCancelled, ELawyerHITLTimeout,
        # 4.6
        EPromptInjectionDetected, EVirusDetected, ECitationRequired,
        EDisclaimerRequired, ESignatureRequired, EHashMismatch,
        # 4.7
        EIncompleteRiskItems, EFinalSignDisagreement,
        EReclassifyInvalid, EUndoWindowExpired,
        # 4.8
        EInternalTraceWriteFailed, EInternalDBError, EInternalUpstreamError,
    )
}


def raise_error(exc_class: type[DocAuditError], *args: Any, **kwargs: Any) -> None:
    """Raise a domain error by class. Convenience for service-layer code."""
    raise exc_class(*args, **kwargs)


# ---------------------------------------------------------------------------
# Backwards-compat constants (UPPER_SNAKE_CASE) — used by tests / fixtures
# ---------------------------------------------------------------------------
# Tests and external fixtures may `from doc_audit_agent.domain.errors import
# E_ALREADY_ACCEPTED`. The canonical names are PascalCase classes (above); the
# constants below map the UPPER_SNAKE_CASE business code to the class for
# ergonomic use: `raise E_ALREADY_ACCEPTED(risk_item_id=...)`.

E_FILE_TOO_LARGE = EFileTooLarge
E_FORMAT_UNSUPPORTED = EFormatUnsupported
E_UPLOAD_INTERRUPTED = EUploadInterrupted
E_OCR_CONFIDENCE_TOO_LOW = EOCRConfidenceTooLow
E_DUPLICATE_SHA256 = EDuplicateSha256
E_BATCH_PARTIAL_FAILURE = EBatchPartialFailure
E_VALIDATION_REQUIRED = EValidationRequired
E_VALIDATION_INCOMPLETE = EValidationIncomplete
E_RECLASSIFY_REASON_TOO_SHORT = EReclassifyReasonTooShort
E_PERM_TENANT_MISMATCH = EPermTenantMismatch
E_PERM_PLAYBOOK_LOCKED = EPermPlaybookLocked
E_PERM_ROLE_INSUFFICIENT = EPermRoleInsufficient
E_STATE_HITL_REQUIRED = EStateHitlRequired
E_HITL_REQUIRED = EHitlRequired
E_STATE_NOT_VIEWED = EStateNotViewed
E_STATE_PARSE_NOT_FAILED = EStateParseNotFailed
E_ALREADY_ACCEPTED = EAlreadyAccepted
E_SIGN_ALREADY_EXISTS = ESignAlreadyExists
E_REVIEW_NOT_AWAITING_HUMAN = EReviewNotAwaitingHuman
E_NOT_FOUND_DOCUMENT = ENotFoundDocument
E_NOT_FOUND_REVIEW = ENotFoundReview
E_NOT_FOUND_RISK_ITEM = ENotFoundRiskItem
E_NOT_FOUND_PLAYBOOK = ENotFoundPlaybook
E_NOT_FOUND_USER = ENotFoundUser
E_LLM_TIMEOUT = ELLMTimeout
E_TOOL_FAILED = EToolFailed
E_PARSE_AGENT_SECONDARY_FAILED = EParseAgentSecondaryFailed
E_PARSE_OCR_UNREADABLE = EParseOCRUnreadable
E_PARSE_TABLE_CORRUPTED = EParseTableCorrupted
E_PARSE_TIMEOUT = EParseTimeout
E_NETWORK_3RD_PARTY = ENetwork3rdParty
E_DATA_INCONSISTENT = EDataInconsistent
E_QUOTA_EXHAUSTED = EQuotaExhausted
E_USER_CANCELLED = EUserCancelled
E_LAWYER_HITL_TIMEOUT = ELawyerHITLTimeout
E_PROMPT_INJECTION_DETECTED = EPromptInjectionDetected
E_VIRUS_DETECTED = EVirusDetected
E_CITATION_REQUIRED = ECitationRequired
E_DISCLAIMER_REQUIRED = EDisclaimerRequired
E_SIGNATURE_REQUIRED = ESignatureRequired
E_HASH_MISMATCH = EHashMismatch
E_INCOMPLETE_RISK_ITEMS = EIncompleteRiskItems
E_FINAL_SIGN_DISAGREEMENT = EFinalSignDisagreement
E_RECLASSIFY_INVALID = EReclassifyInvalid
E_UNDO_WINDOW_EXPIRED = EUndoWindowExpired
E_INTERNAL_TRACE_WRITE_FAILED = EInternalTraceWriteFailed
E_INTERNAL_DB_ERROR = EInternalDBError
E_INTERNAL_UPSTREAM_ERROR = EInternalUpstreamError
E_INTERNAL_UNKNOWN = DocAuditError


# ---------------------------------------------------------------------------
# Re-export state-machine error (defined in state_machine.py) for ergonomic
# `from doc_audit_agent.domain.errors import IllegalStateTransition`.
# ---------------------------------------------------------------------------
from .state_machine import IllegalStateTransition  # noqa: E402, F401
