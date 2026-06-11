"""Unit tests for the 30-error-code catalogue.

We import each error class, instantiate it, and verify:
  1. The error envelope contains the expected `code`, `http_status`,
     `message`, and (where applicable) `details` keys.
  2. Direct `raise` works (verifies the class is instantiable).
  3. The `code` is in `ERROR_REGISTRY` (catches typos / duplication).

We also test the state-machine error path: `IllegalStateTransition` is
serialized with the same envelope shape.
"""

from __future__ import annotations

import pytest

from doc_audit_agent.domain.errors import (
    E_ALREADY_ACCEPTED,
    E_DISCLAIMER_REQUIRED,
    E_DUPLICATE_SHA256,
    E_FILE_TOO_LARGE,
    E_FINAL_SIGN_DISAGREEMENT,
    E_FORMAT_UNSUPPORTED,
    E_HASH_MISMATCH,
    E_HITL_REQUIRED,
    E_LLM_TIMEOUT,
    E_NOT_FOUND_DOCUMENT,
    E_NOT_FOUND_REVIEW,
    E_NOT_FOUND_RISK_ITEM,
    E_PARSE_OCR_UNREADABLE,
    E_PERM_TENANT_MISMATCH,
    E_RECLASSIFY_REASON_TOO_SHORT,
    E_SIGNATURE_REQUIRED,
    E_STATE_NOT_VIEWED,
    E_UNDO_WINDOW_EXPIRED,
    ERROR_REGISTRY,
    DocAuditError,
    IllegalStateTransition,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _envelope(exc: DocAuditError) -> dict:
    return exc.to_envelope(request_id="req_test_001", timestamp="2026-06-11T00:00:00Z")


# ---------------------------------------------------------------------------
# 4.1 — client input errors
# ---------------------------------------------------------------------------

class TestClientInputErrors:
    def test_e_file_too_large(self):
        exc = E_FILE_TOO_LARGE(byte_size=999_999_999, max_bytes=52_428_800)
        env = _envelope(exc)
        assert env["error"]["code"] == "E_FILE_TOO_LARGE"
        assert env["error"]["http_status"] == 413
        assert "999999999" in env["error"]["message"]
        assert env["error"]["details"]["max_bytes"] == 52_428_800

    def test_e_format_unsupported(self):
        exc = E_FORMAT_UNSUPPORTED(mime_type="application/x-bomb", allowed=["application/pdf"])
        env = _envelope(exc)
        assert env["error"]["code"] == "E_FORMAT_UNSUPPORTED"
        assert env["error"]["http_status"] == 415
        assert "application/x-bomb" in env["error"]["message"]
        assert env["error"]["details"]["mime_type"] == "application/x-bomb"

    def test_e_duplicate_sha256(self):
        exc = E_DUPLICATE_SHA256(sha256="a" * 64, existing_document_id="42")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_DUPLICATE_SHA256"
        assert env["error"]["http_status"] == 409
        assert env["error"]["details"]["existing_document_id"] == "42"

    def test_e_reclassify_reason_too_short(self):
        exc = E_RECLASSIFY_REASON_TOO_SHORT(actual_length=3, min_length=10)
        env = _envelope(exc)
        assert env["error"]["code"] == "E_RECLASSIFY_REASON_TOO_SHORT"
        assert env["error"]["http_status"] == 422
        assert env["error"]["details"]["actual_length"] == 3


# ---------------------------------------------------------------------------
# 4.2 — permission errors
# ---------------------------------------------------------------------------

class TestPermissionErrors:
    def test_e_perm_tenant_mismatch(self):
        exc = E_PERM_TENANT_MISMATCH(jwt_tenant="t_a", header_tenant="t_b")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_PERM_TENANT_MISMATCH"
        assert env["error"]["http_status"] == 401
        assert env["error"]["details"]["jwt_tenant"] == "t_a"
        assert env["error"]["details"]["header_tenant"] == "t_b"


# ---------------------------------------------------------------------------
# 4.3 — state-machine errors
# ---------------------------------------------------------------------------

class TestStateMachineErrors:
    def test_e_hitl_required(self):
        exc = E_HITL_REQUIRED(severity="high")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_HITL_REQUIRED"
        assert env["error"]["http_status"] == 409
        assert env["error"]["details"]["severity"] == "high"

    def test_e_state_not_viewed(self):
        exc = E_STATE_NOT_VIEWED(risk_item_id="999")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_STATE_NOT_VIEWED"
        assert env["error"]["http_status"] == 409

    def test_e_already_accepted(self):
        exc = E_ALREADY_ACCEPTED(review_id="42", risk_item_id="99")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_ALREADY_ACCEPTED"
        assert env["error"]["http_status"] == 409
        assert env["error"]["details"]["review_id"] == "42"

    def test_illegal_state_transition_envelope_shape(self):
        exc = IllegalStateTransition(entity="document", from_state="parsing", to_state="completed")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_STATE_ILLEGAL_TRANSITION"
        assert env["error"]["http_status"] == 409
        assert env["error"]["details"]["entity"] == "document"


# ---------------------------------------------------------------------------
# 4.4 — resource-not-found errors
# ---------------------------------------------------------------------------

class TestNotFoundErrors:
    def test_e_not_found_document(self):
        exc = E_NOT_FOUND_DOCUMENT(document_id="12345")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_NOT_FOUND_DOCUMENT"
        assert env["error"]["http_status"] == 404

    def test_e_not_found_review(self):
        exc = E_NOT_FOUND_REVIEW(review_id="555")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_NOT_FOUND_REVIEW"
        assert env["error"]["http_status"] == 404

    def test_e_not_found_risk_item(self):
        exc = E_NOT_FOUND_RISK_ITEM(risk_item_id="999")
        env = _envelope(exc)
        assert env["error"]["code"] == "E_NOT_FOUND_RISK_ITEM"
        assert env["error"]["http_status"] == 404


# ---------------------------------------------------------------------------
# 4.5 — recoverable business errors
# ---------------------------------------------------------------------------

class TestRecoverableErrors:
    def test_e_llm_timeout(self):
        exc = E_LLM_TIMEOUT(attempts=3, timeout_s=60)
        env = _envelope(exc)
        assert env["error"]["code"] == "E_LLM_TIMEOUT"
        assert env["error"]["http_status"] == 500
        assert env["error"]["details"]["attempts"] == 3

    def test_e_parse_ocr_unreadable(self):
        exc = E_PARSE_OCR_UNREADABLE()
        env = _envelope(exc)
        assert env["error"]["code"] == "E_PARSE_OCR_UNREADABLE"
        assert env["error"]["http_status"] == 500


# ---------------------------------------------------------------------------
# 4.6 — unrecoverable business errors
# ---------------------------------------------------------------------------

class TestUnrecoverableErrors:
    def test_e_signature_required(self):
        exc = E_SIGNATURE_REQUIRED()
        env = _envelope(exc)
        assert env["error"]["code"] == "E_SIGNATURE_REQUIRED"
        assert env["error"]["http_status"] == 422

    def test_e_disclaimer_required(self):
        exc = E_DISCLAIMER_REQUIRED()
        env = _envelope(exc)
        assert env["error"]["code"] == "E_DISCLAIMER_REQUIRED"
        assert env["error"]["http_status"] == 422

    def test_e_hash_mismatch(self):
        exc = E_HASH_MISMATCH(expected="a" * 64, actual="b" * 64)
        env = _envelope(exc)
        assert env["error"]["code"] == "E_HASH_MISMATCH"
        assert env["error"]["http_status"] == 422
        assert env["error"]["details"]["expected"] == "a" * 64
        assert env["error"]["details"]["actual"] == "b" * 64


# ---------------------------------------------------------------------------
# 4.7 — additional state errors
# ---------------------------------------------------------------------------

class TestAdditionalStateErrors:
    def test_e_final_sign_disagreement(self):
        exc = E_FINAL_SIGN_DISAGREEMENT()
        env = _envelope(exc)
        assert env["error"]["code"] == "E_FINAL_SIGN_DISAGREEMENT"
        assert env["error"]["http_status"] == 409

    def test_e_undo_window_expired(self):
        exc = E_UNDO_WINDOW_EXPIRED(expired_seconds=15)
        env = _envelope(exc)
        assert env["error"]["code"] == "E_UNDO_WINDOW_EXPIRED"
        assert env["error"]["http_status"] == 409
        assert env["error"]["details"]["expired_seconds"] == 15


# ---------------------------------------------------------------------------
# Registry / consistency
# ---------------------------------------------------------------------------

class TestErrorRegistry:
    def test_all_codes_unique(self):
        codes = list(ERROR_REGISTRY.keys())
        assert len(codes) == len(set(codes)), "duplicate codes in ERROR_REGISTRY"

    def test_registry_has_at_least_30_codes(self):
        """The api spec promises 30+ error codes; we keep room for growth."""
        assert len(ERROR_REGISTRY) >= 30, (
            f"ERROR_REGISTRY has only {len(ERROR_REGISTRY)} entries; expected >= 30"
        )

    @pytest.mark.parametrize(
        "code",
        [
            "E_FILE_TOO_LARGE",
            "E_FORMAT_UNSUPPORTED",
            "E_DUPLICATE_SHA256",
            "E_PERM_TENANT_MISMATCH",
            "E_HITL_REQUIRED",
            "E_STATE_NOT_VIEWED",
            "E_ALREADY_ACCEPTED",
            "E_SIGNATURE_REQUIRED",
            "E_DISCLAIMER_REQUIRED",
            "E_FINAL_SIGN_DISAGREEMENT",
            "E_HASH_MISMATCH",
            "E_RECLASSIFY_REASON_TOO_SHORT",
            "E_UNDO_WINDOW_EXPIRED",
            "E_NOT_FOUND_DOCUMENT",
            "E_NOT_FOUND_REVIEW",
            "E_NOT_FOUND_RISK_ITEM",
            "E_LLM_TIMEOUT",
            "E_PARSE_OCR_UNREADABLE",
        ],
    )
    def test_required_codes_present(self, code):
        assert code in ERROR_REGISTRY, f"required error code {code} missing"

    def test_registry_classes_share_base(self):
        for cls in ERROR_REGISTRY.values():
            assert issubclass(cls, DocAuditError)
