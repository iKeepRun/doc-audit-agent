"""Review subagent — rule matching + risk scoring.

Per `docs/04_核心交互链路设计/teammate2_mid_states.md` §2.1 the review step:

    1. Loads the clauses produced by the parse subagent.
    2. Loads the playbook_version rules (R-8: locked version).
    3. Matches each clause against every rule (rule_match step).
    4. Scores each match into Severity ∈ {low, medium, high}
       (R-9: any `high` triggers HITL).
    5. Emits a list of `RiskItem` dicts into `state["risk_items"]`.

This is a stub. The T3 owner replaces the LLM call with a real Agnes
invocation. For T1 we produce deterministic placeholder RiskItems so
the supervisor graph can be exercised end-to-end in tests.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from ..state import ReviewState, new_audit_step

logger = logging.getLogger(__name__)


def _mock_risk_items(clauses: list[dict], playbook: dict) -> list[dict]:
    """Build a deterministic placeholder RiskItem list for tests.

    The list mirrors the shape of `risk_item` table (`data_model_spec`
    §2 table #12) closely enough that downstream services can consume
    it without crashing. It is intentionally empty for clauses that
    the stub cannot score.
    """
    items: list[dict] = []
    for idx, clause in enumerate(clauses or []):
        text = (clause.get("text") or "").strip()
        if not text:
            continue
        # Trivial rule: anything mentioning "违约金" is `high`.
        severity = "high" if "违约金" in text else "low"
        items.append(
            {
                "clause_id": clause.get("id") or f"clause_{idx}",
                "rule_id": playbook.get("default_rule_id", "rule_default"),
                "severity": severity,
                "status": "open",
                "snippet": text[:80],
            }
        )
    return items


def run(state: ReviewState, llm: Optional[Any] = None) -> dict:
    """Review subagent entry point. Returns a partial state update.

    The function:
      1. Pulls `clauses` and `playbook` out of the state.
      2. Either calls the injected LLM or falls back to the
         deterministic `_mock_risk_items` helper.
      3. Appends 2 audit steps (rule_match + risk_score).
      4. Returns the new `risk_items` list and the audit steps.
    """
    logger.info("review subagent invoked: review_id=%s", state.get("review_id"))

    clauses = state.get("clauses") or []
    playbook = state.get("playbook") or {}

    if llm is None:
        risk_items = _mock_risk_items(clauses, playbook)
    else:
        # Real Agnes call (future): would JSON-encode the LLM response
        # into the same shape. For now we treat any non-None LLM the
        # same as None — T1's job is graph topology, not the LLM
        # contract.
        logger.warning(
            "review subagent received an injected LLM; T1 stub "
            "ignores it and returns deterministic risk items."
        )
        risk_items = _mock_risk_items(clauses, playbook)

    audit_steps = [
        new_audit_step(
            "review_rule_match",
            status="success",
            result={"matched": len(risk_items)},
        ),
        new_audit_step(
            "review_risk_score",
            status="success",
            result={
                "scored": len(risk_items),
                "high": sum(1 for r in risk_items if r["severity"] == "high"),
            },
        ),
    ]

    return {
        "current_subagent": "review",
        "risk_items": risk_items,
        "audit_trace": audit_steps,
    }
