"""Integration test: 跨租户隔离 (E_PERM_TENANT_MISMATCH).

Per `docs/08_API规范/api_spec-v1.0.md` §1.2:
  - X-Tenant-Id header MUST match JWT.tenant_id; mismatch -> 401.
  - 跨租户访问资源 -> 404 (not 200 with leak), 401 if header mismatch.

We seed data in tenant `t_test`, then attempt every key endpoint
from tenant `t_other` and from no-tenant at all.
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# X-Tenant-Id 缺失 / 不匹配 -> 401 E_PERM_TENANT_MISMATCH
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_missing_x_tenant_id_returns_401(client, make_token):
    token = make_token(reviewer_id="1002", tenant_id="t_test", persona="p_b")
    response = await client.get(
        "/api/v1/documents/1",
        headers={"Authorization": f"Bearer {token}"},  # no X-Tenant-Id
    )
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "E_PERM_TENANT_MISMATCH"


@pytest.mark.asyncio
async def test_x_tenant_id_mismatch_returns_401(client, make_token):
    token = make_token(reviewer_id="1002", tenant_id="t_test", persona="p_b")
    response = await client.get(
        "/api/v1/documents/1",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Tenant-Id": "t_attacker",  # not matching jwt
        },
    )
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "E_PERM_TENANT_MISMATCH"


@pytest.mark.asyncio
async def test_missing_authorization_returns_401(client):
    response = await client.get(
        "/api/v1/documents/1",
        headers={"X-Tenant-Id": "t_test"},
    )
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# 跨租户访问种子数据 -> 404 (resource not found, not 200 with leak)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cross_tenant_document_returns_404(
    client, seeded_db, auth_headers_other_tenant
):
    doc_id = seeded_db["document_id"]
    response = await client.get(
        f"/api/v1/documents/{doc_id}", headers=auth_headers_other_tenant
    )
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "E_NOT_FOUND_DOCUMENT"


@pytest.mark.asyncio
async def test_cross_tenant_review_returns_404(
    client, seeded_db, auth_headers_other_tenant
):
    review_id = seeded_db["review_id"]
    response = await client.get(
        f"/api/v1/reviews/{review_id}", headers=auth_headers_other_tenant
    )
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "E_NOT_FOUND_REVIEW"


@pytest.mark.asyncio
async def test_cross_tenant_risk_item_returns_404(
    client, seeded_db, auth_headers_other_tenant
):
    rid = seeded_db["risk_item_low_id"]
    response = await client.get(
        f"/api/v1/risk-items/{rid}", headers=auth_headers_other_tenant
    )
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "E_NOT_FOUND_RISK_ITEM"


@pytest.mark.asyncio
async def test_cross_tenant_review_actions_returns_404(
    client, seeded_db, auth_headers_other_tenant
):
    rid = seeded_db["risk_item_low_id"]
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers_other_tenant,
        json={
            "type": "comment",
            "signature": "n/a",
            "disclaimer_ack": False,
            "text": "x",
        },
    )
    # tenant 过滤 -> 找不到 risk_item -> 404
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_cross_tenant_list_documents_empty(
    client, seeded_db, auth_headers_other_tenant
):
    """t_other 不应看到 t_test 的 document 列表 (空 data)."""
    response = await client.get(
        "/api/v1/documents", headers=auth_headers_other_tenant
    )
    assert response.status_code == 200
    body = response.json()
    # 不应该有 t_test 的 document
    assert body["data"] == [] or all(
        item.get("tenant_id") in (None, "t_other") for item in body["data"]
    )
    # 我们的实现不返回 tenant_id 字段; 简单检查 data 是空 list
    assert body["data"] == []
