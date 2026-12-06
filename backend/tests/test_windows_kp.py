"""Specification of Kp in the window assembler, written before the implementation.

Each window is scored on its own hourly weather, but uses the Kp value of the three-hour
block (in UTC) that contains it.
"""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from skyalerts.astro import SkyWindow
from skyalerts.scoring import Factor, score_window
from skyalerts.windows import assemble_windows

UTC = timezone.utc
LONDON = ZoneInfo("Europe/London")


def utc(hour):
    return datetime(2026, 12, 5, hour, tzinfo=UTC)


def sky_starting(start):
    return SkyWindow(start=start, sun_altitude=-30.0, moon_altitude=20.0, moon_illumination=0.5)


def kp_of(window_start, kp):
    """The measurements of one window, assembled with the given Kp forecast."""
    return assemble_windows([sky_starting(window_start)], {}, kp=kp)[0].measurements


# Two blocks: 09:00-12:00 UTC has Kp 2, and 12:00-15:00 UTC has Kp 5.
KP = {utc(9): 2.0, utc(12): 5.0}


@pytest.mark.parametrize("hour, expected", [(9, 2.0), (10, 2.0), (11, 2.0), (12, 5.0), (14, 5.0)])
def test_a_window_uses_the_kp_of_the_three_hour_block_containing_it(hour, expected):
    assert kp_of(utc(hour), KP)["kp"] == expected


def test_a_window_outside_the_kp_forecast_has_no_kp_reading():
    assert "kp" not in kp_of(utc(8), KP)  # the 06:00 block is not in the forecast
    assert "kp" not in kp_of(utc(15), KP)  # the 15:00 block is not either


def test_without_a_kp_forecast_there_is_no_kp_reading():
    assert "kp" not in assemble_windows([sky_starting(utc(10))], {})[0].measurements


def test_blocks_follow_utc_not_the_local_clock():
    # In July the clocks are on BST (UTC + 1), so 02:00 BST is 01:00 UTC.
    kp = {datetime(2026, 7, 1, 0, tzinfo=UTC): 3.0, datetime(2026, 7, 1, 3, tzinfo=UTC): 6.0}
    starts = [datetime(2026, 7, 1, hour, tzinfo=LONDON) for hour in (2, 3, 4)]
    readings = [kp_of(start, kp)["kp"] for start in starts]
    assert readings == [3.0, 3.0, 6.0]


KP_FACTORS = [Factor("kp", "ramp", {"zero_at": 3, "one_at": 7}, weight=1, hard_min=4)]


def test_kp_works_with_a_hard_minimum_in_the_engine():
    strong = kp_of(utc(12), KP)  # Kp 5: above the minimum of 4, curve value 0.5
    weak = kp_of(utc(10), KP)  # Kp 2: below the minimum
    no_kp = kp_of(utc(8), KP)  # no Kp at all
    assert score_window(strong, KP_FACTORS) == pytest.approx(50.0)
    assert score_window(weak, KP_FACTORS) == 0.0
    assert score_window(no_kp, KP_FACTORS) == 0.0
