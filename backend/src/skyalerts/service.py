"""Alert service: fetch the data once, run every alert and report what it found."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition, GoodPeriod, describe_period, find_good_periods
from skyalerts.astro import sky_windows
from skyalerts.fetchers import KpError, KpForecast, WeatherError, fetch_forecast, fetch_kp
from skyalerts.fetchers.weather import Forecast
from skyalerts.scoring import score_window
from skyalerts.windows import WindowMeasurements, assemble_windows

FORECAST_DAYS = 4
NO_WINDOW = "No window in the next 3 days"
UNAVAILABLE = "Forecast unavailable"


@dataclass(frozen=True)
class AlertResult:
    """What one alert found."""

    name: str
    periods: tuple[GoodPeriod, ...]  # upcoming good periods (empty if none, or unavailable)
    summary: str  # the periods in one line, or NO_WINDOW, or UNAVAILABLE
    available: bool = True  # False when a source the alert needs could not be fetched


@dataclass(frozen=True)
class RunResult:
    """The outcome of one run of all alerts."""

    generated_at: datetime  # the `now` the run was made for (timezone-aware)
    alerts: dict[str, AlertResult]
    problems: tuple[str, ...]  # one line for each source that could not be fetched
    windows: tuple[WindowMeasurements, ...] = ()  # the hourly windows that were scored


def hour_score(
    window: WindowMeasurements, alert: AlertDefinition, result: AlertResult | None
) -> float | None:
    """The window's score for this alert, or None if the alert does not consider the hour."""
    if result is None or not result.available:
        return None
    if not alert.considers_hour(window.start.hour):
        return None
    return round(score_window(window.measurements, alert.factors), 1)


def run_alerts(
    lat: float,
    lon: float,
    tz: ZoneInfo,
    now: datetime,
    alerts: Mapping[str, AlertDefinition],
    get_weather: Callable[[], Forecast] | None = None,
    get_kp: Callable[[], KpForecast] | None = None,
) -> RunResult:
    """Run every alert for the next four days and return what each found.

    Each source is fetched once, however many alerts there are. Periods that have already
    ended are dropped. A source that fails with a WeatherError or KpError makes the alerts
    that need it "unavailable" and is listed in `problems`; any other error is a bug and
    propagates. The getters default to the real fetchers.
    """
    get_weather = get_weather or (lambda: fetch_forecast(lat, lon, FORECAST_DAYS, tz))
    get_kp = get_kp or fetch_kp

    problems = []
    weather = kp = None
    try:
        weather = get_weather()
    except WeatherError as error:
        problems.append(f"Weather forecast unavailable: {error}")
    try:
        kp = get_kp()
    except KpError as error:
        problems.append(f"Kp forecast unavailable: {error}")

    windows = []
    if weather is not None:
        sky = sky_windows(lat, lon, now.astimezone(tz).date(), FORECAST_DAYS, tz)
        windows = assemble_windows(sky, weather, kp)

    results = {}
    for name, alert in alerts.items():
        needs_kp = any(factor.name == "kp" for factor in alert.factors)
        if weather is None or (needs_kp and kp is None):
            results[name] = AlertResult(name, (), UNAVAILABLE, available=False)
            continue
        periods = tuple(p for p in find_good_periods(windows, alert) if p.end > now)
        summary = "; ".join(describe_period(p) for p in periods) or NO_WINDOW
        results[name] = AlertResult(name, periods, summary)
    return RunResult(
        generated_at=now, alerts=results, problems=tuple(problems), windows=tuple(windows)
    )
