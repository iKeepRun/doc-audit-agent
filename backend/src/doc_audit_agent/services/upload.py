"""Document upload service.

Implements api_spec §S1-1: file size / mime / sha256 validation; duplicate
detection; create Document + DocumentUpload rows.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..domain.enums import (
    DocumentStatus,
    DocumentUploadType,
)
from ..domain.errors import (
    EDuplicateSha256,
    EFileTooLarge,
    EFormatUnsupported,
)
from ..domain.models import (
    Document,
    DocumentUpload,
)
from ..domain.schemas import (
    DocumentCreateRequest,
    DocumentCreatedResponse,
)

logger = logging.getLogger(__name__)

# Conservative whitelist — final list lives in 03 §5
ALLOWED_MIMES: list[str] = [
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/msword",
    "text/plain",
    "image/jpeg",
    "image/png",
    "image/tiff",
]

SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _validate_mime(mime: str) -> None:
    if mime not in ALLOWED_MIMES:
        raise EFormatUnsupported(mime, ALLOWED_MIMES)


def _validate_size(byte_size: int) -> None:
    if byte_size > settings.max_upload_bytes:
        raise EFileTooLarge(byte_size, settings.max_upload_bytes)


def _validate_sha256(sha: str) -> None:
    if not SHA256_RE.match(sha):
        raise EFileTooLarge(0, settings.max_upload_bytes)  # generic 413


async def create_document(
    session: AsyncSession,
    payload: DocumentCreateRequest,
    uploaded_by: int,
    tenant_id: str,
    upload_type: DocumentUploadType = DocumentUploadType.CLICK,
) -> DocumentCreatedResponse:
    """Validate + persist a Document (and DocumentUpload audit row).

    Raises:
        EFileTooLarge:        byte_size > MAX
        EFormatUnsupported:   mime not in whitelist
        EDuplicateSha256:     sha256 already exists for the same tenant
    """
    _validate_size(payload.byte_size)
    _validate_mime(payload.mime_type)
    _validate_sha256(payload.sha256)

    # Duplicate check (scoped to tenant)
    existing = (
        await session.execute(
            select(Document.id).where(
                Document.tenant_id == tenant_id,
                Document.sha256 == payload.sha256,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise EDuplicateSha256(sha256=payload.sha256, existing_document_id=str(existing))

    doc = Document(
        status=DocumentStatus.PENDING.value,
        sha256=payload.sha256,
        original_filename=payload.original_filename,
        mime_type=payload.mime_type,
        byte_size=payload.byte_size,
        uploaded_by=uploaded_by,
        playbook_version_id=int(payload.playbook_version_id) if payload.playbook_version_id else None,
        object_key=payload.object_key,
        language=payload.language,
        opt_in_train=payload.opt_in_train,
        opt_in_train_approver_id=(
            int(payload.opt_in_train_approver_id) if payload.opt_in_train_approver_id else None
        ),
        tenant_id=tenant_id,
    )
    session.add(doc)
    await session.flush()  # populate doc.id

    upload = DocumentUpload(
        document_id=doc.id,
        type=upload_type.value,
        uploaded_by=uploaded_by,
        entry_meta={"sha256": payload.sha256, "byte_size": payload.byte_size},
        tenant_id=tenant_id,
    )
    session.add(upload)
    await session.commit()

    logger.info("document created id=%s tenant=%s", doc.id, tenant_id)
    return DocumentCreatedResponse(
        document_id=str(doc.id),
        status=doc.status,
        upload_id="0",  # we don't surface the upload row ID externally in MVP
        created_at=doc.created_at,
    )
