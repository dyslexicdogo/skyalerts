"""Send notifications through an ntfy server using its JSON publish API."""

import json
import urllib.error
import urllib.request
from collections.abc import Callable

from skyalerts.notify.base import Notification, NotifyError


class NtfyNotifier:
    """Publishes to one topic on one ntfy server.

    `opener` is called as opener(request, timeout=...) and defaults to urllib's urlopen;
    tests pass a fake so nothing touches the network.
    """

    def __init__(
        self,
        server: str,
        topic: str,
        token: str | None = None,
        timeout: float = 10,
        opener: Callable = urllib.request.urlopen,
    ) -> None:
        server = server.strip().rstrip("/")
        topic = topic.strip()
        if not server or not topic:
            raise ValueError("ntfy server and topic must not be blank")
        self._server = server
        self._topic = topic
        self._token = token
        self._timeout = timeout
        self._opener = opener

    def send(self, notification: Notification) -> None:
        body = {
            "topic": self._topic,
            "title": notification.title,
            "message": notification.message,
            "priority": notification.priority,
            "tags": list(notification.tags),
        }
        if notification.click is not None:
            body["click"] = notification.click

        request = urllib.request.Request(
            self._server,
            data=json.dumps(body).encode("utf-8"),
            method="POST",
        )
        request.add_header("Content-Type", "application/json")
        if self._token:
            request.add_header("Authorization", f"Bearer {self._token}")

        try:
            with self._opener(request, timeout=self._timeout) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            raise NotifyError(f"ntfy rejected the message: HTTP {error.code}") from error
        except OSError as error:  # URLError and timeouts are both OSErrors
            raise NotifyError(f"could not reach ntfy: {error}") from error

        if not 200 <= status < 300:
            raise NotifyError(f"ntfy rejected the message: HTTP {status}")
