"""Loop health: is the latest snapshot recent enough to trust the loop is alive."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from skyalerts.snapshot import Snapshot, load_latest
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_db_path

DEFAULT_MAX_AGE = timedelta(hours=16)


def snapshot_is_fresh(snapshot: Snapshot | None, now: datetime, max_age: timedelta) -> bool:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if snapshot is None:
        return False
    return now - snapshot.generated_at <= max_age


def check_health(store: SettingsStore, now: datetime, max_age: timedelta) -> bool:
    return snapshot_is_fresh(load_latest(store), now, max_age)


def run_check(db_path: str | Path, now: datetime, max_age: timedelta) -> int:
    """Exit code for a container healthcheck: 0 healthy, 1 not."""
    store = SettingsStore(db_path)
    try:
        return 0 if check_health(store, now, max_age) else 1
    finally:
        store.close()


def main() -> None:
    code = run_check(load_db_path(), datetime.now(timezone.utc), DEFAULT_MAX_AGE)
    if code:
        print("unhealthy: no recent snapshot", file=sys.stderr)
    raise SystemExit(code)


if __name__ == "__main__":
    main()