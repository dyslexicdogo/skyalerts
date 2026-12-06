"""Specification of the Open-Meteo fetcher, written before the implementation.

No test touches the network. Parsing is tested against a small hand-written reply that
follows Open-Meteo's documented shape.
"""

from datetime import datetime
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import pytest

from skyalerts.fetchers import WeatherError, build_forecast_url, fetch_forecast, parse_forecast

LONDON = ZoneInfo("Europe/London")
LAT, LON = 57.4778, -4.2247
MIDNIGHT = datetime(2026, 12, 5, 0, 0, tzinfo=LONDON)
ONE_AM = datetime(2026, 12, 5, 1, 0, tzinfo=LONDON)


def sample_payload():
    """A fresh two-hour reply, so each test can change its own copy."""
    return {
        "latitude": 57.48,
        "longitude": -4.22,
        "utc_offset_seconds": 0,
        "timezone": "Europe/London",
        "hourly_units": {
            "time": "iso8601",
            "temperature_2m": "°C",
            "apparent_temperature": "°C",
            "wind_speed_10m": "km/h",
            "wind_gusts_10m": "km/h",
            "shortwave_radiation": "W/m²",
            "uv_index": "",
            "cloud_cover": "%",
            "cloud_cover_high": "%",
            "relative_humidity_2m": "%",
            "dew_point_2m": "°C",
            "visibility": "m",
        },
        "hourly": {
            "time": ["2026-12-05T00:00", "2026-12-05T01:00"],
            "temperature_2m": [3.1, 2.8],
            "apparent_temperature": [0.4, 0.1],
            "wind_speed_10m": [14.2, 15.0],
            "wind_gusts_10m": [28.1, 30.6],
            "shortwave_radiation": [0.0, 0.0],
            "uv_index": [0.0, 0.0],
            "cloud_cover": [100, 87],
            "cloud_cover_high": [60, 45],
            "relative_humidity_2m": [92, 90],
            "dew_point_2m": [1.9, 1.2],
            "visibility": [24140.0, None],
        },
    }


def query_of(url):
    return parse_qs(urlparse(url).query)


def test_url_points_at_the_open_meteo_forecast_endpoint():
    url = urlparse(build_forecast_url(LAT, LON, 4, LONDON))
    assert (url.scheme, url.netloc, url.path) == ("https", "api.open-meteo.com", "/v1/forecast")


def test_url_asks_for_every_hourly_variable_we_need():
    query = query_of(build_forecast_url(LAT, LON, 4, LONDON))
    assert set(query["hourly"][0].split(",")) == {
        "temperature_2m",
        "apparent_temperature",
        "wind_speed_10m",
        "wind_gusts_10m",
        "shortwave_radiation",
        "uv_index",
        "cloud_cover",
        "cloud_cover_high",
        "relative_humidity_2m",
        "dew_point_2m",
        "visibility",
    }


def test_url_pins_location_units_timezone_and_length():
    query = query_of(build_forecast_url(LAT, LON, 4, LONDON))
    assert query["latitude"] == ["57.4778"]
    assert query["longitude"] == ["-4.2247"]
    assert query["forecast_days"] == ["4"]
    assert query["timezone"] == ["Europe/London"]
    assert query["wind_speed_unit"] == ["kmh"]
    assert query["temperature_unit"] == ["celsius"]


def test_hours_are_keyed_by_timezone_aware_local_time():
    assert list(parse_forecast(sample_payload(), LONDON)) == [MIDNIGHT, ONE_AM]


def test_readings_are_renamed_to_our_own_measurement_names():
    assert parse_forecast(sample_payload(), LONDON)[MIDNIGHT] == {
        "temperature_c": 3.1,
        "feels_like_c": 0.4,
        "wind_kmh": 14.2,
        "gust_kmh": 28.1,
        "radiation_wm2": 0.0,
        "uv_index": 0.0,
        "cloud_pct": 100,
        "cloud_high_pct": 60,
        "humidity_pct": 92,
        "dew_point_c": 1.9,
        "visibility_m": 24140.0,
    }


def test_a_null_reading_is_left_out_so_the_engine_sees_it_as_missing():
    second_hour = parse_forecast(sample_payload(), LONDON)[ONE_AM]
    assert "visibility_m" not in second_hour
    assert second_hour["wind_kmh"] == 15.0


def test_a_variable_the_api_did_not_return_is_left_out_of_every_hour():
    payload = sample_payload()
    del payload["hourly"]["visibility"]
    del payload["hourly_units"]["visibility"]
    forecast = parse_forecast(payload, LONDON)
    assert all("visibility_m" not in hour for hour in forecast.values())
    assert all("wind_kmh" in hour for hour in forecast.values())


@pytest.mark.parametrize("variable", ["wind_speed_10m", "wind_gusts_10m"])
def test_wind_in_unexpected_units_is_rejected(variable):
    payload = sample_payload()
    payload["hourly_units"][variable] = "mp/h"
    with pytest.raises(WeatherError):
        parse_forecast(payload, LONDON)


@pytest.mark.parametrize("variable", ["temperature_2m", "apparent_temperature", "dew_point_2m"])
def test_temperature_in_unexpected_units_is_rejected(variable):
    payload = sample_payload()
    payload["hourly_units"][variable] = "°F"
    with pytest.raises(WeatherError):
        parse_forecast(payload, LONDON)


def test_an_error_reply_raises_with_the_reason():
    payload = {"error": True, "reason": "Latitude must be in range of -90 to 90°."}
    with pytest.raises(WeatherError, match="Latitude"):
        parse_forecast(payload, LONDON)


def test_fetch_forecast_requests_the_built_url_and_parses_the_reply():
    requested = []

    def fake_get(url):
        requested.append(url)
        return sample_payload()

    forecast = fetch_forecast(LAT, LON, 4, LONDON, http_get=fake_get)
    assert requested == [build_forecast_url(LAT, LON, 4, LONDON)]
    assert list(forecast) == [MIDNIGHT, ONE_AM]
