"""Env loader for Cloudflare Access settings."""

import pytest

from skyalerts.api.access_env import load_access_settings
from skyalerts.api.env import ApiConfigError

TEAM = "SKYALERTS_CF_TEAM_DOMAIN"
AUD = "SKYALERTS_CF_AUD"
EMAILS = "SKYALERTS_ADMIN_EMAILS"


def test_neither_set_means_admin_disabled():
    assert load_access_settings({}) is None


def test_blank_values_count_as_unset():
    assert load_access_settings({TEAM: "  ", AUD: ""}) is None


def test_both_set_gives_settings():
    settings = load_access_settings({TEAM: "t.cloudflareaccess.com", AUD: "abc"})
    assert settings.team_domain == "t.cloudflareaccess.com"
    assert settings.audience == "abc"
    assert settings.allowed_emails == frozenset()


def test_values_are_stripped():
    settings = load_access_settings({TEAM: " t.cloudflareaccess.com ", AUD: " abc "})
    assert (settings.team_domain, settings.audience) == ("t.cloudflareaccess.com", "abc")


def test_emails_are_split_stripped_and_empty_entries_ignored():
    env = {TEAM: "t.cloudflareaccess.com", AUD: "abc", EMAILS: " a@x.com, b@y.com ,,"}
    assert load_access_settings(env).allowed_emails == frozenset({"a@x.com", "b@y.com"})


@pytest.mark.parametrize("env", [{TEAM: "t.cloudflareaccess.com"}, {AUD: "abc"}])
def test_only_one_of_team_and_aud_is_a_config_error(env):
    with pytest.raises(ApiConfigError):
        load_access_settings(env)


@pytest.mark.parametrize(
    "bad", ["https://t.cloudflareaccess.com", "t.cloudflareaccess.com/path", "has space.com"]
)
def test_team_domain_must_be_a_bare_hostname(bad):
    with pytest.raises(ApiConfigError):
        load_access_settings({TEAM: bad, AUD: "abc"})
