"""Parse subagent — document OCR / layout / segmentation / metadata.

Per `docs/04_核心交互链路设计/teammate1_upload_and_parse.md` §2.1, the parse
phase has 4 steps:

    1. safety check (R-7: prompt-injection / jailbreak scanner, calls Agnes)
    2. OCR + layout analysis (Agnes)
    3. paragraph segmentation
    4. table extraction + document metadata

The T1 implementation here is a *graph node stub* — it produces the same
state shape that the T3-owned `parse_service` would produce after a real
Agnes call, so the supervisor can be tested end-to-end without any real
LLM or scanner running.

Mock LLM contract (per the workflow task spec):
    `run(state, llm=None) -> dict`
    If `llm` is None, the subagent returns deterministic placeholder
    output. If `llm` is provided (e.g. `FakeListChatModel` in tests), the
    subagent will call `llm.invoke(...)` and treat the result as the
    safety-check verdict.

This file is a node stub ONLY. It does NOT call out to T3's
`services/parse_service` — that integration is the API layer's job
(`api/parse.py` exposes a `/parse-*` endpoint that drives the real
service). T1's responsibility is the *graph topology* and the
*state-mutation contract* of the subagent.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from ..state import ReviewState, new_audit_step

logger = logging.getLogger(__name__)


# Step order, mirrors §2.1 of the parse spec.
_STEP_TYPES: tuple[str, ...] = (
    "parse_ocr",
    "parse_segment",
    "parse_table",
    "parse_meta",
)


def _safety_check(llm: Optional[Any]) -> str:
    """Step 1: R-7 prompt-injection / jailbreak scanner.

    If a real LLM is injected, delegate to it. Otherwise return a
    clean verdict so the happy-path graph can proceed in tests.
    """
    if llm is None:
        return "clean"
    # The injected mock LLM is expected to be a `FakeListChatModel`
    # whose first response is the safety verdict.
    response = llm.invoke(
        "Run R-7 safety check on the uploaded document. "
        "Return one of: clean | suspicious | injection_detected."
    )
    return getattr(response, "content", str(response)).strip().lower() or "clean"


def _run_safety(state: ReviewState, llm: Optional[Any]) -> dict:
    verdict = _safety_check(llm)
    step = new_audit_step(
        "parse_ocr",
        status="success" if verdict == "clean" else "failed",
        payload={"scanner": "r7_injection"},
        result={"r7_result": verdict},
    )
    return {
        "current_subagent": "parse",
        "audit_trace": [step],
    }


def _run_ocr(state: ReviewState) -> dict:
    # Placeholder: the T3 owner replaces this body with a call into
    # `parse_service` that pulls OCR text out of the document. For T1
    # we record a successful step and leave `clauses` untouched.
    return {
        "audit_trace": [
            new_audit_step("parse_ocr", status="success"),
        ],
    }


def _run_segmentation(state: ReviewState) -> dict:
    clauses = state.get("clauses") or []
    # If the caller seeded `clauses` already, treat them as the
    # segmentation output. Otherwise leave the list alone.
    return {
        "audit_trace": [
            new_audit_step(
                "parse_segment",
                status="success",
                result={"clause_count": len(clauses)},
            ),
        ],
    }


def _run_tables_and_meta(state: ReviewState) -> dict:
    return {
        "audit_trace": [
            new_audit_step("parse_table", status="success"),
            new_audit_step("parse_meta", status="success"),
        ],
    }


def run(state: ReviewState, llm: Optional[Any] = None) -> dict:
    """Parse subagent entry point. Returns a partial state update.

    The supervisor wires this function in as the `parse` node, so the
    return value is the LangGraph state-update dict (only the keys
    the parse step wants to mutate).
    """
    logger.info("parse subagent invoked: review_id=%s", state.get("review_id"))

    # Step 1: safety check (may short-circuit on injection_detected).
    safety_update = _run_safety(state, llm)
    safety_step = safety_update["audit_trace"][0]
    if safety_step.get("status") == "failed":
        # R-7 hit: halt the graph (T2 will translate this to a final
        # state of awaiting_human / aborted).
        return safety_update

    # Steps 2-4: OCR, segment, table/meta. We accumulate the audit
    # trace entries into a single list update.
    audit_trace: list[dict] = list(safety_update.get("audit_trace") or [])
    audit_trace.extend(_run_ocr(state).get("audit_trace") or [])
    audit_trace.extend(_run_segmentation(state).get("audit_trace") or [])
    audit_trace.extend(_run_tables_and_meta(state).get("audit_trace") or [])

    return {
        "current_subagent": "parse",
        "audit_trace": audit_trace,
    }
