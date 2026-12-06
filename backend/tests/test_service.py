"""Specification of the alert service, written before the implementation.

Weather and Kp come from fakes, but the sun and moon maths is real. The date is chosen so
the moon is new that night and December nights at Inverness are long and dark.
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import describe_period
from skyalerts.config import default_alerts
from skyalerts.fetchers import KpError, WeatherError
from skyalerts.service import NO_WINDOW, UNAVAILABLE, run_alerts

LAT, LON = 57.4778, -4.2247
LONDON = ZoneInfo("Europe/London")
UTC = timezone.utc
NOW = datetime(2026, 12, 9, 6, 0, tzinfo=LONDON)

PERFECT = {
    "temperature_c": 10.0,
    "feels_like_c": 25.0,
    "wind_kmh": 5.0,
    "gust_kmh": 10.0,
    "radiation_wm2": 800.0,
    "uv_index": 3.0,
    "cloud_pct": 0.0,
    "cloud_high_pct": 0.0,
    "humidity_pct": 60.0,
    "dew_point_c": 3.0,
    "visibility_m": 30000.0,
}


def weather_with(**changes):
    start = datetime(2026, 12, 9, tzinfo=LONDON)
    return {start + timedelta(hours=h): {**PERFECT, **changes} for h in range(97)}


def kp_of(value):
    start = datetime(2026, 12, 9, tzinfo=UTC)
    return {start + timedelta(hours=3 * i): value for i in range(40)}


def failing(error):
    def get():
        raise error

    return get


def run(get_weather=None, get_kp=None, now=NOW):
    return run_alerts(
        LAT,
        LON,
        LONDON,
        now,
        default_alerts(),
        get_weather=get_weather or (lambda: weather_with()),
        get_kp=get_kp or (lambda: kp_of(7.0)),
    )


def test_there_is_one_result_per_alert_and_the_run_records_its_time():
    result = run()
    assert set(result.alerts) == {"sun_bathing", "stargazing", "aurora"}
    assert result.generated_at == NOW
    assert result.problems == ()


def test_perfect_conditions_give_long_night_periods_for_stargazing_and_aurora():
    alerts = run().alerts
    stargazing = alerts["stargazing"].periods
    assert stargazing
    assert any(p.end - p.start >= timedelta(hours=6) for p in stargazing)
    assert [(p.start, p.end) for p in alerts["aurora"].periods] == [
        (p.start, p.end) for p in stargazing
    ]


def test_sun_bathing_periods_stay_inside_the_allowed_daytime_hours():
    periods = run().alerts["sun_bathing"].periods
    assert periods
    assert all(p.start.hour >= 10 and p.end.hour <= 17 for p in periods)


def test_the_summary_is_the_described_periods_joined_in_one_line():
    result = run().alerts["stargazing"]
    assert result.summary == "; ".join(describe_period(p) for p in result.periods)
    assert result.available is True


def test_poor_weather_gives_no_periods_and_the_no_window_summary():
    weather = weather_with(cloud_pct=100.0, cloud_high_pct=100.0, radiation_wm2=0.0)
    for result in run(get_weather=lambda: weather).alerts.values():
        assert result.periods == ()
        assert result.summary == NO_WINDOW
        assert result.available is True


def test_periods_that_have_already_ended_are_dropped():
    now = datetime(2026, 12, 9, 12, 0, tzinfo=LONDON)
    for result in run(now=now).alerts.values():
        assert all(period.end > now for period in result.periods)


def test_a_period_in_progress_is_kept():
    now = datetime(2026, 12, 9, 21, 0, tzinfo=LONDON)
    periods = run(now=now).alerts["stargazing"].periods
    assert any(period.start < now < period.end for period in periods)


def test_each_source_is_fetched_once_however_many_alerts_there_are():
    calls = []

    def get_weather():
        calls.append("weather")
        return weather_with()

    def get_kp():
        calls.append("kp")
        return kp_of(7.0)

    run(get_weather=get_weather, get_kp=get_kp)
    assert sorted(calls) == ["kp", "weather"]


def test_a_weather_failure_makes_every_alert_unavailable():
    result = run(get_weather=failing(WeatherError("service down")))
    for alert_result in result.alerts.values():
        assert alert_result.available is False
        assert alert_result.summary == UNAVAILABLE
        assert alert_result.periods == ()
    assert any("Weather" in problem for problem in result.problems)


def test_a_kp_failure_makes_only_the_aurora_alert_unavailable():
    result = run(get_kp=failing(KpError("service down")))
    assert result.alerts["aurora"].available is False
    assert result.alerts["aurora"].summary == UNAVAILABLE
    assert result.alerts["stargazing"].available is True
    assert result.alerts["stargazing"].periods
    assert any("Kp" in problem for problem in result.problems)


def test_an_unexpected_error_is_not_hidden():
    with pytest.raises(RuntimeError):
        run(get_weather=failing(RuntimeError("a bug")))
