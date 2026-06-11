"""ReviewState TypedDict for the LangGraph supervisor graph.

This is the *only* state shape the supervisor graph knows about. It is
persisted by the checkpointer (C-8 跨会话恢复) at every super-step boundary
(ADR-0001 §4.4.3 — "LangGraph creates a checkpoint at each super-step
boundary. A super-step is a single 'tick' of the graph where all nodes
scheduled for that step execute").

Threading template (C-8):
    thread_id = "review-{review_id}"

Field-by-field justification (mirrors `docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md`
§4.1 + `docs/06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md` §4.1.1):

    review_id / document_id / playbook_version_id
        Identifiers created upstream (S4-1 `POST /api/v1/reviews` etc.).
    thread_id
        The `thread_id` passed to `config["configurable"]` so the checkpointer
        can resume a paused graph on a later request.
    clauses / playbook
        Inputs from S3-4 (`GET /api/v1/documents/{id}/clauses`) and S11-3
        (`GET /api/v1/playbook-versions/{id}`).
    messages
        The running conversation. Uses `add_messages` reducer so subagent
        outputs get appended in order.
    current_subagent
        The supervisor's scratchpad: which subagent did it just dispatch
        to? `route_supervisor` reads this to decide the next edge.
    current_risk_item_id
        When the supervisor is in HITL mode it pins this so the T2-injected
        `interrupt()` payload can include it (C-1: Accept payload 必含
        signature + disclaimer_ack; this id is also required).
    awaiting_decision / decision_payload
        C-1: 一次 resume payload, C-4: payload 必含 signature + disclaimer_ack.
        T2 will read `decision_payload` after `Command(resume=...)` resumes
        the graph.
    risk_items / audit_trace
        Outputs consumed by S7 (Issue Service) and S5 (Trace Logger).
    final_verdict
        Set when the supervisor decides the run is done; the conditional
        edge routes to END.

NOTE: the T2 owner will inject `awaiting_decision` handling and the actual
`interrupt()` call inside `supervisor_node`; the field is reserved here so
the state shape stays stable across T1 and T2.
"""

from __future__ import annotations

from typing import Annotated, Any, Optional, TypedDict

from langgraph.graph import add_messages


class ReviewState(TypedDict, total=False):
    """LangGraph supervisor state (C-8 持久化在 checkpointer).

    `total=False` is deliberate: every subagent / supervisor step writes a
    partial update; the checkpointer is responsible for merging them. This
    matches LangGraph's recommended pattern for incrementally-built state.
    """

    # ---- 标识 (persisted; immutable for the lifetime of the run) ----
    review_id: str
    thread_id: str
    document_id: str
    playbook_version_id: str

    # ---- 输入 (read by subagents) ----
    clauses: list[dict]
    playbook: dict

    # ---- Agent 步骤累积 (append-only) ----
    messages: Annotated[list, add_messages]
    current_subagent: Optional[str]  # "parse" | "review" | "redline" | "cite"
    current_risk_item_id: Optional[str]

    # ---- HITL 状态 (C-1, C-4) ----
    # T2 will flip `awaiting_decision=True` when it calls interrupt() and
    # set `decision_payload` after the frontend posts a Command(resume=...).
    awaiting_decision: bool
    decision_payload: Optional[dict]

    # ---- 输出 (consumed by Issue Service / Trace Logger) ----
    risk_items: list[dict]
    audit_trace: list[dict]
    final_verdict: Optional[dict]


# ---------------------------------------------------------------------------
# Convenience constants — used by `graph.route_supervisor` to label the
# 4 subagent names without typos. These are NOT part of the persisted
# state; they live here purely as a single source of truth.
# ---------------------------------------------------------------------------
SUBAGENT_PARSE = "parse"
SUBAGENT_REVIEW = "review"
SUBAGENT_REDLINE = "redline"
SUBAGENT_CITE = "cite"

ALL_SUBAGENTS = (SUBAGENT_PARSE, SUBAGENT_REVIEW, SUBAGENT_REDLINE, SUBAGENT_CITE)
SUBAGENT_NAMES = type("SUBAGENT_NAMES", (), {name: name for name in ALL_SUBAGENTS})


def make_thread_id(review_id: str) -> str:
    """Build the canonical `thread_id` (C-8).

    Template: ``"review-{review_id}"`` per
    `langchain_hitl_arch-v1.0.md` §4.1 and `adr-0001` §4.3.1.
    """
    return f"review-{review_id}"


def new_audit_step(
    step_type: str,
    *,
    status: str = "running",
    payload: Optional[dict] = None,
    result: Optional[dict] = None,
    error: Optional[str] = None,
) -> dict:
    """Build an `AgentStep`-shaped audit entry (D-7 append-only).

    Mirrors `data_model_spec-v1.0.md` §2 table #18 (`agent_step`) and
    `domain/enums.py` `AgentStepType` / `AgentStepStatus`.

    This helper does NOT touch the DB. The audit_trace list in the graph
    state is what later gets persisted by the T3 owner via the AuditTrace
    service.
    """
    step: dict[str, Any] = {
        "step_type": step_type,
        "status": status,
    }
    if payload is not None:
        step["payload"] = payload
    if result is not None:
        step["result"] = result
    if error is not None:
        step["error"] = error
    return step
