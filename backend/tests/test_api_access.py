"""Cloudflare Access authorizer: validates the Cf-Access-Jwt-Assertion header."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from starlette.requests import Request

from skyalerts.api.access import make_cf_access_authorizer

TEAM = "myteam.cloudflareaccess.com"
ISSUER = f"https://{TEAM}"
AUD = "aud-tag-123"
EMAIL = "san@example.com"


@pytest.fixture(scope="module")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def other_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _provider(key):
    keys = {"k1": key.public_key()}

    def provider(kid: str):
        return keys[kid]  # KeyError for an unknown kid

    return provider


def _token(signing_key, kid="k1", **overrides):
    claims = {
        "aud": [AUD],
        "iss": ISSUER,
        "exp": int(time.time()) + 300,
        "email": EMAIL,
    }
    claims.update(overrides)
    return jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": kid})


def _request(token=None):
    headers = [] if token is None else [(b"cf-access-jwt-assertion", token.encode())]
    return Request({"type": "http", "headers": headers})


def _authorizer(key, allowed_emails=frozenset()):
    return make_cf_access_authorizer(
        team_domain=TEAM,
        audience=AUD,
        key_provider=_provider(key),
        allowed_emails=allowed_emails,
    )


def _assert_denied(authorize, request):
    with pytest.raises(HTTPException) as caught:
        authorize(request)
    assert caught.value.status_code == 401


def test_valid_token_is_accepted(key):
    assert _authorizer(key)(_request(_token(key))) is None


def test_audience_may_be_a_plain_string(key):
    assert _authorizer(key)(_request(_token(key, aud=AUD))) is None


def test_missing_header_is_denied(key):
    _assert_denied(_authorizer(key), _request(None))


def test_garbage_token_is_denied(key):
    _assert_denied(_authorizer(key), _request("not-a-jwt"))


def test_wrong_audience_is_denied(key):
    _assert_denied(_authorizer(key), _request(_token(key, aud=["other"])))


def test_wrong_issuer_is_denied(key):
    _assert_denied(_authorizer(key), _request(_token(key, iss="https://evil.example.com")))


def test_expired_token_is_denied(key):
    _assert_denied(_authorizer(key), _request(_token(key, exp=int(time.time()) - 10)))


def test_token_without_expiry_is_denied(key):
    claims = {"aud": [AUD], "iss": ISSUER, "email": EMAIL}
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})
    _assert_denied(_authorizer(key), _request(token))


def test_token_signed_by_another_key_is_denied(key, other_key):
    _assert_denied(_authorizer(key), _request(_token(other_key)))


def test_unknown_kid_is_denied(key):
    _assert_denied(_authorizer(key), _request(_token(key, kid="nope")))


def test_unsigned_token_is_denied(key):
    claims = {"aud": [AUD], "iss": ISSUER, "exp": int(time.time()) + 300}
    token = jwt.encode(claims, None, algorithm="none", headers={"kid": "k1"})
    _assert_denied(_authorizer(key), _request(token))


def test_allow_list_accepts_listed_email_case_insensitively(key):
    authorize = _authorizer(key, frozenset({"SAN@example.com"}))
    assert authorize(_request(_token(key))) is None


def test_allow_list_denies_unlisted_email(key):
    authorize = _authorizer(key, frozenset({"someone@else.com"}))
    _assert_denied(authorize, _request(_token(key)))


def test_allow_list_denies_token_without_email(key):
    authorize = _authorizer(key, frozenset({EMAIL}))
    claims = {"aud": [AUD], "iss": ISSUER, "exp": int(time.time()) + 300}
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})
    _assert_denied(authorize, _request(token))


def test_empty_allow_list_does_not_check_email(key):
    token = _token(key, email="anyone@anywhere.com")
    assert _authorizer(key)(_request(token)) is None
