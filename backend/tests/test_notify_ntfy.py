"""Tests for the Notification type and the ntfy notifier (ADR-003).

No network: NtfyNotifier takes an injectable `opener`, so each test passes a
fake that records the urllib Request it was given.
"""

import json
import urllib.error

import pytest

from skyalerts.notify.base import Notification, NotifyError
from skyalerts.notify.ntfy import NtfyNotifier


class FakeResponse:
    def __init__(self, status: int = 200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    """Records calls and returns a canned response (or raises)."""

    def __init__(self, status: int = 200, raises: Exception | None = None):
        self.status = status
        self.raises = raises
        self.requests = []
        self.timeouts = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        self.timeouts.append(timeout)
        if self.raises is not None:
            raise self.raises
        return FakeResponse(self.status)

    @property
    def last(self):
        return self.requests[-1]

    def body(self) -> dict:
        return json.loads(self.last.data.decode("utf-8"))


def make(opener=None, **kwargs):
    opener = opener or FakeOpener()
    params = {"server": "https://ntfy.example.com", "topic": "sky-test"}
    params.update(kwargs)
    return NtfyNotifier(opener=opener, **params), opener


NOTE = Notification(title="Stargazing tonight", message="Clear from 21:00 to 23:00")


# --- Notification ---------------------------------------------------------


def test_notification_defaults():
    n = Notification(title="t", message="m")
    assert n.tags == ()
    assert n.priority == 3
    assert n.click is None


def test_notification_is_immutable():
    with pytest.raises(AttributeError):
        NOTE.title = "changed"  # type: ignore[misc]


@pytest.mark.parametrize("priority", [0, 6, -1])
def test_notification_rejects_priority_outside_1_to_5(priority):
    with pytest.raises(ValueError):
        Notification(title="t", message="m", priority=priority)


# --- NtfyNotifier: request shape -------------------------------------------


def test_posts_json_to_server_root():
    notifier, opener = make()
    notifier.send(NOTE)
    assert opener.last.full_url == "https://ntfy.example.com"
    assert opener.last.get_method() == "POST"
    assert opener.last.get_header("Content-type") == "application/json"


def test_trailing_slash_on_server_is_ignored():
    notifier, opener = make(server="https://ntfy.example.com/")
    notifier.send(NOTE)
    assert opener.last.full_url == "https://ntfy.example.com"


def test_body_carries_topic_title_and_message():
    notifier, opener = make()
    notifier.send(NOTE)
    body = opener.body()
    assert body["topic"] == "sky-test"
    assert body["title"] == "Stargazing tonight"
    assert body["message"] == "Clear from 21:00 to 23:00"


def test_body_carries_priority_and_tags_as_list():
    notifier, opener = make()
    notifier.send(Notification(title="t", message="m", tags=("star", "eyes"), priority=4))
    body = opener.body()
    assert body["priority"] == 4
    assert body["tags"] == ["star", "eyes"]


def test_click_is_sent_only_when_set():
    notifier, opener = make()
    notifier.send(NOTE)
    assert "click" not in opener.body()

    notifier.send(Notification(title="t", message="m", click="https://example.com/sky"))
    assert opener.body()["click"] == "https://example.com/sky"


def test_non_ascii_text_survives_round_trip():
    notifier, opener = make()
    notifier.send(Notification(title="Sun \u2600\ufe0f 14\u00b0C", message="Gusts < 20 km/h"))
    assert opener.body()["title"] == "Sun \u2600\ufe0f 14\u00b0C"


def test_timeout_is_passed_to_opener():
    notifier, opener = make(timeout=3)
    notifier.send(NOTE)
    assert opener.timeouts == [3]


# --- NtfyNotifier: auth ------------------------------------------------------


def test_no_authorization_header_without_token():
    notifier, opener = make()
    notifier.send(NOTE)
    assert opener.last.get_header("Authorization") is None


def test_bearer_token_sent_when_configured():
    notifier, opener = make(token="tk_secret")
    notifier.send(NOTE)
    assert opener.last.get_header("Authorization") == "Bearer tk_secret"


# --- NtfyNotifier: failures --------------------------------------------------


def test_http_error_becomes_notify_error():
    err = urllib.error.HTTPError("https://x", 500, "boom", {}, None)
    notifier, _ = make(opener=FakeOpener(raises=err))
    with pytest.raises(NotifyError):
        notifier.send(NOTE)


def test_url_error_becomes_notify_error():
    notifier, _ = make(opener=FakeOpener(raises=urllib.error.URLError("no route")))
    with pytest.raises(NotifyError):
        notifier.send(NOTE)


def test_timeout_becomes_notify_error():
    notifier, _ = make(opener=FakeOpener(raises=TimeoutError("slow")))
    with pytest.raises(NotifyError):
        notifier.send(NOTE)


def test_non_2xx_status_becomes_notify_error():
    notifier, _ = make(opener=FakeOpener(status=503))
    with pytest.raises(NotifyError):
        notifier.send(NOTE)


# --- NtfyNotifier: construction ------------------------------------------------


@pytest.mark.parametrize("field", ["server", "topic"])
def test_blank_server_or_topic_is_rejected(field):
    with pytest.raises(ValueError):
        make(**{field: "  "})
