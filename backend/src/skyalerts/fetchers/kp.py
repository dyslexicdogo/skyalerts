"""NOAA planetary Kp forecast. Network access lives here (the fetcher itself comes next)."""

from datetime import datetime

# Kp values keyed by the start of each three-hour block (timezone-aware, in UTC).
KpForecast = dict[datetime, float]