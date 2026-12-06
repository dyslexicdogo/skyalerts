"""Tests for the payload cache: a TTL, stale-on-failure and a retry delay."""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from skyalerts.api.cache import PayloadCache, PayloadUnavailable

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


def make(**kwargs):
    build, clock = FakeBuild(), FakeClock()
    return PayloadCache(build, clock, **kwargs), build, clock


# --- fresh values --------------------------------------------------------------


def test_first_get_builds_and_returns_the_payload():
    cache, build, _ = make()
    got = cache.get()
    assert got.payload == {"version": 1}
    assert got.fetched_at == START
    assert got.stale is False
    assert build.calls == 1


def test_serves_the_cached_payload_within_the_ttl():
    cache, build, clock = make()
    first = cache.get()
    clock.advance(minutes=14, seconds=59)
    second = cache.get()
    assert second.payload is first.payload
    assert build.calls == 1


def test_refreshes_when_the_ttl_is_reached():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=15)
    got = cache.get()
    assert got.payload == {"version": 2}
    assert got.fetched_at == START + timedelta(minutes=15)
    assert got.stale is False
    assert build.calls == 2


def test_the_ttl_can_be_changed():
    cache, build, clock = make(ttl=timedelta(minutes=5))
    cache.get()
    clock.advance(minutes=5)
    cache.get()
    assert build.calls == 2


# --- a failing refresh -----------------------------------------------------------


def test_failed_refresh_serves_the_last_payload_marked_stale(caplog):
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=15)
    build.fail = True
    with caplog.at_level(logging.ERROR):
        got = cache.get()
    assert got.payload == {"version": 1}
    assert got.fetched_at == START
    assert got.stale is True
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


def test_failed_refresh_is_not_retried_until_the_retry_delay_has_passed():
    cache, build, clock = make()  # default retry delay: one minute
    cache.get()
    clock.advance(minutes=15)
    build.fail = True
    cache.get()
    assert build.calls == 2
    clock.advance(seconds=30)
    assert cache.get().stale is True
    assert build.calls == 2  # not asked again
    clock.advance(seconds=30)
    cache.get()
    assert build.calls == 3  # the delay is over


def test_recovers_when_the_source_comes_back():
    cache, build, clock = make()
    cache.get()
    clock.advance(minutes=15)
    build.fail = True
    cache.get()
    build.fail = False
    clock.advance(minutes=1)
    got = cache.get()
    assert got.payload == {"version": 2}
    assert got.stale is False
    assert got.fetched_at == START + timedelta(minutes=16)


def test_a_payload_older_than_max_stale_is_refused():
    cache, build, clock = make()  # default max_stale: three hours
    cache.get()
    build.fail = True
    clock.advance(hours=4)
    with pytest.raises(PayloadUnavailable):
        cache.get()


def test_a_stale_payload_that_ages_out_during_the_retry_delay_is_refused():
    cache, build, clock = make(
        ttl=timedelta(minutes=15),
        max_stale=timedelta(minutes=17),
        retry_delay=timedelta(minutes=5),
    )
    cache.get()
    clock.advance(minutes=15)
    build.fail = True
    assert cache.get().stale is True  # 15 minutes old: still allowed
    clock.advance(minutes=3)  # 18 minutes old, still inside the retry delay
    with pytest.raises(PayloadUnavailable):
        cache.get()
    assert build.calls == 2  # and the source was not asked again


# --- nothing cached yet ------------------------------------------------------------


def test_first_build_failure_raises_unavailable_with_the_cause():
    cache, build, _ = make()
    build.fail = True
    with pytest.raises(PayloadUnavailable) as info:
        cache.get()
    assert isinstance(info.value.__cause__, RuntimeError)


def test_first_build_failure_is_not_retried_until_the_retry_delay_has_passed():
    cache, build, clock = make()
    build.fail = True
    with pytest.raises(PayloadUnavailable):
        cache.get()
    clock.advance(seconds=30)
    with pytest.raises(PayloadUnavailable):
        cache.get()
    assert build.calls == 1
    build.fail = False
    clock.advance(seconds=30)
    assert cache.get().payload == {"version": 1}
    assert build.calls == 2
