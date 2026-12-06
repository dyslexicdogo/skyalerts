"""Which alerts are due: a pure function of the schedule and the clock.

The loop that sleeps and sends lives elsewhere; this module only decides, so it can be tested
without waiting for real time to pass.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class ScheduledAlert:
    """An alert that should fire once a day at a local wall-clock time."""

    name: str  # for example "sun_bathing"
    at: time  # local time, for example time(7, 0)


def _latest_occurrence(at: time, now: datetime, tz: ZoneInfo) -> datetime:
    """The most recent moment, at or before `now`, when the local clock read `at`."""
    today = now.astimezone(tz).date()
    latest = datetime.combine(today, at, tzinfo=tz)
    if latest.astimezone(timezone.utc) > now.astimezone(timezone.utc):
        latest = datetime.combine(today - timedelta(days=1), at, tzinfo=tz)
    return latest


def due_alerts(
    schedule: Sequence[ScheduledAlert],
    now: datetime,
    last_run: datetime,
    tz: ZoneInfo,
) -> list[str]:
    """Names of the alerts to fire now, in schedule order.

    An alert is due if its latest scheduled time is after `last_run` and not after `now`.
    Each alert therefore fires at most once, however long the gap since `last_run`. Times are
    local to `tz`, so 07:00 stays 07:00 across clock changes. `now` and `last_run` must be
    timezone-aware but may be in any zone.
    """
    last_run_utc = last_run.astimezone(timezone.utc)
    now_utc = now.astimezone(timezone.utc)
    due = []
    for entry in schedule:
        latest = _latest_occurrence(entry.at, now, tz).astimezone(timezone.utc)
        if last_run_utc < latest <= now_utc:
            due.append(entry.name)
    return due
