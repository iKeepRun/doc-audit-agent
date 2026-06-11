"""Idempotent seed script. Run with:

    uv run python scripts/seed_data.py
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Make `src` importable when run as a script
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from doc_audit_agent.infra.db import SessionLocal, init_db  # noqa: E402
from doc_audit_agent.infra.seed import seed  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("seed")


async def main() -> None:
    logger.info("Initialising DB schema...")
    await init_db()
    logger.info("Seeding test data...")
    async with SessionLocal() as session:
        await seed(session)
    logger.info("Done.")


if __name__ == "__main__":
    asyncio.run(main())
