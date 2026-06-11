"""Issue Service: list / detail / view / 5 actions / reclassify / undo / rule logic.

Enforces R-1, R-3, R-4, R-5, R-6, R-7, R-9.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    ReviewActionType,
    ReviewerPersona,
    RiskItemStatus,
    Severity,
)
from ..domain.errors import (
    ECitationRequired,
    EDisclaimerRequired,
    ENotFoundRiskItem,
    ESignatureRequired,
    EStateHitlRequired,
    EStateNotViewed,
    EAlreadyAccepted,
    EReclassifyReasonTooShort,
    EReclassifyInvalid,
    EUndoWindowExpired,
)
from ..domain.models import (
    Citation,
    ReviewAction,
    RiskItem,
    Rule,
    RuleLogic,
)
from ..domain.schemas import (
    ReclassifyRequest,
    ReclassifyResponse,
    ReviewActionRequest,
    ReviewActionResponse,
    RuleLogicOut,
)
from ..domain.state_machine import (
    assert_can_transition,
    assert_reclassify_severity_allowed,
)

logger = logging.getLogger(__name__)

UNDO_WINDOW_SECONDS = 30  # 04 EX-2
RECLASSIFY_REASON_MIN = 10  # 03 EX-5


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _load_risk_item(
    session: AsyncSession, risk_item_id: int, tenant_id: str
) -> RiskItem:
    item = (
        await session.execute(
            select(RiskItem).where(
                RiskItem.id == risk_item_id,
                RiskItem.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise ENotFoundRiskItem(str(risk_item_id))
    return item


# ---------------------------------------------------------------------------
# List (S7-1)
# ---------------------------------------------------------------------------

async def list_risk_items(
    session: AsyncSession,
    review_id: int,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
    severity: Optional[list[str]] = None,
    status: Optional[list[str]] = None,
) -> tuple[list[dict], int]:
    base = select(RiskItem).where(
        RiskItem.review_id == review_id,
        RiskItem.tenant_id == tenant_id,
    )
    if severity:
        base = base.where(RiskItem.severity.in_(severity))
    if status:
        base = base.where(RiskItem.status.in_(status))
    total = (
        await session.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            base.order_by(desc(RiskItem.severity), RiskItem.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items: list[dict] = []
    for r in rows:
        citation_count = (
            await session.execute(
                select(func.count(Citation.id)).where(Citation.risk_item_id == r.id)
            )
        ).scalar_one() or 0
        items.append(
            {
                "id": str(r.id),
                "review_id": str(r.review_id),
                "clause_id": str(r.clause_id),
                "clause_index": int(r.clause_id),  # best-effort; real impl joins clause
                "rule_id": str(r.rule_id),
                "rule_title": None,
                "risk_type_id": str(r.risk_type_id),
                "risk_type_label": None,
                "severity": r.severity,
                "status": r.status,
                "summary": r.summary,
                "suggestion": r.suggestion,
                "agent_confidence": float(r.agent_confidence) if r.agent_confidence is not None else None,
                "viewed_at": r.viewed_at.isoformat() if r.viewed_at else None,
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
                "citation_count": int(citation_count),
            }
        )
    return items, int(total or 0)


# ---------------------------------------------------------------------------
# Detail (S7-2)
# ---------------------------------------------------------------------------

async def get_risk_item(
    session: AsyncSession, risk_item_id: int, tenant_id: str
) -> dict:
    r = await _load_risk_item(session, risk_item_id, tenant_id)
    return {
        "id": str(r.id),
        "review_id": str(r.review_id),
        "clause_id": str(r.clause_id),
        "rule_id": str(r.rule_id),
        "risk_type_id": str(r.risk_type_id),
        "severity": r.severity,
        "status": r.status,
        "summary": r.summary,
        "suggestion": r.suggestion,
        "agent_confidence": float(r.agent_confidence) if r.agent_confidence is not None else None,
        "signature": r.signature,
        "disclaimer_ack": r.disclaimer_ack,
        "reclassify_from": r.reclassify_from,
        "reclassify_to": r.reclassify_to,
        "reclassify_reason": r.reclassify_reason,
        "viewed_at": r.viewed_at.isoformat() if r.viewed_at else None,
        "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
        "reviewed_by": str(r.reviewed_by) if r.reviewed_by else None,
    }


# ---------------------------------------------------------------------------
# View (S7-3)
# ---------------------------------------------------------------------------

async def mark_viewed(
    session: AsyncSession,
    risk_item_id: int,
    tenant_id: str,
    reviewer_id: int,
) -> None:
    r = await _load_risk_item(session, risk_item_id, tenant_id)
    if r.status == RiskItemStatus.OPEN.value:
        assert_can_transition("risk_item", r.status, RiskItemStatus.VIEWED.value)
        r.status = RiskItemStatus.VIEWED.value
        r.viewed_at = datetime.utcnow()
        r.reviewed_by = reviewer_id
        await session.commit()


# ---------------------------------------------------------------------------
# 5 actions (S7-4)
# ---------------------------------------------------------------------------

async def submit_action(
    session: AsyncSession,
    risk_item_id: int,
    payload: ReviewActionRequest,
    tenant_id: str,
    reviewer_id: int,
) -> ReviewActionResponse:
    """Accept / Edit / Reject / Comment in one envelope (api_spec §S7-4).

    04 C-1: this is ONE call, not three.
    """
    r = await _load_risk_item(session, risk_item_id, tenant_id)

    # R-1: require citation snapshot for accept
    if payload.type == ReviewActionType.ACCEPT.value and not payload.rule_logic_snapshot_hash:
        raise ECitationRequired(str(r.id))

    # R-4: accept/edit/reject require signature + disclaimer_ack=true
    if payload.type in {
        ReviewActionType.ACCEPT.value,
        ReviewActionType.EDIT.value,
        ReviewActionType.REJECT.value,
    }:
        if not payload.signature or payload.signature == "n/a":
            raise ESignatureRequired()
        if not payload.disclaimer_ack:
            raise EDisclaimerRequired()

    # R-4: must be viewed before accepting/editing/rejecting
    if (
        payload.type in {ReviewActionType.ACCEPT.value, ReviewActionType.EDIT.value, ReviewActionType.REJECT.value}
        and r.status == RiskItemStatus.OPEN.value
    ):
        raise EStateNotViewed(str(r.id))

    # R-9: open -> accepted low-only check
    if (
        payload.type == ReviewActionType.ACCEPT.value
        and r.severity != Severity.LOW.value
    ):
        raise EStateHitlRequired(r.severity)

    # Duplicate accept / edit / reject
    new_status_map = {
        ReviewActionType.ACCEPT.value: RiskItemStatus.ACCEPTED.value,
        ReviewActionType.EDIT.value: RiskItemStatus.EDITED.value,
        ReviewActionType.REJECT.value: RiskItemStatus.REJECTED.value,
        ReviewActionType.COMMENT.value: RiskItemStatus.COMMENTED.value,
    }
    target_status = new_status_map[payload.type]
    assert_can_transition("risk_item", r.status, target_status)

    # Duplicate guard
    if payload.type == ReviewActionType.ACCEPT.value and r.status == RiskItemStatus.ACCEPTED.value:
        raise EAlreadyAccepted(str(r.review_id), str(r.id))

    # Apply state change
    r.status = target_status
    r.reviewed_by = reviewer_id
    if payload.type in {ReviewActionType.ACCEPT.value, ReviewActionType.EDIT.value, ReviewActionType.REJECT.value}:
        r.signature = payload.signature
        r.disclaimer_ack = "true" if payload.disclaimer_ack else "false"
        r.resolved_at = datetime.utcnow()
    if r.viewed_at is None:
        r.viewed_at = datetime.utcnow()

    # Append ReviewAction (R-3 append-only audit row)
    undo_expires = (
        datetime.utcnow() + timedelta(seconds=UNDO_WINDOW_SECONDS)
        if payload.type in {ReviewActionType.ACCEPT.value, ReviewActionType.EDIT.value, ReviewActionType.REJECT.value}
        else None
    )

    action_payload: dict = {"type": payload.type}
    if payload.edited_text:
        action_payload["edited_text"] = payload.edited_text
    if payload.annotation:
        action_payload["annotation"] = payload.annotation
    if payload.reason:
        action_payload["reason"] = payload.reason
    if payload.text:
        action_payload["text"] = payload.text

    action = ReviewAction(
        review_id=r.review_id,
        risk_item_id=r.id,
        reviewer_id=reviewer_id,
        type=payload.type,
        signature=payload.signature,
        disclaimer_ack=payload.disclaimer_ack,
        undo_window_expires_at=undo_expires,
        payload_json=action_payload,
        rule_logic_snapshot_hash=payload.rule_logic_snapshot_hash,
        tenant_id=tenant_id,
    )
    session.add(action)
    await session.commit()

    return ReviewActionResponse(
        review_action_id=str(action.id),
        risk_item_id=str(r.id),
        type=payload.type,
        reviewer_id=str(reviewer_id),
        created_at=action.created_at,
        undo_window_expires_at=undo_expires or action.created_at,
    )


# ---------------------------------------------------------------------------
# Reclassify (S7-5) — independent endpoint, R-9 not in interrupt
# ---------------------------------------------------------------------------

async def reclassify(
    session: AsyncSession,
    risk_item_id: int,
    payload: ReclassifyRequest,
    tenant_id: str,
) -> ReclassifyResponse:
    if len(payload.reason) < RECLASSIFY_REASON_MIN:
        raise EReclassifyReasonTooShort(len(payload.reason), RECLASSIFY_REASON_MIN)
    assert_reclassify_severity_allowed(payload.from_severity, payload.to_severity)

    r = await _load_risk_item(session, risk_item_id, tenant_id)
    old = r.severity
    r.reclassify_from = old
    r.reclassify_to = payload.to_severity
    r.reclassify_reason = payload.reason
    r.severity = payload.to_severity
    r.status = RiskItemStatus.RECLASSIFIED.value
    r.updated_at = datetime.utcnow()

    # Append a ReviewAction (append-only) for R-3
    action = ReviewAction(
        review_id=r.review_id,
        risk_item_id=r.id,
        reviewer_id=0,  # filled by caller via header in real flow
        type=ReviewActionType.RECLASSIFY.value,
        signature=None,
        disclaimer_ack=False,
        payload_json={
            "from": old,
            "to": payload.to_severity,
            "reason": payload.reason,
        },
        tenant_id=tenant_id,
    )
    session.add(action)
    await session.commit()

    return ReclassifyResponse(
        risk_item_id=str(r.id),
        old_severity=old,
        new_severity=r.severity,
        reclassify_at=datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Undo (S7-6) — 30-second window
# ---------------------------------------------------------------------------

async def undo_action(
    session: AsyncSession,
    risk_item_id: int,
    reason: str,
    tenant_id: str,
) -> None:
    r = await _load_risk_item(session, risk_item_id, tenant_id)

    last_action = (
        await session.execute(
            select(ReviewAction)
            .where(
                ReviewAction.risk_item_id == r.id,
                ReviewAction.tenant_id == tenant_id,
            )
            .order_by(desc(ReviewAction.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    if last_action is None or last_action.undo_window_expires_at is None:
        raise EUndoWindowExpired(UNDO_WINDOW_SECONDS)
    if datetime.utcnow() > last_action.undo_window_expires_at:
        raise EUndoWindowExpired(UNDO_WINDOW_SECONDS)

    # Revert status to viewed
    r.status = RiskItemStatus.VIEWED.value
    r.resolved_at = None
    r.signature = None
    r.disclaimer_ack = None
    r.updated_at = datetime.utcnow()
    await session.commit()


# ---------------------------------------------------------------------------
# Rule Logic (S8-1)
# ---------------------------------------------------------------------------

async def get_rule_logic(
    session: AsyncSession,
    risk_item_id: int,
    tenant_id: str,
) -> RuleLogicOut:
    r = await _load_risk_item(session, risk_item_id, tenant_id)
    logic = (
        await session.execute(
            select(RuleLogic).where(RuleLogic.rule_id == r.rule_id)
        )
    ).scalar_one_or_none()

    if logic is None:
        return RuleLogicOut(
            rule_id=str(r.rule_id),
            citations=[],
            playbook_entry_ref="",
            reasoning_path=[],
            law_references=[],
            template_version="rule-logic-tpl-v2.4",
        )

    return RuleLogicOut(
        rule_id=str(r.rule_id),
        citations=json.loads(logic.citations) if isinstance(logic.citations, str) else logic.citations,
        playbook_entry_ref=logic.playbook_entry_ref,
        reasoning_path=json.loads(logic.reasoning_path) if isinstance(logic.reasoning_path, str) else logic.reasoning_path,
        law_references=json.loads(logic.law_references) if isinstance(logic.law_references, str) else (logic.law_references or []),
        template_version=logic.template_version,
        confidence_explanation=logic.confidence_explanation,
    )
