"""S1 · Upload Service — 4 endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import DocumentStatus
from ..domain.models import Document
from ..domain.schemas import (
    DocumentBatchCreateRequest,
    DocumentBatchResponse,
    DocumentCreateRequest,
    DocumentCreatedResponse,
    DocumentOut,
    TenantContext,
)
from ..infra.auth import get_current_reviewer
from ..infra.db import get_db
from ..services import upload as upload_service
from .shared import ok_envelope, paginated_envelope, parse_pagination

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=None, status_code=202)
async def create_document(
    payload: DocumentCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S1-1 single upload + create document."""
    resp: DocumentCreatedResponse = await upload_service.create_document(
        session=db,
        payload=payload,
        uploaded_by=int(ctx.reviewer_id),
        tenant_id=ctx.tenant_id,
    )
    return ok_envelope(resp.model_dump(mode="json"), request_id="server")


@router.get("/{doc_id}", response_model=None)
async def get_document(
    doc_id: int = Path(...),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S1-2 document detail."""
    doc = (
        await db.execute(
            select(Document).where(
                Document.id == doc_id,
                Document.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        from ..domain.errors import ENotFoundDocument
        raise ENotFoundDocument(str(doc_id))
    return ok_envelope(DocumentOut.model_validate(doc).model_dump(mode="json"), request_id="server")


@router.get("", response_model=None)
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: list[str] | None = Query(default=None),
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S1-3 list documents (P-11 history + P-01 dashboard)."""
    page, page_size = parse_pagination(page, page_size)
    base = select(Document).where(
        Document.tenant_id == ctx.tenant_id,
        Document.is_deleted.is_(False),
    )
    if status:
        base = base.where(Document.status.in_(status))
    rows = (
        await db.execute(
            base.order_by(desc(Document.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    items = [DocumentOut.model_validate(r).model_dump(mode="json") for r in rows]
    return paginated_envelope(items, page, page_size, len(items), request_id="server")


@router.post("/batch", response_model=None, status_code=202)
async def batch_create(
    payload: DocumentBatchCreateRequest,
    ctx: TenantContext = Depends(get_current_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """S1-4 batch upload (≤ 100)."""
    document_ids: list[str] = []
    for d in payload.documents:
        try:
            resp = await upload_service.create_document(
                session=db,
                payload=d,
                uploaded_by=int(ctx.reviewer_id),
                tenant_id=ctx.tenant_id,
            )
        except Exception:
            await db.rollback()
            # best-effort: skip the failing one and continue
            continue
        document_ids.append(resp.document_id)

    return ok_envelope(
        DocumentBatchResponse(
            batch_id="0", document_ids=document_ids, status="active"
        ).model_dump(mode="json"),
        request_id="server",
    )
