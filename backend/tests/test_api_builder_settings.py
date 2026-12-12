"""Tests for the payload builder that reloads saved settings on every refresh."""

import logging
from datetime import datetime, timezone

import pytest

from skyalerts.api.builder import make_settings_builder
from skyalerts.config import DEFAULT_LOCATION
from skyalerts.service import RunResult
from skyalerts.store.db import SettingsStore

MIN = "alert.stargazing.minimum_score"  # default 60
NOW = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)
RESULT = RunResult(generated_at=NOW, alerts={}, problems=())
PAYLOAD = {"hours": [], "alerts": {}}


@pytest.fixture
def store():
    store = SettingsStore()
    yield store
    store.close()


class Calls:
    def __init__(self):
        self.runs = []
        self.builds = []

    def run(self, lat, lon, tz, now, alerts):
        self.runs.append((lat, lon, tz, now, alerts))
        return RESULT

    def build(self, result, alerts, tz):
        self.builds.append((result, alerts, tz))
        return PAYLOAD


def builder_for(store, calls):
    return make_settings_builder(store, lambda: NOW, run=calls.run, build_payload=calls.build)


def test_the_builder_returns_the_payload(store):
    assert builder_for(store, Calls())() == PAYLOAD


def test_it_runs_and_builds_with_the_saved_settings(store):
    store.set(MIN, 70)
    calls = Calls()
    builder_for(store, calls)()
    lat, lon, tz, now, alerts = calls.runs[0]
    assert (lat, lon, tz, now) == (
        DEFAULT_LOCATION.lat,
        DEFAULT_LOCATION.lon,
        DEFAULT_LOCATION.tz,
        NOW,
    )
    assert alerts["stargazing"].minimum_score == 70
    result, build_alerts, build_tz = calls.builds[0]
    assert (result, build_tz) == (RESULT, DEFAULT_LOCATION.tz)
    assert build_alerts is alerts


def test_settings_saved_between_refreshes_take_effect(store):
    calls = Calls()
    build = builder_for(store, calls)
    build()
    store.set(MIN, 80)
    build()
    assert [run[4]["stargazing"].minimum_score for run in calls.runs] == [50, 80]


def test_a_bad_saved_location_does_not_break_a_refresh(store, caplog):
    store.set("location", {"lat": 1})
    calls = Calls()
    with caplog.at_level(logging.ERROR):
        assert builder_for(store, calls)() == PAYLOAD
    assert calls.runs[0][2] == DEFAULT_LOCATION.tz


def test_a_failed_run_is_left_for_the_cache_to_handle(store):
    def broken_run(*args):
        raise RuntimeError("source down")

    build = make_settings_builder(store, lambda: NOW, run=broken_run, build_payload=Calls().build)
    with pytest.raises(RuntimeError):
        build()
