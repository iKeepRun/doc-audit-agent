"""LangGraph workflow orchestration layer (Teammate 1 / T1).

Owns:
  - `state.ReviewState` TypedDict (the supervisor's persisted state)
  - `checkpointer.get_checkpointer` (InMemorySaver for MVP; swap to PostgresSaver in prod)
  - `tools.task` (single dispatch tool exposing the 4 subagents)
  - `subagents.parse / review / redline / cite` (per-invocation context isolation)
  - `graph.build_review_graph` (the `StateGraph` with supervisor + 4 subagents + `InMemorySaver`)

This package deliberately does NOT call the real Agnes LLM at import time.
Subagents accept an optional `llm` argument so tests can inject
`langchain_core.language_models.fake_chat_models.FakeListChatModel`.

Scope boundary (per `docs/00_setup/project_rules.md` §2):
  - T1 (this file)  : `workflow/` — graph topology + subagent stubs + state.
  - T2 (Teammate 2) : HITL `interrupt()` and `Command(resume=...)` injection.
  - T3 (Teammate 3) : `api/`, `domain/`, `services/`, `infra/` (DB, ORM, controllers).
  - T4 (Teammate 4) : `tests/`.
"""

from .graph import build_review_graph
from .state import ReviewState
from .checkpointer import get_checkpointer, make_checkpointer, reset_checkpointer_cache
from .hitl import (
    HITLDecisionPayload,
    HITLDecisionType,
    UNDO_WINDOW_SECONDS,
    hitl_decision_node,
    pre_transition_guard,
    resume_review,
    transition_review,
    undo_review_action,
    validate_decision_payload,
)
from .state import make_thread_id  # re-exported for C-8 thread_id construction

__all__ = [
    # T1: graph + state
    "build_review_graph",
    "ReviewState",
    # T1: checkpointer
    "get_checkpointer",
    "make_checkpointer",
    "reset_checkpointer_cache",
    # T2: HITL 决策注入
    "HITLDecisionPayload",
    "HITLDecisionType",
    "UNDO_WINDOW_SECONDS",
    "validate_decision_payload",
    "pre_transition_guard",
    "hitl_decision_node",
    "resume_review",
    "undo_review_action",
    "transition_review",
    "make_thread_id",
]
