"""Build the ntfy notifier from environment variables.

SKYALERTS_NTFY_SERVER  required, for example https://ntfy.example.com
SKYALERTS_NTFY_TOPIC   required, use a long random name
SKYALERTS_NTFY_TOKEN   optional access token, sent as a bearer token
"""

import os
import urllib.request
from collections.abc import Callable, Mapping

from skyalerts.notify.base import NotifyConfigError
from skyalerts.notify.ntfy import NtfyNotifier

SERVER_VARIABLE = "SKYALERTS_NTFY_SERVER"
TOPIC_VARIABLE = "SKYALERTS_NTFY_TOPIC"
TOKEN_VARIABLE = "SKYALERTS_NTFY_TOKEN"


def _required(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "").strip()
    if not value:
        raise NotifyConfigError(f"{name} is not set (or is blank)")
    return value


def load_ntfy_from_env(
    environ: Mapping[str, str] | None = None,
    opener: Callable = urllib.request.urlopen,
) -> NtfyNotifier:
    """Create the ntfy notifier from the environment (or from `environ`, for tests).

    Raises NotifyConfigError, naming the variable, if the server or topic is missing or
    blank. A missing or blank token means no authentication.
    """
    if environ is None:
        environ = os.environ
    token = environ.get(TOKEN_VARIABLE, "").strip() or None
    return NtfyNotifier(
        server=_required(environ, SERVER_VARIABLE),
        topic=_required(environ, TOPIC_VARIABLE),
        token=token,
        opener=opener,
    )
