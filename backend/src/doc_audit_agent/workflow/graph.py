"""Supervisor graph — the LangGraph `StateGraph` that orchestrates the
4 subagents.

This is the file the `main.py`/API layer imports. The graph topology
follows the LangChain HITL ADR (`docs/06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md`)
verbatim:

  - supervisor + 4 subagents (parse / review / redline / cite)
  - supervisor is the routing brain; subagents never call each other
  - supervisor `compile(checkpointer=...)`; subagents do NOT receive a
    checkpointer (per-invocation isolation, ADR-0001 §4.2.2)
  - single dispatch `task` tool with enum constraint (ADR-0001 §4.2.2)
  - `thread_id = "review-{review_id}"` template (C-8)
  - HITL `interrupt()` and `Command(resume=...)` are NOT wired here —
    that is T2's responsibility. The `supervisor_node` body is left
    intentionally minimal so T2 can drop in `interrupt(...)` + the
    routing branches that follow `Command(resume=...)`.

Edge layout:

    START -> supervisor
    supervisor --(current_subagent is None / "parse")--> "parse"
    supervisor --(current_subagent == "review")--> "review"
    supervisor --(current_subagent == "redline")--> "redline"
    supervisor --(current_subagent == "cite")--> "cite"
    supervisor --(current_subagent == "done")--> END
    parse     -> supervisor
    review    -> supervisor
    redline   -> supervisor
    cite      -> supervisor

`route_supervisor` is the single conditional edge function. It reads
`state["current_subagent"]` (set by the subagent's last update) and
returns the next node name. On the first invocation
`current_subagent` is unset, so we kick off the canonical happy path:
parse -> review -> redline -> cite -> END.
"""

from __future__ import annotations

import logging
from typing import Any, Literal, Optional

from langgraph.graph import END, START, StateGraph

from .checkpointer import get_checkpointer, make_checkpointer
from .state import (
    ReviewState,
    SUBAGENT_CITE,
    SUBAGENT_PARSE,
    SUBAGENT_REDLINE,
    SUBAGENT_REVIEW,
    new_audit_step,
)
from .subagents import cite, parse, redline, review
from .tools import register_subagents

logger = logging.getLogger(__name__)


# Canonical happy-path order. The supervisor's first invocation starts
# at index 0; each subagent's return value advances the index.
_HAPPY_PATH: tuple[str, ...] = (
    SUBAGENT_PARSE,
    SUBAGENT_REVIEW,
    SUBAGENT_REDLINE,
    SUBAGENT_CITE,
)


# ---------------------------------------------------------------------------
# Supervisor node (T1 stub; T2 will inject `interrupt()` here).
# ---------------------------------------------------------------------------
def supervisor_node(state: ReviewState) -> dict:
    """Supervisor node: decide the next subagent (or END).

    Behaviour:
      - If `state["final_verdict"]` is set, return a no-op update —
        `route_supervisor` will see `current_subagent == "done"` and
        route to END.
      - Otherwise, look at `state["current_subagent"]`:
          * unset  -> kick off the happy path (parse first).
          * already at index 3 (cite) -> set `final_verdict` and END.
          * else   -> advance the index by 1.

    The supervisor is *deterministic* in T1; we do not call an LLM
    here. A future revision can replace this body with a tool-calling
    LLM (using the `task` tool from `tools.py`) to allow non-linear
    routing (e.g. skipping `redline` when there are no high/medium
    risks).

    T2 will replace the body of this function (or wrap it) with the
    HITL `interrupt()` call:
        if any risk_item.severity == "high":
            interrupt({"rule_logic_snapshot": ..., ...})
    T2 also owns the post-`Command(resume=...)` routing logic.
    """
    risk_items = state.get("risk_items") or []
    final_verdict = state.get("final_verdict")
    current = state.get("current_subagent")

    if final_verdict is not None:
        # Already done; just bounce the conditional edge to END.
        return {}

    if current is None:
        # First invocation — start at parse.
        return {
            "current_subagent": SUBAGENT_PARSE,
            "audit_trace": [
                new_audit_step(
                    "verdict",
                    status="running",
                    payload={"phase": "dispatch", "next": SUBAGENT_PARSE},
                )
            ],
        }

    if current == SUBAGENT_PARSE:
        nxt = SUBAGENT_REVIEW
    elif current == SUBAGENT_REVIEW:
        nxt = SUBAGENT_REDLINE
    elif current == SUBAGENT_REDLINE:
        nxt = SUBAGENT_CITE
    elif current == SUBAGENT_CITE:
        # Cite was the last subagent. Build a minimal final verdict
        # so the next conditional-edge evaluation routes to END.
        return {
            "current_subagent": "done",
            "final_verdict": {
                "summary": "review complete (T1 stub)",
                "risk_count": len(risk_items),
            },
            "audit_trace": [
                new_audit_step(
                    "verdict",
                    status="success",
                    result={"risk_count": len(risk_items)},
                )
            ],
        }
    else:
        # Unknown / "done" — terminate.
        return {"current_subagent": "done", "final_verdict": {"summary": "done"}}

    return {
        "current_subagent": nxt,
        "audit_trace": [
            new_audit_step(
                "verdict",
                status="running",
                payload={"phase": "dispatch", "next": nxt},
            )
        ],
    }


# ---------------------------------------------------------------------------
# Conditional-edge router
# ---------------------------------------------------------------------------
RouteName = Literal["parse", "review", "redline", "cite", "end"]


def route_supervisor(state: ReviewState) -> RouteName:
    """Pick the next node from `state["current_subagent"]`.

    Edge map:
        "parse"  -> "parse"
        "review" -> "review"
        "redline"-> "redline"
        "cite"   -> "cite"
        "done" / unset final -> END

    NOTE: on the very first invocation, `supervisor_node` writes
    `current_subagent = "parse"`, so by the time `route_supervisor`
    is called we will always have a value. We still defensively fall
    back to END if the field is missing.
    """
    current = state.get("current_subagent")
    if current == SUBAGENT_PARSE:
        return "parse"
    if current == SUBAGENT_REVIEW:
        return "review"
    if current == SUBAGENT_REDLINE:
        return "redline"
    if current == SUBAGENT_CITE:
        return "cite"
    return "end"


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------
def _build_subagent_registry(llm: Optional[Any] = None) -> dict:
    """Build the {name: runner} registry for `register_subagents`.

    Pass an LLM here if you want all 4 subagents to share a single
    `FakeListChatModel` (test convenience). In production, leave
    `llm=None` so each subagent uses its own default (`get_agnes_llm`).
    """
    return {
        SUBAGENT_PARSE: parse.run,
        SUBAGENT_REVIEW: review.run,
        SUBAGENT_REDLINE: redline.run,
        SUBAGENT_CITE: cite.run,
    }


def build_review_graph(
    checkpointer: Optional[Any] = None,
    *,
    llm: Optional[Any] = None,
):
    """Build (and compile) the supervisor `StateGraph`.

    Args:
        checkpointer: A LangGraph checkpointer. If `None`, uses the
            process-wide `InMemorySaver` (C-8 跨会话恢复; ADR-0001
            §4.4.1 — MVP). Pass a `PostgresSaver` for staging/prod.
        llm: Optional LLM to inject into every subagent runner. Used
            by tests; production callers should pass `None`.

    Returns:
        A compiled `StateGraph` ready for `invoke(...)` /
        `stream(...)` with a `config={"configurable": {"thread_id":
        "review-{review_id}"}}` (C-8).
    """
    # 1. Wire the subagent registry so the `task` tool can find them.
    #    (We do this here rather than at import time to avoid a
    #    circular import: tools -> subagents -> graph -> tools.)
    register_subagents(_build_subagent_registry(llm=llm))

    # 2. Build the graph topology.
    builder: StateGraph = StateGraph(ReviewState)

    # Nodes
    builder.add_node("supervisor", supervisor_node)
    builder.add_node(SUBAGENT_PARSE, parse.run)
    builder.add_node(SUBAGENT_REVIEW, review.run)
    builder.add_node(SUBAGENT_REDLINE, redline.run)
    builder.add_node(SUBAGENT_CITE, cite.run)

    # Edges
    builder.add_edge(START, "supervisor")

    # Conditional edge from supervisor -> {subagents, END}
    builder.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "parse": SUBAGENT_PARSE,
            "review": SUBAGENT_REVIEW,
            "redline": SUBAGENT_REDLINE,
            "cite": SUBAGENT_CITE,
            "end": END,
        },
    )

    # Each subagent returns control to the supervisor for re-routing.
    for sub in _HAPPY_PATH:
        builder.add_edge(sub, "supervisor")

    # 3. Checkpointer — supervisor only; subagents run per-invocation
    #    without a checkpointer of their own (ADR-0001 §4.2.2).
    if checkpointer is None:
        try:
            checkpointer = get_checkpointer()
        except Exception:  # pragma: no cover - defensive
            # If the lru_cache lookup fails for any reason, fall back
            # to a fresh in-memory saver so the graph still compiles.
            checkpointer = make_checkpointer()

    return builder.compile(checkpointer=checkpointer)
