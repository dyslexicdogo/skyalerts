"""The scheduling loop: wake up, ask which alerts are due, run and send them.

The clock, the sleep and the stop check are passed in, so tests can run the loop without
waiting. The deciding is in scheduler.py and the sending in runner.py.
"""

import logging
from collections.abc import Callable, Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

from skyalerts.notify import Notifier
from skyalerts.runner import run_due
from skyalerts.scheduler import ScheduledAlert, due_alerts
from skyalerts.service import RunResult

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 60


def tick(
    schedule: Sequence[ScheduledAlert],
    tz: ZoneInfo,
    now: datetime,
    last_run: datetime,
    run: Callable[[], RunResult],
    notifier: Notifier,
) -> datetime:
    """One pass: send whatever is due. Returns `now`, the new `last_run`.

    A bug in a run is logged with its traceback and does not stop the loop. `last_run` still
    moves on, so the next tick does not retry and hit the weather API again every minute.
    """
    due = due_alerts(schedule, now=now, last_run=last_run, tz=tz)
    if due:
        logger.info("alerts due: %s", ", ".join(due))
    try:
        run_due(due, run, notifier)
    except Exception:  # deliberate: one bad run must not kill a daemon
        logger.exception("run of %s failed", ", ".join(due))
    return now


def run_loop(
    schedule: Sequence[ScheduledAlert],
    tz: ZoneInfo,
    run: Callable[[], RunResult],
    notifier: Notifier,
    clock: Callable[[], datetime],
    sleep: Callable[[float], None],
    keep_going: Callable[[], bool],
    interval: float = INTERVAL_SECONDS,
) -> None:
    """Check the schedule every `interval` seconds for as long as `keep_going()` is true.

    `last_run` starts at the moment the loop starts, so times that passed while the program
    was not running are not caught up.
    """
    last_run = clock()
    while keep_going():
        sleep(interval)
        last_run = tick(schedule, tz, clock(), last_run, run, notifier)
