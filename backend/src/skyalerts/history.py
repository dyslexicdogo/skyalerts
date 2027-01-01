"""Score history: what every scheduled run forecast for each hour (see docs/adr/0005).

Readings are kept as well as scores, so past hours can be scored again with new numbers.
"""

from collections.abc import Mapping
from datetime import timedelta

from skyalerts.alerts import AlertDefinition
from skyalerts.config import Location
from skyalerts.service import RunResult, hour_score
from skyalerts.store.db import HistoryRow, SettingsStore

KEEP = timedelta(days=365)


def history_rows(
    result: RunResult, alerts: Mapping[str, AlertDefinition], location: Location
) -> list[HistoryRow]:
    """One row per hour of the run; empty when the weather could not be fetched."""
    return [
        HistoryRow(
            run_at=result.generated_at,
            start=window.start,
            lat=location.lat,
            lon=location.lon,
            readings=dict(window.measurements),
            scores={
                name: hour_score(window, alert, result.alerts.get(name))
                for name, alert in alerts.items()
            },
        )
        for window in result.windows
    ]


def save_history(
    store: SettingsStore,
    result: RunResult,
    alerts: Mapping[str, AlertDefinition],
    location: Location,
) -> None:
    """Record the run and drop runs older than KEEP."""
    rows = history_rows(result, alerts, location)
    store.save_history(rows, delete_before=result.generated_at - KEEP)
