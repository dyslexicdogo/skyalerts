"""Default settings: the alert definitions with their factor limits, curves and weights.

Defaults live in code. Values saved through the admin page override them. Every number
here is a placeholder to be tuned against real days.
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


def _night_sky_factors() -> tuple[Factor, ...]:
    """What makes a good dark sky; stargazing uses it as it is and aurora adds Kp."""
    return (
        _ramp("sun_altitude_deg", 0, -18, 0, hard_max=-12),  # dark enough gate
        _ramp("cloud_pct", 80, 10, 3, hard_max=80),
        _ramp("cloud_high_pct", 80, 10, 1),
        _ramp("moon_light", 1.0, 0.0, 1),
        _ramp("dew_spread_c", 1.0, 4.0, 1, hard_min=1.0),  # fog or dew risk below 1 degree
        _ramp("visibility_m", 2000, 10000, 1),
    )


def default_alerts() -> dict[str, AlertDefinition]:
    """The built-in alerts, keyed by name: sun_bathing, stargazing and aurora."""
    sun_bathing = AlertDefinition(
        name="sun_bathing",
        factors=(
            _ramp("sun_altitude_deg", 0, 1, 0, hard_min=0),  # daylight gate
            _ramp("feels_like_c", 12, 20, 1, hard_min=12),
            _ramp("wind_kmh", 30, 10, 1, hard_max=30),
            _ramp("gust_kmh", 45, 20, 1, hard_max=45),
            _ramp("radiation_wm2", 250, 700, 3),
            _ramp("cloud_pct", 80, 20, 1, hard_max=80),
            _ramp("uv_index", 0, 6, 0),  # optional: weight 0 switches it off
        ),
        minimum_score=60,
        first_hour=10,
        last_hour=16,
    )
    stargazing = AlertDefinition(
        name="stargazing",
        factors=_night_sky_factors(),
        minimum_score=60,
    )
    aurora = AlertDefinition(
        name="aurora",
        factors=_night_sky_factors() + (_ramp("kp", 3, 7, 3, hard_min=4),),
        minimum_score=60,
    )
    return {alert.name: alert for alert in (sun_bathing, stargazing, aurora)}


# When each alert is checked and, if it found a window, sent. Local time.
DEFAULT_SCHEDULE: tuple[ScheduledAlert, ...] = (
    ScheduledAlert("sun_bathing", time(7, 0)),
    ScheduledAlert("stargazing", time(17, 0)),
    ScheduledAlert("aurora", time(17, 0)),
)
