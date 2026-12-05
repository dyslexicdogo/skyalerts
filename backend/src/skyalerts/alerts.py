"""Alert definitions and good periods: which windows qualify, merged into readable ranges."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from skyalerts.scoring import Factor
from skyalerts.windows import WindowMeasurements


@dataclass(frozen=True)
class AlertDefinition:
    """What one alert looks for, described as data so it can be stored and edited."""

    name: str  # for example "sun_bathing"
    factors: tuple[Factor, ...]
    minimum_score: float  # a window qualifies at or above this score
    first_hour: int = 0  # earliest local start hour considered (inclusive)
    last_hour: int = 23  # latest local start hour considered (inclusive)


@dataclass(frozen=True)
class GoodPeriod:
    """A run of consecutive qualifying one-hour windows."""

    start: datetime  # start of the first window (local, timezone-aware)
    end: datetime  # end of the last window (local, timezone-aware)
    best_score: float
    best_start: datetime  # start of the best window (the earliest, if several tie)


def find_good_periods(
    windows: Sequence[WindowMeasurements],
    alert: AlertDefinition,
) -> list[GoodPeriod]:
    """Score each window, keep those at or above the minimum within the allowed hours, and
    merge windows that follow each other by exactly one hour into periods.

    `windows` must be in chronological order. Returns periods in chronological order.
    """
    raise NotImplementedError


def describe_period(period: GoodPeriod) -> str:
    """A short readable line, for example 'Sat 21:00–23:00 (best 82)'.

    Ending at midnight reads 00:00. Running past midnight names the second day, for example
    'Sat 21:00–Sun 02:00 (best 82)'. Times are the local times held in the period.
    """
    raise NotImplementedError