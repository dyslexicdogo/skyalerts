"""Tests for reading the API's settings from environment variables."""

import pytest

from skyalerts.api.env import (
    ApiConfigError,
    ServerSettings,
    load_allowed_origins,
    load_server_settings,
)

ORIGINS = "SKYALERTS_API_ORIGINS"
HOST = "SKYALERTS_API_HOST"
PORT = "SKYALERTS_API_PORT"


# --- allowed origins ---------------------------------------------------------------


def test_no_origins_by_default():
    assert load_allowed_origins({}) == ()


def test_a_blank_value_means_no_origins():
    assert load_allowed_origins({ORIGINS: "   "}) == ()


def test_origins_are_comma_separated_and_stripped():
    value = " https://a.example.com , http://localhost:5173 "
    assert load_allowed_origins({ORIGINS: value}) == (
        "https://a.example.com",
        "http://localhost:5173",
    )


def test_a_trailing_slash_is_removed():
    assert load_allowed_origins({ORIGINS: "https://a.example.com/"}) == ("https://a.example.com",)


def test_empty_items_are_ignored():
    assert load_allowed_origins({ORIGINS: "https://a.example.com,,"}) == ("https://a.example.com",)


@pytest.mark.parametrize("value", ["*", "https://a.example.com,*"])
def test_a_wildcard_is_refused(value):
    with pytest.raises(ApiConfigError, match=ORIGINS):
        load_allowed_origins({ORIGINS: value})


@pytest.mark.parametrize("value", ["sky.example.com", "ftp://sky.example.com"])
def test_an_origin_needs_an_http_or_https_scheme(value):
    with pytest.raises(ApiConfigError, match=ORIGINS):
        load_allowed_origins({ORIGINS: value})


def test_origins_are_read_from_the_real_environment_by_default(monkeypatch):
    monkeypatch.setenv(ORIGINS, "https://a.example.com")
    assert load_allowed_origins() == ("https://a.example.com",)


# --- server settings -----------------------------------------------------------------


def test_server_defaults_are_local_only():
    assert load_server_settings({}) == ServerSettings(host="127.0.0.1", port=8000)


def test_server_host_and_port_can_be_set():
    settings = load_server_settings({HOST: "0.0.0.0", PORT: "9000"})
    assert settings == ServerSettings(host="0.0.0.0", port=9000)


def test_a_blank_host_means_the_default():
    assert load_server_settings({HOST: "  "}).host == "127.0.0.1"


@pytest.mark.parametrize("value", ["abc", "0", "65536", "-1"])
def test_a_bad_port_is_refused_and_named(value):
    with pytest.raises(ApiConfigError, match=PORT):
        load_server_settings({PORT: value})


def test_config_error_is_a_value_error():
    assert issubclass(ApiConfigError, ValueError)


def test_server_settings_are_read_from_the_real_environment_by_default(monkeypatch):
    monkeypatch.setenv(PORT, "8123")
    monkeypatch.delenv(HOST, raising=False)
    assert load_server_settings() == ServerSettings(host="127.0.0.1", port=8123)
