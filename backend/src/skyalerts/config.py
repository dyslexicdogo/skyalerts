"""Default settings: the alert definitions with their factor limits, curves and weights.

Defaults live in code. Values saved through the admin page override them. The numbers are
tuned for Inverness (see tests/test_default_tuning.py) and can be refined against real days.
"""

from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition
from skyalerts.scheduler import ScheduledAlert
from skyalerts.scoring import Factor


@dataclass(frozen=True)
class Location:
    """Where the forecast is for."""

    lat: float
    lon: float
    tz: ZoneInfo


DEFAULT_LOCATION = Location(57.4778, -4.2247, ZoneInfo("Europe/London"))  # Inverness


def _ramp(name, zero_at, one_at, weight, hard_min=None, hard_max=None) -> Factor:
    params = {"zero_at": zero_at, "one_at": one_at}
    return Factor(name, "ramp", params, weight, hard_min, hard_max)


def _night_sky_factors(cloud_weight: float = 3, moon_weight: float = 1) -> tuple[Factor, ...]:
    return (
        _ramp("sun_altitude_deg", 0, -18, 0, hard_max=-12),
        _ramp("cloud_pct", 80, 15, cloud_weight, hard_max=75),
        _ramp("cloud_high_pct", 80, 10, 1),
        _ramp("moon_light", 1.0, 0.0, moon_weight),
        _ramp("dew_spread_c", 1.0, 4.0, 1, hard_min=0.5),
        _ramp("visibility_m", 1500, 8000, 1),
    )


def default_alerts() -> dict[str, AlertDefinition]:
    """The built-in alerts, keyed by name: sun_bathing, stargazing and aurora.

    Tuned for Inverness: good sun and bright aurora are rare, so the limits and minimum
    scores are set to catch the decent days and nights, not only the perfect ones.
    """
    sun_bathing = AlertDefinition(
        name="sun_bathing",
        factors=(
            _ramp("sun_altitude_deg", 0, 1, 0, hard_min=0),  # daylight gate
            _ramp("feels_like_c", 8, 16, 1, hard_min=8),
            _ramp("wind_kmh", 25, 8, 2, hard_max=25),
            _ramp("gust_kmh", 40, 15, 2, hard_max=40),
            _ramp("radiation_wm2", 150, 550, 4),
            _ramp("cloud_pct", 85, 20, 1, hard_max=85),
            _ramp("uv_index", 0, 6, 0),  # optional: weight 0 switches it off
        ),
        minimum_score=50,
        first_hour=10,
        last_hour=16,
    )
    stargazing = AlertDefinition(
        name="stargazing",
        factors=_night_sky_factors(),
        minimum_score=50,
    )
    aurora = AlertDefinition(
        name="aurora",
        factors=_night_sky_factors(cloud_weight=4, moon_weight=0.5)
        + (_ramp("kp", 2, 6, 3, hard_min=2.67),),
        minimum_score=55,
    )
    return {alert.name: alert for alert in (sun_bathing, stargazing, aurora)}


# When each alert is checked and, if it found a window, sent. Local time.
DEFAULT_SCHEDULE: tuple[ScheduledAlert, ...] = (
    ScheduledAlert("sun_bathing", time(7, 0)),
    ScheduledAlert("stargazing", time(17, 0)),
    ScheduledAlert("aurora", time(17, 0)),
)
