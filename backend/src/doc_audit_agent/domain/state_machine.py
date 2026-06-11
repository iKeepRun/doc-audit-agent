"""4 state machines + illegal-transition guard.

Implements `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` §1 P-2
and `docs/03_业务问题建模/problem-statement-20260610.md` §4.2.
"""

from __future__ import annotations

from .enums import (
    DocumentStatus,
    PlaybookStatus,
    ReviewStatus,
    RiskItemStatus,
)
from .errors import (
    DocAuditError,
    EReclassifyInvalid,
    ESignAlreadyExists,
)

# ---------------------------------------------------------------------------
# 1) Document state machine
# ---------------------------------------------------------------------------
# Source: api_spec §S3 / boundary §8.1
# pending -> parsing -> parsed -> reviewing -> completed
# pending -> parsing -> parsing_failed -> pending  (retry)
# pending -> parsing -> cancelled  (terminal)
# pending -> parsing -> injection_detected  (terminal)
# pending -> parsing -> quarantined  (terminal)
# parsed -> rejected  (terminal)
# reviewing -> completed

DOCUMENT_TRANSITIONS: dict[str, set[str]] = {
    DocumentStatus.PENDING.value: {
        DocumentStatus.PARSING.value,
        DocumentStatus.CANCELLED.value,
    },
    DocumentStatus.PARSING.value: {
        DocumentStatus.PARSED.value,
        DocumentStatus.PARSING_FAILED.value,
        DocumentStatus.CANCELLED.value,
        DocumentStatus.INJECTION_DETECTED.value,
        DocumentStatus.QUARANTINED.value,
    },
    DocumentStatus.PARSING_FAILED.value: {
        DocumentStatus.PENDING.value,  # retry -> new ParseAttempt
    },
    DocumentStatus.PARSED.value: {
        DocumentStatus.REVIEWING.value,
        DocumentStatus.REJECTED.value,
    },
    DocumentStatus.REVIEWING.value: {
        DocumentStatus.COMPLETED.value,
        DocumentStatus.REJECTED.value,
    },
    # Terminal states
    DocumentStatus.COMPLETED.value: set(),
    DocumentStatus.REJECTED.value: set(),
    DocumentStatus.INJECTION_DETECTED.value: set(),
    DocumentStatus.QUARANTINED.value: set(),
    DocumentStatus.CANCELLED.value: set(),
}

DOCUMENT_TERMINAL: set[str] = {
    DocumentStatus.COMPLETED.value,
    DocumentStatus.REJECTED.value,
    DocumentStatus.INJECTION_DETECTED.value,
    DocumentStatus.QUARANTINED.value,
    DocumentStatus.CANCELLED.value,
}


# ---------------------------------------------------------------------------
# 2) Review state machine  (R-9: in_progress -> completed 快路径禁止)
# ---------------------------------------------------------------------------
# Source: boundary §8.1 + adr-0001 §3.1
# created -> in_progress -> awaiting_human -> in_progress (loop) -> completed
# in_progress -> aborted  (timeout)
# awaiting_human -> aborted  (timeout)
# any -> revoked  (terminal, user-initiated)
# completed / aborted / revoked = terminal

REVIEW_TRANSITIONS: dict[str, set[str]] = {
    # We treat "created" as a transient in-process state aliased to in_progress.
    "created": {
        ReviewStatus.IN_PROGRESS.value,
        ReviewStatus.ABORTED.value,
    },
    ReviewStatus.IN_PROGRESS.value: {
        ReviewStatus.AWAITING_HUMAN.value,
        ReviewStatus.ABORTED.value,
        ReviewStatus.REVOKED.value,
    },
    ReviewStatus.AWAITING_HUMAN.value: {
        ReviewStatus.IN_PROGRESS.value,  # loop: accept/edit -> continue
        ReviewStatus.COMPLETED.value,   # final sign path
        ReviewStatus.ABORTED.value,
        ReviewStatus.REVOKED.value,
    },
    # Terminal
    ReviewStatus.COMPLETED.value: set(),
    ReviewStatus.ABORTED.value: set(),
    ReviewStatus.REVOKED.value: set(),
}

REVIEW_TERMINAL: set[str] = {
    ReviewStatus.COMPLETED.value,
    ReviewStatus.ABORTED.value,
    ReviewStatus.REVOKED.value,
}


# ---------------------------------------------------------------------------
# 3) RiskItem state machine
# ---------------------------------------------------------------------------
# Source: boundary §8.1 + 03 §4.2
# open -> viewed -> accepted / rejected / edited / commented
# open -> reclassified (any time)
# accepted/rejected/edited/commented -> reclassified  (post-hoc reclassify)

RISK_ITEM_TRANSITIONS: dict[str, set[str]] = {
    RiskItemStatus.OPEN.value: {
        RiskItemStatus.VIEWED.value,
        RiskItemStatus.RECLASSIFIED.value,
    },
    RiskItemStatus.VIEWED.value: {
        RiskItemStatus.ACCEPTED.value,
        RiskItemStatus.REJECTED.value,
        RiskItemStatus.EDITED.value,
        RiskItemStatus.COMMENTED.value,
        RiskItemStatus.RECLASSIFIED.value,
    },
    # Once resolved, allow reclassify but not the other 4 actions.
    RiskItemStatus.ACCEPTED.value: {RiskItemStatus.RECLASSIFIED.value},
    RiskItemStatus.REJECTED.value: {RiskItemStatus.RECLASSIFIED.value},
    RiskItemStatus.EDITED.value: {RiskItemStatus.RECLASSIFIED.value},
    RiskItemStatus.COMMENTED.value: {RiskItemStatus.RECLASSIFIED.value},
    RiskItemStatus.RECLASSIFIED.value: {
        RiskItemStatus.ACCEPTED.value,
        RiskItemStatus.REJECTED.value,
        RiskItemStatus.EDITED.value,
        RiskItemStatus.COMMENTED.value,
        RiskItemStatus.RECLASSIFIED.value,
    },
}

RISK_ITEM_TERMINAL: set[str] = set()  # RiskItem has no terminal state in MVP


# ---------------------------------------------------------------------------
# 4) PlaybookVersion state machine
# ---------------------------------------------------------------------------
# Source: api_spec §S11 + boundary §8.1
# draft -> published -> deprecated
# R-8: published is logically locked (cannot edit, cannot re-publish)

PLAYBOOK_VERSION_TRANSITIONS: dict[str, set[str]] = {
    PlaybookStatus.DRAFT.value: {PlaybookStatus.PUBLISHED.value},
    PlaybookStatus.PUBLISHED.value: {PlaybookStatus.DEPRECATED.value},
    PlaybookStatus.DEPRECATED.value: set(),
}

PLAYBOOK_VERSION_TERMINAL: set[str] = {PlaybookStatus.DEPRECATED.value}


# ---------------------------------------------------------------------------
# Illegal-transition guard
# ---------------------------------------------------------------------------

ALL_MACHINES: dict[str, dict[str, set[str]]] = {
    "document": DOCUMENT_TRANSITIONS,
    "review": REVIEW_TRANSITIONS,
    "risk_item": RISK_ITEM_TRANSITIONS,
    "playbook_version": PLAYBOOK_VERSION_TRANSITIONS,
}


class IllegalStateTransition(DocAuditError):
    """Raised when a state transition is not in the legal-transition table."""

    code = "E_STATE_ILLEGAL_TRANSITION"
    http_status = 409

    def __init__(self, entity: str, from_state: str, to_state: str) -> None:
        super().__init__(
            f"{entity} 状态机非法迁移：{from_state} -> {to_state}",
            details={"entity": entity, "from": from_state, "to": to_state},
        )


def assert_can_transition(entity: str, from_state: str, to_state: str) -> None:
    """Raise IllegalStateTransition if the transition is not allowed.

    Unknown `entity` is a programming error and raises ValueError so it fails
    loud-and-fast in dev (rather than silently allowing the transition).
    """
    machine = ALL_MACHINES.get(entity)
    if machine is None:
        raise ValueError(f"Unknown state-machine entity: {entity!r}")
    allowed = machine.get(from_state, set())
    if to_state not in allowed:
        raise IllegalStateTransition(entity, from_state, to_state)


def is_terminal(entity: str, state: str) -> bool:
    terminal_sets = {
        "document": DOCUMENT_TERMINAL,
        "review": REVIEW_TERMINAL,
        "risk_item": RISK_ITEM_TERMINAL,
        "playbook_version": PLAYBOOK_VERSION_TERMINAL,
    }
    return state in terminal_sets.get(entity, set())


# ---------------------------------------------------------------------------
# Convenience: severity reclassification table (R-9: open -> accepted low only)
# ---------------------------------------------------------------------------

SEVERITY_RECLASSIFY_ALLOWED: dict[str, set[str]] = {
    "high": {"medium", "low"},
    "medium": {"high", "low"},
    "low": {"high", "medium"},
}


def assert_reclassify_severity_allowed(from_sev: str, to_sev: str) -> None:
    if from_sev == to_sev:
        return  # no-op is allowed
    if to_sev not in SEVERITY_RECLASSIFY_ALLOWED.get(from_sev, set()):
        raise EReclassifyInvalid(from_sev, to_sev)
