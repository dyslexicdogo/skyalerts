"""Tests for PayloadCache.invalidate(): rebuild on the next get(), but keep the old payload."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from skyalerts.api.cache import PayloadCache

LONDON = ZoneInfo("Europe/London")
START = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)


class FakeClock:
    def __init__(self):
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs) -> None:
        self.now += timedelta(**kwargs)


class FakeBuild:
    """Builds {"version": n}, n counting the successful builds. Can be told to fail."""

    def __init__(self):
        self.calls = 0
        self.version = 0
        self.fail = False

    def __call__(self) -> dict:
        self.calls += 1
        if self.fail:
            raise RuntimeError("source down")
        self.version += 1
        return {"version": self.version}


def make():
    build, clock = FakeBuild(), FakeClock()
    return PayloadCache(build, clock), build, clock


def test_invalidate_makes_the_next_get_rebuild_within_the_ttl():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=5)
    cache.invalidate()
    got = cache.get()
    assert got.payload == {"version": 2}
    assert got.fetched_at == START + timedelta(minutes=5)
    assert got.stale is False
    assert build.calls == 2


def test_invalidate_does_not_build_by_itself():
    cache, build, _ = make()
    cache.get()
    cache.invalidate()
    assert build.calls == 1


def test_invalidate_on_an_empty_cache_is_harmless():
    cache, build, _ = make()
    cache.invalidate()
    assert cache.get().payload == {"version": 1}
    assert build.calls == 1


def test_a_failed_rebuild_after_invalidate_still_serves_the_old_payload_as_stale():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=5)
    cache.invalidate()
    build.fail = True
    got = cache.get()
    assert got.payload == {"version": 1}
    assert got.fetched_at == START
    assert got.stale is True


def test_invalidate_ends_a_retry_delay():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=15)
    build.fail = True
    cache.get()  # fails: now waiting before the next attempt
    assert build.calls == 2
    build.fail = False
    clock.advance(seconds=10)  # still inside the one-minute retry delay
    cache.invalidate()
    assert cache.get().payload == {"version": 2}
    assert build.calls == 3


def test_the_ttl_starts_again_after_an_invalidated_rebuild():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=5)
    cache.invalidate()
    cache.get()  # rebuilt at +5 minutes
    clock.advance(minutes=14, seconds=59)
    cache.get()
    assert build.calls == 2  # still fresh
    clock.advance(seconds=1)
    cache.get()
    assert build.calls == 3
