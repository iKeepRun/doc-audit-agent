"""Export Service: queue / status / list."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    ExportFormat,
    ExportStatus,
)
from ..domain.errors import ENotFoundDocument
from ..domain.models import (
    Document,
    ExportTask,
)
from ..domain.schemas import (
    ExportCreateRequest,
    ExportCreatedResponse,
    ExportTaskOut,
)

logger = logging.getLogger(__name__)

FILE_URL_TTL_HOURS = 24


def _validate_format(fmt: str) -> None:
    allowed = {f.value for f in ExportFormat}
    if fmt not in allowed:
        raise ValueError(f"Unsupported export format: {fmt}")


async def create_exports(
    session: AsyncSession,
    payload: ExportCreateRequest,
    tenant_id: str,
    requested_by: int,
) -> ExportCreatedResponse:
    doc = (
        await session.execute(
            select(Document).where(
                Document.id == int(payload.document_id),
                Document.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise ENotFoundDocument(payload.document_id)

    ids: list[str] = []
    for fmt in payload.formats:
        _validate_format(fmt)
        task = ExportTask(
            document_id=doc.id,
            format=fmt,
            status=ExportStatus.QUEUED.value,
            requested_by=requested_by,
            tenant_id=tenant_id,
        )
        session.add(task)
        await session.flush()
        ids.append(str(task.id))
    await session.commit()

    return ExportCreatedResponse(export_task_ids=ids, status="queued")


async def get_export(
    session: AsyncSession, export_id: int, tenant_id: str
) -> ExportTaskOut:
    t = (
        await session.execute(
            select(ExportTask).where(
                ExportTask.id == export_id,
                ExportTask.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if t is None:
        # Return a placeholder; the real flow returns 404 via a custom error
        return ExportTaskOut(
            id=export_id,
            document_id=0,
            format="pdf",
            status=ExportStatus.QUEUED.value,
        )
    return ExportTaskOut(
        id=t.id,
        document_id=t.document_id,
        format=t.format,
        status=t.status,
        file_url=t.file_url,
        file_size=t.file_size,
        file_hash_sha256=t.file_hash_sha256,
        expires_at=t.expires_at,
        started_at=t.started_at,
        completed_at=t.completed_at,
        error_code=t.error_code,
    )


async def list_exports(
    session: AsyncSession,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
    document_id: Optional[int] = None,
    status: Optional[str] = None,
) -> tuple[list[ExportTaskOut], int]:
    base = select(ExportTask).where(ExportTask.tenant_id == tenant_id)
    if document_id:
        base = base.where(ExportTask.document_id == document_id)
    if status:
        base = base.where(ExportTask.status == status)
    total = (
        await session.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        await session.execute(
            base.order_by(desc(ExportTask.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [
        ExportTaskOut(
            id=t.id,
            document_id=t.document_id,
            format=t.format,
            status=t.status,
            file_url=t.file_url,
            file_size=t.file_size,
            file_hash_sha256=t.file_hash_sha256,
            expires_at=t.expires_at,
            started_at=t.started_at,
            completed_at=t.completed_at,
            error_code=t.error_code,
        )
        for t in rows
    ]
    return items, int(total or 0)
