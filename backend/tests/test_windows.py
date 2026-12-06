"""Specification of the window assembler, written before the implementation.

Rule A: instantaneous readings are the average of the readings stamped at the window's
start and end; readings that describe the preceding hour (radiation, gusts) use the value
stamped at the window's end.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.astro import SkyWindow
from skyalerts.scoring import Factor, score_window
from skyalerts.windows import assemble_windows

LONDON = ZoneInfo("Europe/London")


def at(hour):
    return datetime(2026, 12, 5, hour, tzinfo=LONDON)


def sky(hour, sun=-30.0, moon=20.0, lit=0.5):
    return SkyWindow(start=at(hour), sun_altitude=sun, moon_altitude=moon, moon_illumination=lit)


def forecast():
    """A fresh three-hour forecast with numbers that are easy to check by hand."""
    return {
        at(10): {
            "temperature_c": 4.0,
            "dew_point_c": 3.0,
            "wind_kmh": 10.0,
            "cloud_pct": 40,
            "radiation_wm2": 100.0,
            "gust_kmh": 20.0,
        },
        at(11): {
            "temperature_c": 6.0,
            "dew_point_c": 3.0,
            "wind_kmh": 14.0,
            "cloud_pct": 60,
            "radiation_wm2": 200.0,
            "gust_kmh": 30.0,
        },
        at(12): {
            "temperature_c": 8.0,
            "dew_point_c": 3.0,
            "wind_kmh": 18.0,
            "cloud_pct": 80,
            "radiation_wm2": 300.0,
            "gust_kmh": 40.0,
        },
    }


def assembled(hour, data=None, **sky_options):
    """Measurements for the single window starting at `hour`."""
    data = forecast() if data is None else data
    return assemble_windows([sky(hour, **sky_options)], data)[0].measurements


def test_one_assembled_window_per_sky_window_in_order():
    result = assemble_windows([sky(10), sky(11)], forecast())
    assert [window.start for window in result] == [at(10), at(11)]


def test_instantaneous_readings_are_the_average_of_the_start_and_end_stamps():
    measurements = assembled(10)
    assert measurements["temperature_c"] == pytest.approx(5.0)  # (4 + 6) / 2
    assert measurements["wind_kmh"] == pytest.approx(12.0)  # (10 + 14) / 2
    assert measurements["cloud_pct"] == pytest.approx(50.0)  # (40 + 60) / 2


def test_radiation_and_gusts_use_the_value_stamped_at_the_end_of_the_window():
    measurements = assembled(10)
    assert measurements["radiation_wm2"] == 200.0  # the 11:00 stamp describes 10:00-11:00
    assert measurements["gust_kmh"] == 30.0


def test_sky_facts_are_carried_across():
    measurements = assembled(10, sun=12.5, moon=33.0, lit=0.25)
    assert measurements["sun_altitude_deg"] == 12.5
    assert measurements["moon_altitude_deg"] == 33.0
    assert measurements["moon_illumination"] == 0.25


def test_dew_spread_is_temperature_minus_dew_point():
    # Averaged temperature 5.0 minus averaged dew point 3.0.
    assert assembled(10)["dew_spread_c"] == pytest.approx(2.0)


@pytest.mark.parametrize("moon_altitude, expected", [(20.0, 0.5), (-5.0, 0.0)])
def test_moon_light_is_the_illumination_only_while_the_moon_is_up(moon_altitude, expected):
    assert assembled(10, moon=moon_altitude, lit=0.5)["moon_light"] == pytest.approx(expected)


def test_a_window_whose_end_stamp_is_missing_gets_no_weather_readings():
    measurements = assembled(12)  # the 13:00 stamp is not in the forecast
    assert "temperature_c" not in measurements
    assert "radiation_wm2" not in measurements
    assert "sun_altitude_deg" in measurements  # sky facts do not depend on the forecast


def test_a_window_before_the_forecast_starts_still_gets_end_stamp_readings():
    measurements = assembled(9)  # the 09:00 stamp is missing, the 10:00 stamp is there
    assert "temperature_c" not in measurements  # needs both stamps
    assert measurements["radiation_wm2"] == 100.0  # needs only the end stamp


def test_a_reading_missing_at_one_stamp_is_left_out_but_the_others_remain():
    data = forecast()
    del data[at(11)]["cloud_pct"]
    measurements = assembled(10, data)
    assert "cloud_pct" not in measurements
    assert measurements["temperature_c"] == pytest.approx(5.0)


def test_dew_spread_is_left_out_when_either_input_is_missing():
    data = forecast()
    del data[at(11)]["dew_point_c"]
    measurements = assembled(10, data)
    assert "dew_point_c" not in measurements
    assert "dew_spread_c" not in measurements


SCORING = [
    # The daylight gate is just a hard limit on the sun's altitude, with no weight.
    Factor("sun_altitude_deg", "ramp", {"zero_at": 0, "one_at": 1}, weight=0, hard_min=0),
    Factor("radiation_wm2", "ramp", {"zero_at": 100, "one_at": 300}, weight=1),
]


def test_the_daylight_gate_works_as_a_hard_limit_in_the_engine():
    daytime = assembled(10, sun=10.0)
    night = assembled(10, sun=-30.0)
    assert score_window(daytime, SCORING) == pytest.approx(50.0)  # radiation 200 -> 0.5
    assert score_window(night, SCORING) == 0.0


def test_a_window_with_no_weather_scores_zero_in_the_engine():
    assert score_window(assembled(12, sun=10.0), SCORING) == 0.0
