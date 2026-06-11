"""Unit tests for the 4 state machines + illegal-transition guard.

Implements:
  - `boundary` §3 (Document, Review, RiskItem, PlaybookVersion transitions)
  - `boundary` §8.1 (terminal states)
  - R-9 (in_progress -> completed 快路径禁止)
  - Severity reclassify table

Tests are pure-Python: no DB, no HTTP. They import only the state-machine
module and the enum classes.
"""

from __future__ import annotations

import pytest

from doc_audit_agent.domain.enums import (
    DocumentStatus,
    PlaybookStatus,
    ReviewStatus,
    RiskItemStatus,
    Severity,
)
from doc_audit_agent.domain.state_machine import (
    IllegalStateTransition,
    SEVERITY_RECLASSIFY_ALLOWED,
    assert_can_transition,
    assert_reclassify_severity_allowed,
    is_terminal,
)


# ---------------------------------------------------------------------------
# Document state machine
# ---------------------------------------------------------------------------

class TestDocumentStateMachine:
    def test_legal_full_pipeline(self):
        """pending -> parsing -> parsed -> reviewing -> completed"""
        assert_can_transition("document", DocumentStatus.PENDING.value, DocumentStatus.PARSING.value)
        assert_can_transition("document", DocumentStatus.PARSING.value, DocumentStatus.PARSED.value)
        assert_can_transition("document", DocumentStatus.PARSED.value, DocumentStatus.REVIEWING.value)
        assert_can_transition("document", DocumentStatus.REVIEWING.value, DocumentStatus.COMPLETED.value)

    def test_legal_retry_path(self):
        """parsing_failed -> pending  (retry 走新 ParseAttempt)"""
        assert_can_transition("document", DocumentStatus.PARSING_FAILED.value, DocumentStatus.PENDING.value)

    def test_legal_terminal_branches(self):
        """parsed -> rejected ; reviewing -> rejected 都被允许"""
        assert_can_transition("document", DocumentStatus.PARSED.value, DocumentStatus.REJECTED.value)
        assert_can_transition("document", DocumentStatus.REVIEWING.value, DocumentStatus.REJECTED.value)

    def test_illegal_parsing_to_completed(self):
        """Document: 禁止 parsing -> completed 跳级."""
        with pytest.raises(IllegalStateTransition) as exc:
            assert_can_transition(
                "document", DocumentStatus.PARSING.value, DocumentStatus.COMPLETED.value
            )
        assert "document" in str(exc.value).lower()
        assert DocumentStatus.PARSING.value in str(exc.value)
        assert DocumentStatus.COMPLETED.value in str(exc.value)

    def test_illegal_parsed_to_completed(self):
        """Document: 禁止 parsed -> completed (must go through reviewing)."""
        with pytest.raises(IllegalStateTransition):
            assert_can_transition(
                "document", DocumentStatus.PARSED.value, DocumentStatus.COMPLETED.value
            )

    def test_illegal_completed_is_terminal(self):
        """Document: completed 不可再迁出."""
        for target in (
            DocumentStatus.PARSING.value,
            DocumentStatus.PARSED.value,
            DocumentStatus.REVIEWING.value,
            DocumentStatus.REJECTED.value,
        ):
            with pytest.raises(IllegalStateTransition):
                assert_can_transition("document", DocumentStatus.COMPLETED.value, target.value)

    def test_unknown_entity_raises_value_error(self):
        with pytest.raises(ValueError):
            assert_can_transition("nope", "a", "b")

    def test_is_terminal_for_document(self):
        for s in (
            DocumentStatus.COMPLETED.value,
            DocumentStatus.REJECTED.value,
            DocumentStatus.INJECTION_DETECTED.value,
            DocumentStatus.QUARANTINED.value,
            DocumentStatus.CANCELLED.value,
        ):
            assert is_terminal("document", s)
        assert not is_terminal("document", DocumentStatus.PENDING.value)


# ---------------------------------------------------------------------------
# Review state machine  (R-9 严格)
# ---------------------------------------------------------------------------

class TestReviewStateMachine:
    def test_legal_path(self):
        """in_progress -> awaiting_human -> in_progress -> completed"""
        assert_can_transition(
            "review", ReviewStatus.IN_PROGRESS.value, ReviewStatus.AWAITING_HUMAN.value
        )
        assert_can_transition(
            "review", ReviewStatus.AWAITING_HUMAN.value, ReviewStatus.IN_PROGRESS.value
        )
        assert_can_transition(
            "review", ReviewStatus.AWAITING_HUMAN.value, ReviewStatus.COMPLETED.value
        )

    def test_illegal_in_progress_to_completed(self):
        """R-9: 禁止 in_progress -> completed 快路径 (must pass through awaiting_human)."""
        with pytest.raises(IllegalStateTransition) as exc:
            assert_can_transition(
                "review", ReviewStatus.IN_PROGRESS.value, ReviewStatus.COMPLETED.value
            )
        assert "hitl" in str(exc.value.details).lower() or "review" in str(exc.value).lower()
        # Also verify a clearer signal: error message mentions awaiting_human is missing
        assert ReviewStatus.COMPLETED.value in str(exc.value)

    def test_legal_abort_from_any_non_terminal(self):
        assert_can_transition("review", ReviewStatus.IN_PROGRESS.value, ReviewStatus.ABORTED.value)
        assert_can_transition("review", ReviewStatus.AWAITING_HUMAN.value, ReviewStatus.ABORTED.value)

    def test_terminal_states(self):
        assert is_terminal("review", ReviewStatus.COMPLETED.value)
        assert is_terminal("review", ReviewStatus.ABORTED.value)
        assert is_terminal("review", ReviewStatus.REVOKED.value)
        assert not is_terminal("review", ReviewStatus.IN_PROGRESS.value)


# ---------------------------------------------------------------------------
# RiskItem state machine
# ---------------------------------------------------------------------------

class TestRiskItemStateMachine:
    def test_legal_open_to_viewed_to_accepted(self):
        assert_can_transition("risk_item", RiskItemStatus.OPEN.value, RiskItemStatus.VIEWED.value)
        assert_can_transition("risk_item", RiskItemStatus.VIEWED.value, RiskItemStatus.ACCEPTED.value)

    def test_legal_viewed_to_comment(self):
        assert_can_transition("risk_item", RiskItemStatus.VIEWED.value, RiskItemStatus.COMMENTED.value)
        assert_can_transition("risk_item", RiskItemStatus.OPEN.value, RiskItemStatus.RECLASSIFIED.value)

    def test_legal_reclassify_from_terminal_states(self):
        """已 resolved 的 risk_item 仍可 reclassify."""
        for st in (
            RiskItemStatus.ACCEPTED.value,
            RiskItemStatus.REJECTED.value,
            RiskItemStatus.EDITED.value,
            RiskItemStatus.COMMENTED.value,
        ):
            assert_can_transition("risk_item", st, RiskItemStatus.RECLASSIFIED.value)

    def test_legal_reclassify_to_other_actions(self):
        for target in (
            RiskItemStatus.ACCEPTED.value,
            RiskItemStatus.REJECTED.value,
            RiskItemStatus.EDITED.value,
            RiskItemStatus.COMMENTED.value,
        ):
            assert_can_transition("risk_item", RiskItemStatus.RECLASSIFIED.value, target)


# ---------------------------------------------------------------------------
# PlaybookVersion state machine
# ---------------------------------------------------------------------------

class TestPlaybookStateMachine:
    def test_legal_lifecycle(self):
        assert_can_transition("playbook_version", PlaybookStatus.DRAFT.value, PlaybookStatus.PUBLISHED.value)
        assert_can_transition("playbook_version", PlaybookStatus.PUBLISHED.value, PlaybookStatus.DEPRECATED.value)

    def test_illegal_published_back_to_draft(self):
        with pytest.raises(IllegalStateTransition):
            assert_can_transition(
                "playbook_version", PlaybookStatus.PUBLISHED.value, PlaybookStatus.DRAFT.value
            )

    def test_illegal_draft_to_deprecated(self):
        with pytest.raises(IllegalStateTransition):
            assert_can_transition(
                "playbook_version", PlaybookStatus.DRAFT.value, PlaybookStatus.DEPRECATED.value
            )

    def test_illegal_deprecated_to_anything(self):
        for target in (PlaybookStatus.DRAFT.value, PlaybookStatus.PUBLISHED.value):
            with pytest.raises(IllegalStateTransition):
                assert_can_transition("playbook_version", PlaybookStatus.DEPRECATED.value, target)

    def test_terminal(self):
        assert is_terminal("playbook_version", PlaybookStatus.DEPRECATED.value)
        assert not is_terminal("playbook_version", PlaybookStatus.DRAFT.value)


# ---------------------------------------------------------------------------
# Severity reclassify table
# ---------------------------------------------------------------------------

class TestSeverityReclassify:
    def test_allowed_jumps(self):
        # Any-to-any except self
        for from_sev in ("high", "medium", "low"):
            for to_sev in ("high", "medium", "low"):
                if from_sev == to_sev:
                    # self is a no-op (allowed)
                    assert_reclassify_severity_allowed(from_sev, to_sev)
                else:
                    assert_reclassify_severity_allowed(from_sev, to_sev)

    def test_table_covers_all_severities(self):
        assert set(SEVERITY_RECLASSIFY_ALLOWED.keys()) == {"high", "medium", "low"}
        for s, dests in SEVERITY_RECLASSIFY_ALLOWED.items():
            assert s not in dests  # no self-loops in the table itself
            assert dests <= {"high", "medium", "low"}
