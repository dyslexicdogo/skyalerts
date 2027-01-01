"""Connects the saved settings to the running program.

Settings are read from the store on every run, so an admin save takes effect without a
restart. A bad saved location is logged and ignored: a typo must never stop a process
starting or a 17:00 run happening.
"""

import logging
import os
from collections.abc import Callable, Mapping
from datetime import datetime

from skyalerts.editable import SettingError, validate_override
from skyalerts.history import save_history
from skyalerts.service import RunResult, run_alerts
from skyalerts.settings import Settings, build_settings
from skyalerts.snapshot import save_latest
from skyalerts.store.db import SettingsStore

logger = logging.getLogger(__name__)

DB_VARIABLE = "SKYALERTS_DB_PATH"
DEFAULT_DB_PATH = "skyalerts.db"


def load_db_path(environ: Mapping[str, str] | None = None) -> str:
    """Where the settings database lives. Blank or missing means the default."""
    values = os.environ if environ is None else environ
    return values.get(DB_VARIABLE, "").strip() or DEFAULT_DB_PATH


def load_settings(store: SettingsStore) -> Settings:
    """The defaults with the saved overrides applied; a bad saved location is ignored."""
    overrides = store.all()
    if "location" in overrides:
        try:
            validate_override("location", overrides["location"], {})
        except SettingError as error:
            logger.error("ignoring the saved location: %s", error)
            overrides = {k: v for k, v in overrides.items() if k != "location"}
    return build_settings(overrides)


def make_runner(
    store: SettingsStore,
    now: Callable[[], datetime],
    run: Callable[..., RunResult] = run_alerts,
    build_payload: Callable[..., dict] | None = None,
) -> Callable[[], RunResult]:
    """A run function for the loop: runs with the saved settings, then saves a snapshot
    and the score history.

    A failure saving either is logged and never stops the run, so a full disk cannot
    silence a notification. A failed run propagates, as before.
    """
    if build_payload is None:
        from skyalerts.api.payload import build_public_payload

        build_payload = build_public_payload

    def runner() -> RunResult:
        settings = load_settings(store)
        location = settings.location
        result = run(location.lat, location.lon, location.tz, now(), settings.alerts)
        try:
            payload = build_payload(result, settings.alerts, location.tz)
            save_latest(store, payload, result.generated_at)
        except Exception:
            logger.exception("could not save the snapshot")
        try:
            save_history(store, result, settings.alerts, location)
        except Exception:
            logger.exception("could not save the history")
        return result

    return runner
