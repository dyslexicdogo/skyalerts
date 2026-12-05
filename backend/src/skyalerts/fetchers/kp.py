"""NOAA planetary Kp forecast: parse the reply and fetch it. Network access lives here."""

from collections.abc import Callable
from datetime import datetime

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
    raise NotImplementedError


def fetch_kp(http_get: Callable[[str], list] | None = None) -> KpForecast:
    """Fetch and parse the Kp forecast. `http_get` takes a URL and returns the decoded JSON.

    It defaults to a plain standard-library request; tests pass in a fake instead.
    """
    raise NotImplementedError