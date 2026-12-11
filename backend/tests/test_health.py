from datetime import datetime, timedelta, timezone

import pytest

from skyalerts.health import (
    DEFAULT_MAX_AGE,
    check_health,
    run_check,
    snapshot_is_fresh,
)
from skyalerts.snapshot import Snapshot, save_latest
from skyalerts.store.db import SettingsStore

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
MAX_AGE = timedelta(hours=14)


def snap(age: timedelta) -> Snapshot:
    return Snapshot({}, NOW - age)


def test_recent_snapshot_is_fresh():
    assert snapshot_is_fresh(snap(timedelta(hours=1)), NOW, MAX_AGE) is True


def test_exactly_max_age_is_still_fresh():
    assert snapshot_is_fresh(snap(MAX_AGE), NOW, MAX_AGE) is True


def test_older_than_max_age_is_stale():
    assert snapshot_is_fresh(snap(MAX_AGE + timedelta(seconds=1)), NOW, MAX_AGE) is False


def test_missing_snapshot_is_unhealthy():
    assert snapshot_is_fresh(None, NOW, MAX_AGE) is False


def test_snapshot_stamped_in_the_future_counts_as_fresh():
    assert snapshot_is_fresh(snap(timedelta(minutes=-5)), NOW, MAX_AGE) is True


def test_naive_now_is_rejected():
    with pytest.raises(ValueError):
        snapshot_is_fresh(snap(timedelta(hours=1)), datetime(2026, 12, 11, 12, 0), MAX_AGE)


def test_default_max_age_covers_the_longest_gap_between_scheduled_runs():
    overnight_gap = timedelta(hours=14)  # 17:00 to 07:00
    assert DEFAULT_MAX_AGE >= overnight_gap + timedelta(hours=1)


def test_check_health_true_for_a_recent_saved_snapshot():
    store = SettingsStore()
    save_latest(store, {}, NOW - timedelta(hours=1))
    assert check_health(store, NOW, MAX_AGE) is True


def test_check_health_false_when_nothing_saved():
    assert check_health(SettingsStore(), NOW, MAX_AGE) is False


def test_check_health_false_for_an_old_snapshot():
    store = SettingsStore()
    save_latest(store, {}, NOW - timedelta(hours=20))
    assert check_health(store, NOW, MAX_AGE) is False


def test_run_check_returns_exit_code_0_when_healthy(tmp_path):
    db = tmp_path / "h.db"
    store = SettingsStore(db)
    save_latest(store, {}, NOW - timedelta(hours=1))
    store.close()
    assert run_check(db, NOW, MAX_AGE) == 0


def test_run_check_returns_exit_code_1_when_stale(tmp_path):
    db = tmp_path / "h.db"
    store = SettingsStore(db)
    save_latest(store, {}, NOW - timedelta(hours=20))
    store.close()
    assert run_check(db, NOW, MAX_AGE) == 1