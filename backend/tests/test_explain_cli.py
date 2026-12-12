from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import AlertDefinition
from skyalerts.explain import find_window, format_report, parse_when, run_explain
from skyalerts.scoring.engine import Factor
from skyalerts.service import RunResult
from skyalerts.windows import WindowMeasurements

TZ = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=TZ)


def at(hour, day=14):
    return datetime(2026, 12, day, hour, 0, tzinfo=TZ)


def ramp_factor(name, zero_at, one_at, weight, hard_max=None):
    return Factor(name, "ramp", {"zero_at": zero_at, "one_at": one_at}, weight, None, hard_max)


NIGHT = AlertDefinition(
    name="night",
    factors=(ramp_factor("cloud_pct", 80, 10, 1, hard_max=80),),
    minimum_score=60,
)
DAY = AlertDefinition(
    name="day",
    factors=(ramp_factor("cloud_pct", 80, 10, 1, hard_max=80),),
    minimum_score=60,
    first_hour=10,
    last_hour=16,
)


def window(hour, cloud):
    return WindowMeasurements(at(hour), {"cloud_pct": cloud})


# parse_when


def test_parse_when_reads_a_naive_time_as_local():
    assert parse_when("2026-12-14T21:00", TZ) == at(21)


def test_parse_when_keeps_an_explicit_offset():
    assert parse_when("2026-12-14T21:00+00:00", TZ) == at(21)


def test_parse_when_rejects_nonsense():
    with pytest.raises(ValueError):
        parse_when("tonight", TZ)


# find_window


def test_find_window_returns_the_window_starting_then():
    windows = (window(20, 10), window(21, 20))
    assert find_window(windows, at(21)) is windows[1]


def test_find_window_returns_none_when_there_is_no_such_hour():
    assert find_window((window(20, 10),), at(23)) is None


# format_report


def test_report_for_a_good_hour_shows_score_factor_and_meets_minimum():
    text = format_report(window(21, 10), {"night": NIGHT})
    assert "night" in text
    assert "100.0" in text
    assert "cloud_pct" in text
    assert "meets minimum" in text


def test_report_for_a_vetoed_hour_names_the_cause():
    text = format_report(window(21, 90), {"night": NIGHT})
    assert "above_max" in text
    assert "0.0" in text
    assert "below minimum" in text


def test_report_marks_an_hour_outside_the_alerts_allowed_hours():
    text = format_report(window(21, 10), {"day": DAY})
    assert "outside allowed hours" in text
    assert "cloud_pct" not in text


def test_report_covers_every_alert():
    text = format_report(window(12, 10), {"night": NIGHT, "day": DAY})
    assert "night" in text and "day" in text


# run_explain


class FakeStore:
    def all(self):
        return {}


def fake_run_with(windows):
    def run(lat, lon, tz, now, alerts):
        return RunResult(now, {}, (), tuple(windows))

    return run


def test_run_explain_prints_the_report_and_returns_0():
    out = []
    code = run_explain(
        ["2026-12-14T21:00"], FakeStore(), lambda: NOW, fake_run_with([window(21, 10)]), out.append
    )
    text = "\n".join(out)
    assert code == 0
    assert "stargazing" in text


def test_run_explain_uses_the_settings_alerts():
    seen = {}

    def run(lat, lon, tz, now, alerts):
        seen["names"] = set(alerts)
        return RunResult(now, {}, (), (window(21, 10),))

    run_explain(["2026-12-14T21:00"], FakeStore(), lambda: NOW, run, lambda line: None)
    assert seen["names"] == {"sun_bathing", "stargazing", "aurora"}


def test_run_explain_says_so_when_the_hour_is_not_in_the_forecast():
    out = []
    code = run_explain(
        ["2026-12-20T21:00"], FakeStore(), lambda: NOW, fake_run_with([window(21, 10)]), out.append
    )
    assert code == 1
    assert "no window" in "\n".join(out).lower()


def test_run_explain_rejects_a_bad_time_with_exit_code_2():
    out = []
    code = run_explain(["tonight"], FakeStore(), lambda: NOW, fake_run_with([]), out.append)
    assert code == 2
    assert out


def test_run_explain_without_an_argument_prints_usage_and_returns_2():
    out = []
    code = run_explain([], FakeStore(), lambda: NOW, fake_run_with([]), out.append)
    assert code == 2
    assert "usage" in "\n".join(out).lower()
