"""Sun and moon facts for one-hour windows, computed locally (no network)."""

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class SkyWindow:
    """Sun and moon facts for one one-hour window, taken at the window's midpoint."""

    start: datetime  # timezone-aware, local time
    sun_altitude: float  # degrees above the horizon (negative means below)
    moon_altitude: float  # degrees above the horizon (negative means below)
    moon_illumination: float  # fraction of the moon's disc that is lit, 0.0 to 1.0


def sky_windows(
    lat: float,
    lon: float,
    first_day: date,
    days: int,
    tz: ZoneInfo,
) -> list[SkyWindow]:
    """Return consecutive one-hour windows from local midnight of first_day, for `days` days.

    A day with a clock change has 23 or 25 windows. This module reports facts only;
    deciding what counts as "dark enough" belongs to the scoring gate.
    """
    raise NotImplementedError
