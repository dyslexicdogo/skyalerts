"""Tests for which settings the admin may change and which values are acceptable."""

import math

import pytest

from skyalerts.config import DEFAULT_LOCATION, default_alerts
from skyalerts.editable import SettingError, editable_defaults, validate_override

GOOD_LOCATION = {"lat": 57.5, "lon": -4.2, "tz": "Europe/London"}


def expected_defaults() -> dict:
    """What the editable settings should be, built straight from the defaults in code."""
    expected = {
        "location": {
            "lat": DEFAULT_LOCATION.lat,
            "lon": DEFAULT_LOCATION.lon,
            "tz": str(DEFAULT_LOCATION.tz),
        }
    }
    for alert in default_alerts().values():
        for field in ("minimum_score", "first_hour", "last_hour"):
            expected[f"alert.{alert.name}.{field}"] = getattr(alert, field)
        for factor in alert.factors:
            base = f"factor.{alert.name}.{factor.name}"
            for field in ("weight", "hard_min", "hard_max"):
                expected[f"{base}.{field}"] = getattr(factor, field)
            for param, value in factor.params.items():
                expected[f"{base}.params.{param}"] = value
    return expected


# --- what is editable --------------------------------------------------------------


def test_location_is_editable_as_plain_json():
    assert editable_defaults()["location"] == {
        "lat": DEFAULT_LOCATION.lat,
        "lon": DEFAULT_LOCATION.lon,
        "tz": "Europe/London",
    }


def test_the_editable_settings_are_exactly_those_in_the_defaults():
    assert editable_defaults() == expected_defaults()


# --- acceptable values -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("location", GOOD_LOCATION),
        ("location", {"lat": -90, "lon": 180, "tz": "UTC"}),
        ("alert.stargazing.minimum_score", 0),
        ("alert.stargazing.minimum_score", 72.5),
        ("alert.stargazing.minimum_score", 100),
        ("alert.sun_bathing.first_hour", 0),
        ("alert.sun_bathing.last_hour", 23),
        ("factor.stargazing.cloud_pct.weight", 0),
        ("factor.stargazing.cloud_pct.weight", 2.5),
        ("factor.stargazing.cloud_pct.hard_max", 70),
        ("factor.stargazing.cloud_pct.hard_max", None),
        ("factor.sun_bathing.feels_like_c.hard_min", None),
        ("factor.stargazing.sun_altitude_deg.params.zero_at", -5),
    ],
)
def test_valid_values_are_accepted(key, value):
    validate_override(key, value, {})


# --- unknown keys ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "key",
    [
        "nonsense",
        "",
        "alert.stargazing.minimum_scor",  # a typo build_settings would silently ignore
        "alert.meteor.minimum_score",
        "factor.stargazing.cloud_pct.colour",
        "factor.stargazing.nope.weight",
        "factor.stargazing.cloud_pct.params.nope",
        "factor.sun_bathing.kp.weight",  # kp belongs to the aurora alert only
        "location.lat",
    ],
)
def test_unknown_keys_are_refused(key):
    with pytest.raises(SettingError, match="unknown setting"):
        validate_override(key, 1, {})


# --- unacceptable values ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("alert.stargazing.minimum_score", -1),
        ("alert.stargazing.minimum_score", 101),
        ("alert.stargazing.minimum_score", "60"),
        ("alert.stargazing.minimum_score", True),
        ("alert.stargazing.minimum_score", None),
        ("alert.stargazing.minimum_score", math.nan),
        ("alert.sun_bathing.first_hour", 24),
        ("alert.sun_bathing.first_hour", -1),
        ("alert.sun_bathing.first_hour", 7.5),
        ("alert.sun_bathing.first_hour", "7"),
        ("alert.sun_bathing.first_hour", True),
        ("alert.sun_bathing.last_hour", 24),
        ("factor.stargazing.cloud_pct.weight", -1),
        ("factor.stargazing.cloud_pct.weight", "3"),
        ("factor.stargazing.cloud_pct.weight", True),
        ("factor.stargazing.cloud_pct.weight", None),
        ("factor.stargazing.cloud_pct.weight", math.inf),
        ("factor.stargazing.cloud_pct.hard_max", "80"),
        ("factor.stargazing.cloud_pct.hard_max", True),
        ("factor.stargazing.cloud_pct.hard_min", math.nan),
        ("factor.stargazing.sun_altitude_deg.params.zero_at", "0"),
        ("factor.stargazing.sun_altitude_deg.params.zero_at", True),
        ("factor.stargazing.sun_altitude_deg.params.zero_at", None),
        ("factor.stargazing.sun_altitude_deg.params.zero_at", math.inf),
        ("location", "Inverness"),
        ("location", {"lat": 57.5, "lon": -4.2}),
        ("location", {**GOOD_LOCATION, "extra": 1}),
        ("location", {**GOOD_LOCATION, "lat": 90.5}),
        ("location", {**GOOD_LOCATION, "lat": -91}),
        ("location", {**GOOD_LOCATION, "lon": 180.5}),
        ("location", {**GOOD_LOCATION, "lat": "57.5"}),
        ("location", {**GOOD_LOCATION, "lat": True}),
        ("location", {**GOOD_LOCATION, "tz": "Not/AZone"}),
        ("location", {**GOOD_LOCATION, "tz": ""}),
        ("location", {**GOOD_LOCATION, "tz": 5}),
    ],
)
def test_unacceptable_values_are_refused(key, value):
    with pytest.raises(SettingError):
        validate_override(key, value, {})


def test_the_error_names_the_key():
    with pytest.raises(SettingError, match="alert.stargazing.minimum_score"):
        validate_override("alert.stargazing.minimum_score", 500, {})


def test_setting_error_is_a_value_error():
    assert issubclass(SettingError, ValueError)


# --- checks across settings ------------------------------------------------------------
# Defaults these rely on (from config.py): sun_bathing runs 10:00 to 16:00; stargazing's
# cloud_pct has hard_max 80 and no hard_min; sun_bathing's feels_like_c has hard_min 12 and no
# hard_max; sun_bathing's wind_kmh has hard_max 30 and no hard_min.


def test_first_hour_cannot_pass_the_last_hour():
    with pytest.raises(SettingError, match="first_hour"):
        validate_override("alert.sun_bathing.first_hour", 17, {})


def test_first_hour_may_equal_the_last_hour():
    validate_override("alert.sun_bathing.first_hour", 16, {})


def test_last_hour_cannot_go_before_a_saved_first_hour():
    saved = {"alert.sun_bathing.first_hour": 12}
    with pytest.raises(SettingError, match="last_hour"):
        validate_override("alert.sun_bathing.last_hour", 11, saved)
    validate_override("alert.sun_bathing.last_hour", 12, saved)


def test_hour_checks_use_the_saved_values_not_only_the_defaults():
    saved = {"alert.sun_bathing.last_hour": 20}
    validate_override("alert.sun_bathing.first_hour", 18, saved)


def test_hard_min_cannot_exceed_hard_max():
    with pytest.raises(SettingError, match="hard_min"):
        validate_override("factor.stargazing.cloud_pct.hard_min", 90, {})


def test_hard_min_may_equal_hard_max():
    validate_override("factor.stargazing.cloud_pct.hard_min", 80, {})


def test_hard_max_cannot_go_below_a_saved_hard_min():
    saved = {"factor.stargazing.cloud_pct.hard_min": 10}
    with pytest.raises(SettingError, match="hard_max"):
        validate_override("factor.stargazing.cloud_pct.hard_max", 5, saved)


def test_removing_a_limit_is_always_allowed():
    validate_override("factor.stargazing.cloud_pct.hard_max", None, {})
    saved = {"factor.stargazing.cloud_pct.hard_min": 10}
    validate_override("factor.stargazing.cloud_pct.hard_max", None, saved)
    validate_override("factor.stargazing.cloud_pct.hard_min", None, saved)


def test_a_limit_with_no_opposite_limit_is_not_compared():
    validate_override("factor.sun_bathing.wind_kmh.hard_min", 0, {})


def test_hard_max_below_the_default_hard_min_is_refused():
    with pytest.raises(SettingError, match="hard_max"):
        validate_override("factor.sun_bathing.feels_like_c.hard_max", 5, {})


def test_a_ramp_cannot_have_equal_zero_and_one_points():
    with pytest.raises(SettingError, match="differ"):
        validate_override("factor.stargazing.cloud_pct.params.one_at", 80, {})  # zero_at is 80


def test_the_ramp_check_uses_saved_values():
    saved = {"factor.stargazing.cloud_pct.params.zero_at": 50}
    with pytest.raises(SettingError, match="differ"):
        validate_override("factor.stargazing.cloud_pct.params.one_at", 50, saved)


def test_validation_does_not_change_the_saved_values():
    saved = {"alert.sun_bathing.last_hour": 20}
    validate_override("alert.sun_bathing.first_hour", 18, saved)
    assert saved == {"alert.sun_bathing.last_hour": 20}
