"""Tests for the public endpoint, using FastAPI's test client (no real server or port)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from skyalerts.api.app import create_app
from skyalerts.api.cache import CachedPayload, PayloadUnavailable

LONDON = ZoneInfo("Europe/London")
FETCHED = datetime(2026, 12, 7, 12, 0, tzinfo=LONDON)
PAYLOAD = {
    "generated_at": "2026-12-07T12:00:00+00:00",
    "timezone": "Europe/London",
    "problems": [],
    "hours": [],
    "alerts": {},
}
SITE = "https://sky.example.com"


class FakeCache:
    """Stands in for PayloadCache: hands out a canned payload or raises."""

    def __init__(self, stale: bool = False, error: Exception | None = None):
        self.stale = stale
        self.error = error
        self.calls = 0

    def get(self) -> CachedPayload:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return CachedPayload(PAYLOAD, FETCHED, self.stale)


def client(cache: FakeCache | None = None, **kwargs) -> TestClient:
    return TestClient(create_app(cache or FakeCache(), **kwargs))


# --- GET /api/sky -----------------------------------------------------------------


def test_sky_returns_the_payload_as_json():
    response = client().get("/api/sky")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == PAYLOAD


def test_sky_asks_the_cache_on_every_request():
    cache = FakeCache()
    http = client(cache)
    http.get("/api/sky")
    http.get("/api/sky")
    assert cache.calls == 2  # the cache decides when to rebuild, not the endpoint


def test_sky_can_be_cached_publicly_for_a_minute_and_reports_when_it_was_built():
    response = client().get("/api/sky")
    assert response.headers["cache-control"] == "public, max-age=60"
    assert response.headers["x-payload-fetched-at"] == FETCHED.isoformat()


def test_a_fresh_payload_has_no_stale_header():
    assert "x-payload-stale" not in client(FakeCache(stale=False)).get("/api/sky").headers


def test_a_stale_payload_is_marked_stale():
    response = client(FakeCache(stale=True)).get("/api/sky")
    assert response.status_code == 200
    assert response.headers["x-payload-stale"] == "true"


def test_unavailable_data_is_a_503_that_is_not_cached():
    response = client(FakeCache(error=PayloadUnavailable("nothing yet"))).get("/api/sky")
    assert response.status_code == 503
    assert response.json() == {"detail": "Sky data is not available right now"}
    assert response.headers["retry-after"] == "60"
    assert response.headers["cache-control"] == "no-store"


def test_the_endpoint_is_read_only():
    assert client().post("/api/sky").status_code == 405


# --- GET /api/health ----------------------------------------------------------------


def test_health_is_ok_and_does_not_touch_the_cache():
    cache = FakeCache()
    response = client(cache).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert cache.calls == 0


def test_health_stays_ok_when_the_data_is_unavailable():
    cache = FakeCache(error=PayloadUnavailable("down"))
    assert client(cache).get("/api/health").status_code == 200


# --- no automatic documentation --------------------------------------------------------


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_automatic_documentation_is_switched_off(path):
    assert client().get(path).status_code == 404


# --- CORS ------------------------------------------------------------------------------


def test_a_listed_origin_is_allowed():
    response = client(allowed_origins=(SITE,)).get("/api/sky", headers={"Origin": SITE})
    assert response.headers["access-control-allow-origin"] == SITE


def test_an_unlisted_origin_is_not_allowed():
    response = client(allowed_origins=(SITE,)).get(
        "/api/sky", headers={"Origin": "https://evil.example.com"}
    )
    assert "access-control-allow-origin" not in response.headers


def test_no_origin_is_allowed_unless_configured():
    response = client().get("/api/sky", headers={"Origin": SITE})
    assert "access-control-allow-origin" not in response.headers
