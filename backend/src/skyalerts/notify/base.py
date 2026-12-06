"""The notification type and the Notifier interface (ADR-003).

A Notifier is anything that can deliver a Notification. ntfy is the first one; an Android
app could be another without the rest of the code changing.
"""

from dataclasses import dataclass
from typing import Protocol


class NotifyError(Exception):
    """A notification could not be delivered."""


class NotifyConfigError(ValueError):
    """The notifier is not configured properly (for example a missing environment variable)."""


@dataclass(frozen=True)
class Notification:
    """One message to send to the user."""

    title: str
    message: str
    tags: tuple[str, ...] = ()  # ntfy emoji short codes, for example "sunny"
    priority: int = 3  # 1 (min) to 5 (max), as in ntfy
    click: str | None = None  # URL opened when the notification is tapped

    def __post_init__(self) -> None:
        if not 1 <= self.priority <= 5:
            raise ValueError(f"priority must be between 1 and 5, got {self.priority}")


class Notifier(Protocol):
    """Delivers notifications. Raises NotifyError if delivery fails."""

    def send(self, notification: Notification) -> None: ...
