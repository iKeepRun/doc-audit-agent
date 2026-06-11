"""S12 · Batch / Portfolio — 4 endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import BatchStatus
from ..domain.errors import ENotFoundDocument
from ..domain.models import Batch
from ..domain.schemas import (
    BatchAbortRequest,
    BatchCreateRequest,
    BatchCreatedResponse,
    BatchDetailOut,
    DocumentCreateRequest,
    TenantContext,
)
from ..domain.state_machine import assert_can_transition
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import upload as upload_service
from .shared import ok_envelope

router = APIRouter(prefix="/batches", tags=["batches"])


@router.post("", response_model=None, status_code=202)
async def create_batch(
    payload: BatchCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S12-1 create batch."""
    batch = Batch(
        batch_name=payload.batch_name or f"batch-{int(datetime.utcnow().timestamp())}",
        owner_id=int(ctx.reviewer_id),
        total=len(payload.documents),
        status=BatchStatus.ACTIVE.value,
        sla_deadline=datetime.utcnow() + timedelta(hours=24),
        started_at=datetime.utcnow(),
        tenant_id=ctx.tenant_id,
    )
    db.add(batch)
    await db.flush()

    for d in payload.documents:
        try:
            await upload_service.create_document(
                session=db,
                payload=d,
                uploaded_by=int(ctx.reviewer_id),
                tenant_id=ctx.tenant_id,
            )
        except Exception:
            await db.rollback()
            continue
    await db.commit()
    return ok_envelope(
        BatchCreatedResponse(id=str(batch.id), total=batch.total, status=batch.status).model_dump(),
        request_id="server",
    )


@router.get("/{batch_id}", response_model=None)
async def get_batch(
    batch_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S12-2 batch detail (P-06)."""
    b = (
        await db.execute(
            select(Batch).where(
                Batch.id == batch_id,
                Batch.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if b is None:
        return ok_envelope({}, request_id="server")
    return ok_envelope(
        BatchDetailOut.model_validate(b).model_dump(mode="json"),
        request_id="server",
    )


@router.post("/{batch_id}/pause", response_model=None)
async def pause_batch(
    batch_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S12-3 pause."""
    b = (
        await db.execute(
            select(Batch).where(
                Batch.id == batch_id,
                Batch.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if b is None:
        return ok_envelope({}, request_id="server")
    assert_can_transition("batch", b.status, BatchStatus.PAUSED.value)
    b.status = BatchStatus.PAUSED.value
    await db.commit()
    return ok_envelope({"batch_id": str(b.id), "status": b.status}, request_id="server")


@router.post("/{batch_id}/abort", response_model=None)
async def abort_batch(
    batch_id: int,
    payload: BatchAbortRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S12-4 abort."""
    b = (
        await db.execute(
            select(Batch).where(
                Batch.id == batch_id,
                Batch.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if b is None:
        return ok_envelope({}, request_id="server")
    if b.status in {BatchStatus.ACTIVE.value, BatchStatus.PAUSED.value}:
        assert_can_transition("batch", b.status, BatchStatus.ABORTED.value)
        b.status = BatchStatus.ABORTED.value
        b.finished_at = datetime.utcnow()
        await db.commit()
    return ok_envelope({"batch_id": str(b.id), "status": b.status}, request_id="server")
