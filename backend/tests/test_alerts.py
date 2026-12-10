"""Specification of good periods and their descriptions, written before the implementation."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import AlertDefinition, GoodPeriod, describe_period, find_good_periods
from skyalerts.scoring import Factor
from skyalerts.windows import WindowMeasurements

LONDON = ZoneInfo("Europe/London")

# One factor whose measurement "x" is itself the score: x = 70 scores exactly 70.
SCORE_IS_X = (Factor("x", "ramp", {"zero_at": 0, "one_at": 100}, weight=1),)


def alert(minimum=60, first_hour=0, last_hour=23):
    return AlertDefinition("test", SCORE_IS_X, minimum, first_hour, last_hour)


def window(hour, x, day=5):
    return WindowMeasurements(datetime(2026, 12, day, hour, tzinfo=LONDON), {"x": x})


def local(day, hour, month=12):
    return datetime(2026, month, day, hour, tzinfo=LONDON)


def test_a_window_qualifies_at_exactly_the_minimum_score():
    assert len(find_good_periods([window(21, 60)], alert(minimum=60))) == 1


def test_a_window_below_the_minimum_does_not_qualify():
    assert find_good_periods([window(21, 59.9)], alert(minimum=60)) == []


def test_consecutive_qualifying_windows_merge_into_one_period():
    windows = [window(21, 70), window(22, 90), window(23, 65)]
    [period] = find_good_periods(windows, alert())
    assert period.start == local(5, 21)
    assert period.end == local(6, 0)
    assert period.best_score == pytest.approx(90.0)
    assert period.best_start == local(5, 22)


def test_a_poor_window_between_two_good_ones_splits_the_period():
    windows = [window(20, 80), window(21, 30), window(22, 80)]
    periods = find_good_periods(windows, alert())
    assert [(p.start.hour, p.end.hour) for p in periods] == [(20, 21), (22, 23)]


def test_a_missing_window_also_splits_the_period():
    windows = [window(20, 80), window(22, 80)]  # there is no 21:00 window at all
    assert len(find_good_periods(windows, alert())) == 2


def test_no_qualifying_windows_gives_no_periods():
    assert find_good_periods([window(hour, 10) for hour in range(20, 24)], alert()) == []
    assert find_good_periods([], alert()) == []


def test_best_start_is_the_earliest_window_when_scores_tie():
    [period] = find_good_periods([window(21, 80), window(22, 80)], alert())
    assert period.best_start == local(5, 21)


def test_a_period_can_run_past_midnight():
    windows = [window(23, 80), window(0, 80, day=6)]
    [period] = find_good_periods(windows, alert())
    assert (period.start, period.end) == (local(5, 23), local(6, 1))


def test_windows_either_side_of_a_clock_change_count_as_consecutive():
    # On 29 March 2026 the clocks jump from 01:00 GMT to 02:00 BST, so a window starting at
    # 00:00 and one starting at 02:00 are exactly one hour apart.
    windows = [
        WindowMeasurements(local(29, 0, month=3), {"x": 80}),
        WindowMeasurements(local(29, 2, month=3), {"x": 80}),
    ]
    [period] = find_good_periods(windows, alert())
    assert period.end == local(29, 3, month=3)


def test_only_windows_within_the_allowed_hours_are_considered():
    windows = [window(hour, 90) for hour in (9, 10, 16, 17)]
    periods = find_good_periods(windows, alert(first_hour=10, last_hour=16))
    assert [(p.start.hour, p.end.hour) for p in periods] == [(10, 11), (16, 17)]


def period(start, end, best_score=82.0):
    return GoodPeriod(start=start, end=end, best_score=best_score, best_start=start)


def test_a_same_day_period_reads_day_start_end_and_best_score():
    assert describe_period(period(local(5, 21), local(5, 23))) == "Sat 21:00–23:00 (best 82)"


def test_a_period_ending_at_midnight_reads_00_00():
    assert describe_period(period(local(5, 21), local(6, 0))) == "Sat 21:00–00:00 (best 82)"


def test_a_period_past_midnight_names_the_second_day():
    assert describe_period(period(local(5, 21), local(6, 2))) == "Sat 21:00–Sun 02:00 (best 82)"


@pytest.mark.parametrize("best_score, expected", [(81.4, "81"), (81.6, "82")])
def test_the_best_score_is_rounded_to_a_whole_number(best_score, expected):
    text = describe_period(period(local(5, 21), local(5, 22), best_score))
    assert text.endswith(f"(best {expected})")


@pytest.mark.parametrize(
    ("hour", "expected"),
    [(9, False), (10, True), (13, True), (16, True), (17, False)],
)
def test_considers_hour_is_inclusive_at_both_ends(hour, expected):
    alert = AlertDefinition("test", (), 0.5, first_hour=10, last_hour=16)
    assert alert.considers_hour(hour) is expected


def test_considers_hour_defaults_to_the_whole_day():
    alert = AlertDefinition("test", (), 0.5)
    assert all(alert.considers_hour(h) for h in range(24))
