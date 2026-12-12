from datetime import datetime, timedelta, timezone

import pytest

from skyalerts.health import (
    DEFAULT_MAX_AGE,
    check_health,
    make_watchdog_check,
    run_check,
    run_watchdog,
    should_restart,
    snapshot_is_fresh,
    watchdog_step,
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


def test_restart_when_stale_and_process_has_been_up_longer_than_max_age():
    started = NOW - MAX_AGE - timedelta(minutes=1)
    stale = snap(MAX_AGE + timedelta(hours=1))
    assert should_restart(stale, started, NOW, MAX_AGE) is True


def test_no_restart_when_snapshot_is_fresh():
    started = NOW - timedelta(days=3)
    assert should_restart(snap(timedelta(hours=1)), started, NOW, MAX_AGE) is False


def test_no_restart_while_process_is_younger_than_max_age():
    started = NOW - timedelta(hours=2)
    assert should_restart(None, started, NOW, MAX_AGE) is False


def test_restart_when_no_snapshot_ever_and_process_is_old_enough():
    started = NOW - MAX_AGE - timedelta(minutes=1)
    assert should_restart(None, started, NOW, MAX_AGE) is True


def test_should_restart_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        should_restart(None, datetime(2026, 12, 11), NOW, MAX_AGE)


def _db_with_snapshot(tmp_path, age: timedelta):
    db = tmp_path / "w.db"
    store = SettingsStore(db)
    save_latest(store, {}, NOW - age)
    store.close()
    return db


def test_watchdog_step_true_when_stale_and_process_old(tmp_path):
    db = _db_with_snapshot(tmp_path, timedelta(hours=20))
    started = NOW - timedelta(days=2)
    assert watchdog_step(db, started, NOW, MAX_AGE) is True


def test_watchdog_step_false_when_fresh(tmp_path):
    db = _db_with_snapshot(tmp_path, timedelta(hours=1))
    started = NOW - timedelta(days=2)
    assert watchdog_step(db, started, NOW, MAX_AGE) is False


def test_run_watchdog_calls_on_stuck_once_and_stops():
    stuck_calls = []
    sleeps = []
    run_watchdog(
        check=lambda: True,
        interval_seconds=900,
        sleep=sleeps.append,
        on_stuck=lambda: stuck_calls.append(1),
    )
    assert stuck_calls == [1]
    assert sleeps == [900]


def test_run_watchdog_keeps_polling_while_healthy_then_stops_when_told():
    checks = []
    answers = iter([False, False, False])
    keep = iter([True, True, True, False])

    def check():
        checks.append(1)
        return next(answers)

    stuck_calls = []
    run_watchdog(
        check=check,
        interval_seconds=60,
        sleep=lambda s: None,
        on_stuck=lambda: stuck_calls.append(1),
        keep_running=lambda: next(keep),
    )
    assert len(checks) == 3
    assert stuck_calls == []


def test_run_watchdog_survives_a_failing_check():
    results = iter([RuntimeError("db busy"), True])

    def check():
        value = next(results)
        if isinstance(value, Exception):
            raise value
        return value

    stuck_calls = []
    run_watchdog(
        check=check,
        interval_seconds=60,
        sleep=lambda s: None,
        on_stuck=lambda: stuck_calls.append(1),
    )
    assert stuck_calls == [1]


def test_make_watchdog_check_uses_the_clock_on_every_call(tmp_path):
    db = _db_with_snapshot(tmp_path, timedelta(hours=1))  # saved at NOW - 1h
    started = NOW - timedelta(days=2)
    clock = iter([NOW, NOW + timedelta(hours=30)])
    check = make_watchdog_check(db, started, lambda: next(clock), MAX_AGE)
    assert check() is False  # snapshot 1h old
    assert check() is True  # same snapshot now 31h old
