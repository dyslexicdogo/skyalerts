"""Run the alert loop: python -m skyalerts

Needs SKYALERTS_NTFY_SERVER and SKYALERTS_NTFY_TOPIC in the environment (see notify/env.py).
Saved settings are read from the database at SKYALERTS_DB_PATH (default skyalerts.db).
"""

import logging
import os
import threading
import time
from datetime import datetime, timezone

from skyalerts.config import DEFAULT_SCHEDULE
from skyalerts.health import DEFAULT_MAX_AGE, make_watchdog_check, run_watchdog
from skyalerts.loop import run_loop
from skyalerts.notify import NotifyConfigError, load_ntfy_from_env
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_db_path, load_settings, make_runner

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


WATCHDOG_INTERVAL_SECONDS = 15 * 60


def _start_watchdog(db_path: str, started_at: datetime) -> None:
    def die() -> None:
        logger.error("no fresh snapshot and the loop looks stuck; exiting so Docker restarts it")
        logging.shutdown()
        os._exit(1)

    check = make_watchdog_check(db_path, started_at, _now, DEFAULT_MAX_AGE)
    thread = threading.Thread(
        target=run_watchdog,
        args=(check, WATCHDOG_INTERVAL_SECONDS, time.sleep, die),
        name="watchdog",
        daemon=True,
    )
    thread.start()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        notifier = load_ntfy_from_env()
    except NotifyConfigError as error:
        raise SystemExit(f"Configuration error: {error}") from error

    db_path = load_db_path()
    store = SettingsStore(db_path)
    # The schedule's time zone is fixed at startup; everything else is reloaded on each run.
    tz = load_settings(store).location.tz
    run = make_runner(store, _now)

    _start_watchdog(db_path, _now())
    logger.info("sky alerts started; checking the schedule every minute")
    try:
        run_loop(DEFAULT_SCHEDULE, tz, run, notifier, _now, time.sleep, lambda: True)
    except KeyboardInterrupt:
        logger.info("stopped")
    finally:
        store.close()


if __name__ == "__main__":
    main()
