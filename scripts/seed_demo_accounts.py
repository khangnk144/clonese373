"""Seed the simulated demo accounts (and learner history when it exists). Idempotent.

Run from repository root: uv run python scripts/seed_demo_accounts.py
Password for every demo account: env DEMO_PASSWORD (default Demo@2026). Demo only.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.auth.store import AuthStore  # noqa: E402
from agent.progress.store import ProgressStore  # noqa: E402

ACCOUNTS = ROOT / "data" / "demo" / "accounts.json"
HISTORY = ROOT / "data" / "demo" / "history.json"


def main() -> int:
    password = os.getenv("DEMO_PASSWORD") or "Demo@2026"
    auth = AuthStore()
    counts = auth.seed_from_file(ACCOUNTS, password)
    print(f"Accounts ({auth.path}): {counts['classes']} classes, "
          f"{counts['users_created']} users created, {counts['users_updated']} users updated.")
    if HISTORY.exists():
        progress = ProgressStore()
        inserted = progress.seed_from_file(HISTORY)
        print(f"History ({progress.path}): {inserted} rows added "
              f"(0 means it was already seeded).")
    else:
        print(f"No {HISTORY.relative_to(ROOT)}: learner history not seeded.")
    print("Demo password comes from DEMO_PASSWORD" +
          (" (set)." if os.getenv("DEMO_PASSWORD") else " (default Demo@2026)."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
