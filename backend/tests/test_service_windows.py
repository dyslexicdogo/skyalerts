"""RunResult must carry the hourly windows it scored, so the API can graph them."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts import service
from skyalerts.fetchers import KpError, WeatherError
from skyalerts.service import RunResult, run_alerts
from skyalerts.windows import WindowMeasurements

LONDON = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)

WINDOWS = [
    WindowMeasurements(datetime(2026, 12, 7, 17, tzinfo=LONDON), {"cloud_pct": 20.0}),
    WindowMeasurements(datetime(2026, 12, 7, 18, tzinfo=LONDON), {"cloud_pct": 25.0}),
]


@pytest.fixture
def fake_assembly(monkeypatch):
    """Replace the astronomy and assembly steps, which have their own tests."""
    monkeypatch.setattr(service, "sky_windows", lambda *args, **kwargs: "sky")
    monkeypatch.setattr(service, "assemble_windows", lambda sky, weather, kp: list(WINDOWS))


def failing(error: Exception):
    def get():
        raise error

    return get


def run(get_weather=lambda: object(), get_kp=lambda: object()) -> RunResult:
    return run_alerts(57.4778, -4.2247, LONDON, NOW, {}, get_weather=get_weather, get_kp=get_kp)


def test_windows_default_to_empty():
    assert RunResult(NOW, {}, ()).windows == ()


def test_run_result_carries_the_windows_it_used(fake_assembly):
    assert run().windows == tuple(WINDOWS)


def test_windows_are_kept_when_only_kp_fails(fake_assembly):
    result = run(get_kp=failing(KpError("down")))
    assert result.windows == tuple(WINDOWS)
    assert len(result.problems) == 1


def test_no_windows_when_the_weather_fails():
    result = run(get_weather=failing(WeatherError("down")))
    assert result.windows == ()
