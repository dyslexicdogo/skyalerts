"""The default schedule must agree with the default alerts."""

from datetime import time

from skyalerts.config import DEFAULT_SCHEDULE, default_alerts


def test_schedule_covers_exactly_the_default_alerts_once_each():
    scheduled = [entry.name for entry in DEFAULT_SCHEDULE]
    assert sorted(scheduled) == sorted(default_alerts())


def test_default_times():
    times = {entry.name: entry.at for entry in DEFAULT_SCHEDULE}
    assert times == {
        "sun_bathing": time(7, 0),
        "stargazing": time(17, 0),
        "aurora": time(17, 0),
    }
