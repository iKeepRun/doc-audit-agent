"""Integration test: P-05 审核中页 (review list + detail)."""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_list_reviews(client, seeded_db, auth_headers):
    response = await client.get("/api/v1/reviews", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert "data" in body
    assert "pagination" in body
    assert len(body["data"]) >= 1
    item = body["data"][0]
    assert item["status"] in ("in_progress", "awaiting_human", "completed", "aborted")
    assert "issue_count" in item
    assert "high" in item["issue_count"]


@pytest.mark.asyncio
async def test_get_review_detail(client, seeded_db, auth_headers):
    review_id = seeded_db["review_id"]
    response = await client.get(f"/api/v1/reviews/{review_id}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["id"] == str(review_id)
    assert body["data"]["status"] == "in_progress"
    assert body["data"]["thread_id"] == seeded_db["thread_id"]


@pytest.mark.asyncio
async def test_get_review_not_found(client, auth_headers):
    response = await client.get("/api/v1/reviews/99999", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "E_NOT_FOUND_REVIEW"


@pytest.mark.asyncio
async def test_list_risk_items(client, seeded_db, auth_headers):
    review_id = seeded_db["review_id"]
    response = await client.get(
        f"/api/v1/risk-items?review_id={review_id}", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["data"]
    # 必有 3 个 risk_item, 严重度分布: high / medium / low
    sevs = sorted([item["severity"] for item in body["data"]])
    assert sevs == ["high", "low", "medium"]


@pytest.mark.asyncio
async def test_filter_risk_items_by_severity(client, seeded_db, auth_headers):
    review_id = seeded_db["review_id"]
    response = await client.get(
        f"/api/v1/risk-items?review_id={review_id}&severity=high",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert all(item["severity"] == "high" for item in data)


@pytest.mark.asyncio
async def test_get_risk_item_detail(client, seeded_db, auth_headers):
    rid = seeded_db["risk_item_high_id"]
    response = await client.get(f"/api/v1/risk-items/{rid}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["severity"] == "high"
    assert body["status"] == "open"


@pytest.mark.asyncio
async def test_mark_viewed_changes_status(client, seeded_db, auth_headers):
    rid = seeded_db["risk_item_low_id"]
    rv = await client.post(f"/api/v1/risk-items/{rid}/view", headers=auth_headers)
    assert rv.status_code == 204
    check = await client.get(f"/api/v1/risk-items/{rid}", headers=auth_headers)
    assert check.json()["data"]["status"] == "viewed"


@pytest.mark.asyncio
async def test_audit_summary(client, seeded_db, auth_headers):
    review_id = seeded_db["review_id"]
    response = await client.get(
        f"/api/v1/reviews/{review_id}/audit-summary", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["review_id"] == str(review_id)
    assert body["issue_total"] >= 3
    assert "by_status" in body
    assert "by_severity" in body
