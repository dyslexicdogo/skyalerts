"""Open-Meteo weather forecast: build the request and parse the reply. Network access lives here."""

from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo's variable name -> our own measurement name. Using our own names keeps the rest
# of the code independent of the weather provider.
VARIABLES = {
    "temperature_2m": "temperature_c",
    "apparent_temperature": "feels_like_c",
    "wind_speed_10m": "wind_kmh",
    "wind_gusts_10m": "gust_kmh",
    "shortwave_radiation": "radiation_wm2",
    "uv_index": "uv_index",
    "cloud_cover": "cloud_pct",
    "cloud_cover_high": "cloud_high_pct",
    "relative_humidity_2m": "humidity_pct",
    "dew_point_2m": "dew_point_c",
    "visibility": "visibility_m",
}

# One dictionary of measurements per hour, keyed by the hour's timezone-aware local timestamp.
Forecast = dict[datetime, dict[str, float]]


class WeatherError(Exception):
    """The weather service refused the request or returned something we cannot trust."""


def build_forecast_url(lat: float, lon: float, days: int, tz: ZoneInfo) -> str:
    """Build the Open-Meteo request URL, pinning units, timezone and forecast length."""
    raise NotImplementedError


def parse_forecast(payload: dict, tz: ZoneInfo) -> Forecast:
    """Turn an Open-Meteo reply into our measurements.

    Readings are renamed to our own names. A null or absent reading is left out of that
    hour's dictionary, which the scoring engine treats as missing. Raises WeatherError for an
    error reply or unexpected units. Note: Open-Meteo stamps radiation and gusts with the END
    of the hour they describe.
    """
    raise NotImplementedError


def fetch_forecast(
    lat: float,
    lon: float,
    days: int,
    tz: ZoneInfo,
    http_get: Callable[[str], dict] | None = None,
) -> Forecast:
    """Fetch and parse a forecast. `http_get` takes a URL and returns the decoded JSON.

    It defaults to a plain standard-library request; tests pass in a fake instead.
    """
    raise NotImplementedError