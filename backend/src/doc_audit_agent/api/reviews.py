"""S4 · Review Agent — 4 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import (
    ReviewCreateRequest,
    ReviewCreatedResponse,
    ReviewOut,
    ReviewRetryRequest,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import review_service
from .shared import ok_envelope, paginated_envelope, parse_pagination

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=None, status_code=201)
async def create_review(
    payload: ReviewCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S4-1."""
    resp = await review_service.create_review(
        session=db,
        payload=payload,
        tenant_id=ctx.tenant_id,
        current_reviewer_id=int(ctx.reviewer_id),
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.get("/{review_id}", response_model=None)
async def get_review(
    review_id: int = Path(...),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S4-2."""
    out = await review_service.get_review(
        session=db, review_id=review_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(out.model_dump(mode="json"), request_id="server")


@router.get("", response_model=None)
async def list_reviews(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S4-3."""
    page, page_size = parse_pagination(page, page_size)
    items, total = await review_service.list_reviews(
        session=db,
        tenant_id=ctx.tenant_id,
        page=page,
        page_size=page_size,
        status=status,
    )
    payload = [i.model_dump(mode="json") for i in items]
    return paginated_envelope(payload, page, page_size, total, request_id="server")


@router.post("/{review_id}/retry", response_model=None, status_code=202)
async def retry_review(
    review_id: int,
    payload: ReviewRetryRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S4-4 retry after aborted."""
    out = await review_service.retry_review(
        session=db, review_id=review_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(out.model_dump(mode="json"), request_id="server")
