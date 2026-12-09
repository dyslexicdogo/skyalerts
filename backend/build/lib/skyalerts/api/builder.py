"""The functions the payload cache calls to build a fresh payload."""

from collections.abc import Callable, Mapping
from datetime import datetime
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition
from skyalerts.api.payload import build_public_payload
from skyalerts.service import RunResult, run_alerts
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_settings


def make_payload_builder(
    run: Callable[[], RunResult],
    alerts: Mapping[str, AlertDefinition],
    tz: ZoneInfo,
) -> Callable[[], dict]:
    """A function that runs the alerts and returns the public payload.

    Errors from `run` are not caught here: the cache decides what to do about a failed
    refresh.
    """

    def build() -> dict:
        return build_public_payload(run(), alerts, tz)

    return build


def make_settings_builder(
    store: SettingsStore,
    now: Callable[[], datetime],
    run: Callable[..., RunResult] = run_alerts,
    build_payload: Callable[..., dict] = build_public_payload,
) -> Callable[[], dict]:
    """Like make_payload_builder, but reads the saved settings afresh on every refresh."""

    def build() -> dict:
        settings = load_settings(store)
        location = settings.location
        result = run(location.lat, location.lon, location.tz, now(), settings.alerts)
        return build_payload(result, settings.alerts, location.tz)

    return build
