"""Specification of the SQLite settings store, written before the implementation."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.store import SettingsStore

SAVED = datetime(2026, 12, 5, 17, 0, tzinfo=ZoneInfo("Europe/London"))


@pytest.fixture
def store():
    opened = SettingsStore()  # in memory: fast, and nothing left behind
    yield opened
    opened.close()


def test_a_new_store_has_no_settings(store):
    assert store.all() == {}


@pytest.mark.parametrize(
    "value",
    [4.5, 3, "Europe/London", None, True, [1, 2], {"lat": 57.4778, "lon": -4.2247}],
)
def test_values_of_any_json_kind_round_trip(store, value):
    store.set("key", value)
    assert store.get("key") == value


def test_setting_a_key_again_replaces_its_value(store):
    store.set("alert.stargazing.minimum_score", 60)
    store.set("alert.stargazing.minimum_score", 75)
    assert store.all() == {"alert.stargazing.minimum_score": 75}


def test_a_null_value_is_stored_and_differs_from_a_missing_key(store):
    store.set("factor.sun_bathing.feels_like_c.hard_min", None)  # "remove this limit"
    assert "factor.sun_bathing.feels_like_c.hard_min" in store.all()
    assert store.get("factor.sun_bathing.feels_like_c.hard_min", default="x") is None
    assert store.get("never.set", default="x") == "x"


def test_deleting_a_key_removes_it_and_deleting_a_missing_key_is_harmless(store):
    store.set("key", 1)
    store.delete("key")
    store.delete("key")
    assert store.all() == {}


def test_settings_survive_closing_and_reopening(tmp_path):
    path = tmp_path / "sky.db"
    first = SettingsStore(path)
    first.set("alert.stargazing.minimum_score", 75)
    first.close()
    second = SettingsStore(path)
    assert second.get("alert.stargazing.minimum_score") == 75
    second.close()


def test_a_second_connection_sees_committed_changes(tmp_path):
    path = tmp_path / "sky.db"
    writer, reader = SettingsStore(path), SettingsStore(path)
    writer.set("key", 1)
    assert reader.get("key") == 1
    writer.close()
    reader.close()


def test_a_snapshot_round_trips_with_its_time(store):
    store.save_snapshot("latest", '{"a": 1}', SAVED)
    payload, saved_at = store.load_snapshot("latest")
    assert payload == '{"a": 1}'
    assert saved_at == SAVED
    assert saved_at.tzinfo is not None


def test_an_unknown_snapshot_is_none(store):
    assert store.load_snapshot("nope") is None


def test_saving_a_snapshot_again_replaces_it(store):
    store.save_snapshot("latest", "old", SAVED)
    store.save_snapshot("latest", "new", SAVED)
    assert store.load_snapshot("latest")[0] == "new"
