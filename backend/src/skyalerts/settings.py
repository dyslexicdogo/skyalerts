"""Effective settings: the defaults in code with the owner's saved overrides applied.

Override keys (values are plain JSON):
  location                                   {"lat": 57.5, "lon": -4.2, "tz": "Europe/London"}
  alert.<alert>.<field>                      minimum_score, first_hour or last_hour
  factor.<alert>.<factor>.<field>            weight, hard_min or hard_max (null removes a limit)
  factor.<alert>.<factor>.params.<param>     a curve setting such as zero_at
Keys that match nothing in the defaults are ignored, so renaming a factor in code can never
break a scheduled run.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition
from skyalerts.config import DEFAULT_LOCATION, Location, default_alerts
from skyalerts.scoring import Factor

ALERT_FIELDS = ("minimum_score", "first_hour", "last_hour")
FACTOR_FIELDS = ("weight", "hard_min", "hard_max")


@dataclass(frozen=True)
class Settings:
    """What the rest of the program runs on."""

    location: Location
    alerts: dict[str, AlertDefinition]


def _apply_to_factor(alert_name: str, factor: Factor, overrides: Mapping[str, object]) -> Factor:
    prefix = f"factor.{alert_name}.{factor.name}."
    changes = {f: overrides[prefix + f] for f in FACTOR_FIELDS if prefix + f in overrides}
    params = {
        name: overrides.get(f"{prefix}params.{name}", value)
        for name, value in factor.params.items()
    }
    return replace(factor, params=params, **changes)


def _apply_to_alert(alert: AlertDefinition, overrides: Mapping[str, object]) -> AlertDefinition:
    prefix = f"alert.{alert.name}."
    changes = {f: overrides[prefix + f] for f in ALERT_FIELDS if prefix + f in overrides}
    factors = tuple(_apply_to_factor(alert.name, f, overrides) for f in alert.factors)
    return replace(alert, factors=factors, **changes)


def build_settings(overrides: Mapping[str, object]) -> Settings:
    """The defaults with the owner's overrides applied."""
    location = DEFAULT_LOCATION
    if "location" in overrides:
        saved = overrides["location"]
        location = Location(saved["lat"], saved["lon"], ZoneInfo(saved["tz"]))
    alerts = {
        name: _apply_to_alert(alert, overrides) for name, alert in default_alerts().items()
    }
    return Settings(location=location, alerts=alerts)