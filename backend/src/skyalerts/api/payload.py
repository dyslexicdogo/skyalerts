"""The public JSON payload: what the website reads. Pure functions, no web framework.

The shape is the contract between the backend and the site (see docs/adr/0004). Everything
returned here is JSON-safe: strings, numbers, booleans, None, lists and dicts.
"""

from collections.abc import Mapping
from datetime import datetime
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition, GoodPeriod
from skyalerts.scoring import score_window
from skyalerts.service import UNAVAILABLE, AlertResult, RunResult
from skyalerts.windows import WindowMeasurements

# Civil twilight. Deliberately not the -12 degrees of the stargazing gate: at Inverness the
# sun barely gets below -9 degrees at midsummer, so a stricter value would never say "night".
NIGHT_SUN_ALTITUDE_DEG = -6.0


def _iso(moment: datetime, tz: ZoneInfo) -> str:
    return moment.astimezone(tz).isoformat()


def _is_night(window: WindowMeasurements) -> bool:
    altitude = window.measurements.get("sun_altitude_deg")
    return altitude is not None and altitude < NIGHT_SUN_ALTITUDE_DEG


def _score(
    window: WindowMeasurements, alert: AlertDefinition, result: AlertResult | None
) -> float | None:
    """The window's score for this alert, or None if the alert does not consider the hour."""
    if result is None or not result.available:
        return None
    if not alert.first_hour <= window.start.hour <= alert.last_hour:
        return None
    return round(score_window(window.measurements, alert.factors), 1)


def _hour(
    window: WindowMeasurements,
    result: RunResult,
    alerts: Mapping[str, AlertDefinition],
    tz: ZoneInfo,
) -> dict:
    return {
        "start": _iso(window.start, tz),
        "is_night": _is_night(window),
        "scores": {
            name: _score(window, alert, result.alerts.get(name)) for name, alert in alerts.items()
        },
    }


def _period(period: GoodPeriod, tz: ZoneInfo) -> dict:
    return {
        "start": _iso(period.start, tz),
        "end": _iso(period.end, tz),
        "best_score": round(period.best_score, 1),
        "best_start": _iso(period.best_start, tz),
    }


def _alert(alert: AlertDefinition, result: AlertResult | None, tz: ZoneInfo) -> dict:
    if result is None:  # defined, but not part of this run
        return {
            "available": False,
            "minimum_score": alert.minimum_score,
            "summary": UNAVAILABLE,
            "periods": [],
        }
    return {
        "available": result.available,
        "minimum_score": alert.minimum_score,
        "summary": result.summary,
        "periods": [_period(period, tz) for period in result.periods],
    }


def build_public_payload(
    result: RunResult,
    alerts: Mapping[str, AlertDefinition],
    tz: ZoneInfo,
) -> dict:
    """Turn one run into the JSON-ready dictionary the website reads.

    `hours` is one shared timeline with a score per alert (None where the alert does not
    apply: it is unavailable, or the hour is outside its allowed hours). `alerts` holds each
    alert's good periods and the one-line summary, which is "No window in the next 3 days"
    when there are none. All times are ISO 8601 in the local zone.
    """
    return {
        "generated_at": _iso(result.generated_at, tz),
        "timezone": str(tz),
        "problems": list(result.problems),
        "hours": [_hour(window, result, alerts, tz) for window in result.windows],
        "alerts": {
            name: _alert(alert, result.alerts.get(name), tz) for name, alert in alerts.items()
        },
    }
