"""LLM factory: Agnes 2.0 Flash via the OpenAI-compatible API.

IMPORTANT: This module NEVER instantiates a real `ChatOpenAI` at import time.
We use `@lru_cache` so the first call lazily creates the client, and the
underlying TCP connection is only made when the LLM is actually invoked.
This satisfies the project rule "do not call real LLM at startup".

The actual LangGraph workflow / `interrupt()` / `Command(resume=...)` machinery
is owned by Teammate 1 + 2 and lives in `backend/src/doc_audit_agent/workflow/`.
This file only exposes the chat model so other code (e.g. ad-hoc services, the
seed script, or a future agent runner) can ask for the LLM when needed.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from langchain_openai import ChatOpenAI

from ..config import settings


@lru_cache(maxsize=1)
def get_agnes_llm(
    temperature: float = 0.0,
    max_retries: int = 3,
) -> ChatOpenAI:
    """Return a cached `ChatOpenAI` pointed at the Agnes endpoint.

    Defaults are tuned for legal review (deterministic, low temp, retries).
    """
    if not settings.agnes_api_key:
        # Fail fast at call-site so missing config is obvious.
        raise RuntimeError(
            "AGNES_API_KEY is not set. Add it to backend/.env "
            "(see backend/.env.example)."
        )

    return ChatOpenAI(
        base_url=settings.agnes_base_url,
        api_key=settings.agnes_api_key,
        model=settings.agnes_model,
        temperature=temperature,
        max_retries=max_retries,
    )


def reset_agnes_llm_cache() -> None:
    """Drop the cached LLM (test-only convenience)."""
    get_agnes_llm.cache_clear()
