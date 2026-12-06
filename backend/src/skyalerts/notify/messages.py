"""Turn what an alert found into a notification message."""

from skyalerts.alerts import describe_period
from skyalerts.notify.base import Notification
from skyalerts.service import AlertResult

TITLES = {
    "sun_bathing": "Sun bathing window",
    "stargazing": "Clear skies for stargazing",
    "aurora": "Aurora chance",
}

# ntfy emoji short codes: sun, telescope, milky way
TAGS = {
    "sun_bathing": ("sunny",),
    "stargazing": ("telescope",),
    "aurora": ("milky_way",),
}


def build_notification(result: AlertResult) -> Notification | None:
    """One notification for one alert, or None when there is nothing to tell.

    Nothing is sent when the alert found no good period or could not be run. The message has
    one line per period, in chronological order.
    """
    if not result.available or not result.periods:
        return None
    title = TITLES.get(result.name) or result.name.replace("_", " ").capitalize()
    return Notification(
        title=title,
        message="\n".join(describe_period(period) for period in result.periods),
        tags=TAGS.get(result.name, ()),
    )
