"""Window assembler: join sky facts and weather into one measurement dictionary per window.

Rule A for weather readings, for the window from T to T + 1 hour:
- Instantaneous readings (temperature, feels-like, wind, cloud, humidity, dew point,
  visibility, UV) are the average of the readings stamped T and T + 1 hour.
- Readings that describe the preceding hour (radiation, gusts) use the value stamped
  T + 1 hour.
A reading is left out when a stamp it needs is missing.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from skyalerts.astro import SkyWindow
from skyalerts.fetchers.kp import KpForecast
from skyalerts.fetchers.weather import Forecast

HOUR = timedelta(hours=1)
KP_BLOCK_HOURS = 3  # Kp is published for three-hour blocks starting 00:00, 03:00... UTC

# Readings that describe a moment: average the stamps at the window's start and end.
INSTANTANEOUS = (
    "temperature_c",
    "feels_like_c",
    "wind_kmh",
    "cloud_pct",
    "cloud_high_pct",
    "humidity_pct",
    "dew_point_c",
    "visibility_m",
    "uv_index",
)

# Readings that describe the hour before their stamp: take the stamp at the window's end.
PRECEDING_HOUR = ("radiation_wm2", "gust_kmh")


@dataclass(frozen=True)
class WindowMeasurements:
    """Everything the scoring engine may need for one window."""

    start: datetime  # timezone-aware, local time
    measurements: dict[str, float]


def _kp_block_start(instant: datetime) -> datetime:
    """The start of the three-hour Kp block (UTC) that contains `instant` (given in UTC)."""
    hour = instant.hour - instant.hour % KP_BLOCK_HOURS
    return instant.replace(hour=hour, minute=0, second=0, microsecond=0)


def assemble_windows(
    sky: Sequence[SkyWindow],
    forecast: Forecast,
    kp: KpForecast | None = None,
) -> list[WindowMeasurements]:
    """Build one WindowMeasurements per sky window, in the same order.

    Besides the weather readings (see the module note), each window carries the sky facts as
    sun_altitude_deg, moon_altitude_deg and moon_illumination (0 to 1), plus two derived
    readings: dew_spread_c (temperature minus dew point) and moon_light (the moon's
    illumination while it is above the horizon, otherwise 0).

    If a Kp forecast is given, each window also gets `kp`: the value of the three-hour
    block (in UTC) that contains the window. It is left out when no block covers it.
    """
    # Look hours up by their UTC instant, so clock changes cannot confuse the arithmetic.
    readings_by_instant = {
        stamp.astimezone(timezone.utc): readings for stamp, readings in forecast.items()
    }

    assembled = []
    for window in sky:
        start = window.start.astimezone(timezone.utc)
        at_start = readings_by_instant.get(start, {})
        at_end = readings_by_instant.get(start + HOUR, {})

        measurements = {
            "sun_altitude_deg": window.sun_altitude,
            "moon_altitude_deg": window.moon_altitude,
            "moon_illumination": window.moon_illumination,
            "moon_light": window.moon_illumination if window.moon_altitude > 0 else 0.0,
        }
        for name in INSTANTANEOUS:
            if name in at_start and name in at_end:
                measurements[name] = (at_start[name] + at_end[name]) / 2
        for name in PRECEDING_HOUR:
            if name in at_end:
                measurements[name] = at_end[name]
        if "temperature_c" in measurements and "dew_point_c" in measurements:
            measurements["dew_spread_c"] = (
                measurements["temperature_c"] - measurements["dew_point_c"]
            )
        if kp is not None and _kp_block_start(start) in kp:
            measurements["kp"] = kp[_kp_block_start(start)]

        assembled.append(WindowMeasurements(start=window.start, measurements=measurements))
    return assembled
