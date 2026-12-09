"""JWKS key provider: fetches Cloudflare's public keys, caches them, survives rotation."""

import json

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from skyalerts.api.jwks import make_jwks_key_provider

TEAM = "myteam.cloudflareaccess.com"
URL = f"https://{TEAM}/cdn-cgi/access/certs"


def _jwk(private_key, kid):
    data = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    data["kid"] = kid
    return data


@pytest.fixture(scope="module")
def key_a():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def key_b():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Fetcher:
    def __init__(self, keys):
        self.keys = keys
        self.urls = []
        self.fail = False

    def __call__(self, url):
        self.urls.append(url)
        if self.fail:
            raise OSError("network down")
        return {"keys": self.keys}


def _numbers(public_key):
    return public_key.public_numbers()


def _provider(fetch, clock):
    return make_jwks_key_provider(TEAM, fetch=fetch, now=clock, ttl=3600, refresh_cooldown=60)


def test_returns_public_key_for_known_kid(key_a):
    provider = _provider(Fetcher([_jwk(key_a, "a")]), Clock())
    assert _numbers(provider("a")) == _numbers(key_a.public_key())


def test_fetches_from_the_team_certs_url(key_a):
    fetch = Fetcher([_jwk(key_a, "a")])
    _provider(fetch, Clock())("a")
    assert fetch.urls == [URL]


def test_caches_between_calls(key_a):
    fetch = Fetcher([_jwk(key_a, "a")])
    provider = _provider(fetch, Clock())
    provider("a")
    provider("a")
    assert len(fetch.urls) == 1


def test_refetches_after_ttl(key_a):
    fetch, clock = Fetcher([_jwk(key_a, "a")]), Clock()
    provider = _provider(fetch, clock)
    provider("a")
    clock.t += 3601
    provider("a")
    assert len(fetch.urls) == 2


def test_unknown_kid_raises_keyerror_after_one_refresh(key_a):
    fetch, clock = Fetcher([_jwk(key_a, "a")]), Clock()
    provider = _provider(fetch, clock)
    provider("a")
    clock.t += 61
    with pytest.raises(KeyError):
        provider("zzz")
    assert len(fetch.urls) == 2


def test_unknown_kid_does_not_refetch_within_cooldown(key_a):
    fetch, clock = Fetcher([_jwk(key_a, "a")]), Clock()
    provider = _provider(fetch, clock)
    provider("a")
    clock.t += 10
    for _ in range(3):
        with pytest.raises(KeyError):
            provider("zzz")
    assert len(fetch.urls) == 1


def test_rotated_key_is_found_after_cooldown(key_a, key_b):
    fetch, clock = Fetcher([_jwk(key_a, "a")]), Clock()
    provider = _provider(fetch, clock)
    provider("a")
    fetch.keys = [_jwk(key_a, "a"), _jwk(key_b, "b")]
    clock.t += 61
    assert _numbers(provider("b")) == _numbers(key_b.public_key())


def test_fetch_failure_without_cache_raises_keyerror():
    fetch = Fetcher([])
    fetch.fail = True
    with pytest.raises(KeyError):
        _provider(fetch, Clock())("a")


def test_fetch_failure_serves_stale_cache(key_a):
    fetch, clock = Fetcher([_jwk(key_a, "a")]), Clock()
    provider = _provider(fetch, clock)
    provider("a")
    fetch.fail = True
    clock.t += 7200
    assert _numbers(provider("a")) == _numbers(key_a.public_key())


def test_entries_without_kid_or_non_rsa_are_ignored(key_a):
    junk = [{"kty": "RSA"}, {"kty": "EC", "kid": "ec", "crv": "P-256", "x": "x", "y": "y"}]
    provider = _provider(Fetcher(junk + [_jwk(key_a, "a")]), Clock())
    assert _numbers(provider("a")) == _numbers(key_a.public_key())
    with pytest.raises(KeyError):
        provider("ec")


def test_malformed_response_is_a_keyerror():
    provider = _provider(lambda url: {"unexpected": 1}, Clock())
    with pytest.raises(KeyError):
        provider("a")
