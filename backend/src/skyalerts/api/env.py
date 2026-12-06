"""Read the API's settings from environment variables.

SKYALERTS_API_ORIGINS  comma-separated website origins allowed to call the API from a
                       browser, for example https://sky.example.com (default: none)
SKYALERTS_API_HOST     address to listen on (default 127.0.0.1; Docker needs 0.0.0.0)
SKYALERTS_API_PORT     port to listen on (default 8000)
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass

ORIGINS_VARIABLE = "SKYALERTS_API_ORIGINS"
HOST_VARIABLE = "SKYALERTS_API_HOST"
PORT_VARIABLE = "SKYALERTS_API_PORT"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


class ApiConfigError(ValueError):
    """The API is not configured properly. Raised at startup, naming the variable."""


@dataclass(frozen=True)
class ServerSettings:
    host: str
    port: int


def _values(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def load_allowed_origins(environ: Mapping[str, str] | None = None) -> tuple[str, ...]:
    """The origins that may call the API from a browser. Empty means none.

    A wildcard is refused: it would let any website read the API, and it is too easy to type
    by accident. Each origin needs a scheme, and a trailing slash is removed because
    browsers never send one.
    """
    raw = _values(environ).get(ORIGINS_VARIABLE, "")
    origins = []
    for item in raw.split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        if origin == "*":
            raise ApiConfigError(f"{ORIGINS_VARIABLE} must list origins, not '*'")
        if not origin.startswith(("http://", "https://")):
            raise ApiConfigError(
                f"{ORIGINS_VARIABLE}: {origin!r} must start with http:// or https://"
            )
        origins.append(origin)
    return tuple(origins)


def load_server_settings(environ: Mapping[str, str] | None = None) -> ServerSettings:
    """Where to listen. Raises ApiConfigError if the port is not a number from 1 to 65535."""
    values = _values(environ)
    host = values.get(HOST_VARIABLE, "").strip() or DEFAULT_HOST
    raw_port = values.get(PORT_VARIABLE, "").strip()
    if not raw_port:
        return ServerSettings(host, DEFAULT_PORT)
    try:
        port = int(raw_port)
    except ValueError:
        raise ApiConfigError(f"{PORT_VARIABLE} must be a number, got {raw_port!r}") from None
    if not 1 <= port <= 65535:
        raise ApiConfigError(f"{PORT_VARIABLE} must be between 1 and 65535, got {port}")
    return ServerSettings(host, port)
