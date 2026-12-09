"""Which settings the admin may change, and which values are acceptable.

settings.py is lenient on purpose: it ignores keys that match nothing, so a rename in code can
never break a scheduled run. This module is the strict gatekeeper for saving. A typo in a key,
a string where a number belongs, or two limits that contradict each other is refused here, with
a message that names the key, instead of silently doing nothing (or crashing at 17:00).

The editable keys are built from the defaults in code, so there is no second list to keep in
step when a factor is renamed. Everything here is pure: no storage, no web framework.
"""

import math
from collections.abc import Mapping
from zoneinfo import ZoneInfo

from skyalerts.config import DEFAULT_LOCATION, default_alerts
from skyalerts.settings import ALERT_FIELDS, FACTOR_FIELDS


class SettingError(ValueError):
    """A setting that may not be saved. The message names the key."""


def editable_defaults() -> dict[str, object]:
    """Every editable key with its default value, as plain JSON."""
    defaults: dict[str, object] = {
        "location": {
            "lat": DEFAULT_LOCATION.lat,
            "lon": DEFAULT_LOCATION.lon,
            "tz": str(DEFAULT_LOCATION.tz),
        }
    }
    for alert in default_alerts().values():
        for field in ALERT_FIELDS:
            defaults[f"alert.{alert.name}.{field}"] = getattr(alert, field)
        for factor in alert.factors:
            base = f"factor.{alert.name}.{factor.name}"
            for field in FACTOR_FIELDS:
                defaults[f"{base}.{field}"] = getattr(factor, field)
            for param, value in factor.params.items():
                defaults[f"{base}.params.{param}"] = value
    return defaults


# --- single values ------------------------------------------------------------------


def _is_number(value: object) -> bool:
    # bool is a kind of int in Python, so True would otherwise pass as 1; NaN and infinity are
    # not usable settings either.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_number(key: str, value: object) -> None:
    if not _is_number(value):
        raise SettingError(f"{key}: must be a finite number, got {value!r}")


def _check_range(key: str, value: object, low: float, high: float) -> None:
    _check_number(key, value)
    if not low <= value <= high:
        raise SettingError(f"{key}: must be between {low} and {high}, got {value}")


def _check_hour(key: str, value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 23:
        raise SettingError(f"{key}: must be a whole hour from 0 to 23, got {value!r}")


def _check_location(value: object) -> None:
    if not isinstance(value, Mapping) or set(value) != {"lat", "lon", "tz"}:
        raise SettingError('location: must be {"lat": ..., "lon": ..., "tz": ...} and nothing else')
    _check_range("location lat", value["lat"], -90, 90)
    _check_range("location lon", value["lon"], -180, 180)
    tz = value["tz"]
    if not isinstance(tz, str) or not tz.strip():
        raise SettingError(f"location: tz must be a time zone name, got {tz!r}")
    try:
        ZoneInfo(tz)
    except (KeyError, ValueError, OSError):
        raise SettingError(f"location: unknown time zone {tz!r}") from None


# --- checks across settings ----------------------------------------------------------
# "Effective" means the saved override if there is one, otherwise the default. The key being
# validated uses the new value. Callers saving several settings at once can pass
# {**saved, **batch} as `saved`, so the pairs are checked as they would end up together.


def _check_hour_order(
    key: str, field: str, value: int, saved: Mapping[str, object], defaults: Mapping[str, object]
) -> None:
    base = key.rsplit(".", 1)[0]
    if field == "first_hour":
        last_key = f"{base}.last_hour"
        last = saved.get(last_key, defaults[last_key])
        if value > last:
            raise SettingError(f"{key}: first_hour {value} is after last_hour {last}")
    else:
        first_key = f"{base}.first_hour"
        first = saved.get(first_key, defaults[first_key])
        if value < first:
            raise SettingError(f"{key}: last_hour {value} is before first_hour {first}")


def _check_limit_order(
    key: str, field: str, value: float, saved: Mapping[str, object], defaults: Mapping[str, object]
) -> None:
    base = key.rsplit(".", 1)[0]
    if field == "hard_min":
        other_key = f"{base}.hard_max"
        other = saved.get(other_key, defaults[other_key])
        if other is not None and value > other:
            raise SettingError(f"{key}: hard_min {value} is above hard_max {other}")
    else:
        other_key = f"{base}.hard_min"
        other = saved.get(other_key, defaults[other_key])
        if other is not None and value < other:
            raise SettingError(f"{key}: hard_max {value} is below hard_min {other}")


def _check_ramp_points(
    key: str, value: float, saved: Mapping[str, object], defaults: Mapping[str, object]
) -> None:
    """A ramp whose two end points are equal has no slope: it would divide by zero."""
    base, param = key.split(".params.")
    partner = {"zero_at": "one_at", "one_at": "zero_at"}.get(param)
    partner_key = f"{base}.params.{partner}"
    if partner is None or partner_key not in defaults:
        return
    other = saved.get(partner_key, defaults[partner_key])
    if value == other:
        raise SettingError(f"{key}: zero_at and one_at must differ (both would be {value})")


# --- the gate --------------------------------------------------------------------------


def validate_override(key: str, value: object, saved: Mapping[str, object]) -> None:
    """Raise SettingError unless `key` may be saved with `value`.

    `saved` holds the overrides already stored; it is read, never changed. Keys that match
    nothing in the defaults are refused, unlike build_settings, which ignores them.
    """
    defaults = editable_defaults()
    if key not in defaults:
        raise SettingError(f"unknown setting: {key!r}")

    if key == "location":
        _check_location(value)
        return

    field = key.rsplit(".", 1)[1]
    if ".params." in key:
        _check_number(key, value)
        _check_ramp_points(key, value, saved, defaults)
    elif field == "minimum_score":
        _check_range(key, value, 0, 100)
    elif field in ("first_hour", "last_hour"):
        _check_hour(key, value)
        _check_hour_order(key, field, value, saved, defaults)
    elif field == "weight":
        _check_number(key, value)
        if value < 0:
            raise SettingError(f"{key}: must be 0 or more, got {value}")
    elif value is not None:  # hard_min or hard_max; None removes the limit
        _check_number(key, value)
        _check_limit_order(key, field, value, saved, defaults)
