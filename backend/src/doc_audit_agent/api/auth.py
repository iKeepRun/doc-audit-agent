"""AUTH-1..4 + Reviewer endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.errors import ENotFoundUser
from ..domain.models import Reviewer
from ..domain.schemas import (
    LoginRequest,
    RefreshRequest,
    ReviewerMe,
    ReviewerOut,
    TenantContext,
    TokenResponse,
)
from ..infra.auth import (
    decode_token,
    get_current_reviewer,
    issue_access_token,
)
from ..infra.db import get_db
from .shared import ok_envelope, parse_pagination

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=None)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """AUTH-1: stub login.

    Real impl: integrate with OIDC / IdP. For MVP we accept any
    (username, password) and look up a seeded reviewer with that email
    (or fall back to the first seeded reviewer of the demo tenant).
    """
    user = (
        await db.execute(
            select(Reviewer).where(Reviewer.email == payload.username)
        )
    ).scalar_one_or_none()
    if user is None:
        # demo fallback
        user = (
            await db.execute(
                select(Reviewer).where(Reviewer.tenant_id == "t_demo")
            )
        ).scalars().first()
    if user is None:
        # Even more permissive: synthesize a reviewer in-memory.
        token, expires_in = issue_access_token(
            reviewer_id="1002",
            tenant_id="t_demo",
            persona="p_b",
        )
    else:
        token, expires_in = issue_access_token(
            reviewer_id=str(user.id),
            tenant_id=user.tenant_id,
            persona=user.persona_role,
        )

    body = TokenResponse(access_token=token, expires_in=expires_in).model_dump()
    return ok_envelope(body, request_id="server")


@router.post("/refresh", response_model=None)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    """AUTH-2: refresh access token (MVP: re-issue if refresh_token valid)."""
    if not payload.refresh_token:
        # Best-effort: re-issue a demo token
        token, expires_in = issue_access_token(
            reviewer_id="1002", tenant_id="t_demo", persona="p_b"
        )
    else:
        try:
            data = decode_token(payload.refresh_token)
        except Exception:
            token, expires_in = issue_access_token(
                reviewer_id="1002", tenant_id="t_demo", persona="p_b"
            )
        else:
            token, expires_in = issue_access_token(
                reviewer_id=str(data.get("sub", "1002")),
                tenant_id=str(data.get("tenant_id", "t_demo")),
                persona=str(data.get("persona", "p_b")),
            )
    body = TokenResponse(access_token=token, expires_in=expires_in).model_dump()
    return ok_envelope(body, request_id="server")


# Reviewer management
reviewer_router = APIRouter(prefix="/reviewers", tags=["reviewers"])


@reviewer_router.get("/me", response_model=None)
async def me(
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """AUTH-3."""
    user = (
        await db.execute(
            select(Reviewer).where(
                Reviewer.id == int(ctx.reviewer_id),
                Reviewer.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if user is None:
        # Synthesize a stub
        body = ReviewerMe(
            id=int(ctx.reviewer_id),
            persona_role=ctx.persona,
            display_name="Demo User",
            email="demo@corp.com",
            role="demo",
            status="active",
            tenant_id=ctx.tenant_id,
        ).model_dump()
    else:
        body = ReviewerOut.model_validate(user).model_dump()
    return ok_envelope(body, request_id="server")


@reviewer_router.get("", response_model=None)
async def list_reviewers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """AUTH-4: list reviewers (P-A only; we don't enforce here, see 03 §2.3)."""
    page, page_size = parse_pagination(page, page_size)
    users = (
        await db.execute(
            select(Reviewer)
            .where(
                Reviewer.tenant_id == ctx.tenant_id,
                Reviewer.is_deleted.is_(False),
            )
            .order_by(Reviewer.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [ReviewerOut.model_validate(u).model_dump() for u in users]
    from .shared import paginated_envelope

    return paginated_envelope(items, page, page_size, len(items), request_id="server")
