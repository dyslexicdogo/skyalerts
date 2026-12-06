"""Tests for the public JSON payload (the contract the website relies on)."""

import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import AlertDefinition, GoodPeriod
from skyalerts.api.payload import NIGHT_SUN_ALTITUDE_DEG, build_public_payload
from skyalerts.scoring import Factor, score_window
from skyalerts.service import NO_WINDOW, UNAVAILABLE, AlertResult, RunResult
from skyalerts.windows import WindowMeasurements

LONDON = ZoneInfo("Europe/London")

CLOUD = Factor("cloud_pct", "ramp", {"zero_at": 80, "one_at": 10}, 1, None, 80)
STARGAZING = AlertDefinition("stargazing", (CLOUD,), minimum_score=60)
SUN_BATHING = AlertDefinition(
    "sun_bathing", (CLOUD,), minimum_score=60, first_hour=10, last_hour=16
)
ALERTS = {"sun_bathing": SUN_BATHING, "stargazing": STARGAZING}

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)


def window(
    hour: int, cloud: float = 30.0, sun_altitude: float | None = -20.0
) -> WindowMeasurements:
    measurements = {"cloud_pct": cloud}
    if sun_altitude is not None:
        measurements["sun_altitude_deg"] = sun_altitude
    return WindowMeasurements(datetime(2026, 12, 7, hour, tzinfo=LONDON), measurements)


def nothing_found(name: str) -> AlertResult:
    return AlertResult(name, (), NO_WINDOW)


DEFAULT_RESULTS = {name: nothing_found(name) for name in ALERTS}


def payload(windows=(), alerts=None, problems=(), generated_at=NOW):
    result = RunResult(
        generated_at,
        dict(DEFAULT_RESULTS) if alerts is None else alerts,
        tuple(problems),
        windows=tuple(windows),
    )
    return build_public_payload(result, ALERTS, LONDON)


def expected_score(alert: AlertDefinition, w: WindowMeasurements) -> float:
    return round(score_window(w.measurements, alert.factors), 1)


# --- top level -----------------------------------------------------------------


def test_top_level_fields():
    utc_summer = datetime(2026, 7, 1, 16, 0, tzinfo=timezone.utc)
    data = payload(generated_at=utc_summer, problems=("Weather forecast unavailable: down",))
    assert data["generated_at"] == "2026-07-01T17:00:00+01:00"
    assert data["timezone"] == "Europe/London"
    assert data["problems"] == ["Weather forecast unavailable: down"]


def test_payload_survives_a_round_trip_through_json():
    w = window(20)
    period = GoodPeriod(w.start, window(22).start, 82.44, w.start)
    found = {
        "sun_bathing": nothing_found("sun_bathing"),
        "stargazing": AlertResult("stargazing", (period,), "Mon 20:00\u201322:00 (best 82)"),
    }
    data = payload([w], alerts=found)
    assert json.loads(json.dumps(data)) == data


# --- hours -----------------------------------------------------------------------


def test_hours_are_listed_in_order_with_local_start_times():
    data = payload([window(17), window(18), window(19)])
    assert [hour["start"] for hour in data["hours"]] == [
        "2026-12-07T17:00:00+00:00",
        "2026-12-07T18:00:00+00:00",
        "2026-12-07T19:00:00+00:00",
    ]


def test_no_windows_means_no_hours():
    assert payload([])["hours"] == []


def test_scores_come_from_the_scoring_engine():
    w = window(20, cloud=30.0)
    scores = payload([w])["hours"][0]["scores"]
    assert scores["stargazing"] == expected_score(STARGAZING, w)


def test_scores_have_a_key_for_every_alert_in_order():
    scores = payload([window(20)])["hours"][0]["scores"]
    assert list(scores) == ["sun_bathing", "stargazing"]


def test_hours_outside_an_alerts_allowed_hours_have_no_score():
    night, noon = window(3), window(12)
    hours = payload([night, noon])["hours"]
    assert hours[0]["scores"]["sun_bathing"] is None
    assert hours[0]["scores"]["stargazing"] == expected_score(STARGAZING, night)
    assert hours[1]["scores"]["sun_bathing"] == expected_score(SUN_BATHING, noon)


def test_an_unavailable_alert_has_no_scores_in_any_hour():
    results = {
        "sun_bathing": AlertResult("sun_bathing", (), UNAVAILABLE, available=False),
        "stargazing": nothing_found("stargazing"),
    }
    hours = payload([window(11), window(12)], alerts=results)["hours"]
    assert [hour["scores"]["sun_bathing"] for hour in hours] == [None, None]
    assert hours[0]["scores"]["stargazing"] is not None


@pytest.mark.parametrize(
    ("sun_altitude", "expected"),
    [(-30.0, True), (-6.1, True), (-6.0, False), (10.0, False)],
)
def test_is_night_means_the_sun_is_below_the_threshold(sun_altitude, expected):
    assert payload([window(20, sun_altitude=sun_altitude)])["hours"][0]["is_night"] is expected


def test_is_night_is_false_when_the_sun_altitude_is_missing():
    assert payload([window(20, sun_altitude=None)])["hours"][0]["is_night"] is False


def test_the_night_threshold_is_civil_twilight():
    assert NIGHT_SUN_ALTITUDE_DEG == -6.0


# --- alerts ------------------------------------------------------------------------


def test_alert_with_no_window_says_so():
    entry = payload()["alerts"]["stargazing"]
    assert entry == {
        "available": True,
        "minimum_score": 60,
        "summary": NO_WINDOW,
        "periods": [],
    }


def test_alert_with_a_period():
    start, end = window(21).start, window(23).start
    period = GoodPeriod(start, end, 82.44, start)
    found = {
        "sun_bathing": nothing_found("sun_bathing"),
        "stargazing": AlertResult("stargazing", (period,), "Mon 21:00\u201323:00 (best 82)"),
    }
    entry = payload(alerts=found)["alerts"]["stargazing"]
    assert entry["available"] is True
    assert entry["summary"] == "Mon 21:00\u201323:00 (best 82)"
    assert entry["periods"] == [
        {
            "start": "2026-12-07T21:00:00+00:00",
            "end": "2026-12-07T23:00:00+00:00",
            "best_score": 82.4,
            "best_start": "2026-12-07T21:00:00+00:00",
        }
    ]


def test_unavailable_alert_says_so():
    results = {
        "sun_bathing": nothing_found("sun_bathing"),
        "stargazing": AlertResult("stargazing", (), UNAVAILABLE, available=False),
    }
    entry = payload(alerts=results)["alerts"]["stargazing"]
    assert entry == {
        "available": False,
        "minimum_score": 60,
        "summary": UNAVAILABLE,
        "periods": [],
    }
