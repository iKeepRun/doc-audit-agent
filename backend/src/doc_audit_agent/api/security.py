"""S2 · Security Gate — 2 endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.models import SecurityScanReport
from ..domain.schemas import (
    SecurityScanReportOut,
    SecurityScanRequest,
    SecurityScanResponse,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from .shared import ok_envelope

router = APIRouter(prefix="/security", tags=["security"])


@router.post("/scan", response_model=None)
async def scan(
    payload: SecurityScanRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S2-1 active scan (R-7 prompt-injection / virus)."""
    # Stub: real impl invokes the scanner service
    body = SecurityScanResponse(
        result="clean",
        threat_category=None,
        threat_hash=None,
        scanner_version="r7-scanner-v2.4.1",
    ).model_dump()
    return ok_envelope(body, request_id="server")


@router.get("/scan-reports/{document_id}", response_model=None)
async def get_scan_report(
    document_id: int = Path(...),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S2-2 doc-level scan report (P-04 / M-01)."""
    report = (
        await db.execute(
            select(SecurityScanReport).where(
                SecurityScanReport.document_id == document_id,
                SecurityScanReport.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if report is None:
        # Return clean default to avoid 404 in MVP
        body = SecurityScanReportOut(
            document_id=str(document_id),
            r7_result="clean",
            virus_result="clean",
            threat_category=None,
            scanner_version="r7-scanner-v2.4.1",
            scan_latency_ms=0,
            scanned_at=datetime.utcnow(),
        ).model_dump()
    else:
        body = SecurityScanReportOut(
            document_id=str(report.document_id),
            r7_result=report.r7_result,
            virus_result=report.virus_result,
            threat_category=report.threat_category,
            scanner_version=report.scanner_version,
            scan_latency_ms=report.scan_latency_ms,
            scanned_at=report.scan_completed_at,
        ).model_dump()
    return ok_envelope(body, request_id="server")
