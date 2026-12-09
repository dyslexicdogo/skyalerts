"""Sun and moon facts for one-hour windows, computed locally (no network)."""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import ephem

HOUR = timedelta(hours=1)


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
    # Walk through time in UTC, which has no clock changes, and convert to local only
    # for labelling each window. That keeps the 23- and 25-hour days correct.
    first_local_midnight = datetime(first_day.year, first_day.month, first_day.day, tzinfo=tz)
    last_day = first_day + timedelta(days=days)
    end_local_midnight = datetime(last_day.year, last_day.month, last_day.day, tzinfo=tz)
    start_utc = first_local_midnight.astimezone(timezone.utc)
    end_utc = end_local_midnight.astimezone(timezone.utc)

    observer = ephem.Observer()
    observer.lat = math.radians(lat)  # ephem expects radians when given a number
    observer.lon = math.radians(lon)
    observer.elevation = 0
    observer.pressure = 0  # no atmospheric refraction: report the geometric altitude
    sun, moon = ephem.Sun(), ephem.Moon()

    windows = []
    window_start = start_utc
    while window_start < end_utc:
        midpoint = window_start + HOUR / 2
        observer.date = midpoint.replace(tzinfo=None)  # ephem reads naive datetimes as UTC
        sun.compute(observer)
        moon.compute(observer)
        windows.append(
            SkyWindow(
                start=window_start.astimezone(tz),
                sun_altitude=math.degrees(sun.alt),
                moon_altitude=math.degrees(moon.alt),
                moon_illumination=moon.phase / 100,  # ephem gives a percentage
            )
        )
        window_start += HOUR
    return windows
