"""Subagent stubs: 4 LangGraph subgraphs invoked by the supervisor.

Each module exposes a `run(state, llm=None) -> dict` function that is wired
into the supervisor `StateGraph` as a node.

The 4 subagents mirror the LangChain HITL ADR-0001 §4.2.2 supervisor+subagent
architecture (parse / review / redline / cite). They share the same state
shape (`ReviewState`) but each operates on its own context window (per-invocation
isolation) so that the supervisor's main context is never polluted (ADR-0001
§4.2.2 — "subagent 上下文隔离 | per-invocation | 不污染 supervisor 主对话").

None of these modules call the real LLM at import time; the `llm` argument
is injected by the supervisor (or by tests).
"""

from . import cite, parse, redline, review

__all__ = ["parse", "review", "redline", "cite"]
