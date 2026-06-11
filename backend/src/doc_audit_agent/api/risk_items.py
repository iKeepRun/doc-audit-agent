"""S7 · Issue Service — 6 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import (
    ReclassifyRequest,
    ReclassifyResponse,
    ReviewActionRequest,
    ReviewActionResponse,
    RuleLogicOut,
    TenantContext,
    UndoRequest,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import issue_service
from .shared import ok_envelope, paginated_envelope, parse_pagination

router = APIRouter(prefix="/risk-items", tags=["risk-items"])


@router.get("", response_model=None)
async def list_risk_items(
    review_id: int = Query(...),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    severity: list[str] | None = Query(default=None),
    status: list[str] | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-1 list (P-07)."""
    page, page_size = parse_pagination(page, page_size)
    items, total = await issue_service.list_risk_items(
        session=db,
        review_id=review_id,
        tenant_id=ctx.tenant_id,
        page=page,
        page_size=page_size,
        severity=severity,
        status=status,
    )
    return paginated_envelope(items, page, page_size, total, request_id="server")


@router.get("/{risk_item_id}", response_model=None)
async def get_risk_item(
    risk_item_id: int = Path(...),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-2 detail."""
    item = await issue_service.get_risk_item(
        session=db, risk_item_id=risk_item_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(item, request_id="server")


@router.post("/{risk_item_id}/view", status_code=204)
async def mark_viewed(
    risk_item_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-3 mark viewed (R-4 prerequisite)."""
    await issue_service.mark_viewed(
        session=db,
        risk_item_id=risk_item_id,
        tenant_id=ctx.tenant_id,
        reviewer_id=int(ctx.reviewer_id),
    )
    return Response(status_code=204)


@router.post("/{risk_item_id}/review-actions", response_model=None)
async def review_action(
    risk_item_id: int,
    payload: ReviewActionRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-4 5 actions in one call (C-1)."""
    resp = await issue_service.submit_action(
        session=db,
        risk_item_id=risk_item_id,
        payload=payload,
        tenant_id=ctx.tenant_id,
        reviewer_id=int(ctx.reviewer_id),
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.post("/{risk_item_id}/reclassify", response_model=None)
async def reclassify(
    risk_item_id: int,
    payload: ReclassifyRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-5 reclassify (independent endpoint per C-7)."""
    resp = await issue_service.reclassify(
        session=db,
        risk_item_id=risk_item_id,
        payload=payload,
        tenant_id=ctx.tenant_id,
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.post("/{risk_item_id}/undo", status_code=204)
async def undo(
    risk_item_id: int,
    payload: UndoRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S7-6 30-second undo (EX-2)."""
    await issue_service.undo_action(
        session=db,
        risk_item_id=risk_item_id,
        reason=payload.reason,
        tenant_id=ctx.tenant_id,
    )
    return Response(status_code=204)
