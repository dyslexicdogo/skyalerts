"""Tests for turning an AlertResult into a Notification."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import GoodPeriod, describe_period
from skyalerts.notify.base import Notification
from skyalerts.notify.messages import build_notification
from skyalerts.service import NO_WINDOW, UNAVAILABLE, AlertResult

LONDON = ZoneInfo("Europe/London")


def period(day: int, start_hour: int, end_hour: int, best: float) -> GoodPeriod:
    start = datetime(2026, 12, day, start_hour, tzinfo=LONDON)
    return GoodPeriod(
        start=start,
        end=datetime(2026, 12, day, end_hour, tzinfo=LONDON),
        best_score=best,
        best_start=start,
    )


SAT = period(12, 21, 23, 82.4)  # Sat 12 Dec 2026
SUN = period(13, 20, 22, 75.0)


def found(name: str, *periods: GoodPeriod) -> AlertResult:
    return AlertResult(name, tuple(periods), "; ".join(describe_period(p) for p in periods))


def test_returns_none_when_there_is_no_window():
    assert build_notification(AlertResult("stargazing", (), NO_WINDOW)) is None


def test_returns_none_when_the_alert_is_unavailable():
    result = AlertResult("stargazing", (), UNAVAILABLE, available=False)
    assert build_notification(result) is None


def test_returns_a_notification_when_a_period_exists():
    assert isinstance(build_notification(found("stargazing", SAT)), Notification)


def test_single_period_message():
    note = build_notification(found("stargazing", SAT))
    assert note.message == "Sat 21:00\u201323:00 (best 82)"


def test_one_line_per_period_in_order():
    note = build_notification(found("stargazing", SAT, SUN))
    assert note.message.splitlines() == [
        "Sat 21:00\u201323:00 (best 82)",
        "Sun 20:00\u201322:00 (best 75)",
    ]


def test_message_uses_describe_period():
    note = build_notification(found("aurora", SAT, SUN))
    assert note.message == "\n".join(describe_period(p) for p in (SAT, SUN))


@pytest.mark.parametrize(
    ("name", "title", "tag"),
    [
        ("sun_bathing", "Sun bathing window", "sunny"),
        ("stargazing", "Clear skies for stargazing", "telescope"),
        ("aurora", "Aurora chance", "milky_way"),
    ],
)
def test_known_alerts_have_their_own_title_and_tag(name, title, tag):
    note = build_notification(found(name, SAT))
    assert note.title == title
    assert note.tags == (tag,)


def test_unknown_alert_gets_a_readable_title_and_no_tags():
    note = build_notification(found("meteor_shower", SAT))
    assert note.title == "Meteor shower"
    assert note.tags == ()


def test_priority_is_the_default():
    assert build_notification(found("aurora", SAT)).priority == 3
