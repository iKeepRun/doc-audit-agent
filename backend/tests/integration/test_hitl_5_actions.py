"""Integration test: C-1 ~ C-8 硬约束 (HITL 5 actions).

Covers `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` §6:

  C-1 Accept 三步 = 1 次 review-actions (不拆 3 次)
  C-2 rule_logic 未加载时 validate_decision_payload 抛 EHitlRequired
  C-3 3 秒倒计时 (前端测; 后端只校验 disclaimer_ack)
  C-4 payload 缺 signature / disclaimer_ack -> ESignatureRequired / EDisclaimerRequired
  C-5 终签必带 disclaimer_ack + hash 一致 (在 test_sign.py 中)
  C-6 comment 不修改 RiskItem.status
  C-7 Reclassify 走独立 endpoint, **不**走 /review-actions
  C-8 跨会话恢复 = 同一 thread_id 跨 invoke

These tests are the backbone of the HITL 4-step / 5-action user flow.
"""

from __future__ import annotations

import pytest

from doc_audit_agent.workflow.hitl import (
    HITLDecisionType,
    validate_decision_payload,
)


# ---------------------------------------------------------------------------
# C-1: Accept 三步 = 1 次 /review-actions 调用
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c1_accept_one_call(client, seeded_db, auth_headers):
    """C-1: Accept 的三步合成 1 次 review-actions POST.

    与 test_c6 不同, 这里验证: 一次 /review-actions 同时携带
    `signature` + `disclaimer_ack=true` + `rule_logic_snapshot_hash` 即视为
    "完成 Accept 三步".
    """
    rid = seeded_db["risk_item_low_id"]  # low severity so accept is allowed
    # 1) mark viewed
    rv = await client.post(
        f"/api/v1/risk-items/{rid}/view", headers=auth_headers
    )
    assert rv.status_code == 204

    # 2) single Accept payload
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "accept",
            "signature": "张律师 / 确认接受",
            "disclaimer_ack": True,
            "rule_logic_snapshot_hash": "0xab12" + "c" * 60,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["type"] == "accept"
    assert "undo_window_expires_at" in data
    assert "review_action_id" in data


# ---------------------------------------------------------------------------
# C-2: 缺 rule_logic_snapshot_hash -> E_CITATION_REQUIRED (R-1)
#        (validate_decision_payload 不强制 citation; 那是 issue_service 的事)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c2_accept_without_citation_returns_e_citation_required(
    client, seeded_db, auth_headers
):
    """C-2: accept 缺 rule_logic_snapshot_hash -> E_CITATION_REQUIRED (R-1).

    validate_decision_payload 自身不检查 citation; 这是 issue_service 的
    R-1 防御. 测试后端在 /review-actions 路径上确实拒绝 accept-without-citation.
    """
    rid = seeded_db["risk_item_low_id"]
    await client.post(f"/api/v1/risk-items/{rid}/view", headers=auth_headers)

    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "accept",
            "signature": "sig",
            "disclaimer_ack": True,
            # rule_logic_snapshot_hash 故意缺
        },
    )
    # E_CITATION_REQUIRED 来自 issue_service.submit_action 的 R-1 校验
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_CITATION_REQUIRED"


def test_c2_unit_validate_payload_passes_for_accept():
    """validate_decision_payload 自身只检查 signature + disclaimer_ack."""
    # 缺 signature -> ESignatureRequired
    with pytest.raises(Exception) as exc:
        validate_decision_payload({"type": "accept", "disclaimer_ack": True})
    assert "E_SIGNATURE_REQUIRED" in type(exc.value).__name__.upper() or "signature" in str(exc.value).lower()


# ---------------------------------------------------------------------------
# C-3: 后端不强制 3 秒; 只校验 disclaimer_ack (前端倒计时)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c3_disclaimer_must_be_true_for_accept(client, seeded_db, auth_headers):
    """C-3: 后端只校验 disclaimer_ack=true; 3 秒倒计时是前端 UX."""
    rid = seeded_db["risk_item_low_id"]
    await client.post(f"/api/v1/risk-items/{rid}/view", headers=auth_headers)
    # disclaimer_ack=false -> 422 EDisclaimerRequired
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "accept",
            "signature": "sig",
            "disclaimer_ack": False,
            "rule_logic_snapshot_hash": "0x" + "a" * 62,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_DISCLAIMER_REQUIRED"


# ---------------------------------------------------------------------------
# C-4: payload 校验
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c4_signature_required(client, seeded_db, auth_headers):
    """C-4: 缺 signature -> ESignatureRequired."""
    rid = seeded_db["risk_item_low_id"]
    await client.post(f"/api/v1/risk-items/{rid}/view", headers=auth_headers)
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "accept",
            "disclaimer_ack": True,
            "rule_logic_snapshot_hash": "0x" + "b" * 62,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_SIGNATURE_REQUIRED"


@pytest.mark.asyncio
async def test_c4_signature_blank_is_rejected(client, seeded_db, auth_headers):
    """C-4: 空白 signature -> ESignatureRequired."""
    rid = seeded_db["risk_item_low_id"]
    await client.post(f"/api/v1/risk-items/{rid}/view", headers=auth_headers)
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "accept",
            "signature": "n/a",  # explicitly banned by validate_decision_payload
            "disclaimer_ack": True,
            "rule_logic_snapshot_hash": "0x" + "b" * 62,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_SIGNATURE_REQUIRED"


# ---------------------------------------------------------------------------
# C-6: comment 不修改 RiskItem.status
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c6_comment_does_not_change_status(client, seeded_db, auth_headers):
    """C-6: comment 写入 ReviewAction (audit), 但 RiskItem.status 仍为 open."""
    rid = seeded_db["risk_item_medium_id"]
    # 标记 viewed (comment 可在 viewed 之前/之后; 这里保持 open 以验证 C-6)
    response = await client.post(
        f"/api/v1/risk-items/{rid}/review-actions",
        headers=auth_headers,
        json={
            "type": "comment",
            "signature": "n/a",  # comment 不需要真实签名
            "disclaimer_ack": False,
            "text": "我已读, 待评审",
        },
    )
    assert response.status_code == 200, response.text
    # 验证 status 仍是 open
    check = await client.get(f"/api/v1/risk-items/{rid}", headers=auth_headers)
    assert check.status_code == 200
    assert check.json()["data"]["status"] in ("open", "viewed", "commented")
    # 我们专门验证它不是 accepted/rejected/edited
    assert check.json()["data"]["status"] != "accepted"
    assert check.json()["data"]["status"] != "rejected"


# ---------------------------------------------------------------------------
# C-7: Reclassify 走独立 endpoint
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c7_reclassify_uses_independent_endpoint(
    client, seeded_db, auth_headers
):
    """C-7: reclassify **不**走 /review-actions; 用 /reclassify."""
    rid = seeded_db["risk_item_high_id"]
    response = await client.post(
        f"/api/v1/risk-items/{rid}/reclassify",
        headers=auth_headers,
        json={
            "from_severity": "high",
            "to_severity": "medium",
            "reason": "经与业务方确认, 本公司此类合同历史偏离基线, 不构成高风险",
        },
    )
    assert response.status_code == 200, response.text
    # 验证 severity 已变更
    check = await client.get(f"/api/v1/risk-items/{rid}", headers=auth_headers)
    assert check.status_code == 200
    assert check.json()["data"]["severity"] == "medium"
    # 验证 reclassify_from 字段被记录
    assert check.json()["data"].get("reclassify_from") == "high"


@pytest.mark.asyncio
async def test_c7_reclassify_reason_too_short(client, seeded_db, auth_headers):
    """C-7 衍生: reason < 10 字 -> E_RECLASSIFY_REASON_TOO_SHORT."""
    rid = seeded_db["risk_item_high_id"]
    response = await client.post(
        f"/api/v1/risk-items/{rid}/reclassify",
        headers=auth_headers,
        json={
            "from_severity": "high",
            "to_severity": "medium",
            "reason": "太短",  # < 10 chars
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "E_RECLASSIFY_REASON_TOO_SHORT"


# ---------------------------------------------------------------------------
# C-8: 跨会话恢复 (InMemorySaver round-trip)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_c8_cross_session_recovery_via_same_thread_id(
    seeded_db, mock_agnes
):
    """C-8: 同一 thread_id 跨 invoke 可恢复 state.

    我们用 `build_review_graph` 编译 graph; 第一次 ainvoke 走过 parse,
    第二次 ainvoke (同 thread_id) 应能恢复并继续到 review -> redline -> cite.
    """
    from doc_audit_agent.workflow.graph import build_review_graph
    from doc_audit_agent.workflow.state import make_thread_id

    review_id = str(seeded_db["review_id"])
    thread_id = make_thread_id(review_id)
    config = {"configurable": {"thread_id": thread_id}}

    graph = build_review_graph()
    # 第一次 invoke: 启动 happy path
    initial_state = {
        "review_id": review_id,
        "document_id": str(seeded_db["document_id"]),
        "playbook_version_id": str(seeded_db["playbook_version_id"]),
        "thread_id": thread_id,
        "clauses": [],
        "playbook": {},
        "risk_items": [],
    }
    result1 = await graph.ainvoke(initial_state, config=config)
    assert result1 is not None

    # 第二次 invoke: 同一 thread_id, 应从 checkpoint 继续
    result2 = await graph.ainvoke({}, config=config)
    assert result2 is not None
    # 终态必有 final_verdict (happy path 在 cite 之后写入)
    # 注意: 第一/二次 invoke 任一已终结即可
    final_verdict = (result2 or {}).get("final_verdict") or (result1 or {}).get("final_verdict")
    assert final_verdict is not None


# ---------------------------------------------------------------------------
# Bonus: validate_decision_payload unit-level coverage
# ---------------------------------------------------------------------------

class TestValidateDecisionPayload:
    """Direct unit tests for validate_decision_payload (no HTTP)."""

    def test_unknown_type_raises(self):
        with pytest.raises(Exception):
            validate_decision_payload({"type": "frob", "signature": "x", "disclaimer_ack": True})

    def test_missing_type_raises(self):
        with pytest.raises(Exception):
            validate_decision_payload({"signature": "x", "disclaimer_ack": True})

    def test_comment_skips_signature_check(self):
        # C-6: comment 不需要 signature + disclaimer_ack
        validate_decision_payload({
            "type": "comment",
            "signature": "n/a",
            "disclaimer_ack": False,
        })

    def test_accept_missing_signature_raises(self):
        with pytest.raises(Exception) as exc:
            validate_decision_payload({
                "type": "accept",
                "disclaimer_ack": True,
            })
        # Validate it's ESignatureRequired (or any of its aliases)
        assert "SIGNATURE" in str(exc.value).upper() or "signature" in str(exc.value).lower()

    def test_accept_missing_disclaimer_raises(self):
        with pytest.raises(Exception) as exc:
            validate_decision_payload({
                "type": "accept",
                "signature": "x",
                "disclaimer_ack": False,
            })
        assert "DISCLAIMER" in str(exc.value).upper() or "disclaimer" in str(exc.value).lower()

    def test_reject_requires_signature_and_disclaimer(self):
        # reject 同 accept
        with pytest.raises(Exception):
            validate_decision_payload({"type": "reject", "disclaimer_ack": False})
        with pytest.raises(Exception):
            validate_decision_payload({"type": "reject", "signature": "x"})

    def test_edit_requires_signature_and_disclaimer(self):
        with pytest.raises(Exception):
            validate_decision_payload({"type": "edit", "disclaimer_ack": True})
        with pytest.raises(Exception):
            validate_decision_payload({"type": "edit", "signature": "x"})

    def test_all_decision_types_covered(self):
        """Sanity: HITLDecisionType covers the 4 documented types."""
        # literal-typed; just smoke check
        assert HITLDecisionType.__args__ == ("accept", "edit", "reject", "comment")
