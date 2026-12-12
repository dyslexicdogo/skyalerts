"""Loop health: is the latest snapshot recent enough to trust the loop is alive."""

import logging
import sys
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from skyalerts.snapshot import Snapshot, load_latest
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_db_path

logger = logging.getLogger(__name__)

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


def should_restart(
    snapshot: Snapshot | None,
    started_at: datetime,
    now: datetime,
    max_age: timedelta,
) -> bool:
    """True when the loop looks stuck: stale snapshot and up long enough to have made one."""
    if started_at.tzinfo is None:
        raise ValueError("started_at must be timezone-aware")
    if snapshot_is_fresh(snapshot, now, max_age):
        return False
    return now - started_at > max_age


def watchdog_step(
    db_path: str | Path, started_at: datetime, now: datetime, max_age: timedelta
) -> bool:
    """One watchdog decision, on its own short-lived connection (safe from any thread)."""
    store = SettingsStore(db_path)
    try:
        return should_restart(load_latest(store), started_at, now, max_age)
    finally:
        store.close()


def run_watchdog(
    check: Callable[[], bool],
    interval_seconds: float,
    sleep: Callable[[float], None],
    on_stuck: Callable[[], None],
    keep_running: Callable[[], bool] = lambda: True,
) -> None:
    """Poll check() until it says the loop is stuck, then call on_stuck() once and return."""
    while keep_running():
        sleep(interval_seconds)
        try:
            stuck = check()
        except Exception:
            logger.exception("watchdog check failed; will try again")
            continue
        if stuck:
            on_stuck()
            return


def make_watchdog_check(
    db_path: str | Path,
    started_at: datetime,
    now: Callable[[], datetime],
    max_age: timedelta,
) -> Callable[[], bool]:
    def check() -> bool:
        return watchdog_step(db_path, started_at, now(), max_age)

    return check
