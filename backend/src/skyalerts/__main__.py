"""Run the alert loop: python -m skyalerts

Needs SKYALERTS_NTFY_SERVER and SKYALERTS_NTFY_TOPIC in the environment (see notify/env.py).
Saved settings are read from the database at SKYALERTS_DB_PATH (default skyalerts.db).
"""

import logging
import time
from datetime import datetime, timezone

from skyalerts.config import DEFAULT_SCHEDULE
from skyalerts.loop import run_loop
from skyalerts.notify import NotifyConfigError, load_ntfy_from_env
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_db_path, load_settings, make_runner

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        notifier = load_ntfy_from_env()
    except NotifyConfigError as error:
        raise SystemExit(f"Configuration error: {error}") from error

    store = SettingsStore(load_db_path())
    # The schedule's time zone is fixed at startup; everything else is reloaded on each run.
    tz = load_settings(store).location.tz
    run = make_runner(store, _now)

    logger.info("sky alerts started; checking the schedule every minute")
    try:
        run_loop(DEFAULT_SCHEDULE, tz, run, notifier, _now, time.sleep, lambda: True)
    except KeyboardInterrupt:
        logger.info("stopped")
    finally:
        store.close()


if __name__ == "__main__":
    main()
