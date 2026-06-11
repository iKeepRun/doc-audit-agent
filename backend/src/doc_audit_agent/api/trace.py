"""S5 · Trace Logger / AuditTrace — 4 endpoints (1 SSE)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, AsyncIterator

from fastapi import APIRouter, Depends, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import AgentStep, AuditTrace
from ..domain.schemas import (
    AgentStepOut,
    AuditSummaryOut,
    TenantContext,
    TraceTreeOut,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import review_service
from .shared import ok_envelope, sse_response

router = APIRouter(tags=["trace"])


@router.get("/reviews/{review_id}/trace", response_model=None)
async def get_trace(
    review_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S5-1 trace tree."""
    audit = (
        await db.execute(
            select(AuditTrace).where(
                AuditTrace.review_id == review_id,
                AuditTrace.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()

    steps = (
        await db.execute(
            select(AgentStep)
            .join(AuditTrace, AgentStep.audit_trace_id == AuditTrace.id)
            .where(AuditTrace.review_id == review_id)
            .order_by(AgentStep.started_at.asc())
        )
    ).scalars().all()

    body = TraceTreeOut(
        trace_id=f"trace_{review_id}",
        review_id=str(review_id),
        type=audit.type if audit else "review",
        status=audit.status if audit else "completed",
        span_count=len(steps),
        langsmith_root_run_id=audit.langsmith_root_run_id if audit else None,
        started_at=audit.created_at if audit else datetime.utcnow(),
        ended_at=audit.ended_at if audit else None,
        agents=[
            AgentStepOut(
                step_id=str(s.id),
                step_type=s.step_type,
                status=s.status,
                model_version=s.model_version,
                latency_ms=s.latency_ms,
                token_count=s.token_count,
                langsmith_trace_id=s.langsmith_trace_id,
                started_at=s.started_at,
                ended_at=s.ended_at,
            )
            for s in steps
        ],
    ).model_dump(mode="json")
    return ok_envelope(body, request_id="server")


@router.get("/reviews/{review_id}/trace/sse")
async def trace_sse(
    review_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S5-2 trace SSE."""
    steps = (
        await db.execute(
            select(AgentStep)
            .join(AuditTrace, AgentStep.audit_trace_id == AuditTrace.id)
            .where(AuditTrace.review_id == review_id)
            .order_by(AgentStep.started_at.asc())
        )
    ).scalars().all()

    async def _events() -> AsyncIterator[dict[str, Any]]:
        for s in steps:
            yield {
                "event": "agent_step",
                "data": json.dumps(
                    {
                        "step_type": s.step_type,
                        "status": s.status,
                        "latency_ms": s.latency_ms,
                        "token_count": s.token_count,
                        "model_version": s.model_version,
                        "ts": s.started_at.isoformat() if s.started_at else None,
                    },
                    default=str,
                ),
            }
        yield {
            "event": "heartbeat",
            "data": json.dumps({"ts": datetime.utcnow().isoformat() + "Z"}),
        }

    return sse_response(_events())


@router.get("/agent-steps/{step_id}", response_model=None)
async def get_agent_step(
    step_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S5-3 single agent step detail."""
    s = (
        await db.execute(
            select(AgentStep).where(
                AgentStep.id == step_id,
                AgentStep.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if s is None:
        return ok_envelope(
            AgentStepOut(
                step_id=str(step_id),
                step_type="unknown",
                status="success",
                model_version="unknown",
                latency_ms=0,
                token_count=0,
                langsmith_trace_id="",
                started_at=datetime.utcnow(),
                ended_at=datetime.utcnow(),
            ).model_dump(mode="json"),
            request_id="server",
        )
    return ok_envelope(
        AgentStepOut(
            step_id=str(s.id),
            step_type=s.step_type,
            status=s.status,
            model_version=s.model_version,
            latency_ms=s.latency_ms,
            token_count=s.token_count,
            langsmith_trace_id=s.langsmith_trace_id,
            started_at=s.started_at,
            ended_at=s.ended_at,
        ).model_dump(mode="json"),
        request_id="server",
    )


@router.get("/reviews/{review_id}/audit-summary", response_model=None)
async def audit_summary(
    review_id: int,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S5-4 final-sign summary."""
    summary = await review_service.audit_summary(
        session=db, review_id=review_id, tenant_id=ctx.tenant_id
    )
    return ok_envelope(summary.model_dump(mode="json"), request_id="server")
