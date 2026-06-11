"""S6 · Notification — 4 endpoints (1 SSE)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import TenantContext
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import notification_service
from .shared import ok_envelope, paginated_envelope, parse_pagination, sse_response

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=None)
async def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    is_read: bool | None = Query(default=None),
    type: str | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S6-1."""
    page, page_size = parse_pagination(page, page_size)
    items, total = await notification_service.list_notifications(
        session=db,
        recipient_id=int(ctx.reviewer_id),
        tenant_id=ctx.tenant_id,
        page=page,
        page_size=page_size,
        is_read=is_read,
        type_filter=type,
    )
    payload = [i.model_dump(mode="json") for i in items]
    return paginated_envelope(payload, page, page_size, total, request_id="server")


@router.post("/{notif_id}/read", status_code=204)
async def mark_read(
    notif_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S6-2."""
    await notification_service.mark_read(
        session=db, notification_id=notif_id, tenant_id=ctx.tenant_id
    )
    return Response(status_code=204)


@router.post("/read-all", response_model=None)
async def mark_all_read(
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S6-3."""
    out = await notification_service.mark_all_read(
        session=db,
        recipient_id=int(ctx.reviewer_id),
        tenant_id=ctx.tenant_id,
    )
    return ok_envelope(out.model_dump(mode="json"), request_id="server")


@router.get("/stream")
async def notification_stream(
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S6-4 SSE."""
    stream = notification_service.notification_stream(
        session=db, recipient_id=int(ctx.reviewer_id), tenant_id=ctx.tenant_id
    )
    return sse_response(stream)
