"""Score history: every scheduled run's hourly readings and scores (see ADR-0005)."""

import logging
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import AlertDefinition
from skyalerts.config import DEFAULT_LOCATION
from skyalerts.history import KEEP, HistoryRow, history_rows, save_history
from skyalerts.scoring import Factor, score_window
from skyalerts.service import NO_WINDOW, UNAVAILABLE, AlertResult, RunResult
from skyalerts.snapshot import load_latest
from skyalerts.store.db import SettingsStore
from skyalerts.windows import WindowMeasurements
from skyalerts.wiring import make_runner

LONDON = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 7, 17, 0, tzinfo=LONDON)
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)
NINE_PM = datetime(2026, 12, 7, 21, 0, tzinfo=LONDON)

CLOUD = Factor("cloud_pct", "ramp", {"zero_at": 80, "one_at": 10}, 1, None, 80)
ALERTS = {
    "sun_bathing": AlertDefinition("sun_bathing", (CLOUD,), 60, first_hour=10, last_hour=16),
    "stargazing": AlertDefinition("stargazing", (CLOUD,), 60),
}


def run_result(*starts, now=NOW, cloud=33.0, unavailable=()):
    return RunResult(
        generated_at=now,
        alerts={
            name: AlertResult(name, (), UNAVAILABLE, available=False)
            if name in unavailable
            else AlertResult(name, (), NO_WINDOW)
            for name in ALERTS
        },
        problems=(),
        windows=tuple(WindowMeasurements(start, {"cloud_pct": cloud}) for start in starts),
    )


@pytest.fixture
def store():
    store = SettingsStore()
    yield store
    store.close()


# --- what is recorded -----------------------------------------------------------------------


def test_each_hour_becomes_a_row_with_its_readings_and_scores():
    (row,) = history_rows(run_result(NOON), ALERTS, DEFAULT_LOCATION)
    score = round(score_window({"cloud_pct": 33.0}, (CLOUD,)), 1)
    assert row == HistoryRow(
        run_at=NOW,
        start=NOON,
        lat=DEFAULT_LOCATION.lat,
        lon=DEFAULT_LOCATION.lon,
        readings={"cloud_pct": 33.0},
        scores={"sun_bathing": score, "stargazing": score},
    )


def test_an_alert_has_no_score_outside_its_hours_or_when_unavailable():
    result = run_result(NINE_PM, unavailable=("stargazing",))
    (row,) = history_rows(result, ALERTS, DEFAULT_LOCATION)
    assert row.scores == {"sun_bathing": None, "stargazing": None}


def test_a_run_without_weather_records_nothing(store):
    save_history(store, run_result(), ALERTS, DEFAULT_LOCATION)
    assert store.history_for(NOON) == []


# --- saving and reading ---------------------------------------------------------------------


def test_saved_rows_come_back_unchanged(store):
    result = run_result(NOON, NINE_PM)
    save_history(store, result, ALERTS, DEFAULT_LOCATION)
    noon, nine_pm = history_rows(result, ALERTS, DEFAULT_LOCATION)
    assert store.history_for(NOON) == [noon]
    assert store.history_for(NINE_PM) == [nine_pm]


def test_an_hour_lists_every_run_that_forecast_it_oldest_first(store):
    earlier = NOW - timedelta(hours=10)
    save_history(store, run_result(NINE_PM, now=NOW, cloud=20), ALERTS, DEFAULT_LOCATION)
    save_history(store, run_result(NINE_PM, now=earlier, cloud=60), ALERTS, DEFAULT_LOCATION)
    rows = store.history_for(NINE_PM)
    assert [(row.run_at, row.readings["cloud_pct"]) for row in rows] == [(earlier, 60), (NOW, 20)]


def test_saving_the_same_run_twice_does_not_duplicate_it(store):
    save_history(store, run_result(NOON, cloud=50), ALERTS, DEFAULT_LOCATION)
    save_history(store, run_result(NOON, cloud=40), ALERTS, DEFAULT_LOCATION)
    assert [row.readings["cloud_pct"] for row in store.history_for(NOON)] == [40]


def test_the_repeated_hour_when_clocks_go_back_is_two_hours(store):
    first = datetime(2026, 10, 25, 1, 0, tzinfo=LONDON)  # 01:00 BST
    second = first.replace(fold=1)  # 01:00 GMT, one hour later
    save_history(store, run_result(first, second), ALERTS, DEFAULT_LOCATION)
    assert len(store.history_for(first)) == 1
    assert len(store.history_for(second)) == 1


# --- keeping it small -----------------------------------------------------------------------


def test_rows_are_kept_for_a_year():
    assert KEEP == timedelta(days=365)


def test_saving_deletes_runs_older_than_the_limit_only(store):
    at_limit, too_old = NOW - KEEP, NOW - KEEP - timedelta(minutes=1)
    for moment in (too_old, at_limit, NOW):
        save_history(store, run_result(NOON, now=moment), ALERTS, DEFAULT_LOCATION)
    assert [row.run_at for row in store.history_for(NOON)] == [at_limit, NOW]


def test_a_failed_save_leaves_the_history_as_it_was(tmp_path):
    path = tmp_path / "sky.db"
    store = SettingsStore(path)
    old = NOW - KEEP - timedelta(days=1)
    save_history(store, run_result(NOON, now=old), ALERTS, DEFAULT_LOCATION)
    connection = sqlite3.connect(path)  # let one row in, then make the database fail
    connection.execute(
        "CREATE TRIGGER refuse BEFORE INSERT ON history "
        "WHEN (SELECT COUNT(*) FROM history) >= 2 "
        "BEGIN SELECT RAISE(ABORT, 'refused'); END"
    )
    connection.commit()
    connection.close()
    with pytest.raises(sqlite3.Error):
        save_history(store, run_result(NOON, NINE_PM), ALERTS, DEFAULT_LOCATION)
    assert [row.run_at for row in store.history_for(NOON)] == [old]
    assert store.history_for(NINE_PM) == []
    store.close()


# --- the scheduled run ----------------------------------------------------------------------


def runner_for(store, result, build_payload=lambda *args: {}):
    return make_runner(store, lambda: NOW, run=lambda *args: result, build_payload=build_payload)


def test_a_scheduled_run_is_recorded(store):
    runner_for(store, run_result(NINE_PM))()
    (row,) = store.history_for(NINE_PM)
    assert row.run_at == NOW
    assert (row.lat, row.lon) == (DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lon)


def test_a_failure_saving_history_does_not_stop_the_run_or_the_snapshot(caplog):
    class FullDisk(SettingsStore):
        def save_history(self, *args, **kwargs):
            raise sqlite3.OperationalError("database or disk is full")

    store = FullDisk()
    result = run_result(NINE_PM)
    with caplog.at_level(logging.ERROR):
        assert runner_for(store, result)() is result
    assert "history" in caplog.text
    assert load_latest(store) is not None
    store.close()


def test_a_failure_saving_the_snapshot_does_not_stop_the_history(store):
    def broken(*args):
        raise RuntimeError("boom")

    runner_for(store, run_result(NINE_PM), build_payload=broken)()
    assert len(store.history_for(NINE_PM)) == 1
