"""Tests for the function the cache calls to build a fresh payload."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import AlertDefinition
from skyalerts.api.builder import make_payload_builder
from skyalerts.api.payload import build_public_payload
from skyalerts.scoring import Factor
from skyalerts.service import NO_WINDOW, AlertResult, RunResult

LONDON = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)

CLOUD = Factor("cloud_pct", "ramp", {"zero_at": 80, "one_at": 10}, 1, None, 80)
ALERTS = {"stargazing": AlertDefinition("stargazing", (CLOUD,), minimum_score=60)}
RESULT = RunResult(NOW, {"stargazing": AlertResult("stargazing", (), NO_WINDOW)}, ())


class FakeRun:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.calls = 0

    def __call__(self) -> RunResult:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return RESULT


def test_the_builder_returns_the_public_payload_of_a_run():
    build = make_payload_builder(FakeRun(), ALERTS, LONDON)
    assert build() == build_public_payload(RESULT, ALERTS, LONDON)


def test_each_call_runs_the_alerts_again():
    run = FakeRun()
    build = make_payload_builder(run, ALERTS, LONDON)
    build()
    build()
    assert run.calls == 2


def test_errors_from_the_run_reach_the_caller():
    build = make_payload_builder(FakeRun(error=RuntimeError("a real bug")), ALERTS, LONDON)
    with pytest.raises(RuntimeError):
        build()
