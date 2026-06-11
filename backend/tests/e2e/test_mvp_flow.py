"""End-to-end test: UC-1 MVP 完整链路.

Walks through the canonical happy path (without real LLM calls):

  1. Upload a document (POST /documents)
  2. List & view the document
  3. Create a review (POST /reviews)
  4. List risk items (GET /risk-items?review_id=...)
  5. Mark each risk item as viewed (POST /risk-items/{id}/view)
  6. For each risk item:
       - if low: accept (POST /review-actions)
       - if medium: comment
       - if high: reclassify to medium, then comment
  7. Move review to awaiting_human (manual state update)
  8. Final sign (POST /reviews/{id}/sign)
  9. Verify review is completed

This is a high-level smoke test; detailed assertion tests live in
`tests/integration/`.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_mvp_happy_path(client, seeded_db, auth_headers, auth_headers_persona_a, db):
    """UC-1 端到端: upload -> review -> risk_items -> close -> sign."""
    # 1) 上传一个新文档 (sha 必须唯一)
    new_sha = "d" * 64
    upload_response = await client.post(
        "/api/v1/documents",
        headers=auth_headers,
        json={
            "original_filename": "uc1.docx",
            "mime_type": "application/pdf",
            "byte_size": 1_000_000,
            "sha256": new_sha,
            "object_key": "uploads/uc1/uc1.pdf",
            "playbook_version_id": str(seeded_db["playbook_version_id"]),
            "language": "zh-CN",
            "opt_in_train": False,
        },
    )
    assert upload_response.status_code in (200, 202), upload_response.text
    document_id = upload_response.json()["data"]["document_id"]

    # 2) 验证可读
    doc_response = await client.get(
        f"/api/v1/documents/{document_id}", headers=auth_headers
    )
    assert doc_response.status_code == 200
    assert doc_response.json()["data"]["id"] == document_id

    # 3) 创建 review
    review_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "document_id": document_id,
            "playbook_version_id": str(seeded_db["playbook_version_id"]),
            "sla_hours": 24,
        },
    )
    assert review_response.status_code in (200, 201), review_response.text
    review_id = review_response.json()["data"]["id"]

    # 4) List risk items (注意: 新 review 没有 risk_item, 这是 seed 的 review 才有)
    seed_review_id = seeded_db["review_id"]
    risk_response = await client.get(
        f"/api/v1/risk-items?review_id={seed_review_id}", headers=auth_headers
    )
    assert risk_response.status_code == 200
    risk_items = risk_response.json()["data"]
    assert len(risk_items) == 3

    # 5) 关闭所有 risk_item
    for ri in risk_items:
        rid = ri["id"]
        # view
        rv = await client.post(
            f"/api/v1/risk-items/{rid}/view", headers=auth_headers
        )
        assert rv.status_code == 204
        sev = ri["severity"]
        if sev == "low":
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=auth_headers,
                json={
                    "type": "accept",
                    "signature": "demo",
                    "disclaimer_ack": True,
                    "rule_logic_snapshot_hash": "0x" + "a" * 62,
                },
            )
        elif sev == "medium":
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=auth_headers,
                json={
                    "type": "comment",
                    "signature": "n/a",
                    "disclaimer_ack": False,
                    "text": "ok",
                },
            )
        else:  # high
            await client.post(
                f"/api/v1/risk-items/{rid}/reclassify",
                headers=auth_headers,
                json={
                    "from_severity": "high",
                    "to_severity": "medium",
                    "reason": "理由足够长的中文文本以通过最小长度校验 (≥10)",
                },
            )
            await client.post(
                f"/api/v1/risk-items/{rid}/review-actions",
                headers=auth_headers,
                json={
                    "type": "comment",
                    "signature": "n/a",
                    "disclaimer_ack": False,
                    "text": "ok",
                },
            )

    # 6) 切到 awaiting_human (实际由 workflow 完成; 测试中手动)
    from doc_audit_agent.domain.enums import ReviewStatus
    from doc_audit_agent.domain.models import Review
    from sqlalchemy import update

    await db.execute(
        update(Review)
        .where(Review.id == seed_review_id)
        .values(status=ReviewStatus.AWAITING_HUMAN.value)
    )
    await db.commit()

    # 7) Final sign
    sign_response = await client.post(
        f"/api/v1/reviews/{seed_review_id}/sign",
        headers=auth_headers_persona_a,
        json={
            "method": "platform_digital",
            "signature_blob": "blob",
            "hash_of_document": seeded_db["document_sha256"],
            "disclaimer_ack": True,
            "co_signers": [],
        },
    )
    assert sign_response.status_code == 200, sign_response.text
    signed = sign_response.json()["data"]
    assert signed["method"] == "platform_digital"
    assert signed["disclaimer_ack"] is True

    # 8) Review 状态变为 completed
    detail = await client.get(
        f"/api/v1/reviews/{seed_review_id}", headers=auth_headers
    )
    assert detail.json()["data"]["status"] == "completed"


@pytest.mark.asyncio
async def test_mvp_sse_progress(client, seeded_db, auth_headers):
    """MVP 进度流: parse-status + trace/sse + notifications 端点都可访问."""
    document_id = seeded_db["document_id"]
    review_id = seeded_db["review_id"]

    # parse-status (just check 200)
    r1 = await client.get(
        f"/api/v1/documents/{document_id}/parse-status", headers=auth_headers
    )
    # httpx 非流式读取会读完整 body
    assert r1.status_code == 200

    # trace/sse
    r2 = await client.get(
        f"/api/v1/reviews/{review_id}/trace/sse", headers=auth_headers
    )
    assert r2.status_code == 200

    # notifications/stream
    r3 = await client.get(
        "/api/v1/notifications/stream", headers=auth_headers
    )
    assert r3.status_code == 200
