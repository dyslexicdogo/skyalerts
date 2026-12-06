"""Run the alerts that are due and send their notifications."""

import logging
from collections.abc import Callable, Sequence

from skyalerts.notify import Notification, Notifier, NotifyError
from skyalerts.notify.messages import build_notification
from skyalerts.service import RunResult

logger = logging.getLogger(__name__)

FALLBACK_PROBLEM = "A forecast source could not be fetched."


def _send(notifier: Notifier, notification: Notification, label: str) -> bool:
    """Send one notification. A delivery failure is logged, never raised."""
    try:
        notifier.send(notification)
    except NotifyError as error:
        logger.error("could not send the %s notification: %s", label, error)
        return False
    return True


def _warning(problems: Sequence[str]) -> Notification:
    return Notification(
        title="Sky alerts: forecast unavailable",
        message="\n".join(problems) or FALLBACK_PROBLEM,
        tags=("warning",),
        priority=2,  # low: worth knowing, not worth a buzz
    )


def run_due(
    due: Sequence[str],
    run: Callable[[], RunResult],
    notifier: Notifier,
) -> int:
    """Run the alerts once and send a notification for each due alert that found a window.

    If any due alert could not be run, one quiet warning listing the problems is sent after
    the alert notifications. Nothing is fetched when `due` is empty. A failed send is logged
    and does not stop the others; any other error from `run` is a bug and propagates.
    Returns the number of notifications delivered.
    """
    if not due:
        return 0

    result = run()
    delivered = 0
    any_unavailable = False
    for name in due:
        alert = result.alerts.get(name)
        if alert is None:
            logger.warning("alert %s is due but was not part of the run", name)
            continue
        if not alert.available:
            any_unavailable = True
            continue
        notification = build_notification(alert)
        if notification is not None and _send(notifier, notification, name):
            delivered += 1

    if any_unavailable and _send(notifier, _warning(result.problems), "forecast warning"):
        delivered += 1
    return delivered
