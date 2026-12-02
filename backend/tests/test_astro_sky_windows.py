"""Specification of sky_windows, written before the implementation.

Reference values come from sources independent of the code under test:
astronomy geometry and well-known lunar events, not the library's own output.
"""

from datetime import date, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from skyalerts.astro import sky_windows

LAT, LON = 57.4778, -4.2247  # Inverness
LONDON = ZoneInfo("Europe/London")
SOLSTICE_DECLINATION = 23.44  # degrees: the sun's greatest distance north or south of the equator


def windows_for(day: date, days: int = 1):
    return sky_windows(LAT, LON, day, days, LONDON)


def window_starting_at(windows, day: date, hour: int):
    for window in windows:
        if window.start.date() == day and window.start.hour == hour:
            return window
    raise AssertionError(f"no window starting at {hour:02d}:00 on {day}")


@pytest.mark.parametrize(
    "day, noon_hour, declination",
    [
        (date(2026, 12, 21), 12, -SOLSTICE_DECLINATION),  # winter solstice, clocks on GMT
        (date(2026, 6, 21), 13, +SOLSTICE_DECLINATION),  # summer solstice, clocks on BST
    ],
)
def test_sun_altitude_near_solar_noon_matches_geometry(day, noon_hour, declination):
    expected = 90 - LAT + declination
    window = window_starting_at(windows_for(day), day, noon_hour)
    assert window.sun_altitude == pytest.approx(expected, abs=0.5)


def test_moon_is_nearly_full_at_a_known_full_moon():
    # Full moon: 24 December 2026, about 01:28 UTC (GMT in winter, so the 01:00 window).
    day = date(2026, 12, 24)
    window = window_starting_at(windows_for(day), day, 1)
    assert window.moon_illumination >= 0.97
    assert window.moon_altitude > 40  # a midwinter full moon at night rides high


def test_moon_is_nearly_new_at_a_known_new_moon():
    # New moon: 9 December 2026, about 23:52 UTC (the 23:00 window).
    day = date(2026, 12, 9)
    window = window_starting_at(windows_for(day), day, 23)
    assert window.moon_illumination <= 0.03


def test_midsummer_never_gets_dark_enough_for_stargazing():
    lowest = min(w.sun_altitude for w in windows_for(date(2026, 6, 20), days=3))
    # At 57.5 degrees north the sun only dips to about 90 - 57.5 - 23.4 = 9 degrees below.
    assert -10.0 < lowest < -8.0


def test_midwinter_night_is_astronomically_dark_for_many_hours():
    dark = [w for w in windows_for(date(2026, 12, 21)) if w.sun_altitude < -18]
    assert len(dark) >= 10


def test_start_times_are_local_and_follow_daylight_saving():
    summer = windows_for(date(2026, 7, 1))[17]
    winter = windows_for(date(2026, 1, 15))[17]
    assert summer.start.hour == 17 and summer.start.utcoffset() == timedelta(hours=1)
    assert winter.start.hour == 17 and winter.start.utcoffset() == timedelta(0)


def test_four_days_give_96_hourly_windows_in_order():
    windows = windows_for(date(2026, 12, 21), days=4)
    utc = [w.start.astimezone(timezone.utc) for w in windows]
    assert len(windows) == 96
    assert {b - a for a, b in zip(utc, utc[1:])} == {timedelta(hours=1)}


@pytest.mark.parametrize(
    "day, expected_windows",
    [
        (date(2026, 3, 29), 23),  # clocks go forward
        (date(2026, 10, 25), 25),  # clocks go back
        (date(2026, 7, 1), 24),  # an ordinary day
    ],
)
def test_clock_change_days_have_23_or_25_windows_with_no_gaps(day, expected_windows):
    windows = windows_for(day)
    utc = [w.start.astimezone(timezone.utc) for w in windows]
    assert len(windows) == expected_windows
    assert {b - a for a, b in zip(utc, utc[1:])} == {timedelta(hours=1)}


def test_values_stay_in_physical_ranges():
    for window in windows_for(date(2026, 12, 21), days=4):
        assert -90 <= window.sun_altitude <= 90
        assert -90 <= window.moon_altitude <= 90
        assert 0.0 <= window.moon_illumination <= 1.0
