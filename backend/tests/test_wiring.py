"""Tests for loading saved settings at runtime and running alerts with them."""

import logging
import sqlite3
from datetime import datetime, timezone

import pytest

from skyalerts.config import DEFAULT_LOCATION
from skyalerts.service import RunResult
from skyalerts.snapshot import load_latest
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import (
    DB_VARIABLE,
    DEFAULT_DB_PATH,
    load_db_path,
    load_settings,
    make_runner,
)

MIN = "alert.stargazing.minimum_score"  # default 60
NOW = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)
RESULT = RunResult(generated_at=NOW, alerts={}, problems=())
PAYLOAD = {"hours": [], "alerts": {"stargazing": {"summary": "x"}}}


@pytest.fixture
def store():
    store = SettingsStore()
    yield store
    store.close()


# --- database path ---------------------------------------------------------------------------


def test_the_database_path_has_a_default():
    assert DEFAULT_DB_PATH == "skyalerts.db"
    assert load_db_path({}) == DEFAULT_DB_PATH


def test_the_database_path_can_be_set():
    assert load_db_path({DB_VARIABLE: "/data/sky.db"}) == "/data/sky.db"


@pytest.mark.parametrize("value", ["", "   "])
def test_a_blank_database_path_falls_back_to_the_default(value):
    assert load_db_path({DB_VARIABLE: value}) == DEFAULT_DB_PATH


def test_the_database_path_is_trimmed():
    assert load_db_path({DB_VARIABLE: "  /data/sky.db "}) == "/data/sky.db"


# --- loading settings ------------------------------------------------------------------------


def test_an_empty_store_gives_the_defaults(store):
    settings = load_settings(store)
    assert settings.location == DEFAULT_LOCATION
    assert settings.alerts["stargazing"].minimum_score == 50


def test_saved_overrides_are_applied(store):
    store.set(MIN, 70)
    assert load_settings(store).alerts["stargazing"].minimum_score == 70


@pytest.mark.parametrize("bad", [{"lat": 1}, {"lat": 1, "lon": 2, "tz": "Nowhere/Land"}, "x"])
def test_a_bad_saved_location_is_ignored_and_logged(store, caplog, bad):
    store.set("location", bad)
    store.set(MIN, 70)
    with caplog.at_level(logging.ERROR):
        settings = load_settings(store)
    assert settings.location == DEFAULT_LOCATION
    assert settings.alerts["stargazing"].minimum_score == 70  # the rest still applies
    assert "location" in caplog.text


# --- the runner ------------------------------------------------------------------------------


class Calls:
    """Fakes for run_alerts and the payload builder that remember how they were called."""

    def __init__(self, payload=PAYLOAD):
        self.runs = []
        self.builds = []
        self.payload = payload

    def run(self, lat, lon, tz, now, alerts):
        self.runs.append((lat, lon, tz, now, alerts))
        return RESULT

    def build(self, result, alerts, tz):
        self.builds.append((result, alerts, tz))
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def runner_for(store, calls):
    return make_runner(store, lambda: NOW, run=calls.run, build_payload=calls.build)


def test_the_runner_runs_the_alerts_with_the_saved_settings(store):
    store.set(MIN, 70)
    calls = Calls()
    assert runner_for(store, calls)() is RESULT
    lat, lon, tz, now, alerts = calls.runs[0]
    assert (lat, lon, tz) == (DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lon, DEFAULT_LOCATION.tz)
    assert now == NOW
    assert alerts["stargazing"].minimum_score == 70


def test_settings_are_read_afresh_on_every_call(store):
    calls = Calls()
    runner = runner_for(store, calls)
    runner()
    store.set(MIN, 80)
    runner()
    assert [run[4]["stargazing"].minimum_score for run in calls.runs] == [50, 80]


def test_the_runner_saves_a_snapshot_of_the_payload(store):
    calls = Calls()
    runner_for(store, calls)()
    snapshot = load_latest(store)
    assert snapshot.payload == PAYLOAD
    assert snapshot.generated_at == RESULT.generated_at
    result, alerts, tz = calls.builds[0]
    assert result is RESULT
    assert alerts is calls.runs[0][4]
    assert tz == DEFAULT_LOCATION.tz


def test_a_failure_building_the_snapshot_does_not_stop_the_run(store, caplog):
    calls = Calls(payload=RuntimeError("boom"))
    with caplog.at_level(logging.ERROR):
        assert runner_for(store, calls)() is RESULT
    assert "snapshot" in caplog.text
    assert load_latest(store) is None


def test_a_full_disk_does_not_stop_the_run(caplog):
    class FullDisk(SettingsStore):
        def save_snapshot(self, name, payload, saved_at):
            raise sqlite3.OperationalError("database or disk is full")

    store = FullDisk()
    try:
        with caplog.at_level(logging.ERROR):
            assert runner_for(store, Calls())() is RESULT
        assert "snapshot" in caplog.text
    finally:
        store.close()


def test_a_failed_run_propagates_and_saves_nothing(store):
    def broken_run(*args):
        raise RuntimeError("bug")

    runner = make_runner(store, lambda: NOW, run=broken_run, build_payload=Calls().build)
    with pytest.raises(RuntimeError):
        runner()
    assert load_latest(store) is None
