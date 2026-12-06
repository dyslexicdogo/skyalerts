"""Tests for deciding which alerts are due. Pure: no clock, no sleeping."""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from skyalerts.scheduler import ScheduledAlert, due_alerts

LONDON = ZoneInfo("Europe/London")

SCHEDULE = (
    ScheduledAlert("sun_bathing", time(7, 0)),
    ScheduledAlert("stargazing", time(17, 0)),
    ScheduledAlert("aurora", time(17, 0)),
)


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """A London time in December 2026 (Mon 7 Dec is day 7)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=LONDON)


def due(now: datetime, last_run: datetime, schedule=SCHEDULE) -> list[str]:
    return due_alerts(schedule, now=now, last_run=last_run, tz=LONDON)


def test_nothing_is_due_before_the_scheduled_time():
    assert due(now=at(7, 6, 59), last_run=at(7, 6, 0)) == []


def test_due_when_now_is_just_past_the_time():
    assert due(now=at(7, 7, 1), last_run=at(7, 6, 59)) == ["sun_bathing"]


def test_due_when_now_is_exactly_the_time():
    assert due(now=at(7, 7, 0), last_run=at(7, 6, 59)) == ["sun_bathing"]


def test_not_due_again_when_last_run_is_exactly_the_time():
    assert due(now=at(7, 7, 1), last_run=at(7, 7, 0)) == []


def test_not_due_again_later_the_same_day():
    assert due(now=at(7, 12, 0), last_run=at(7, 7, 1)) == []


def test_due_again_the_next_day():
    assert due(
        now=at(
            8,
            7,
            0,
        ),
        last_run=at(7, 17, 5),
    ) == ["sun_bathing"]


def test_alerts_sharing_a_time_are_both_due_in_schedule_order():
    assert due(now=at(7, 17, 0), last_run=at(7, 16, 59)) == ["stargazing", "aurora"]


def test_only_the_alerts_whose_time_has_come_are_due():
    assert due(now=at(7, 17, 0), last_run=at(7, 7, 30)) == ["stargazing", "aurora"]
    assert due(now=at(7, 7, 0), last_run=at(6, 17, 5)) == ["sun_bathing"]


def test_a_long_gap_fires_each_alert_once():
    names = due(now=at(10, 18, 0), last_run=at(7, 8, 0))
    assert sorted(names) == ["aurora", "stargazing", "sun_bathing"]
    assert len(names) == len(set(names))


def test_empty_schedule_means_nothing_is_due():
    assert due(now=at(7, 12, 0), last_run=at(6, 12, 0), schedule=()) == []


def test_times_are_local_in_summer():
    # 07:05 BST on 1 July is 06:05 UTC: the alert is due although the UTC hour is 6.
    now = datetime(2026, 7, 1, 6, 5, tzinfo=timezone.utc)
    last_run = datetime(2026, 7, 1, 5, 50, tzinfo=timezone.utc)  # 06:50 BST
    assert due(now, last_run) == ["sun_bathing"]


def test_times_are_local_in_winter():
    # In December local time equals UTC, so 07:05 UTC is 07:05 local.
    now = datetime(2026, 12, 7, 7, 5, tzinfo=timezone.utc)
    last_run = datetime(2026, 12, 7, 6, 50, tzinfo=timezone.utc)
    assert due(now, last_run) == ["sun_bathing"]


def test_summer_time_does_not_fire_at_the_old_utc_hour():
    # 07:05 UTC on 1 July is 08:05 BST. The 07:00 BST run was at 06:00 UTC, so the
    # alert is not due again if it was last checked after that.
    now = datetime(2026, 7, 1, 7, 5, tzinfo=timezone.utc)
    last_run = datetime(2026, 7, 1, 6, 50, tzinfo=timezone.utc)  # 07:50 BST
    assert due(now, last_run) == []
