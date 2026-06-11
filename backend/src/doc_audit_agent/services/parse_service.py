"""Parse Service: status stream (SSE), retry, cancel, clauses list."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any, AsyncIterator, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    DocumentStatus,
    ParseStepStatus,
    ParseTriggerReason,
)
from ..domain.errors import (
    ENotFoundDocument,
    EStateParseNotFailed,
)
from ..domain.models import (
    Clause,
    Document,
    ParseAttempt,
)
from ..domain.schemas import (
    ClauseOut,
    ParseRetryResponse,
)
from ..domain.state_machine import assert_can_transition

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _load_doc(session: AsyncSession, document_id: int, tenant_id: str) -> Document:
    doc = (
        await session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise ENotFoundDocument(str(document_id))
    return doc


# ---------------------------------------------------------------------------
# Parse status — SSE event source
# ---------------------------------------------------------------------------

async def parse_status_stream(
    session: AsyncSession,
    document_id: int,
    tenant_id: str,
) -> AsyncIterator[dict[str, Any]]:
    """SSE feed for parse status. In MVP this re-derives events from the
    latest `ParseAttempt` row and emits them once. The real-time scheduler
    (T1/T2) will replace this with a Pub/Sub-based push.
    """
    doc = await _load_doc(session, document_id, tenant_id)
    attempt = (
        await session.execute(
            select(ParseAttempt)
            .where(ParseAttempt.document_id == doc.id)
            .order_by(ParseAttempt.attempt_no.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if attempt is None:
        # No attempt yet — emit a single document_status and stop.
        yield {
            "event": "document_status",
            "data": json.dumps(
                {"document_id": str(doc.id), "status": doc.status}, default=str
            ),
        }
        return

    for step_no, step_status_attr in enumerate(
        ["step1_status", "step2_status", "step3_status", "step4_status"], start=1
    ):
        status_value = getattr(attempt, step_status_attr)
        yield {
            "event": "step_update",
            "data": json.dumps(
                {
                    "step": step_no,
                    "step_name": ["上传", "OCR 与版面", "段落切分", "元数据"][step_no - 1],
                    "status": status_value,
                    "percent": 25 * step_no if status_value == ParseStepStatus.SUCCEEDED.value else 0,
                },
                default=str,
            ),
        }

    yield {
        "event": "document_status",
        "data": json.dumps(
            {
                "document_id": str(doc.id),
                "status": doc.status,
                "confidence_avg": str(doc.confidence_avg) if doc.confidence_avg is not None else None,
            },
            default=str,
        ),
    }

    # 5-second heartbeat per api_spec §6
    yield {
        "event": "heartbeat",
        "data": json.dumps({"ts": datetime.utcnow().isoformat() + "Z"}),
    }


# ---------------------------------------------------------------------------
# Retry
# ---------------------------------------------------------------------------

async def retry_parse(
    session: AsyncSession,
    document_id: int,
    tenant_id: str,
    trigger_reason: str = "user_manual",
) -> ParseRetryResponse:
    doc = await _load_doc(session, document_id, tenant_id)
    if doc.status != DocumentStatus.PARSING_FAILED.value:
        raise EStateParseNotFailed(doc.status)

    # State transition: parsing_failed -> pending
    assert_can_transition("document", doc.status, DocumentStatus.PENDING.value)
    doc.status = DocumentStatus.PENDING.value
    doc.updated_at = datetime.utcnow()

    # Create a new ParseAttempt row
    last = (
        await session.execute(
            select(func.max(ParseAttempt.attempt_no)).where(
                ParseAttempt.document_id == doc.id
            )
        )
    ).scalar() or 0
    new_attempt = ParseAttempt(
        document_id=doc.id,
        attempt_no=int(last) + 1,
        trigger_reason=trigger_reason,
        started_at=datetime.utcnow(),
        tenant_id=tenant_id,
    )
    session.add(new_attempt)
    await session.commit()

    return ParseRetryResponse(
        parse_attempt_id=str(new_attempt.id),
        attempt_no=new_attempt.attempt_no,
    )


# ---------------------------------------------------------------------------
# Cancel
# ---------------------------------------------------------------------------

async def cancel_parse(
    session: AsyncSession,
    document_id: int,
    tenant_id: str,
) -> None:
    doc = await _load_doc(session, document_id, tenant_id)
    if doc.status in {DocumentStatus.CANCELLED.value, DocumentStatus.COMPLETED.value}:
        return  # idempotent
    assert_can_transition("document", doc.status, DocumentStatus.CANCELLED.value)
    doc.status = DocumentStatus.CANCELLED.value
    doc.updated_at = datetime.utcnow()
    await session.commit()


# ---------------------------------------------------------------------------
# Clauses
# ---------------------------------------------------------------------------

async def list_clauses(
    session: AsyncSession,
    document_id: int,
    tenant_id: str,
    is_current: bool = True,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ClauseOut], int]:
    await _load_doc(session, document_id, tenant_id)
    base = select(Clause).where(
        Clause.document_id == document_id,
        Clause.tenant_id == tenant_id,
    )
    if is_current:
        base = base.where(Clause.is_current.is_(True))
    total = (
        await session.execute(
            select(func.count()).select_from(base.subquery())
        )
    ).scalar_one()
    rows = (
        await session.execute(
            base.order_by(Clause.clause_index.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [
        ClauseOut(
            id=c.id,
            clause_index=c.clause_index,
            page_num=c.page_num,
            offset_start=c.offset_start,
            offset_end=c.offset_end,
            text_excerpt=c.text_excerpt,
            confidence=float(c.confidence) if c.confidence is not None else 0.0,
            clause_type=c.clause_type,
            risk_item_count=c.risk_item_count,
            latest_risk_item_id=c.latest_risk_item_id,
        )
        for c in rows
    ]
    return items, int(total or 0)
