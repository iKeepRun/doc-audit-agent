"""HITL 决策注入层 (Teammate 2 / T2).

落地于:
  - `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` §6 (C-1 ~ C-8)
  - `docs/06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md` §4.1
  - `docs/08_API规范/api_spec-v1.0.md` §S7-4 / S7-5 / S7-6
  - `docs/06_系统架构设计/data_model_spec-v1.0.md` Review / ReviewAction / AuditTrace

## 职责

1. `hitl_decision_node(state)` — LangGraph 决策点
   - 通过 `langgraph.types.interrupt()` 暂停图执行
   - 把当前 risk_item 的"待审核快照"暴露给前端
   - 收到 `Command(resume=...)` 后校验 + 路由

2. `resume_review(...)` — S7-4 后端核心
   - C-1: 1 次调用完成 Accept 三步 (前端 Step 1/2/3 合成 1 个 resume payload)
   - C-4: 后端真校验 `signature` + `disclaimer_ack`
   - C-6: comment 不修改 RiskItem.status (只写 AuditTrace)
   - C-7: reclassify 不在 (走独立 endpoint, 由 T3 的 issue_service.reclassify 处理)

3. `undo_review_action(...)` — S7-6 30s 撤销窗

4. `validate_decision_payload(...)` — 公开校验函数, 供 API 层 (T3) 复用

## 决策类型严格映射 (ADR-0001 §4.2.1)

| 04 T3 动作 | LangChain 决策类型 | 映射规则 |
|---|---|---|
| Accept  | approve | `decisions[0].type = "approve"` |
| Edit    | edit    | `decisions[0].type = "edit"`    |
| Reject  | reject  | `decisions[0].type = "reject"`  |
| Comment | respond | `decisions[0].type = "respond"` (C-6: 不构成决策) |
| Reclassify | **不经过 interrupt** | 走独立 endpoint `POST /risk-items/{id}/reclassify` |

## 关键不变式 (C-1 ~ C-8)

- C-1: Accept 三步 = 1 次 `Command(resume=...)`, 不拆 3 次
- C-4: payload 必含 `signature` + `disclaimer_ack=true` (后端真防御)
- C-6: comment 不修改 RiskItem.status
- C-7: Reclassify 走独立 endpoint
- C-8: 跨会话恢复 = 同一个 `thread_id` (template: `"review-{review_id}"`)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional, TypedDict

from langgraph.types import Command, interrupt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    AgentStepStatus,
    AgentStepType,
    ReviewStatus,
    RiskItemStatus,
    Severity,
)
from ..domain.errors import (
    EAlreadyAccepted,
    EDisclaimerRequired,
    EHitlRequired,
    ENotFoundReview,
    ENotFoundRiskItem,
    ESignatureRequired,
    EStateNotViewed,
    EUndoWindowExpired,
)
from ..domain.models import AgentStep, AuditTrace, Review, ReviewAction, RiskItem
from ..domain.schemas import ReviewActionRequest
from ..domain.state_machine import (
    IllegalStateTransition,
    assert_can_transition,
    is_terminal,
)
from ..services import issue_service
from .state import ReviewState, make_thread_id

logger = logging.getLogger(__name__)

# 04 EX-2: 30s 撤销窗
UNDO_WINDOW_SECONDS = 30

# 4 决策类型 (C-1/C-4/C-6/C-7 共同决定)
HITLDecisionType = Literal["accept", "edit", "reject", "comment"]


# ---------------------------------------------------------------------------
# 1) Interrupt Payload (前端 M-06 弹窗 Step 3 提交)
# ---------------------------------------------------------------------------

class HITLDecisionPayload(TypedDict, total=False):
    """前端 `Command(resume=...)` 注入的决策 payload.

    必含字段 (C-4 后端真校验):
      - type:            accept | edit | reject | comment
      - signature:       律师签名 (accept/edit/reject 必填; comment 填 "n/a")
      - disclaimer_ack:  bool (accept/edit/reject 必为 true)

    变体字段 (按 type 选填, 详见 api_spec §S7-4):
      - edited_text:                 edit 专属
      - annotation:                  edit 专属
      - diff_hash:                   edit 专属
      - reason:                      reject 专属
      - text:                        comment 专属
      - rule_logic_snapshot_hash:    accept 专属 (R-1 强引用)
    """

    # ---- C-4 公共字段 ----
    type: HITLDecisionType
    signature: str
    disclaimer_ack: bool

    # ---- edit ----
    edited_text: Optional[str]
    annotation: Optional[str]
    diff_hash: Optional[str]

    # ---- reject ----
    reason: Optional[str]

    # ---- comment ----
    text: Optional[str]

    # ---- accept (R-1 强引用) ----
    rule_logic_snapshot_hash: Optional[str]


# ---------------------------------------------------------------------------
# 2) Payload 校验 (C-4 后端真防御)
# ---------------------------------------------------------------------------

def validate_decision_payload(
    decision: dict[str, Any],
    *,
    risk_item_id: str | int | None = None,
) -> None:
    """C-1 + C-4 + C-6 后端真防御: 1 个 payload 包含全部字段, signature + disclaimer_ack 必填.

    抛出业务错误码 (api_spec §4):
      - E_SIGNATURE_REQUIRED: 缺 signature (R-4)
      - E_DISCLAIMER_REQUIRED: disclaimer_ack=false (R-6)
      - E_HITL_REQUIRED: severity=high 时不允许直接 accept
      - E_STATE_NOT_VIEWED: accept 前未 viewed
      - E_ALREADY_ACCEPTED: 重复 accept

    注意:
      - C-6: comment 不需要 signature + disclaimer_ack (signature 允许 "n/a", disclaimer_ack 允许 false)
      - C-7: reclassify **不**走此函数, 走 issue_service.reclassify
    """
    if not isinstance(decision, dict):
        raise ESignatureRequired()  # type: ignore[arg-type]
    if "type" not in decision:
        raise ESignatureRequired()

    decision_type = decision["type"]
    if decision_type not in ("accept", "edit", "reject", "comment"):
        raise ESignatureRequired()  # unknown type → 防御性拒绝

    # C-6: comment 跳过 signature + disclaimer_ack 强校验
    if decision_type == "comment":
        return

    # C-4: signature 必填
    sig = decision.get("signature")
    if not sig or sig == "n/a" or not str(sig).strip():
        raise ESignatureRequired()

    # C-4: disclaimer_ack 必为 true
    if not decision.get("disclaimer_ack"):
        raise EDisclaimerRequired()


async def pre_transition_guard(
    db: AsyncSession,
    risk_item_id: str | int,
    decision_type: str,
    tenant_id: str,
) -> RiskItem:
    """R-4 / R-9 状态机前置校验 (在调用 issue_service.submit_action 之前).

    返回 RiskItem ORM 行 (供后续 decision 字段写入).

    抛出:
      - E_NOT_FOUND_RISK_ITEM: 租户内找不到
      - E_STATE_NOT_VIEWED: accept/edit/reject 时 status=open 且 severity!=low
      - E_HITL_REQUIRED: severity=high 直接 accept
      - E_ALREADY_ACCEPTED: 重复 accept
    """
    ri = await _load_risk_item(db, risk_item_id, tenant_id)

    if decision_type == "comment":
        # C-6: comment 不触发状态机迁移, 无需前置校验
        return ri

    if decision_type in ("accept", "edit", "reject"):
        # R-4: accept/edit/reject 必须在 viewed (或 open + severity=low) 状态
        if ri.status == RiskItemStatus.OPEN.value and ri.severity != Severity.LOW.value:
            raise EStateNotViewed(str(ri.id))

        # R-9: high 风险必须经过 viewed 才能 accept
        if decision_type == "accept" and ri.severity == Severity.HIGH.value and ri.status == RiskItemStatus.OPEN.value:
            raise EHitlRequired(ri.severity)

        # 重复 accept 防御
        if decision_type == "accept" and ri.status == RiskItemStatus.ACCEPTED.value:
            raise EAlreadyAccepted(str(ri.review_id), str(ri.id))

    return ri


# ---------------------------------------------------------------------------
# 3) HITL Decision Node (LangGraph 节点; T1 在 supervisor_graph 里调用)
# ---------------------------------------------------------------------------

def hitl_decision_node(state: ReviewState) -> Command:
    """LangGraph 决策点 (ADR-0001 §4.1.1 hitl_decision_node).

    流程:
      1. 读 `state["current_risk_item_id"]` + `state["current_clause_text"]` + `state["current_severity"]`
      2. `interrupt({...})` 暂停图执行 + 把快照暴露给前端 (stream.interrupts)
      3. 前端 M-06 弹窗 Step 1/2/3 完成后 POST 一次
         `Command(resume={type, signature, disclaimer_ack, ...})`
      4. 校验 + 返回 Command(goto="proceed" | "abort")

    路由规则 (C-1 / ADR §4.3.2):
      - approve / edit / respond  → goto="proceed"   (继续 review)
      - reject                     → goto="abort"     (risk_item 标 rejected, 但 Review 仍继续其他 items)
      - system_timeout             → goto="abort"     (cron 触发, 不在本函数)
    """
    risk_item_id = state.get("current_risk_item_id")
    clause_text = state.get("current_clause_text", "")
    severity = state.get("current_severity", "medium")
    rule_logic = state.get("rule_logic") or state.get("current_rule_logic")
    playbook_ref = state.get("playbook_ref", "")

    if not risk_item_id:
        # 编程错误: 上游 supervisor 未设 current_risk_item_id 就走到了 HITL 节点
        raise ValueError("hitl_decision_node requires state['current_risk_item_id']")

    # --- 1. 触发 interrupt (pause + 暴露 payload) ---
    decision = interrupt({
        "question": f"请审核风险条款 ({severity})",
        "risk_item_id": risk_item_id,
        "rule_logic_snapshot": rule_logic,
        "original_text": clause_text,
        "severity": severity,
        "playbook_ref": playbook_ref,
        "thread_id": state.get("thread_id"),
        # Reclassify 不在 allowed_decisions (C-7 走独立 endpoint)
        "allowed_decisions": ["accept", "edit", "reject", "comment"],
    })

    # --- 2. 校验 resume payload (C-4 后端真防御) ---
    validate_decision_payload(decision, risk_item_id=risk_item_id)

    # --- 3. 决定下一步路由 ---
    decision_type = decision["type"]
    if decision_type in ("accept", "edit", "comment"):
        goto = "proceed"
    else:  # "reject"
        goto = "abort"

    return Command(
        update={
            "decision_payload": decision,
            "decision": decision,                       # 兼容 ADR §4.1.1
            "decided_at": _now().isoformat(),
            "reviewer": state.get("current_reviewer_id"),
            "awaiting_decision": False,
        },
        goto=goto,
    )


# ---------------------------------------------------------------------------
# 4) Resume Review (S7-4 后端核心: 5 动作提交)
# ---------------------------------------------------------------------------

async def resume_review(
    review_id: str | int,
    risk_item_id: str | int,
    decision: HITLDecisionPayload,
    db: AsyncSession,
    *,
    tenant_id: str,
    reviewer_id: int,
) -> dict[str, Any]:
    """S7-4 `POST /risk-items/{id}/review-actions` 的核心实现.

    C-1: 1 次调用完成 Accept 三步 (前端 Step 1/2/3 合成 1 个 resume payload).
    C-4: 后端校验 signature + disclaimer_ack.
    C-6: comment 不修改 RiskItem.status (issue_service.submit_action 已强制 COMMENTED
         状态; AuditTrace 由 issue_service 写).
    C-7: reclassify 不在 (走 issue_service.reclassify).

    行为:
      1. validate_decision_payload (C-4)
      2. pre_transition_guard (R-4 / R-9)
      3. issue_service.submit_action (写 ReviewAction 落库 + 状态机迁移)
      4. 30s 撤销窗
      5. 返回 api_spec §S7-4 响应 schema
    """
    # 1. 防御性校验 (C-4 后端真防御)
    validate_decision_payload(dict(decision), risk_item_id=risk_item_id)

    # 2. 状态机前置校验 (R-4 / R-9)
    ri = await pre_transition_guard(
        db,
        risk_item_id,
        decision["type"],
        tenant_id=tenant_id,
    )

    # 3. 委托给 issue_service.submit_action (T3 实现, 5 动作统一入口)
    payload = ReviewActionRequest(
        type=decision["type"],
        signature=decision.get("signature", "n/a"),
        disclaimer_ack=bool(decision.get("disclaimer_ack", False)),
        rule_logic_snapshot_hash=decision.get("rule_logic_snapshot_hash"),
        edited_text=decision.get("edited_text"),
        annotation=decision.get("annotation"),
        diff_hash=decision.get("diff_hash"),
        reason=decision.get("reason"),
        text=decision.get("text"),
    )
    response = await issue_service.submit_action(
        session=db,
        risk_item_id=ri.id,
        payload=payload,
        tenant_id=tenant_id,
        reviewer_id=reviewer_id,
    )

    # 4. 30s 撤销窗 (04 EX-2)
    undo_expires_at = _now() + timedelta(seconds=UNDO_WINDOW_SECONDS)

    # 5. 响应 schema (api_spec §S7-4)
    return {
        "review_action_id": response.review_action_id,
        "risk_item_id": response.risk_item_id,
        "type": response.type,
        "reviewer_id": response.reviewer_id,
        "created_at": response.created_at.isoformat() if hasattr(response.created_at, "isoformat") else str(response.created_at),
        "undo_window_expires_at": undo_expires_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# 5) Undo (S7-6: 30s 撤销窗)
# ---------------------------------------------------------------------------

async def undo_review_action(
    review_action_id: str | int,
    reason: str,
    db: AsyncSession,
    *,
    tenant_id: str,
) -> None:
    """S7-6 `POST /risk-items/{id}/undo` — 30s 撤销窗 (04 EX-2).

    注: 当前实现走 `risk_item_id` 路径 (issue_service.undo_action 是按 risk_item 反查
    最近一个未过期的 ReviewAction); API 层在调本函数前已经从 review_action_id 反查到
    risk_item_id, 然后调 `issue_service.undo_action`.

    错误:
      - E_UNDO_WINDOW_EXPIRED (409): 超过 30 秒
    """
    # 校验 review_action_id 属于本租户
    action = await _load_review_action(db, review_action_id, tenant_id)
    if action is None:
        raise EUndoWindowExpired(UNDO_WINDOW_SECONDS)

    if (
        action.undo_window_expires_at is None
        or _now() > action.undo_window_expires_at
    ):
        raise EUndoWindowExpired(UNDO_WINDOW_SECONDS)

    # 委托 issue_service.undo_action (按 risk_item 维度撤销, 与 api_spec S7-6 对齐)
    await issue_service.undo_action(
        session=db,
        risk_item_id=action.risk_item_id,
        reason=reason,
        tenant_id=tenant_id,
    )

    # 追加 AuditTrace (R-3)
    await _write_audit_trace_undo(db, action, reason, tenant_id)


# ---------------------------------------------------------------------------
# 6) Review 状态机迁移 (R-9 awaiting_human <-> in_progress)
# ---------------------------------------------------------------------------

async def transition_review(
    db: AsyncSession,
    review_id: str | int,
    to_state: str,
    *,
    tenant_id: str,
) -> None:
    """Review 状态机迁移 (R-9 禁止 in_progress -> completed 快路径).

    合法迁移 (state_machine.REVIEW_TRANSITIONS):
      - in_progress   -> awaiting_human (HITL 触发)
      - awaiting_human -> in_progress   (resume 后 continue)
      - awaiting_human -> completed     (终签完成)
      - 任意非终态     -> aborted        (超时)
      - 任意非终态     -> revoked        (用户撤销)
    """
    rv = await _load_review(db, review_id, tenant_id)
    if is_terminal("review", rv.status):
        # 终态不可迁
        raise IllegalStateTransition("review", rv.status, to_state)

    assert_can_transition("review", rv.status, to_state)
    rv.status = to_state
    if to_state == ReviewStatus.COMPLETED.value:
        rv.completed_at = _now()
    rv.updated_at = _now()
    await db.commit()


# ---------------------------------------------------------------------------
# 7) AuditTrace 写入 (R-3 必留)
# ---------------------------------------------------------------------------

async def _write_audit_trace_undo(
    db: AsyncSession,
    action: ReviewAction,
    reason: str,
    tenant_id: str,
) -> None:
    """追加 1 条 AuditTrace (R-3 append-only).

    注: AuditTrace 主表是 1:1 Review; 这里只在 audit_trace.ended_at 与 AgentStep.payload_json
    上做轻量追加, 完整的 span 落库留给 T3 的 trace_service 收口.
    """
    try:
        trace = (
            await db.execute(
                __select_audit_trace_by_review(action.review_id, tenant_id)
            )
        ).scalar_one_or_none()
        if trace is not None:
            # 增加 1 个 span (撤销事件) — undo 复用 RESCORE 槽位
            step = AgentStep(
                audit_trace_id=trace.id,
                step_type=AgentStepType.RESCORE.value,
                status=AgentStepStatus.SUCCESS.value,
                latency_ms=0,
                token_count=0,
                model_version="n/a",
                payload_json={
                    "event": "undo",
                    "review_action_id": str(action.id),
                    "reason": reason,
                },
                tenant_id=tenant_id,
            )
            db.add(step)
            trace.span_count = (trace.span_count or 0) + 1
            await db.commit()
    except Exception:  # pragma: no cover — R-3 trace 写入失败不影响主流程
        logger.exception("R-3 audit trace write failed (undo event) for action=%s", action.id)
        await db.rollback()


def __select_audit_trace_by_review(review_id: int, tenant_id: str):
    """Helper: select AuditTrace by (review_id, tenant_id)."""
    return select(AuditTrace).where(
        AuditTrace.review_id == review_id,
        AuditTrace.tenant_id == tenant_id,
    )


# ---------------------------------------------------------------------------
# 8) Helpers (private)
# ---------------------------------------------------------------------------

def _now() -> datetime:
    """UTC now (timezone-aware) — 对齐 api_spec §1.3 服务器存 UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)  # 写入 DB 用 naive UTC


async def _load_risk_item(
    db: AsyncSession, risk_item_id: str | int, tenant_id: str
) -> RiskItem:
    ri = (
        await db.execute(
            select(RiskItem).where(
                RiskItem.id == int(risk_item_id),
                RiskItem.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if ri is None:
        raise ENotFoundRiskItem(str(risk_item_id))
    return ri


async def _load_review(
    db: AsyncSession, review_id: str | int, tenant_id: str
) -> Review:
    rv = (
        await db.execute(
            select(Review).where(
                Review.id == int(review_id),
                Review.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if rv is None:
        raise ENotFoundReview(str(review_id))
    return rv


async def _load_review_action(
    db: AsyncSession, review_action_id: str | int, tenant_id: str
) -> ReviewAction | None:
    return (
        await db.execute(
            select(ReviewAction).where(
                ReviewAction.id == int(review_action_id),
                ReviewAction.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()


# ---------------------------------------------------------------------------
# 9) 公开符号 (供 T1 supervisor_graph 与 T3 api 层 import)
# ---------------------------------------------------------------------------

__all__ = [
    "HITLDecisionPayload",
    "HITLDecisionType",
    "UNDO_WINDOW_SECONDS",
    "validate_decision_payload",
    "pre_transition_guard",
    "hitl_decision_node",
    "resume_review",
    "undo_review_action",
    "transition_review",
    "make_thread_id",  # re-export from .state, 供 API 层构造 C-8 thread_id
]
