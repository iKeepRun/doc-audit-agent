"""S9 · Sign Service — 2 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.schemas import (
    CoSignRequest,
    SignRequest,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import sign_service
from .shared import ok_envelope

router = APIRouter(prefix="/reviews", tags=["sign"])


@router.post("/{review_id}/sign", response_model=None)
async def sign(
    review_id: int,
    payload: SignRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S9-1 final sign (R-6 + EX-9)."""
    resp = await sign_service.sign(
        session=db,
        review_id=review_id,
        payload=payload,
        tenant_id=ctx.tenant_id,
        reviewer_id=int(ctx.reviewer_id),
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.post("/{review_id}/signatures", response_model=None, status_code=201)
async def co_sign(
    review_id: int,
    payload: CoSignRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S9-2 co-signer append (EX-3)."""
    sig_id = await sign_service.co_sign(
        session=db,
        review_id=review_id,
        payload=payload,
        tenant_id=ctx.tenant_id,
        reviewer_id=int(ctx.reviewer_id),
    )
    return ok_envelope({"signature_id": sig_id}, request_id="server")
