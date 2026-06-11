"""S8 · Rule Logic — 2 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import RuleLogic
from ..domain.schemas import RuleLogicOut, TenantContext
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import issue_service
from .shared import ok_envelope

router = APIRouter(tags=["rule-logics"])


@router.get("/risk-items/{risk_item_id}/rule-logic", response_model=None)
async def get_rule_logic_by_risk_item(
    risk_item_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S8-1 lazy-load rule logic (P-07 right column)."""
    out = await issue_service.get_rule_logic(
        session=db, risk_item_id=risk_item_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(out.model_dump(mode="json"), request_id="server")


@router.get("/rule-logics/{rule_id}", response_model=None)
async def get_rule_logic_by_rule(
    rule_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S8-2 by rule_id (less common path)."""
    logic = (
        await db.execute(
            select(RuleLogic).where(RuleLogic.rule_id == rule_id)
        )
    ).scalar_one_or_none()
    if logic is None:
        return ok_envelope({}, request_id="server")
    import json as _json
    body = RuleLogicOut(
        rule_id=str(rule_id),
        citations=_json.loads(logic.citations) if isinstance(logic.citations, str) else logic.citations,
        playbook_entry_ref=logic.playbook_entry_ref,
        reasoning_path=_json.loads(logic.reasoning_path) if isinstance(logic.reasoning_path, str) else logic.reasoning_path,
        law_references=_json.loads(logic.law_references) if isinstance(logic.law_references, str) else (logic.law_references or []),
        template_version=logic.template_version,
        confidence_explanation=logic.confidence_explanation,
    ).model_dump(mode="json")
    return ok_envelope(body, request_id="server")
