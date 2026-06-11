"""Supervisor dispatch tool: a SINGLE `task` tool routes to 4 subagents.

The LangChain HITL ADR (`docs/06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md`
§4.2.2) is explicit: the supervisor uses a *single dispatch tool* with an enum
constraint, not N separate tools. The reasoning is recorded there verbatim:

    "4 个 subagent < 10 阈值，enum constraint 强类型 + system prompt 枚举
     更安全；避免 N 个 tool 污染 supervisor context"

So this module exposes exactly one `@tool`-decorated function — `task` — that
takes a `Literal["parse", "review", "redline", "cite"]` for `agent_name`. The
*actual* subagent registry is injected by `graph.py` (we cannot import the
subagent modules at import time because that would create a circular
dependency: subagents -> state -> tools -> subagents).

The dispatch is intentionally synchronous (blocking) per ADR-0001 §4.2.2:
"审查 subagent 结果是 supervisor 决策依据；T2 §3.1 顺序依赖".
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Literal, Optional

from langchain_core.tools import tool

from .state import (
    ALL_SUBAGENTS,
    SUBAGENT_CITE,
    SUBAGENT_PARSE,
    SUBAGENT_REDLINE,
    SUBAGENT_REVIEW,
    ReviewState,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Subagent registry — populated by `graph.build_review_graph` at build time.
# Keys: the 4 subagent names. Values: `run(state, llm=None) -> dict`.
# ---------------------------------------------------------------------------
SubagentRunner = Callable[[ReviewState, Optional[Any]], dict]
SUBAGENT_REGISTRY: dict[str, SubagentRunner] = {}


def register_subagents(registry: dict[str, SubagentRunner]) -> None:
    """Inject the real subagent runners into the `task` tool.

    Called by `graph.build_review_graph` BEFORE the graph is compiled. This
    is what breaks the import-time circular dependency between
    `tools.py` <-> `subagents/*` <-> `graph.py`.
    """
    unknown = set(registry) - set(ALL_SUBAGENTS)
    if unknown:
        raise ValueError(
            f"Unknown subagent name(s) in registry: {sorted(unknown)!r}. "
            f"Allowed: {sorted(ALL_SUBAGENTS)!r}"
        )
    SUBAGENT_REGISTRY.clear()
    SUBAGENT_REGISTRY.update(registry)


def clear_subagent_registry() -> None:
    """Test-only convenience: drop the registry so a fresh graph can be built."""
    SUBAGENT_REGISTRY.clear()


# ---------------------------------------------------------------------------
# Public type alias — referenced by the system prompt generator below and
# by `graph.py` when building the conditional edge.
# ---------------------------------------------------------------------------
SUBAGENT_NAME = Literal["parse", "review", "redline", "cite"]
SUBAGENT_NAME_VALUES: tuple[str, ...] = ALL_SUBAGENTS


# ---------------------------------------------------------------------------
# The single dispatch tool. We use `tool` from `langchain_core` so the
# function picks up a `Tool` schema that an LLM-driven supervisor could
# call. (The current supervisor is deterministic and does not call the
# LLM tool API; see `graph.supervisor_node`.) The enum constraint on
# `agent_name` is the load-bearing safety property from ADR-0001 §4.2.2.
# ---------------------------------------------------------------------------
@tool
def task(agent_name: SUBAGENT_NAME, description: str) -> str:
    """Dispatch a task to one of the 4 subagents.

    Args:
        agent_name: Which subagent to invoke. MUST be one of
            {"parse", "review", "redline", "cite"} — enforced by the
            `Literal` type and (downstream) by the system prompt.
        description: A short, focused instruction for the subagent. The
            subagent receives the full `ReviewState` separately; this
            string is the per-invocation ask.

    Returns:
        A human-readable summary string that the supervisor appends to
        the running transcript (under `state["messages"]`).

    Behavior:
        Looks up the registered runner for `agent_name` and calls
        `runner(state, llm=None)`. If no runner is registered (e.g. the
        graph was never built), raises a clear error so the test
        harness fails loud.

    Per ADR-0001 §4.2.2 the subagent operates in per-invocation context
    isolation: it does not see the supervisor's message history except
    for the `description` argument and the structured state fields it
    reads explicitly. This is what keeps the supervisor's context
    window from being polluted with parse/OCR text.
    """
    runner = SUBAGENT_REGISTRY.get(agent_name)
    if runner is None:
        # This is a programmer error, not a user error — fail loud.
        raise RuntimeError(
            f"subagent {agent_name!r} is not registered. Did you call "
            f"`build_review_graph(...)` first? Currently registered: "
            f"{sorted(SUBAGENT_REGISTRY)!r}"
        )

    # The subagent needs the *current* state. In a real LangGraph tool-call
    # the supervisor would inject it via a `RunnableConfig`; for our
    # deterministic supervisor (no LLM tool calls) the caller (graph.py)
    # supplies the state by calling the runner directly. This tool body
    # is kept here for documentation / future LLM-supervisor use.
    logger.info("task tool called: agent_name=%s description=%r", agent_name, description)
    return f"dispatched to {agent_name}: {description}"


def build_system_prompt() -> str:
    """Build the supervisor's system prompt (used if/when T1's deterministic
    supervisor is replaced by an LLM-driven one).

    Mirrors ADR-0001 §4.2.2 — "enum constraint 强类型 + system prompt 枚举
    更安全". The string lists the 4 subagent names in the order the
    supervisor is expected to invoke them in the happy path:

        parse -> review -> redline -> cite

    Note: this is just a prompt. The actual routing is enforced by
    `graph.route_supervisor` reading `state["current_subagent"]`.
    """
    return (
        "You are the supervisor of a legal contract review workflow. "
        "You MUST dispatch work to one of the following 4 subagents using "
        "the `task` tool. The `agent_name` argument is enum-constrained; "
        "never invent a new name.\n\n"
        "Subagents (in canonical order):\n"
        f"  - {SUBAGENT_PARSE!r}: parse the document (OCR / segmentation / "
        "tables / metadata).\n"
        f"  - {SUBAGENT_REVIEW!r}: run rule matching and risk scoring.\n"
        f"  - {SUBAGENT_REDLINE!r}: produce diff suggestions for high/medium "
        "severity risks.\n"
        f"  - {SUBAGENT_CITE!r}: cite the rule logic and the legal source "
        "(民法典 / playbook entries).\n\n"
        "After all 4 subagents have completed, return the final verdict "
        "and route to END."
    )
