"""Integration test: S9 final sign + co-sign (C-5 终签).

Covers:
  - C-5 终签必带 disclaimer_ack + hash_of_document == upload sha256
  - 不一致 -> E_HASH_MISMATCH
  - 终签必须在 awaiting_human 状态 (E_REVIEW_NOT_AWAITING_HUMAN 否则)
  - 终签前必须所有 RiskItem 已 closed (E_INCOMPLETE_RISK_ITEMS)
  - 重复终签 -> E_SIGN_ALREADY_EXISTS
  - Co-signer 追加 (EX-3)
"""

from __future__ import annotations

import pytest


async def _mark_all_viewed_and_closed(client, headers, ids):
    """Helper: mark all risk_items viewed, then close them (low+medium by accept)."""
    for rid in ids:
        await client.post(f"/api/v1/risk-items/{rid}/view", headers=headers)
        # We accept only low; for high we reclassify to low first.
        item = (await client.get(f"/api/v1/risk-items/{rid}", headers=headers)).json()["data"]
        if item["severity"] == "low":
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=headers,
                json={
                    "type": "accept",
                    "signature": "sig",
                    "disclaimer_ack": True,
                    "rule_logic_snapshot_hash": "0x" + "a" * 62,
                },
            )
        elif item["severity"] == "medium":
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=headers,
                json={
                    "type": "comment",
                    "signature": "n/a",
                    "disclaimer_ack": False,
                    "text": "comment",
                },
            )
        else:  # high
            # Reclassify to medium first
            await client.post(
                f"/api/v1/risk-items/{rid}/reclassify",
                headers=headers,
                json={
                    "from_severity": "high",
                    "to_severity": "medium",
                    "reason": "理由足够长的中文文本用于通过最小长度校验",
                },
            )
            # Then comment to close
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=headers,
                json={
                    "type": "comment",
                    "signature": "n/a",
                    "disclaimer_ack": False,
                    "text": "comment",
                },
            )


async def _move_review_to_awaiting_human(db, review_id):
    """Force the review into awaiting_human so sign is allowed."""
    from doc_audit_agent.domain.enums import ReviewStatus
    from sqlalchemy import update
    from doc_audit_agent.domain.models import Review

    await db.execute(
        update(Review)
        .where(Review.id == review_id)
        .values(status=ReviewStatus.AWAITING_HUMAN.value)
    )
    await db.commit()


# ---------------------------------------------------------------------------
# C-5: 终签必带 disclaimer_ack + 正确 hash
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c5_sign_requires_disclaimer_ack(
    client, seeded_db, auth_headers_persona_a, db
):
    """C-5: disclaimer_ack=false -> E_FINAL_SIGN_DISAGREEMENT."""
    review_id = seeded_db["review_id"]
    await _move_review_to_awaiting_human(db, review_id)

    response = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": seeded_db["document_sha256"],
            "disclaimer_ack": False,  # 故意
            "co_signers": [],
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "E_FINAL_SIGN_DISAGREEMENT"


@pytest.mark.asyncio
async def test_c5_sign_wrong_hash_returns_e_hash_mismatch(
    client, seeded_db, auth_headers_persona_a, db
):
    """C-5: hash 不一致 -> E_HASH_MISMATCH."""
    review_id = seeded_db["review_id"]
    await _move_review_to_awaiting_human(db, review_id)

    response = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": "0" * 64,  # 错误
            "disclaimer_ack": True,
            "co_signers": [],
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_HASH_MISMATCH"


@pytest.mark.asyncio
async def test_c5_sign_requires_awaiting_human_status(
    client, seeded_db, auth_headers_persona_a
):
    """不在 awaiting_human -> E_REVIEW_NOT_AWAITING_HUMAN."""
    review_id = seeded_db["review_id"]
    # 默认是 in_progress; 试签 -> 409
    response = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": seeded_db["document_sha256"],
            "disclaimer_ack": True,
            "co_signers": [],
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "E_REVIEW_NOT_AWAITING_HUMAN"


@pytest.mark.asyncio
async def test_c5_sign_requires_all_risk_items_closed(
    client, seeded_db, auth_headers_persona_a, db
):
    """所有 RiskItem 必须是 terminal 状态才能签."""
    review_id = seeded_db["review_id"]
    await _move_review_to_awaiting_human(db, review_id)

    response = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": seeded_db["document_sha256"],
            "disclaimer_ack": True,
            "co_signers": [],
        },
    )
    # 三个 risk_item 都是 open, 触发 E_INCOMPLETE_RISK_ITEMS
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "E_INCOMPLETE_RISK_ITEMS"


@pytest.mark.asyncio
async def test_c5_sign_happy_path(
    client, seeded_db, auth_headers_persona_a, db
):
    """完整 happy path: 关闭所有 risk_item -> 切到 awaiting_human -> 签."""
    review_id = seeded_db["review_id"]
    await _mark_all_viewed_and_closed(
        client,
        auth_headers_persona_a,
        [
            seeded_db["risk_item_low_id"],
            seeded_db["risk_item_medium_id"],
            seeded_db["risk_item_high_id"],
        ],
    )
    await _move_review_to_awaiting_human(db, review_id)

    response = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": seeded_db["document_sha256"],
            "disclaimer_ack": True,
            "co_signers": [],
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["method"] == "platform_digital"
    assert data["hash_of_document"] == seeded_db["document_sha256"]
    assert data["disclaimer_ack"] is True


# ---------------------------------------------------------------------------
# 重复终签防御
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_double_sign_returns_e_sign_already_exists(
    client, seeded_db, auth_headers_persona_a, db
):
    """同一 reviewer 重复签 -> E_SIGN_ALREADY_EXISTS (C-SIG-4)."""
    review_id = seeded_db["review_id"]
    await _mark_all_viewed_and_closed(
        client,
        auth_headers_persona_a,
        [
            seeded_db["risk_item_low_id"],
            seeded_db["risk_item_medium_id"],
            seeded_db["risk_item_high_id"],
        ],
    )
    await _move_review_to_awaiting_human(db, review_id)

    payload = {
        "method": "platform_digital",
        "signature_blob": "blob",
        "hash_of_document": seeded_db["document_sha256"],
        "disclaimer_ack": True,
        "co_signers": [],
    }
    r1 = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json=payload,
    )
    assert r1.status_code == 200

    r2 = await client.post(
        f"/api/v1/reviews/{review_id}/sign",
        headers=auth_headers_persona_a,
        json=payload,
    )
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "E_SIGN_ALREADY_EXISTS"


# ---------------------------------------------------------------------------
# Co-signer (S9-2)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cosign_requires_completed_review(
    client, seeded_db, auth_headers, db
):
    """Review 状态 != completed -> E_REVIEW_NOT_AWAITING_HUMAN (复用 4xx 错误)."""
    review_id = seeded_db["review_id"]
    response = await client.post(
        f"/api/v1/reviews/{review_id}/signatures",
        headers=auth_headers,
        json={"method": "platform_digital", "signature_blob": "blob"},
    )
    # 状态是 in_progress, 不是 completed -> 409
    assert response.status_code == 409
