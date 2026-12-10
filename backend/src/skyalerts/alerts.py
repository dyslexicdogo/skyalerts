"""Alert definitions and good periods: which windows qualify, merged into readable ranges."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from skyalerts.scoring import Factor, score_window
from skyalerts.windows import WindowMeasurements

HOUR = timedelta(hours=1)
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")  # not locale dependent


@dataclass(frozen=True)
class AlertDefinition:
    """What one alert looks for, described as data so it can be stored and edited."""

    name: str  # for example "sun_bathing"
    factors: tuple[Factor, ...]
    minimum_score: float  # a window qualifies at or above this score
    first_hour: int = 0  # earliest local start hour considered (inclusive)
    last_hour: int = 23  # latest local start hour considered (inclusive)

    def considers_hour(self, hour: int) -> bool:
        """True when the hour falls inside the allowed hours (inclusive both ends)."""
        return self.first_hour <= hour <= self.last_hour


@dataclass(frozen=True)
class GoodPeriod:
    """A run of consecutive qualifying one-hour windows."""

    start: datetime  # start of the first window (local, timezone-aware)
    end: datetime  # end of the last window (local, timezone-aware)
    best_score: float
    best_start: datetime  # start of the best window (the earliest, if several tie)


def _utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc)


def _close(run: list[tuple[datetime, float]]) -> GoodPeriod:
    """Turn a run of consecutive qualifying windows into one period."""
    last_start = run[-1][0]
    best_start, best_score = max(run, key=lambda window: window[1])  # first wins a tie
    return GoodPeriod(
        start=run[0][0],
        end=(_utc(last_start) + HOUR).astimezone(last_start.tzinfo),
        best_score=best_score,
        best_start=best_start,
    )


def find_good_periods(
    windows: Sequence[WindowMeasurements],
    alert: AlertDefinition,
) -> list[GoodPeriod]:
    """Score each window, keep those at or above the minimum within the allowed hours, and
    merge windows that follow each other by exactly one hour into periods.

    `windows` must be in chronological order. Returns periods in chronological order.
    """
    qualifying = []
    for window in windows:
        if not alert.first_hour <= window.start.hour <= alert.last_hour:
            continue
        score = score_window(window.measurements, alert.factors)
        if score >= alert.minimum_score:
            qualifying.append((window.start, score))

    periods = []
    run: list[tuple[datetime, float]] = []
    for start, score in qualifying:
        # Compare in UTC so a clock change cannot make one hour look like two (or none).
        if run and _utc(start) - _utc(run[-1][0]) != HOUR:
            periods.append(_close(run))
            run = []
        run.append((start, score))
    if run:
        periods.append(_close(run))
    return periods


def describe_period(period: GoodPeriod) -> str:
    """A short readable line, for example 'Sat 21:00–23:00 (best 82)'.

    Ending at midnight reads 00:00. Running past midnight names the second day, for example
    'Sat 21:00–Sun 02:00 (best 82)'. Times are the local times held in the period.
    """
    start, end = period.start, period.end
    ends_at_midnight = (end.hour, end.minute) == (0, 0)
    next_day = (end.date() - start.date()).days == 1
    if end.date() == start.date() or (ends_at_midnight and next_day):
        end_label = f"{end:%H:%M}"
    else:
        end_label = f"{WEEKDAYS[end.weekday()]} {end:%H:%M}"
    start_label = f"{WEEKDAYS[start.weekday()]} {start:%H:%M}"
    return f"{start_label}–{end_label} (best {round(period.best_score)})"
