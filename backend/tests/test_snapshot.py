"""Tests for the latest-result snapshot: a versioned JSON record of the public payload."""

import json
from datetime import datetime, timezone

import pytest

from skyalerts.snapshot import (
    SCHEMA_VERSION,
    SNAPSHOT_NAME,
    Snapshot,
    decode_snapshot,
    encode_snapshot,
    load_latest,
    save_latest,
)
from skyalerts.store.db import SettingsStore

NOW = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)
LATER = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)
ISO = NOW.isoformat()
PAYLOAD = {"hours": [{"time": "2026-12-08T17:00"}], "alerts": {"aurora": {"summary": "None"}}}


@pytest.fixture
def store():
    store = SettingsStore()
    yield store
    store.close()


def test_a_snapshot_survives_a_round_trip():
    assert decode_snapshot(encode_snapshot(PAYLOAD, NOW)) == Snapshot(PAYLOAD, NOW)


def test_the_text_is_json_carrying_a_schema_version():
    data = json.loads(encode_snapshot(PAYLOAD, NOW))
    assert data["schema_version"] == SCHEMA_VERSION == 1
    assert data["payload"] == PAYLOAD
    assert data["generated_at"] == ISO


def test_a_time_without_a_zone_cannot_be_encoded():
    with pytest.raises(ValueError):
        encode_snapshot(PAYLOAD, datetime(2026, 12, 8, 17, 0))


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not json",
        "[]",
        "null",
        json.dumps({"schema_version": 2, "generated_at": ISO, "payload": {}}),
        json.dumps({"generated_at": ISO, "payload": {}}),
        json.dumps({"schema_version": 1, "payload": {}}),
        json.dumps({"schema_version": 1, "generated_at": ISO}),
        json.dumps({"schema_version": 1, "generated_at": ISO, "payload": []}),
        json.dumps({"schema_version": 1, "generated_at": "yesterday", "payload": {}}),
        json.dumps({"schema_version": 1, "generated_at": "2026-12-08T17:00:00", "payload": {}}),
    ],
)
def test_text_that_cannot_be_trusted_decodes_to_none(text):
    assert decode_snapshot(text) is None


def test_nothing_is_loaded_from_an_empty_store(store):
    assert load_latest(store) is None


def test_a_saved_snapshot_is_loaded_back(store):
    save_latest(store, PAYLOAD, NOW)
    assert load_latest(store) == Snapshot(PAYLOAD, NOW)


def test_saving_again_replaces_the_earlier_snapshot(store):
    save_latest(store, PAYLOAD, NOW)
    save_latest(store, {"hours": [], "alerts": {}}, LATER)
    assert load_latest(store) == Snapshot({"hours": [], "alerts": {}}, LATER)


def test_it_is_kept_under_one_well_known_name(store):
    save_latest(store, PAYLOAD, NOW)
    assert store.load_snapshot(SNAPSHOT_NAME) is not None


def test_a_damaged_stored_snapshot_loads_as_none(store):
    store.save_snapshot(SNAPSHOT_NAME, "garbage", NOW)
    assert load_latest(store) is None
