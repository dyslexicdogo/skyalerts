"""Admin router is mounted only when Cloudflare Access is configured (fail closed)."""

import pytest
from fastapi.testclient import TestClient

from skyalerts.api.access_env import AccessSettings
from skyalerts.api.assembly import build_app
from skyalerts.store.db import SettingsStore

# Set this to any existing GET route under the admin router.
ADMIN_PATH = "/admin/api/settings"

ACCESS = AccessSettings(
    team_domain="example.cloudflareaccess.com",
    audience="test-aud",
    allowed_emails=frozenset(),
)


class FakeCache:
    def __init__(self):
        self.invalidated = 0

    def invalidate(self):
        self.invalidated += 1

    def get(self):
        raise NotImplementedError  # these tests never read the payload


def _no_keys(kid):
    raise AssertionError("key provider must not be used without a token")


@pytest.fixture
def store(tmp_path):
    return SettingsStore(tmp_path / "settings.db")


def _client(store, access):
    app = build_app(
        store=store, cache=FakeCache(), allowed_origins=(), access=access, key_provider=_no_keys
    )
    return TestClient(app)


def test_without_access_settings_admin_is_not_mounted(store):
    assert _client(store, None).get(ADMIN_PATH).status_code == 404


def test_without_access_settings_public_health_still_works(store):
    assert _client(store, None).get("/api/health").status_code == 200


def test_with_access_settings_admin_rejects_request_without_token(store):
    assert _client(store, ACCESS).get(ADMIN_PATH).status_code == 401


def test_with_access_settings_public_health_needs_no_token(store):
    assert _client(store, ACCESS).get("/api/health").status_code == 200


def test_without_access_settings_admin_page_is_not_mounted(store):
    assert _client(store, None).get("/admin").status_code == 404


def test_with_access_settings_admin_page_rejects_request_without_token(store):
    assert _client(store, ACCESS).get("/admin").status_code == 401
