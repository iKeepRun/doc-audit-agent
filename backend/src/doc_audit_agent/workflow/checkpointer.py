"""Checkpointer factory.

The supervisor graph is compiled with `compile(checkpointer=...)` so that
every super-step boundary is persisted — this is the C-8 跨会话恢复 primitive
(`docs/04_核心交互链路设计/langchain_hitl_arch-v1.0.md` §4.1 + §6 C-8, and
`docs/06_系统架构设计/adr-0001-langchain-hitl-workflow-v1.0.md` §4.4).

MVP uses `InMemorySaver` (per ADR-0001 §4.4.1: "dev / 单元测试 | InMemorySaver |
LangGraph 官方推荐 For testing or prototyping"). The T3 owner is expected to
swap to `PostgresSaver` (synchronous) for staging and `AsyncPostgresSaver` for
production (ADR-0001 §4.4.1); this module is the single point of change.

The checkpointer is created lazily so we do not eagerly allocate any state at
import time (mirrors the "do not call real LLM at startup" rule in
`services/llm.py`).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver


@lru_cache(maxsize=1)
def get_checkpointer() -> InMemorySaver:
    """Return the process-wide checkpointer (MVP: InMemorySaver).

    Subagents do NOT receive this checkpointer; the supervisor graph does
    (ADR-0001 §4.2.2 — "supervisor `compile(checkpointer=PostgresSaver())` +
    subagent 不设 checkpointer"). Each subagent runs in per-invocation mode
    and inherits persistence via the parent's checkpointer only.
    """
    return InMemorySaver()


def reset_checkpointer_cache() -> None:
    """Drop the cached checkpointer (test-only convenience)."""
    get_checkpointer.cache_clear()


def make_checkpointer() -> Any:
    """Build a *fresh* checkpointer (no cache).

    Useful for tests that need checkpoint isolation between cases. Production
    callers should prefer `get_checkpointer()`.
    """
    return InMemorySaver()
