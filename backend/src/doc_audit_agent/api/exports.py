"""S10 · Export Service — 3 endpoints (+ 1 SSE stub)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, AsyncIterator

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import (
    ExportCreateRequest,
    ExportCreatedResponse,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import export_service
from .shared import ok_envelope, paginated_envelope, parse_pagination, sse_response

router = APIRouter(prefix="/exports", tags=["exports"])


@router.post("", response_model=None, status_code=202)
async def create_exports(
    payload: ExportCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S10-1 queue."""
    resp = await export_service.create_exports(
        session=db,
        payload=payload,
        tenant_id=ctx.tenant_id,
        requested_by=int(ctx.reviewer_id),
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.get("/{export_id}", response_model=None)
async def get_export(
    export_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S10-2 detail."""
    out = await export_service.get_export(
        session=db, export_id=export_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(out.model_dump(mode="json"), request_id="server")


@router.get("", response_model=None)
async def list_exports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    document_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S10-3 list (P-10)."""
    page, page_size = parse_pagination(page, page_size)
    items, total = await export_service.list_exports(
        session=db,
        tenant_id=ctx.tenant_id,
        page=page,
        page_size=page_size,
        document_id=document_id,
        status=status,
    )
    payload = [i.model_dump(mode="json") for i in items]
    return paginated_envelope(payload, page, page_size, total, request_id="server")


@router.get("/{export_id}/status/stream")
async def export_status_stream(
    export_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """SSE: export task status (api_spec §6)."""
    out = await export_service.get_export(
        session=db, export_id=export_id, tenant_id=ctx.tenant_id
    )

    async def _events() -> AsyncIterator[dict[str, Any]]:
        yield {
            "event": "export_status",
            "data": json.dumps(
                {"id": str(out.id), "status": out.status, "format": out.format},
                default=str,
            ),
        }
        yield {
            "event": "heartbeat",
            "data": json.dumps({"ts": datetime.utcnow().isoformat() + "Z"}),
        }

    return sse_response(_events())
