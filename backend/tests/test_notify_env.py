"""Tests for building the ntfy notifier from environment variables."""

import json

import pytest

from skyalerts.notify.base import Notification, NotifyConfigError
from skyalerts.notify.env import load_ntfy_from_env
from skyalerts.notify.ntfy import NtfyNotifier

SERVER = "SKYALERTS_NTFY_SERVER"
TOPIC = "SKYALERTS_NTFY_TOPIC"
TOKEN = "SKYALERTS_NTFY_TOKEN"

ENV = {SERVER: "https://ntfy.example.com", TOPIC: "sky-abc123"}
NOTE = Notification(title="t", message="m")


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    def __init__(self):
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        return FakeResponse()

    @property
    def last(self):
        return self.requests[-1]


def send_with(environ):
    """Build a notifier from `environ`, send one notification, return the request seen."""
    opener = FakeOpener()
    load_ntfy_from_env(environ, opener=opener).send(NOTE)
    return opener.last


def test_returns_an_ntfy_notifier():
    assert isinstance(load_ntfy_from_env(ENV), NtfyNotifier)


def test_uses_the_configured_server_and_topic():
    request = send_with(ENV)
    assert request.full_url == "https://ntfy.example.com"
    assert json.loads(request.data)["topic"] == "sky-abc123"


def test_values_are_stripped():
    request = send_with({SERVER: " https://ntfy.example.com \n", TOPIC: "  sky-abc123\n"})
    assert request.full_url == "https://ntfy.example.com"
    assert json.loads(request.data)["topic"] == "sky-abc123"


def test_no_token_means_no_authorization_header():
    assert send_with(ENV).get_header("Authorization") is None


def test_blank_token_means_no_authorization_header():
    assert send_with({**ENV, TOKEN: "   "}).get_header("Authorization") is None


def test_token_is_sent_as_bearer():
    assert send_with({**ENV, TOKEN: "tk_secret"}).get_header("Authorization") == "Bearer tk_secret"


@pytest.mark.parametrize("variable", [SERVER, TOPIC])
@pytest.mark.parametrize("problem", ["missing", "blank"])
def test_missing_or_blank_server_or_topic_names_the_variable(variable, problem):
    environ = dict(ENV)
    if problem == "blank":
        environ[variable] = "   "
    else:
        del environ[variable]
    with pytest.raises(NotifyConfigError, match=variable):
        load_ntfy_from_env(environ)


def test_config_error_is_a_value_error():
    assert issubclass(NotifyConfigError, ValueError)


def test_reads_the_real_environment_by_default(monkeypatch):
    monkeypatch.setenv(SERVER, "https://ntfy.example.com")
    monkeypatch.setenv(TOPIC, "sky-from-os")
    monkeypatch.delenv(TOKEN, raising=False)
    opener = FakeOpener()
    load_ntfy_from_env(opener=opener).send(NOTE)
    assert json.loads(opener.last.data)["topic"] == "sky-from-os"
