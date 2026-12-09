"""Open-Meteo weather forecast: build the request and parse the reply. Network access lives here."""

import json
from collections.abc import Callable
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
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

# Units our scoring numbers assume. A reply in any other unit is refused, not converted.
EXPECTED_UNITS = {
    "temperature_2m": "°C",
    "apparent_temperature": "°C",
    "dew_point_2m": "°C",
    "wind_speed_10m": "km/h",
    "wind_gusts_10m": "km/h",
}

# One dictionary of measurements per hour, keyed by the hour's timezone-aware local timestamp.
Forecast = dict[datetime, dict[str, float]]


class WeatherError(Exception):
    """The weather service refused the request or returned something we cannot trust."""


def build_forecast_url(lat: float, lon: float, days: int, tz: ZoneInfo) -> str:
    """Build the Open-Meteo request URL, pinning units, timezone and forecast length."""
    query = urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(VARIABLES),
            "forecast_days": days,
            "timezone": tz.key,
            "wind_speed_unit": "kmh",
            "temperature_unit": "celsius",
        }
    )
    return f"{FORECAST_URL}?{query}"


def parse_forecast(payload: dict, tz: ZoneInfo) -> Forecast:
    """Turn an Open-Meteo reply into our measurements.

    Readings are renamed to our own names. A null or absent reading is left out of that
    hour's dictionary, which the scoring engine treats as missing. Raises WeatherError for an
    error reply or unexpected units. Note: Open-Meteo stamps radiation and gusts with the END
    of the hour they describe.
    """
    if payload.get("error"):
        raise WeatherError(f"Open-Meteo refused the request: {payload.get('reason', 'no reason')}")

    units = payload.get("hourly_units", {})
    for variable, expected in EXPECTED_UNITS.items():
        if variable in units and units[variable] != expected:
            raise WeatherError(f"{variable} is in {units[variable]!r}, expected {expected!r}")

    hourly = payload["hourly"]
    forecast: Forecast = {}
    for index, stamp in enumerate(hourly["time"]):
        hour = datetime.fromisoformat(stamp).replace(tzinfo=tz)
        readings = {}
        for variable, name in VARIABLES.items():
            values = hourly.get(variable)
            if values is not None and values[index] is not None:
                readings[name] = values[index]
        forecast[hour] = readings
    return forecast


def _default_get(url: str) -> dict:
    """Plain standard-library request. Any failure becomes a WeatherError."""
    try:
        with urlopen(url, timeout=20) as response:
            return json.load(response)
    except HTTPError as error:  # Open-Meteo explains refused requests in the reply body
        try:
            return json.load(error)
        except ValueError:
            raise WeatherError(f"weather service answered HTTP {error.code}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise WeatherError(f"could not get the forecast: {error}") from error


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
    get = http_get or _default_get
    return parse_forecast(get(build_forecast_url(lat, lon, days, tz)), tz)
