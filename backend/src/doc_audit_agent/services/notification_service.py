"""Notification Service: list / mark-read / mark-all-read / SSE stream."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, AsyncIterator, Optional

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import NotificationStatus
from ..domain.models import Notification
from ..domain.schemas import NotificationOut, NotificationReadAllResponse

logger = logging.getLogger(__name__)


async def list_notifications(
    session: AsyncSession,
    recipient_id: int,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
    is_read: Optional[bool] = None,
    type_filter: Optional[str] = None,
) -> tuple[list[NotificationOut], int]:
    base = select(Notification).where(
        Notification.recipient_id == recipient_id,
        Notification.tenant_id == tenant_id,
    )
    if is_read is True:
        base = base.where(Notification.read_at.is_not(None))
    elif is_read is False:
        base = base.where(Notification.read_at.is_(None))
    if type_filter:
        base = base.where(Notification.type == type_filter)

    total = (
        await session.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            base.order_by(desc(Notification.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items = [
        NotificationOut(
            id=n.id,
            type=n.type,
            recipient_id=n.recipient_id,
            ref_type=n.ref_type,
            ref_id=n.ref_id,
            payload=n.payload if isinstance(n.payload, dict) else json.loads(n.payload or "{}"),
            read_at=n.read_at,
            status=n.status,
            created_at=n.created_at,
        )
        for n in rows
    ]
    return items, int(total or 0)


async def mark_read(
    session: AsyncSession, notification_id: int, tenant_id: str
) -> None:
    n = (
        await session.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if n is None:
        return
    if n.read_at is None:
        n.read_at = datetime.utcnow()
        n.status = NotificationStatus.READ.value
        await session.commit()


async def mark_all_read(
    session: AsyncSession,
    recipient_id: int,
    tenant_id: str,
) -> NotificationReadAllResponse:
    result = await session.execute(
        update(Notification)
        .where(
            Notification.recipient_id == recipient_id,
            Notification.tenant_id == tenant_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.utcnow(), status=NotificationStatus.READ.value)
    )
    await session.commit()
    return NotificationReadAllResponse(updated_count=result.rowcount or 0)


async def notification_stream(
    session: AsyncSession,
    recipient_id: int,
    tenant_id: str,
) -> AsyncIterator[dict[str, Any]]:
    """SSE feed: emit one heartbeat and stop.

    Real-time push (push on notification insert) is owned by the workflow
    layer; this stub emits a single heartbeat to satisfy the contract.
    """
    yield {
        "event": "heartbeat",
        "data": json.dumps({"ts": datetime.utcnow().isoformat() + "Z"}),
    }
