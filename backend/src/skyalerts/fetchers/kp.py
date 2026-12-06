"""NOAA planetary Kp forecast: parse the reply and fetch it. Network access lives here."""

import json
from collections.abc import Callable
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.request import urlopen

KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"

# Kp values keyed by the start of each three-hour block (timezone-aware, in UTC).
KpForecast = dict[datetime, float]


class KpError(Exception):
    """The Kp service returned something we cannot trust."""


def parse_kp(payload: list) -> KpForecast:
    """Turn NOAA's reply (a list of {time_tag, kp, observed, noaa_scale}) into Kp by block.

    Observed, estimated and predicted values are all kept. Time tags are UTC. An entry whose
    kp is null is left out (a missing value). Raises KpError for a reply that is not a
    non-empty list, an entry without a time tag, or a kp that is not a number.
    """
    if not isinstance(payload, list) or not payload:
        raise KpError("expected a non-empty list of Kp entries")

    forecast: KpForecast = {}
    for entry in payload:
        try:
            block = datetime.fromisoformat(entry["time_tag"]).replace(tzinfo=timezone.utc)
            value = entry.get("kp")
            if value is not None:
                forecast[block] = float(value)
        except (KeyError, TypeError, ValueError) as error:
            raise KpError(f"unusable Kp entry: {entry!r}") from error
    return forecast


def _default_get(url: str) -> list:
    """Plain standard-library request. Any failure becomes a KpError."""
    try:
        with urlopen(url, timeout=20) as response:
            return json.load(response)
    except (URLError, TimeoutError, ValueError) as error:
        raise KpError(f"could not get the Kp forecast: {error}") from error


def fetch_kp(http_get: Callable[[str], list] | None = None) -> KpForecast:
    """Fetch and parse the Kp forecast. `http_get` takes a URL and returns the decoded JSON.

    It defaults to a plain standard-library request; tests pass in a fake instead.
    """
    get = http_get or _default_get
    return parse_kp(get(KP_URL))
