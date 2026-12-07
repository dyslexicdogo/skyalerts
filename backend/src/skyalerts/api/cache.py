"""A small cache for the public payload: refresh after a TTL, serve stale data if a refresh fails.

Pure Python with an injected clock, so it is tested without waiting and without a web
framework. The payload dictionary is handed out as it is, so callers must not change it.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

DEFAULT_TTL = timedelta(minutes=15)
DEFAULT_MAX_STALE = timedelta(hours=3)
DEFAULT_RETRY_DELAY = timedelta(minutes=1)


class PayloadUnavailable(Exception):
    """There is no payload fit to serve: none yet, or the last one is too old."""


@dataclass(frozen=True)
class CachedPayload:
    payload: dict
    fetched_at: datetime  # when this payload was built
    stale: bool  # True if it is older than it should be because a refresh failed


class PayloadCache:
    """Builds the payload on demand and remembers it.

    - Within `ttl` of being built, the payload is served as it is.
    - After that the next get() rebuilds it.
    - invalidate() makes the next get() rebuild at once, whatever the age. The old payload is
      kept, so if that rebuild fails it is still served (marked stale).
    - If a rebuild fails, the last payload is served marked stale and the source is not asked
      again until `retry_delay` has passed.
    - A payload older than `max_stale` is never served: PayloadUnavailable is raised instead.
    """

    def __init__(
        self,
        build: Callable[[], dict],
        clock: Callable[[], datetime],
        ttl: timedelta = DEFAULT_TTL,
        max_stale: timedelta = DEFAULT_MAX_STALE,
        retry_delay: timedelta = DEFAULT_RETRY_DELAY,
    ) -> None:
        self._build = build
        self._clock = clock
        self._ttl = ttl
        self._max_stale = max_stale
        self._retry_delay = retry_delay
        self._payload: dict | None = None
        self._fetched_at: datetime | None = None
        self._retry_after: datetime | None = None
        self._last_error: Exception | None = None
        self._invalidated = False  # set by invalidate(), cleared by a successful build
        # A web server handles requests in several threads; the lock stops them all rebuilding
        # at once (the others wait, then find a fresh payload). Not covered by a test.
        self._lock = threading.Lock()

    def invalidate(self) -> None:
        """Make the next get() rebuild, for example after a setting was changed.

        Nothing is built here, so the caller (a request that just saved a setting) stays fast.
        A pending retry delay is cancelled, because the change should be tried straight away.
        """
        with self._lock:
            self._invalidated = True
            self._retry_after = None

    def get(self) -> CachedPayload:
        with self._lock:
            now = self._clock()
            if (
                self._payload is not None
                and not self._invalidated
                and now - self._fetched_at < self._ttl
            ):
                return CachedPayload(self._payload, self._fetched_at, stale=False)
            if self._retry_after is not None and now < self._retry_after:
                return self._fallback(now)
            try:
                payload = self._build()
            except Exception as error:  # deliberate: one bad refresh must not take the site down
                logger.exception("could not refresh the public payload")
                self._last_error = error
                self._retry_after = now + self._retry_delay
                return self._fallback(now)
            self._payload, self._fetched_at = payload, now
            self._retry_after = self._last_error = None
            self._invalidated = False
            return CachedPayload(payload, now, stale=False)

    def _fallback(self, now: datetime) -> CachedPayload:
        """The last payload marked stale, or PayloadUnavailable if there is none worth serving."""
        if self._payload is None:
            raise PayloadUnavailable("no payload has been built yet") from self._last_error
        if now - self._fetched_at > self._max_stale:
            raise PayloadUnavailable("the last payload is too old to serve") from self._last_error
        return CachedPayload(self._payload, self._fetched_at, stale=True)
