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
from datetime import datetime

from skyalerts.astro import SkyWindow
from skyalerts.fetchers.weather import Forecast


@dataclass(frozen=True)
class WindowMeasurements:
    """Everything the scoring engine may need for one window."""

    start: datetime  # timezone-aware, local time
    measurements: dict[str, float]


def assemble_windows(sky: Sequence[SkyWindow], forecast: Forecast) -> list[WindowMeasurements]:
    """Build one WindowMeasurements per sky window, in the same order.

    Besides the weather readings (see the module note), each window carries the sky facts as
    sun_altitude_deg, moon_altitude_deg and moon_illumination (0 to 1), plus two derived
    readings: dew_spread_c (temperature minus dew point) and moon_light (the moon's
    illumination while it is above the horizon, otherwise 0).
    """
    raise NotImplementedError