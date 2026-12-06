"""Specification of the scoring engine, written before the implementation.

A window's measurements and a list of factors go in; a score from 0 to 100 comes out.
"""

import pytest

from skyalerts.scoring import Factor, score_window


def ramp_factor(name, zero_at, one_at, weight=1.0, hard_min=None, hard_max=None):
    return Factor(
        name=name,
        curve="ramp",
        params={"zero_at": zero_at, "one_at": one_at},
        weight=weight,
        hard_min=hard_min,
        hard_max=hard_max,
    )


# A small sun bathing set-up, using the placeholder numbers from the design discussion.
SUN_BATHING = [
    ramp_factor("feels_like_c", zero_at=12, one_at=20, weight=1, hard_min=12),
    ramp_factor("wind_kmh", zero_at=30, one_at=10, weight=1, hard_max=30),
    ramp_factor("radiation_wm2", zero_at=250, one_at=700, weight=2),
]


def test_single_factor_scores_100_times_its_curve():
    factors = [ramp_factor("radiation_wm2", zero_at=250, one_at=700)]
    assert score_window({"radiation_wm2": 475}, factors) == pytest.approx(50.0)


def test_score_is_the_weighted_average_of_the_curves():
    factors = [
        ramp_factor("a", zero_at=0, one_at=10, weight=3),
        ramp_factor("b", zero_at=0, one_at=10, weight=1),
    ]
    # a is perfect (1.0) and b is useless (0.0): (3 * 1.0 + 1 * 0.0) / 4 = 0.75
    assert score_window({"a": 10, "b": 0}, factors) == pytest.approx(75.0)


def test_sigmoid_factors_work_too():
    factor = Factor("cloud_pct", "sigmoid", {"midpoint": 60, "width": -10}, weight=1)
    assert score_window({"cloud_pct": 60}, [factor]) == pytest.approx(50.0)


def test_breaking_a_hard_minimum_scores_zero_whatever_the_other_factors_say():
    measurements = {"feels_like_c": 9, "wind_kmh": 10, "radiation_wm2": 700}
    assert score_window(measurements, SUN_BATHING) == 0.0


def test_breaking_a_hard_maximum_scores_zero():
    measurements = {"feels_like_c": 20, "wind_kmh": 31, "radiation_wm2": 700}
    assert score_window(measurements, SUN_BATHING) == 0.0


def test_a_reading_exactly_on_a_limit_is_acceptable():
    factors = [
        ramp_factor("feels_like_c", zero_at=12, one_at=20, hard_min=12),
        ramp_factor("radiation_wm2", zero_at=250, one_at=700),
    ]
    # Temperature curve is 0.0 at 12 but not vetoed; radiation is 1.0: average is 0.5.
    assert score_window({"feels_like_c": 12, "radiation_wm2": 700}, factors) == pytest.approx(50.0)


def test_a_hard_limit_still_applies_when_the_factor_has_zero_weight():
    factors = [
        ramp_factor("gust_kmh", zero_at=45, one_at=20, weight=0, hard_max=45),
        ramp_factor("radiation_wm2", zero_at=250, one_at=700),
    ]
    assert score_window({"gust_kmh": 50, "radiation_wm2": 700}, factors) == 0.0


def test_a_missing_measurement_scores_zero():
    assert score_window({"feels_like_c": 20, "radiation_wm2": 700}, SUN_BATHING) == 0.0


def test_a_switched_off_factor_does_not_need_its_measurement():
    # UV index is optional: weight 0 and no hard limits means "ignore it".
    factors = [
        ramp_factor("uv_index", zero_at=0, one_at=6, weight=0),
        ramp_factor("radiation_wm2", zero_at=250, one_at=700),
    ]
    assert score_window({"radiation_wm2": 700}, factors) == pytest.approx(100.0)


def test_unused_measurements_are_ignored():
    factors = [ramp_factor("radiation_wm2", zero_at=250, one_at=700)]
    assert score_window({"radiation_wm2": 700, "humidity_pct": 90}, factors) == pytest.approx(100.0)


def test_worked_example_good_sun_bathing_hour():
    # Curves: temperature 0.75, wind 1.0, radiation 1.0. Weights 1, 1, 2.
    # (0.75 * 1 + 1.0 * 1 + 1.0 * 2) / 4 = 0.9375
    measurements = {"feels_like_c": 18, "wind_kmh": 10, "radiation_wm2": 700}
    assert score_window(measurements, SUN_BATHING) == pytest.approx(93.75)


@pytest.mark.parametrize("radiation", [-50, 0, 250, 475, 700, 5000])
def test_score_always_stays_between_0_and_100(radiation):
    measurements = {"feels_like_c": 25, "wind_kmh": 5, "radiation_wm2": radiation}
    assert 0.0 <= score_window(measurements, SUN_BATHING) <= 100.0


def test_an_empty_factor_list_is_a_configuration_error():
    with pytest.raises(ValueError):
        score_window({"radiation_wm2": 700}, [])


def test_at_least_one_factor_must_have_a_positive_weight():
    factors = [ramp_factor("radiation_wm2", zero_at=250, one_at=700, weight=0)]
    with pytest.raises(ValueError):
        score_window({"radiation_wm2": 700}, factors)


def test_a_negative_weight_is_a_configuration_error():
    factors = [ramp_factor("radiation_wm2", zero_at=250, one_at=700, weight=-1)]
    with pytest.raises(ValueError):
        score_window({"radiation_wm2": 700}, factors)


def test_an_unknown_curve_is_a_configuration_error():
    factors = [Factor("radiation_wm2", "trapezoid", {}, weight=1)]
    with pytest.raises(ValueError):
        score_window({"radiation_wm2": 700}, factors)
