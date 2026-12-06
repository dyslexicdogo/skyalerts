"""Tests for running the due alerts and sending their notifications."""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from skyalerts.alerts import GoodPeriod
from skyalerts.notify.base import NotifyError
from skyalerts.runner import run_due
from skyalerts.service import NO_WINDOW, UNAVAILABLE, AlertResult, RunResult

LONDON = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 7, 17, 0, tzinfo=LONDON)

_START = datetime(2026, 12, 7, 21, 0, tzinfo=LONDON)
PERIOD = GoodPeriod(
    start=_START,
    end=datetime(2026, 12, 7, 23, 0, tzinfo=LONDON),
    best_score=82.0,
    best_start=_START,
)

STARGAZING_TITLE = "Clear skies for stargazing"
AURORA_TITLE = "Aurora chance"
WARNING_TITLE = "Sky alerts: forecast unavailable"


def good(name: str) -> AlertResult:
    return AlertResult(name, (PERIOD,), "Mon 21:00\u201323:00 (best 82)")


def empty(name: str) -> AlertResult:
    return AlertResult(name, (), NO_WINDOW)


def unavailable(name: str) -> AlertResult:
    return AlertResult(name, (), UNAVAILABLE, available=False)


def outcome(*alerts: AlertResult, problems: tuple[str, ...] = ()) -> RunResult:
    return RunResult(NOW, {alert.name: alert for alert in alerts}, problems)


class FakeRun:
    """Stands in for run_alerts: returns a canned RunResult and counts the calls."""

    def __init__(self, result: RunResult):
        self.result = result
        self.calls = 0

    def __call__(self) -> RunResult:
        self.calls += 1
        return self.result


class RecordingNotifier:
    def __init__(self, fail_titles: tuple[str, ...] = ()):
        self.sent = []
        self.fail_titles = set(fail_titles)

    def send(self, notification) -> None:
        if notification.title in self.fail_titles:
            raise NotifyError("ntfy is down")
        self.sent.append(notification)

    @property
    def titles(self) -> list[str]:
        return [n.title for n in self.sent]


def test_nothing_due_sends_nothing_and_does_not_fetch():
    run = FakeRun(outcome(good("stargazing")))
    notifier = RecordingNotifier()
    assert run_due([], run, notifier) == 0
    assert run.calls == 0
    assert notifier.sent == []


def test_runs_the_alerts_once_however_many_are_due():
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    run_due(["stargazing", "aurora"], run, RecordingNotifier())
    assert run.calls == 1


def test_sends_one_notification_for_each_due_alert_with_a_window():
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    notifier = RecordingNotifier()
    delivered = run_due(["stargazing", "aurora"], run, notifier)
    assert notifier.titles == [STARGAZING_TITLE, AURORA_TITLE]
    assert notifier.sent[0].message == "Mon 21:00\u201323:00 (best 82)"
    assert delivered == 2


def test_alert_without_a_window_sends_nothing():
    run = FakeRun(outcome(empty("stargazing")))
    notifier = RecordingNotifier()
    assert run_due(["stargazing"], run, notifier) == 0
    assert notifier.sent == []


def test_alerts_that_are_not_due_are_not_sent():
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    notifier = RecordingNotifier()
    run_due(["stargazing"], run, notifier)
    assert notifier.titles == [STARGAZING_TITLE]


def test_due_name_missing_from_the_run_is_skipped_and_logged(caplog):
    run = FakeRun(outcome(good("stargazing")))
    notifier = RecordingNotifier()
    with caplog.at_level(logging.WARNING):
        delivered = run_due(["meteor_shower"], run, notifier)
    assert delivered == 0
    assert notifier.sent == []
    assert any("meteor_shower" in r.getMessage() for r in caplog.records)


def test_unavailable_alert_sends_one_quiet_warning_with_the_problems():
    problems = ("Weather forecast unavailable: timed out",)
    run = FakeRun(outcome(unavailable("stargazing"), problems=problems))
    notifier = RecordingNotifier()
    assert run_due(["stargazing"], run, notifier) == 1
    warning = notifier.sent[0]
    assert warning.title == WARNING_TITLE
    assert warning.message == "Weather forecast unavailable: timed out"
    assert warning.priority == 2
    assert warning.tags == ("warning",)


def test_several_unavailable_alerts_send_only_one_warning():
    problems = ("Weather forecast unavailable: timed out",)
    run = FakeRun(outcome(unavailable("stargazing"), unavailable("aurora"), problems=problems))
    notifier = RecordingNotifier()
    assert run_due(["stargazing", "aurora"], run, notifier) == 1
    assert notifier.titles == [WARNING_TITLE]


def test_unavailable_alert_that_is_not_due_sends_no_warning():
    problems = ("Kp forecast unavailable: bad data",)
    run = FakeRun(outcome(good("stargazing"), unavailable("aurora"), problems=problems))
    notifier = RecordingNotifier()
    run_due(["stargazing"], run, notifier)
    assert notifier.titles == [STARGAZING_TITLE]


def test_good_alert_and_warning_in_the_same_run():
    problems = ("Kp forecast unavailable: bad data",)
    run = FakeRun(outcome(good("stargazing"), unavailable("aurora"), problems=problems))
    notifier = RecordingNotifier()
    assert run_due(["stargazing", "aurora"], run, notifier) == 2
    assert notifier.titles == [STARGAZING_TITLE, WARNING_TITLE]


def test_a_failed_send_does_not_stop_the_others(caplog):
    run = FakeRun(outcome(good("stargazing"), good("aurora")))
    notifier = RecordingNotifier(fail_titles=(STARGAZING_TITLE,))
    with caplog.at_level(logging.ERROR):
        delivered = run_due(["stargazing", "aurora"], run, notifier)
    assert notifier.titles == [AURORA_TITLE]
    assert delivered == 1
    assert any("stargazing" in r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR)


def test_a_failed_warning_is_logged_not_raised(caplog):
    problems = ("Weather forecast unavailable: timed out",)
    run = FakeRun(outcome(unavailable("stargazing"), problems=problems))
    notifier = RecordingNotifier(fail_titles=(WARNING_TITLE,))
    with caplog.at_level(logging.ERROR):
        assert run_due(["stargazing"], run, notifier) == 0
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


def test_unexpected_errors_from_the_run_propagate():
    def broken() -> RunResult:
        raise RuntimeError("a real bug")

    with pytest.raises(RuntimeError):
        run_due(["stargazing"], broken, RecordingNotifier())
