"""Sign Service: final signature + co-signers.

Enforces R-6, EX-9 hash check, E_SIGN_ALREADY_EXISTS, E_INCOMPLETE_RISK_ITEMS.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    ReviewStatus,
    RiskItemStatus,
    SignatureMethod,
)
from ..domain.errors import (
    EFinalSignDisagreement,
    EHashMismatch,
    EIncompleteRiskItems,
    ENotFoundDocument,
    ENotFoundReview,
    EReviewNotAwaitingHuman,
    ESignAlreadyExists,
)
from ..domain.models import (
    Document,
    Review,
    Reviewer,
    RiskItem,
    SignatureRecord,
)
from ..domain.schemas import (
    CoSignRequest,
    SignRequest,
    SignResponse,
)
from ..domain.state_machine import assert_can_transition

logger = logging.getLogger(__name__)


async def _load_review(session: AsyncSession, review_id: int, tenant_id: str) -> Review:
    r = (
        await session.execute(
            select(Review).where(
                Review.id == review_id,
                Review.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if r is None:
        raise ENotFoundReview(str(review_id))
    return r


async def _load_doc(session: AsyncSession, document_id: int, tenant_id: str) -> Document:
    d = (
        await session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if d is None:
        raise ENotFoundDocument(str(document_id))
    return d


# ---------------------------------------------------------------------------
# Sign
# ---------------------------------------------------------------------------

async def sign(
    session: AsyncSession,
    review_id: int,
    payload: SignRequest,
    tenant_id: str,
    reviewer_id: int,
) -> SignResponse:
    """Final sign (api_spec §S9-1).

    Validates:
      - Review.status == awaiting_human
      - disclaimer_ack = True
      - hash_of_document matches Document.sha256 (EX-9)
      - All RiskItems in terminal status (accepted/rejected/edited/commented/reclassified)
    """
    review = await _load_review(session, review_id, tenant_id)

    # 1. Status must be awaiting_human
    if review.status != ReviewStatus.AWAITING_HUMAN.value:
        raise EReviewNotAwaitingHuman(review.status)

    # 2. Disclaimer must be acknowledged
    if not payload.disclaimer_ack:
        raise EFinalSignDisagreement()

    # 3. Hash match (EX-9)
    doc = await _load_doc(session, review.document_id, tenant_id)
    if payload.hash_of_document.lower() != doc.sha256.lower():
        raise EHashMismatch(expected=doc.sha256, actual=payload.hash_of_document)

    # 4. C-SIG-4: one signature per reviewer (we use reviewer_id PK)
    existing = (
        await session.execute(
            select(SignatureRecord).where(
                SignatureRecord.review_id == review.id,
                SignatureRecord.reviewer_id == reviewer_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ESignAlreadyExists(str(review.id))

    # 5. Incomplete RiskItems
    open_count = (
        await _open_risk_item_count(session, review.id, tenant_id)
    )
    if open_count > 0:
        raise EIncompleteRiskItems(open_count)

    # 6. Compute risk-items hash
    risk_items = (
        await session.execute(
            select(RiskItem.id).where(
                RiskItem.review_id == review.id,
                RiskItem.tenant_id == tenant_id,
            ).order_by(RiskItem.id.asc())
        )
    ).scalars().all()
    h = hashlib.sha256()
    for rid in risk_items:
        h.update(str(rid).encode())
    hash_of_risk_items = h.hexdigest()

    # 7. State transition awaiting_human -> completed (R-9 必经)
    assert_can_transition("review", review.status, ReviewStatus.COMPLETED.value)
    review.status = ReviewStatus.COMPLETED.value
    review.completed_at = datetime.utcnow()

    # 8. Insert signature (append-only)
    sig = SignatureRecord(
        review_id=review.id,
        reviewer_id=reviewer_id,
        method=payload.method,
        signature_blob=payload.signature_blob,
        hash_of_document=payload.hash_of_document,
        hash_of_risk_items=hash_of_risk_items,
        signed_at=datetime.utcnow(),
        disclaimer_ack=True,
        tenant_id=tenant_id,
    )
    session.add(sig)
    await session.flush()

    # 9. Co-signers (best-effort; real impl looks up reviewer IDs)
    for co in payload.co_signers:
        co_id = int(co.get("reviewer_id", "0"))
        if co_id and co_id != reviewer_id:
            session.add(
                SignatureRecord(
                    review_id=review.id,
                    reviewer_id=co_id,
                    method=co.get("method", SignatureMethod.PLATFORM_DIGITAL.value),
                    signature_blob=co.get("signature_blob", ""),
                    hash_of_document=payload.hash_of_document,
                    hash_of_risk_items=hash_of_risk_items,
                    signed_at=datetime.utcnow(),
                    disclaimer_ack=True,
                    tenant_id=tenant_id,
                )
            )
    await session.commit()

    return SignResponse(
        signature_id=str(sig.id),
        review_id=str(review.id),
        method=payload.method,
        hash_of_document=payload.hash_of_document,
        signed_at=sig.signed_at,
        disclaimer_ack=True,
        triggered_exports=[],  # real impl queues export tasks
    )


# ---------------------------------------------------------------------------
# Co-sign
# ---------------------------------------------------------------------------

async def co_sign(
    session: AsyncSession,
    review_id: int,
    payload: CoSignRequest,
    tenant_id: str,
    reviewer_id: int,
) -> str:
    """Add a co-signer signature (api_spec §S9-2)."""
    review = await _load_review(session, review_id, tenant_id)
    if review.status != ReviewStatus.COMPLETED.value:
        raise EReviewNotAwaitingHuman(review.status)

    existing = (
        await session.execute(
            select(SignatureRecord).where(
                SignatureRecord.review_id == review.id,
                SignatureRecord.reviewer_id == reviewer_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ESignAlreadyExists(str(review.id))

    # Re-derive hashes from existing primary signature
    primary = (
        await session.execute(
            select(SignatureRecord).where(SignatureRecord.review_id == review.id)
        )
    ).scalars().first()
    sig = SignatureRecord(
        review_id=review.id,
        reviewer_id=reviewer_id,
        method=payload.method,
        signature_blob=payload.signature_blob,
        hash_of_document=primary.hash_of_document if primary else "",
        hash_of_risk_items=primary.hash_of_risk_items if primary else "",
        signed_at=datetime.utcnow(),
        disclaimer_ack=True,
        tenant_id=tenant_id,
    )
    session.add(sig)
    await session.commit()
    return str(sig.id)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

TERMINAL_RISK_STATUSES = {
    RiskItemStatus.ACCEPTED.value,
    RiskItemStatus.REJECTED.value,
    RiskItemStatus.EDITED.value,
    RiskItemStatus.COMMENTED.value,
    RiskItemStatus.RECLASSIFIED.value,
}


async def _open_risk_item_count(session: AsyncSession, review_id: int, tenant_id: str) -> int:
    from sqlalchemy import func as sa_func

    count = (
        await session.execute(
            select(sa_func.count(RiskItem.id)).where(
                RiskItem.review_id == review_id,
                RiskItem.tenant_id == tenant_id,
                RiskItem.status.notin_(TERMINAL_RISK_STATUSES),
            )
        )
    ).scalar_one() or 0
    return int(count)
