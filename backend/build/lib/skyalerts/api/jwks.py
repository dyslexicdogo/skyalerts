"""Cloudflare Access public keys (JWKS): fetched over HTTPS, cached, refreshed on rotation."""

import json
import logging
import threading
import time
import urllib.request
from collections.abc import Callable
from typing import Any

import jwt
from jwt.algorithms import RSAAlgorithm

log = logging.getLogger(__name__)


def _fetch_json(url: str) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": "skyalerts"})
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        return json.load(response)


def _parse(data: Any) -> dict[str, Any]:
    keys: dict[str, Any] = {}
    for entry in data["keys"]:
        kid = entry.get("kid")
        if entry.get("kty") != "RSA" or not isinstance(kid, str):
            continue
        try:
            keys[kid] = RSAAlgorithm.from_jwk(json.dumps(entry))
        except (jwt.PyJWTError, ValueError):
            continue
    return keys


def make_jwks_key_provider(
    team_domain: str,
    *,
    fetch: Callable[[str], Any] = _fetch_json,
    now: Callable[[], float] = time.monotonic,
    ttl: float = 3600.0,
    refresh_cooldown: float = 60.0,
) -> Callable[[str], Any]:
    """Return key_provider(kid): the public key, or KeyError if unknown or unavailable.

    Keys are cached for ttl seconds. An unknown kid triggers one refresh (key rotation), but
    fetch attempts are at most one per refresh_cooldown so bad tokens cannot hammer
    Cloudflare. If a refresh fails, the previous keys keep being served.
    """
    url = f"https://{team_domain}/cdn-cgi/access/certs"
    lock = threading.Lock()
    keys: dict[str, Any] = {}
    fetched_at: float | None = None
    last_attempt: float | None = None

    def refresh(t: float) -> None:
        nonlocal keys, fetched_at, last_attempt
        if last_attempt is not None and t - last_attempt < refresh_cooldown:
            return
        last_attempt = t
        try:
            parsed = _parse(fetch(url))
        except (OSError, ValueError, KeyError, TypeError) as error:
            log.warning("Could not refresh Cloudflare Access keys: %s", error)
            return
        keys = parsed
        fetched_at = t

    def provider(kid: str) -> Any:
        with lock:
            t = now()
            stale = fetched_at is None or t - fetched_at >= ttl
            if stale:
                refresh(t)
            if kid not in keys and not stale:
                refresh(t)
            return keys[kid]

    return provider
