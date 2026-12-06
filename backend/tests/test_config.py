"""Specification of the default alert definitions, written before the implementation.

The numbers are placeholders that will be tuned, so these tests check behaviour (a perfect
hour scores high, a disqualifying hour scores zero), not the exact numbers.
"""

import pytest

from skyalerts.config import default_alerts
from skyalerts.scoring import score_window

PERFECT_SUN_BATHING = {
    "sun_altitude_deg": 25.0,
    "feels_like_c": 25.0,
    "wind_kmh": 5.0,
    "gust_kmh": 10.0,
    "radiation_wm2": 800.0,
    "cloud_pct": 5.0,
}

PERFECT_STARGAZING = {
    "sun_altitude_deg": -40.0,
    "cloud_pct": 0.0,
    "cloud_high_pct": 0.0,
    "moon_light": 0.0,
    "dew_spread_c": 6.0,
    "visibility_m": 30000.0,
}

PERFECT_AURORA = {**PERFECT_STARGAZING, "kp": 7.0}


def score(alert_name, measurements):
    return score_window(measurements, default_alerts()[alert_name].factors)


def test_the_default_alerts_are_sun_bathing_stargazing_and_aurora():
    assert set(default_alerts()) == {"sun_bathing", "stargazing", "aurora"}


def test_each_alert_is_named_after_its_key_and_has_a_sensible_minimum():
    for key, alert in default_alerts().items():
        assert alert.name == key
        assert 0 < alert.minimum_score <= 100


def test_sun_bathing_considers_windows_from_10_to_17():
    alert = default_alerts()["sun_bathing"]
    assert (alert.first_hour, alert.last_hour) == (10, 16)


def test_a_perfect_sun_bathing_hour_scores_high():
    assert score("sun_bathing", PERFECT_SUN_BATHING) >= 90


@pytest.mark.parametrize(
    "change",
    [
        {"feels_like_c": 5.0},  # too cold
        {"wind_kmh": 50.0},  # too windy
        {"gust_kmh": 80.0},  # gusty
        {"sun_altitude_deg": -10.0},  # not daylight
    ],
)
def test_a_disqualifying_condition_zeroes_the_sun_bathing_score(change):
    assert score("sun_bathing", {**PERFECT_SUN_BATHING, **change}) == 0.0


def test_a_perfect_stargazing_hour_scores_high():
    assert score("stargazing", PERFECT_STARGAZING) >= 90


@pytest.mark.parametrize(
    "change",
    [
        {"cloud_pct": 95.0},  # overcast
        {"sun_altitude_deg": 10.0},  # daylight
        {"dew_spread_c": 0.5},  # fog or dew risk
    ],
)
def test_a_disqualifying_condition_zeroes_the_stargazing_score(change):
    assert score("stargazing", {**PERFECT_STARGAZING, **change}) == 0.0


def test_a_bright_moon_lowers_the_stargazing_score_without_vetoing_it():
    bright = score("stargazing", {**PERFECT_STARGAZING, "moon_light": 1.0})
    assert default_alerts()["stargazing"].minimum_score < bright < 90


def test_a_perfect_aurora_hour_scores_high():
    assert score("aurora", PERFECT_AURORA) >= 90


@pytest.mark.parametrize(
    "change",
    [
        {"kp": 3.0},  # activity too low
        {"cloud_pct": 95.0},  # overcast
        {"sun_altitude_deg": 10.0},  # daylight
        {"dew_spread_c": 0.5},  # fog or dew risk
    ],
)
def test_a_disqualifying_condition_zeroes_the_aurora_score(change):
    assert score("aurora", {**PERFECT_AURORA, **change}) == 0.0


def test_an_aurora_hour_without_a_kp_reading_scores_zero():
    assert score("aurora", PERFECT_STARGAZING) == 0.0


def test_stronger_kp_scores_higher():
    assert score("aurora", {**PERFECT_AURORA, "kp": 5.0}) < score("aurora", PERFECT_AURORA)
