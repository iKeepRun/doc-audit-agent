"""Redline subagent — diff suggestions for high/medium risk clauses.

Per `docs/04_核心交互链路设计/teammate3_human_approval.md` §2.3 the redline
step produces *redline suggestions* (a diff between the current clause
text and a rewritten version) for every risk item whose severity is
`high` or `medium`. Low-severity items are skipped (R-9: open -> accepted
is allowed for `low` only; redline is a courtesy for `high`/`medium`).

This is a stub. The T3 owner replaces the body with a real Agnes call
that emits a real diff. For T1 we generate a deterministic placeholder
diff so the graph topology is testable end-to-end.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from ..state import ReviewState, new_audit_step

logger = logging.getLogger(__name__)


_HIGH_OR_MEDIUM = {"high", "medium"}


def _build_redline(clause_text: str) -> dict:
    """Build a placeholder redline suggestion.

    The shape mirrors what the 09 frontend's diff view (M-05/M-07) will
    consume. `diff_hash` is the load-bearing field for `ReviewAction`
    (`data_model_spec` §2 table #15, D-7 append-only).
    """
    suggestion = clause_text.rstrip("。") + "（建议增加违约责任上限条款）。"
    return {
        "original": clause_text,
        "suggested": suggestion,
        "diff_hash": f"diff_{abs(hash(clause_text)) % 10**8:08d}",
        "annotation": "auto-generated redline (T1 stub)",
    }


def run(state: ReviewState, llm: Optional[Any] = None) -> dict:
    """Redline subagent entry point. Returns a partial state update.

    For every risk_item with severity in {high, medium}, attach a
    `redline` dict. Append one `redline` audit step per redline we
    produce.
    """
    logger.info("redline subagent invoked: review_id=%s", state.get("review_id"))

    risk_items = list(state.get("risk_items") or [])
    clauses_by_id = {c.get("id"): c for c in (state.get("clauses") or [])}

    new_audit_steps: list[dict] = []
    updated_items: list[dict] = []
    for item in risk_items:
        item = dict(item)  # copy
        if item.get("severity") in _HIGH_OR_MEDIUM:
            clause = clauses_by_id.get(item.get("clause_id")) or {}
            clause_text = clause.get("text") or item.get("snippet") or ""
            item["redline"] = _build_redline(clause_text)
            new_audit_steps.append(
                new_audit_step(
                    "redline",
                    status="success",
                    payload={"risk_item_id": item.get("clause_id")},
                    result={"diff_hash": item["redline"]["diff_hash"]},
                )
            )
        updated_items.append(item)

    return {
        "current_subagent": "redline",
        "risk_items": updated_items,
        "audit_trace": new_audit_steps,
    }
