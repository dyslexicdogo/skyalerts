import pytest

from skyalerts.config import default_alerts
from skyalerts.scoring.engine import score_window

ALERTS = default_alerts()

SUN = dict(
    sun_altitude_deg=30,
    feels_like_c=15,
    wind_kmh=15,
    gust_kmh=28,
    radiation_wm2=450,
    cloud_pct=45,
    uv_index=3,
)
NIGHT = dict(
    sun_altitude_deg=-30,
    cloud_pct=20,
    cloud_high_pct=10,
    moon_light=0.2,
    dew_spread_c=3.0,
    visibility_m=20000,
)


def score(name, base, **changes):
    return score_window({**base, **changes}, ALERTS[name].factors)


def meets(name, base, **changes):
    return score(name, base, **changes) >= ALERTS[name].minimum_score


# --- sun bathing: a pleasant Highland day must be enough ---


def test_decent_spring_day_alerts():
    assert meets("sun_bathing", SUN)


def test_marginal_but_enjoyable_day_alerts():
    assert meets(
        "sun_bathing",
        SUN,
        feels_like_c=11,
        wind_kmh=14,
        gust_kmh=24,
        radiation_wm2=380,
        cloud_pct=60,
    )


def test_grey_mild_day_does_not_alert():
    assert not meets(
        "sun_bathing",
        SUN,
        feels_like_c=14,
        wind_kmh=10,
        gust_kmh=20,
        radiation_wm2=120,
        cloud_pct=80,
    )


@pytest.mark.parametrize(
    "change",
    [dict(feels_like_c=7), dict(gust_kmh=60), dict(wind_kmh=40), dict(cloud_pct=90)],
)
def test_cold_gale_or_overcast_scores_zero(change):
    assert score("sun_bathing", SUN, **change) == 0.0


# --- stargazing: partly clear nights count ---


def test_typical_good_night_alerts():
    assert meets("stargazing", NIGHT, cloud_pct=30, moon_light=0.3)


def test_hazy_cloudy_moonlit_night_does_not_alert():
    assert not meets(
        "stargazing",
        NIGHT,
        cloud_pct=70,
        cloud_high_pct=60,
        moon_light=0.9,
        dew_spread_c=1.5,
        visibility_m=5000,
    )


@pytest.mark.parametrize("change", [dict(cloud_pct=80), dict(dew_spread_c=0.3)])
def test_overcast_or_dewing_scores_zero(change):
    assert score("stargazing", NIGHT, **change) == 0.0


# --- aurora: Kp 3 with a clear sky is worth a message ---

AURORA = {**NIGHT, "kp": 3.0}


def test_kp3_clear_sky_alerts():
    assert meets("aurora", AURORA)


def test_kp3_with_some_cloud_alerts():
    assert meets("aurora", AURORA, cloud_pct=40)


def test_kp3_with_mostly_cloudy_sky_does_not_alert():
    assert not meets("aurora", AURORA, cloud_pct=60)


def test_bright_moon_barely_matters_for_aurora():
    assert meets("aurora", AURORA, moon_light=1.0)


def test_kp5_scores_clearly_higher_than_kp3():
    assert score("aurora", AURORA, cloud_pct=40, kp=5.0) > score("aurora", AURORA, cloud_pct=40) + 8


def test_kp_below_2_67_is_vetoed_even_with_a_perfect_sky():
    assert score("aurora", AURORA, kp=2.5) == 0.0


def test_partly_cloudy_moonlit_night_still_alerts():
    assert meets(
        "stargazing",
        NIGHT,
        cloud_pct=45,
        cloud_high_pct=30,
        moon_light=0.6,
        dew_spread_c=2.0,
        visibility_m=12000,
    )


def test_calm_cool_sunny_day_beats_warm_windy_day():
    calm_cool = score(
        "sun_bathing",
        SUN,
        feels_like_c=9,
        wind_kmh=8,
        gust_kmh=15,
        radiation_wm2=500,
        cloud_pct=30,
    )
    warm_windy = score(
        "sun_bathing",
        SUN,
        feels_like_c=18,
        wind_kmh=22,
        gust_kmh=38,
        radiation_wm2=600,
        cloud_pct=20,
    )
    assert calm_cool > warm_windy + 10


def test_a_gust_just_over_the_limit_vetoes_the_day():
    assert score("sun_bathing", SUN, gust_kmh=41) == 0.0
