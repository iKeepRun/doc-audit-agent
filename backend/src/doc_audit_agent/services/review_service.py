"""Review Service: create / list / detail / retry / audit-summary."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    AgentStepStatus,
    AgentStepType,
    AuditTraceStatus,
    AuditTraceType,
    DocumentStatus,
    PlaybookStatus,
    ReviewStatus,
    RiskItemStatus,
)
from ..domain.errors import (
    ENotFoundDocument,
    ENotFoundPlaybook,
    ENotFoundReview,
    EStateParseNotFailed,
)
from ..domain.models import (
    AgentStep,
    AuditTrace,
    Document,
    Playbook,
    PlaybookVersion,
    Review,
    ReviewQueue,
    RiskItem,
)
from ..domain.schemas import (
    AuditSummaryOut,
    ReviewCreateRequest,
    ReviewCreatedResponse,
    ReviewListItem,
    ReviewOut,
)
from ..domain.state_machine import assert_can_transition

logger = logging.getLogger(__name__)


async def _load_review(session: AsyncSession, review_id: int, tenant_id: str) -> Review:
    r = (
        await session.execute(
            select(Review).where(
                Review.id == review_id,
                Review.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if r is None:
        raise ENotFoundReview(str(review_id))
    return r


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

async def create_review(
    session: AsyncSession,
    payload: ReviewCreateRequest,
    tenant_id: str,
    current_reviewer_id: int,
) -> ReviewCreatedResponse:
    doc = (
        await session.execute(
            select(Document).where(
                Document.id == int(payload.document_id),
                Document.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise ENotFoundDocument(payload.document_id)

    if doc.status != DocumentStatus.PARSED.value:
        # We don't raise an error per se in MVP (workflow not implemented), but
        # we still record this as a soft precondition. The real workflow
        # (Teammate 1+2) is what auto-creates a Review.
        logger.warning(
            "create_review on document in non-parsed status: %s", doc.status
        )

    version = (
        await session.execute(
            select(PlaybookVersion).where(
                PlaybookVersion.id == int(payload.playbook_version_id),
                PlaybookVersion.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if version is None:
        raise ENotFoundPlaybook(payload.playbook_version_id)

    review = Review(
        document_id=doc.id,
        playbook_version_id=version.id,
        status=ReviewStatus.IN_PROGRESS.value,
        current_reviewer_id=current_reviewer_id,
        thread_id=f"review-{doc.id}-{int(datetime.utcnow().timestamp())}",
        sla_expires_at=datetime.utcnow() + timedelta(hours=payload.sla_hours),
        tenant_id=tenant_id,
    )
    session.add(review)
    await session.flush()

    # Create an audit trace placeholder for R-3
    audit = AuditTrace(
        review_id=review.id,
        type=AuditTraceType.REVIEW.value,
        status=AuditTraceStatus.IN_PROGRESS.value,
        span_count=0,
        tenant_id=tenant_id,
    )
    session.add(audit)
    await session.flush()

    # Enqueue
    q = ReviewQueue(
        review_id=review.id,
        position=int(datetime.utcnow().timestamp()) % 10_000,
        priority=5,
        status="queued",
        sla_deadline=review.sla_expires_at,
        tenant_id=tenant_id,
    )
    session.add(q)

    doc.status = DocumentStatus.REVIEWING.value
    await session.commit()

    return ReviewCreatedResponse(
        id=str(review.id),
        thread_id=review.thread_id,
        status=review.status,
        sla_expires_at=review.sla_expires_at,
        created_at=review.created_at,
    )


# ---------------------------------------------------------------------------
# Detail
# ---------------------------------------------------------------------------

def _to_out(r: Review) -> ReviewOut:
    return ReviewOut(
        id=r.id,
        document_id=r.document_id,
        playbook_version_id=r.playbook_version_id,
        status=r.status,
        current_reviewer_id=r.current_reviewer_id,
        thread_id=r.thread_id,
        sla_expires_at=r.sla_expires_at,
        abort_reason=r.abort_reason,
        completed_at=r.completed_at,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


async def get_review(
    session: AsyncSession,
    review_id: int,
    tenant_id: str,
) -> ReviewOut:
    r = await _load_review(session, review_id, tenant_id)
    return _to_out(r)


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def list_reviews(
    session: AsyncSession,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
) -> tuple[list[ReviewListItem], int]:
    base = select(Review).where(
        Review.tenant_id == tenant_id,
        Review.is_deleted.is_(False),
    )
    if status:
        base = base.where(Review.status == status)
    total = (
        await session.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            base.order_by(desc(Review.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items: list[ReviewListItem] = []
    for r in rows:
        # Count risk items by severity
        counts = {
            "high": 0,
            "medium": 0,
            "low": 0,
        }
        risk_rows = (
            await session.execute(
                select(RiskItem.severity, func.count(RiskItem.id))
                .where(
                    RiskItem.review_id == r.id,
                    RiskItem.tenant_id == tenant_id,
                )
                .group_by(RiskItem.severity)
            )
        ).all()
        for sev, n in risk_rows:
            if sev in counts:
                counts[sev] = int(n)

        remaining = None
        if r.sla_expires_at is not None:
            delta = r.sla_expires_at - datetime.utcnow()
            remaining = max(0, int(delta.total_seconds() // 3600))

        items.append(
            ReviewListItem(
                id=str(r.id),
                document_id=str(r.document_id),
                status=r.status,
                issue_count=counts,
                sla_remaining_hours=remaining,
            )
        )
    return items, int(total or 0)


# ---------------------------------------------------------------------------
# Retry
# ---------------------------------------------------------------------------

async def retry_review(
    session: AsyncSession,
    review_id: int,
    tenant_id: str,
) -> ReviewOut:
    r = await _load_review(session, review_id, tenant_id)
    if r.status != ReviewStatus.ABORTED.value:
        # R-9 禁止 in_progress -> completed；retry 同样只允许从 aborted 走
        raise EStateParseNotFailed(r.status)  # reuse state error
    assert_can_transition("review", r.status, ReviewStatus.IN_PROGRESS.value)
    r.status = ReviewStatus.IN_PROGRESS.value
    r.abort_reason = None
    r.updated_at = datetime.utcnow()
    await session.commit()
    return _to_out(r)


# ---------------------------------------------------------------------------
# Audit summary (S5-4)
# ---------------------------------------------------------------------------

async def audit_summary(
    session: AsyncSession,
    review_id: int,
    tenant_id: str,
) -> AuditSummaryOut:
    r = await _load_review(session, review_id, tenant_id)

    by_status: dict[str, int] = {s.value: 0 for s in RiskItemStatus}
    rows = (
        await session.execute(
            select(RiskItem.status, func.count(RiskItem.id))
            .where(
                RiskItem.review_id == r.id,
                RiskItem.tenant_id == tenant_id,
            )
            .group_by(RiskItem.status)
        )
    ).all()
    for status_value, n in rows:
        by_status[status_value] = int(n)

    by_severity = {"high": 0, "medium": 0, "low": 0}
    sev_rows = (
        await session.execute(
            select(RiskItem.severity, func.count(RiskItem.id))
            .where(
                RiskItem.review_id == r.id,
                RiskItem.tenant_id == tenant_id,
            )
            .group_by(RiskItem.severity)
        )
    ).all()
    for sev, n in sev_rows:
        if sev in by_severity:
            by_severity[sev] = int(n)

    steps_count = (
        await session.execute(
            select(func.count(AgentStep.id))
            .join(AuditTrace, AgentStep.audit_trace_id == AuditTrace.id)
            .where(AuditTrace.review_id == r.id)
        )
    ).scalar_one()

    diff_summary = f"{by_status.get('edited', 0)} 处 Edit，对方已确认 {by_status.get('edited', 0)}/{by_status.get('edited', 0)}"

    return AuditSummaryOut(
        review_id=str(r.id),
        issue_total=sum(by_status.values()),
        by_status=by_status,
        by_severity=by_severity,
        agent_steps_count=int(steps_count or 0),
        diff_summary=diff_summary,
    )
