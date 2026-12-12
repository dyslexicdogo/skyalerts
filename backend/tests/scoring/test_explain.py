import pytest

from skyalerts.scoring.engine import Factor, score_window
from skyalerts.scoring.explain import explain_window


def ramp_factor(name, zero_at, one_at, weight, hard_min=None, hard_max=None):
    return Factor(name, "ramp", {"zero_at": zero_at, "one_at": one_at}, weight, hard_min, hard_max)


FACTORS = (
    ramp_factor("wind_kmh", 30, 10, 1, hard_max=30),
    ramp_factor("cloud_pct", 80, 20, 3, hard_max=80),
    ramp_factor("temp_c", 12, 20, 1, hard_min=12),
)
GOOD = {"wind_kmh": 20.0, "cloud_pct": 50.0, "temp_c": 16.0}


def by_name(explanation):
    return {f.name: f for f in explanation.factors}


def test_all_ok_lists_every_factor_with_value_and_quality():
    result = explain_window(GOOD, FACTORS)
    factors = by_name(result)
    assert [f.name for f in result.factors] == ["wind_kmh", "cloud_pct", "temp_c"]
    assert factors["wind_kmh"].value == 20.0
    assert factors["wind_kmh"].quality == pytest.approx(0.5)
    assert factors["wind_kmh"].weight == 1
    assert all(f.status == "ok" for f in result.factors)


def test_score_matches_score_window_when_all_ok():
    assert explain_window(GOOD, FACTORS).score == pytest.approx(score_window(GOOD, FACTORS))


def test_above_max_is_flagged_score_is_zero_and_other_factors_still_listed():
    result = explain_window({**GOOD, "cloud_pct": 85.0}, FACTORS)
    factors = by_name(result)
    assert result.score == 0.0
    assert factors["cloud_pct"].status == "above_max"
    assert factors["cloud_pct"].value == 85.0
    assert factors["wind_kmh"].status == "ok"
    assert factors["wind_kmh"].quality == pytest.approx(0.5)


def test_below_min_is_flagged():
    result = explain_window({**GOOD, "temp_c": 10.0}, FACTORS)
    assert result.score == 0.0
    assert by_name(result)["temp_c"].status == "below_min"


def test_reading_exactly_on_a_limit_is_ok():
    result = explain_window({**GOOD, "cloud_pct": 80.0, "temp_c": 12.0}, FACTORS)
    assert by_name(result)["cloud_pct"].status == "ok"
    assert by_name(result)["temp_c"].status == "ok"
    assert result.score == pytest.approx(
        score_window({**GOOD, "cloud_pct": 80.0, "temp_c": 12.0}, FACTORS)
    )


def test_missing_measurement_is_flagged_with_no_value_or_quality():
    measurements = {k: v for k, v in GOOD.items() if k != "wind_kmh"}
    result = explain_window(measurements, FACTORS)
    wind = by_name(result)["wind_kmh"]
    assert result.score == 0.0
    assert wind.status == "missing"
    assert wind.value is None
    assert wind.quality is None


def test_switched_off_factor_is_marked_off_and_has_no_quality():
    factors = FACTORS + (ramp_factor("uv_index", 0, 6, 0),)
    result = explain_window({**GOOD, "uv_index": 3.0}, factors)
    uv = by_name(result)["uv_index"]
    assert uv.status == "off"
    assert uv.quality is None
    assert result.score == pytest.approx(score_window({**GOOD, "uv_index": 3.0}, factors))


def test_switched_off_factor_with_missing_reading_does_not_veto():
    factors = FACTORS + (ramp_factor("uv_index", 0, 6, 0),)
    result = explain_window(GOOD, factors)
    assert by_name(result)["uv_index"].status == "off"
    assert result.score > 0


def test_weight_zero_gate_still_gets_a_quality_and_can_veto():
    factors = (ramp_factor("sun_deg", 0, -18, 0, hard_max=-12),) + FACTORS
    ok = explain_window({**GOOD, "sun_deg": -15.0}, factors)
    assert by_name(ok)["sun_deg"].status == "ok"
    assert by_name(ok)["sun_deg"].quality == pytest.approx(15 / 18)
    vetoed = explain_window({**GOOD, "sun_deg": -5.0}, factors)
    assert by_name(vetoed)["sun_deg"].status == "above_max"
    assert vetoed.score == 0.0


def test_several_problems_are_all_reported():
    result = explain_window({"cloud_pct": 90.0, "temp_c": 5.0}, FACTORS)
    statuses = {f.name: f.status for f in result.factors}
    assert statuses == {"wind_kmh": "missing", "cloud_pct": "above_max", "temp_c": "below_min"}


def test_bad_configuration_raises_like_score_window():
    with pytest.raises(ValueError):
        explain_window(GOOD, ())
