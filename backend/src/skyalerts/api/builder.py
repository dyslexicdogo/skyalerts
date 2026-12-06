"""The function the payload cache calls to build a fresh payload."""

from collections.abc import Callable, Mapping
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition
from skyalerts.api.payload import build_public_payload
from skyalerts.service import RunResult


def make_payload_builder(
    run: Callable[[], RunResult],
    alerts: Mapping[str, AlertDefinition],
    tz: ZoneInfo,
) -> Callable[[], dict]:
    """A function that runs the alerts and returns the public payload.

    Errors from `run` are not caught here: the cache decides what to do about a failed
    refresh.
    """

    def build() -> dict:
        return build_public_payload(run(), alerts, tz)

    return build
