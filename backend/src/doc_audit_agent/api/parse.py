"""S3 · Parse Agent — 4 endpoints (1 SSE)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import (
    ParseRetryRequest,
    ParseRetryResponse,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import parse_service
from .shared import ok_envelope, paginated_envelope, parse_pagination, sse_response

router = APIRouter(prefix="/documents", tags=["parse"])


@router.get("/{doc_id}/parse-status")
async def parse_status(
    doc_id: int = Path(...),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S3-1 SSE: parse status events."""
    stream = parse_service.parse_status_stream(
        session=db, document_id=doc_id, tenant_id=ctx.tenant_id
    )
    return sse_response(stream)


@router.post("/{doc_id}/parse-retry", response_model=None, status_code=202)
async def parse_retry(
    doc_id: int,
    payload: ParseRetryRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S3-2 retry (P-04)."""
    resp = await parse_service.retry_parse(
        session=db,
        document_id=doc_id,
        tenant_id=ctx.tenant_id,
        trigger_reason=payload.trigger_reason,
    )
    return ok_envelope(resp.model_dump(), request_id="server")


@router.post("/{doc_id}/parse-cancel", status_code=204)
async def parse_cancel(
    doc_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S3-3 cancel."""
    await parse_service.cancel_parse(
        session=db, document_id=doc_id, tenant_id=ctx.tenant_id
    )
    return Response(status_code=204)


@router.get("/{doc_id}/clauses", response_model=None)
async def list_clauses(
    doc_id: int,
    is_current: bool = Query(default=True),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S3-4 clauses list."""
    page, page_size = parse_pagination(page, page_size)
    items, total = await parse_service.list_clauses(
        session=db,
        document_id=doc_id,
        tenant_id=ctx.tenant_id,
        is_current=is_current,
        page=page,
        page_size=page_size,
    )
    payload = [i.model_dump(mode="json") for i in items]
    return paginated_envelope(payload, page, page_size, total, request_id="server")
