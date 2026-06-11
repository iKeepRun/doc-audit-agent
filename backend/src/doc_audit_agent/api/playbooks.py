"""S11 · Playbook Service — 8 endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import PlaybookStatus
from ..domain.errors import ENotFoundPlaybook, EPermPlaybookLocked
from ..domain.models import Playbook, PlaybookVersion, RiskType, Rule
from ..domain.schemas import (
    PlaybookCreateRequest,
    PlaybookDetailOut,
    PlaybookOut,
    PlaybookRuleOut,
    PlaybookVersionCreateRequest,
    PlaybookVersionPublishResponse,
    PlaybookVersionSummary,
    RiskTypeOut,
    TenantContext,
)
from ..domain.state_machine import assert_can_transition
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from .shared import ok_envelope, paginated_envelope, parse_pagination

router = APIRouter(tags=["playbooks"])


# ---------------------------------------------------------------------------
# Playbooks
# ---------------------------------------------------------------------------

@router.get("/playbooks", response_model=None)
async def list_playbooks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-1 list (P-09 + upload picker)."""
    page, page_size = parse_pagination(page, page_size)
    base = select(Playbook).where(
        Playbook.tenant_id == ctx.tenant_id,
        Playbook.is_deleted.is_(False),
    )
    if status:
        base = base.where(Playbook.status == status)
    rows = (
        await db.execute(
            base.order_by(desc(Playbook.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [PlaybookOut.model_validate(r).model_dump(mode="json") for r in rows]
    return paginated_envelope(items, page, page_size, len(items), request_id="server")


@router.post("/playbooks", response_model=None, status_code=201)
async def create_playbook(
    payload: PlaybookCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-2 create (draft)."""
    import json as _json
    pb = Playbook(
        name=payload.name,
        description=payload.description,
        tenant_id=ctx.tenant_id,
        status=PlaybookStatus.DRAFT.value,
        tags=_json.dumps(payload.tags),
        created_by=int(ctx.reviewer_id),
    )
    db.add(pb)
    await db.commit()
    return ok_envelope(PlaybookOut.model_validate(pb).model_dump(mode="json"), request_id="server")


@router.get("/playbooks/{playbook_id}", response_model=None)
async def get_playbook(
    playbook_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-3 detail with versions."""
    pb = (
        await db.execute(
            select(Playbook).where(
                Playbook.id == playbook_id,
                Playbook.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if pb is None:
        raise ENotFoundPlaybook(str(playbook_id))

    versions = (
        await db.execute(
            select(PlaybookVersion)
            .where(PlaybookVersion.playbook_id == pb.id)
            .order_by(PlaybookVersion.version_no.desc())
        )
    ).scalars().all()
    version_items = [
        PlaybookVersionSummary(
            id=str(v.id),
            version_no=v.version_no,
            status=v.status,
            published_at=v.published_at,
            deprecated_at=v.deprecated_at,
        )
        for v in versions
    ]
    body = PlaybookDetailOut(
        id=pb.id,
        name=pb.name,
        description=pb.description,
        status=pb.status,
        current_version_id=pb.current_version_id,
        current_version_no=versions[0].version_no if versions else None,
        hit_count=pb.hit_count,
        last_hit_at=pb.last_hit_at,
        versions=version_items,
    ).model_dump(mode="json")
    return ok_envelope(body, request_id="server")


@router.post("/playbooks/{playbook_id}/versions", response_model=None, status_code=201)
async def create_version(
    playbook_id: int,
    payload: PlaybookVersionCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-4 new draft version."""
    import json as _json
    pb = (
        await db.execute(
            select(Playbook).where(
                Playbook.id == playbook_id,
                Playbook.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if pb is None:
        raise ENotFoundPlaybook(str(playbook_id))

    last = (
        await db.execute(
            select(PlaybookVersion.version_no)
            .where(PlaybookVersion.playbook_id == pb.id)
            .order_by(PlaybookVersion.version_no.desc())
            .limit(1)
        )
    ).scalar() or 0

    v = PlaybookVersion(
        playbook_id=pb.id,
        version_no=int(last) + 1,
        change_note=payload.change_note,
        snapshot_json={"rules": []},
        tenant_id=ctx.tenant_id,
        created_by=int(ctx.reviewer_id),
    )
    db.add(v)
    await db.commit()
    return ok_envelope(
        {"playbook_version_id": str(v.id), "version_no": v.version_no, "status": v.status},
        request_id="server",
    )


@router.post("/playbook-versions/{version_id}/publish", response_model=None)
async def publish_version(
    version_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-5 publish (R-8: locked=true)."""
    v = (
        await db.execute(
            select(PlaybookVersion).where(
                PlaybookVersion.id == version_id,
                PlaybookVersion.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if v is None:
        raise ENotFoundPlaybook(str(version_id))
    if v.locked:
        raise EPermPlaybookLocked(str(v.id))

    assert_can_transition("playbook_version", v.status, PlaybookStatus.PUBLISHED.value)
    v.status = PlaybookStatus.PUBLISHED.value
    v.published_at = datetime.utcnow()
    v.published_by = int(ctx.reviewer_id)
    v.locked = True

    # Update playbook pointer
    pb = (
        await db.execute(select(Playbook).where(Playbook.id == v.playbook_id))
    ).scalar_one()
    pb.current_version_id = v.id
    pb.status = PlaybookStatus.PUBLISHED.value
    await db.commit()
    return ok_envelope(
        PlaybookVersionPublishResponse(
            playbook_version_id=str(v.id),
            locked=True,
            published_at=v.published_at,
        ).model_dump(mode="json"),
        request_id="server",
    )


@router.post("/playbook-versions/{version_id}/deprecate", response_model=None)
async def deprecate_version(
    version_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-6 deprecate."""
    v = (
        await db.execute(
            select(PlaybookVersion).where(
                PlaybookVersion.id == version_id,
                PlaybookVersion.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if v is None:
        raise ENotFoundPlaybook(str(version_id))
    assert_can_transition("playbook_version", v.status, PlaybookStatus.DEPRECATED.value)
    v.status = PlaybookStatus.DEPRECATED.value
    v.deprecated_at = datetime.utcnow()
    v.deprecated_by = int(ctx.reviewer_id)
    await db.commit()
    return ok_envelope({"playbook_version_id": str(v.id), "status": v.status}, request_id="server")


@router.get("/playbook-versions/{version_id}/rules", response_model=None)
async def list_version_rules(
    version_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-7 rules in a version (P-09 mid column)."""
    rules = (
        await db.execute(
            select(Rule).where(
                Rule.playbook_version_id == version_id,
                Rule.tenant_id == ctx.tenant_id,
            )
        )
    ).scalars().all()
    items = [PlaybookRuleOut.model_validate(r).model_dump(mode="json") for r in rules]
    return ok_envelope(items, request_id="server")


@router.get("/risk-types", response_model=None)
async def list_risk_types(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S11-8 risk type dictionary."""
    page, page_size = parse_pagination(page, page_size)
    rows = (
        await db.execute(
            select(RiskType)
            .where(RiskType.is_deleted.is_(False))
            .order_by(RiskType.display_order.asc(), RiskType.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [RiskTypeOut.model_validate(r).model_dump(mode="json") for r in rows]
    return paginated_envelope(items, page, page_size, len(items), request_id="server")
