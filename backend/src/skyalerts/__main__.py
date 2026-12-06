"""Run the alert loop with the built-in defaults: python -m skyalerts

Needs SKYALERTS_NTFY_SERVER and SKYALERTS_NTFY_TOPIC in the environment (see notify/env.py).
"""

import logging
import time
from datetime import datetime, timezone

from skyalerts.config import DEFAULT_LOCATION, DEFAULT_SCHEDULE, default_alerts
from skyalerts.loop import run_loop
from skyalerts.notify import NotifyConfigError, load_ntfy_from_env
from skyalerts.service import RunResult, run_alerts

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

    location = DEFAULT_LOCATION
    alerts = default_alerts()

    def run() -> RunResult:
        return run_alerts(location.lat, location.lon, location.tz, _now(), alerts)

    logger.info("sky alerts started; checking the schedule every minute")
    try:
        run_loop(DEFAULT_SCHEDULE, location.tz, run, notifier, _now, time.sleep, lambda: True)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
