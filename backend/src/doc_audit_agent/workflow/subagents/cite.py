"""Cite subagent — rule logic + legal source citation.

Per `docs/04_核心交互链路设计/teammate3_human_approval.md` §2.1 and rule
R-1 (强制引用, `docs/03_业务问题建模/problem-statement-20260610.md` §6.1),
every risk item must carry at least one `citation` record referencing:

    - the legal source (e.g. 民法典 §584 for breach-of-contract damages), and
    - the playbook rule id+version that fired, and
    - the reasoning path the LLM took.

The T1 stub attaches a placeholder citation to every risk_item so the
09 frontend's "Rule Logic" lazy-loaded panel (M-05) has something to
render in tests.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from ..state import ReviewState, new_audit_step

logger = logging.getLogger(__name__)


def _build_citation(risk_item: dict, playbook: dict) -> dict:
    """Build a placeholder citation dict.

    Mirrors `citation` table (`data_model_spec` §2 table #13). The
    `highlights` list shape is what the 09 frontend's diff view paints
    on top of the clause text.
    """
    rule_id = (playbook or {}).get("default_rule_id", "rule_default")
    severity = risk_item.get("severity", "low")
    return {
        "rule_id": rule_id,
        "rule_version": (playbook or {}).get("version", "v1"),
        "legal_source": "民法典 §584",
        "reasoning_path": (
            f"matched rule {rule_id} on clause {risk_item.get('clause_id')!r}; "
            f"scored severity={severity} based on keyword heuristics (T1 stub)."
        ),
        "highlights": [
            {
                "start": 0,
                "end": 8,
                "color": {"high": "red", "medium": "orange", "low": "yellow"}.get(
                    severity, "yellow"
                ),
            }
        ],
    }


def run(state: ReviewState, llm: Optional[Any] = None) -> dict:
    """Cite subagent entry point. Returns a partial state update.

    Attach a `citation` to every risk item and emit one `cite` audit
    step per item.
    """
    logger.info("cite subagent invoked: review_id=%s", state.get("review_id"))

    risk_items = list(state.get("risk_items") or [])
    playbook = state.get("playbook") or {}

    audit_steps: list[dict] = []
    updated_items: list[dict] = []
    for item in risk_items:
        item = dict(item)
        item["citation"] = _build_citation(item, playbook)
        audit_steps.append(
            new_audit_step(
                "cite",
                status="success",
                payload={"risk_item_id": item.get("clause_id")},
                result={"rule_id": item["citation"]["rule_id"]},
            )
        )
        updated_items.append(item)

    return {
        "current_subagent": "cite",
        "risk_items": updated_items,
        "audit_trace": audit_steps,
    }
