"""Specification of settings overrides, written before the implementation.

The database holds only what the owner has changed; everything else comes from the defaults
in config.py. Keys: location, alert.<alert>.<field>, factor.<alert>.<factor>.<field> and
factor.<alert>.<factor>.params.<param>.
"""

from zoneinfo import ZoneInfo

from skyalerts.config import DEFAULT_LOCATION, default_alerts
from skyalerts.scoring import score_window
from skyalerts.settings import build_settings


def factor(settings, alert, name):
    return next(f for f in settings.alerts[alert].factors if f.name == name)


def test_no_overrides_gives_exactly_the_defaults():
    settings = build_settings({})
    assert settings.location == DEFAULT_LOCATION
    assert settings.alerts == default_alerts()


def test_the_default_location_is_inverness():
    assert (DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lon) == (57.4778, -4.2247)
    assert DEFAULT_LOCATION.tz == ZoneInfo("Europe/London")


def test_a_saved_location_replaces_the_default():
    saved = {"lat": 53.35, "lon": -6.26, "tz": "Europe/Dublin"}
    location = build_settings({"location": saved}).location
    assert (location.lat, location.lon) == (53.35, -6.26)
    assert location.tz == ZoneInfo("Europe/Dublin")


def test_alert_level_settings_can_be_overridden_one_alert_at_a_time():
    overrides = {
        "alert.stargazing.minimum_score": 75,
        "alert.sun_bathing.first_hour": 11,
        "alert.sun_bathing.last_hour": 15,
    }
    alerts = build_settings(overrides).alerts
    assert alerts["stargazing"].minimum_score == 75
    assert alerts["aurora"].minimum_score == 55  # untouched
    assert (alerts["sun_bathing"].first_hour, alerts["sun_bathing"].last_hour) == (11, 15)


def test_a_factor_weight_override_leaves_its_other_settings_and_other_alerts_alone():
    settings = build_settings({"factor.stargazing.cloud_pct.weight": 5})
    cloud = factor(settings, "stargazing", "cloud_pct")
    assert cloud.weight == 5
    assert cloud.hard_max == 75
    assert cloud.params == {"zero_at": 80, "one_at": 15}
    assert factor(settings, "aurora", "cloud_pct").weight == 4


def test_a_hard_limit_can_be_changed_or_removed():
    changed = build_settings({"factor.sun_bathing.feels_like_c.hard_min": 15})
    removed = build_settings({"factor.sun_bathing.feels_like_c.hard_min": None})
    assert factor(changed, "sun_bathing", "feels_like_c").hard_min == 15
    assert factor(removed, "sun_bathing", "feels_like_c").hard_min is None


def test_a_curve_setting_can_be_changed():
    settings = build_settings({"factor.stargazing.cloud_pct.params.zero_at": 90})
    assert factor(settings, "stargazing", "cloud_pct").params == {"zero_at": 90, "one_at": 15}


def test_settings_for_things_that_do_not_exist_are_ignored():
    overrides = {
        "alert.nonsense.minimum_score": 1,
        "factor.stargazing.nonsense.weight": 9,
        "factor.stargazing.cloud_pct.params.nonsense": 3,
        "something.else": 1,
    }
    assert build_settings(overrides).alerts == default_alerts()


def test_overridden_settings_change_what_the_engine_scores():
    measurements = {
        "sun_altitude_deg": 25.0,
        "feels_like_c": 13.0,
        "wind_kmh": 5.0,
        "gust_kmh": 10.0,
        "radiation_wm2": 800.0,
        "cloud_pct": 5.0,
    }
    default_factors = default_alerts()["sun_bathing"].factors
    stricter = build_settings({"factor.sun_bathing.feels_like_c.hard_min": 15})
    assert score_window(measurements, default_factors) > 0
    assert score_window(measurements, stricter.alerts["sun_bathing"].factors) == 0.0
