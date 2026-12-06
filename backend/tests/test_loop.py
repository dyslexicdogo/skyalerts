"""Tests for the scheduling loop, using a fake clock so nothing really waits."""

import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from skyalerts.alerts import GoodPeriod
from skyalerts.loop import run_loop, tick
from skyalerts.scheduler import ScheduledAlert
from skyalerts.service import AlertResult, RunResult

LONDON = ZoneInfo("Europe/London")

SCHEDULE = (
    ScheduledAlert("sun_bathing", time(7, 0)),
    ScheduledAlert("stargazing", time(17, 0)),
    ScheduledAlert("aurora", time(17, 0)),
)


def at(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=LONDON)


_START = at(7, 21)
PERIOD = GoodPeriod(start=_START, end=at(7, 23), best_score=82.0, best_start=_START)


def good(name: str) -> AlertResult:
    return AlertResult(name, (PERIOD,), "Mon 21:00\u201323:00 (best 82)")


def outcome(*alerts: AlertResult) -> RunResult:
    return RunResult(at(7, 17), {alert.name: alert for alert in alerts}, ())


class FakeRun:
    def __init__(self, result: RunResult | None = None, error: Exception | None = None):
        self.result = result or outcome()
        self.error = error
        self.calls = 0

    def __call__(self) -> RunResult:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


class RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, notification) -> None:
        self.sent.append(notification)

    @property
    def titles(self) -> list[str]:
        return [n.title for n in self.sent]


class FakeClock:
    """A clock that only moves when sleep() is called."""

    def __init__(self, start: datetime):
        self.now = start
        self.sleeps = []

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += timedelta(seconds=seconds)


def ticks(count: int):
    """A keep_going check that allows exactly `count` passes round the loop."""
    remaining = [count]

    def keep_going() -> bool:
        if remaining[0] == 0:
            return False
        remaining[0] -= 1
        return True

    return keep_going


# --- tick: one pass ----------------------------------------------------------


def test_tick_does_nothing_when_nothing_is_due():
    run, notifier = FakeRun(), RecordingNotifier()
    tick(SCHEDULE, LONDON, at(7, 12), at(7, 11, 59), run, notifier)
    assert run.calls == 0
    assert notifier.sent == []


def test_tick_runs_and_sends_the_due_alerts():
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    notifier = RecordingNotifier()
    tick(SCHEDULE, LONDON, at(7, 17, 0, 30), at(7, 16, 59, 30), run, notifier)
    assert run.calls == 1
    assert notifier.titles == ["Clear skies for stargazing", "Aurora chance"]


def test_tick_returns_now_as_the_new_last_run():
    now = at(7, 12)
    assert tick(SCHEDULE, LONDON, now, at(7, 11, 59), FakeRun(), RecordingNotifier()) == now


def test_an_alert_is_not_sent_again_on_the_next_tick():
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    notifier = RecordingNotifier()
    last_run = tick(SCHEDULE, LONDON, at(7, 17, 0, 30), at(7, 16, 59, 30), run, notifier)
    tick(SCHEDULE, LONDON, at(7, 17, 1, 30), last_run, run, notifier)
    assert len(notifier.sent) == 2
    assert run.calls == 1


def test_a_bug_in_the_run_is_logged_and_the_tick_carries_on(caplog):
    run = FakeRun(error=RuntimeError("a real bug"))
    now = at(7, 17, 0, 30)
    with caplog.at_level(logging.ERROR):
        result = tick(SCHEDULE, LONDON, now, at(7, 16, 59, 30), run, RecordingNotifier())
    assert result == now  # last_run still advances, so the next tick does not retry
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


# --- run_loop ------------------------------------------------------------------


def test_loop_sleeps_the_interval_between_checks():
    clock = FakeClock(at(7, 12))
    run_loop(SCHEDULE, LONDON, FakeRun(), RecordingNotifier(), clock, clock.sleep, ticks(3))
    assert clock.sleeps == [60, 60, 60]


def test_loop_uses_the_interval_it_is_given():
    clock = FakeClock(at(7, 12))
    run_loop(
        SCHEDULE, LONDON, FakeRun(), RecordingNotifier(), clock, clock.sleep, ticks(2), interval=30
    )
    assert clock.sleeps == [30, 30]


def test_loop_stops_when_told_to():
    clock = FakeClock(at(7, 12))
    run = FakeRun()
    run_loop(SCHEDULE, LONDON, run, RecordingNotifier(), clock, clock.sleep, ticks(0))
    assert clock.sleeps == []
    assert run.calls == 0


def test_loop_fires_an_alert_once_when_the_clock_passes_its_time():
    clock = FakeClock(at(7, 16, 58, 30))  # ticks at 16:59:30, 17:00:30 and 17:01:30
    run = FakeRun(outcome(good("stargazing")))
    notifier = RecordingNotifier()
    run_loop(SCHEDULE, LONDON, run, notifier, clock, clock.sleep, ticks(3))
    assert notifier.titles == ["Clear skies for stargazing"]
    assert run.calls == 1


def test_loop_does_not_catch_up_on_times_passed_before_it_started():
    clock = FakeClock(at(7, 17, 30))  # started after both 07:00 and 17:00
    run = FakeRun(outcome(good("stargazing")))
    notifier = RecordingNotifier()
    run_loop(SCHEDULE, LONDON, run, notifier, clock, clock.sleep, ticks(3))
    assert notifier.sent == []
    assert run.calls == 0
