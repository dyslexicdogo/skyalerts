"""Tests for the admin API: list, save and revert settings, behind a required login check."""

import inspect
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from skyalerts.api.admin import create_admin_router
from skyalerts.api.app import create_app
from skyalerts.api.cache import CachedPayload
from skyalerts.editable import editable_defaults
from skyalerts.store.db import SettingsStore

SETTINGS = "/admin/api/settings"
MIN = "alert.stargazing.minimum_score"  # default 60
WEIGHT = "factor.stargazing.cloud_pct.weight"
HARD_MAX = "factor.stargazing.cloud_pct.hard_max"
FIRST = "alert.sun_bathing.first_hour"  # default 10
LAST = "alert.sun_bathing.last_hour"  # default 16
STALE = "factor.stargazing.renamed.weight"  # matches nothing in the defaults
LOGIN = {"x-test-user": "owner"}


class FakeCache:
    """Enough of a payload cache for the public endpoint."""

    def get(self) -> CachedPayload:
        fetched = datetime(2026, 12, 7, 12, 0, tzinfo=ZoneInfo("Europe/London"))
        return CachedPayload({"hours": [], "alerts": {}}, fetched, False)


def authorize(request: Request) -> None:
    """A stand-in for the real Cloudflare check: a header says who is calling."""
    if request.headers.get("x-test-user") != "owner":
        raise HTTPException(status_code=401, detail="Not authorised")


class Setup:
    """A real in-memory store behind the admin router, a counter standing in for the cache."""

    def __init__(self, database=":memory:"):
        self.store = SettingsStore(database)
        self.invalidations = 0
        router = create_admin_router(self.store, self.invalidate, authorize)
        app = create_app(FakeCache(), admin=router)
        self.client = TestClient(app, headers=LOGIN)
        self.anonymous = TestClient(app)

    def invalidate(self) -> None:
        self.invalidations += 1

    def put(self, changes):
        return self.client.put(SETTINGS, json={"changes": changes})


@pytest.fixture
def setup():
    setup = Setup()
    yield setup
    setup.store.close()


# --- GET --------------------------------------------------------------------------------


def test_get_returns_defaults_overrides_and_effective_values(setup):
    body = setup.client.get(SETTINGS).json()
    assert set(body) == {"defaults", "overrides", "effective", "labels"}
    assert body["defaults"] == editable_defaults()
    assert body["overrides"] == {}
    assert body["effective"] == editable_defaults()


def test_get_shows_saved_overrides_in_the_effective_values(setup):
    setup.store.set(MIN, 70)
    body = setup.client.get(SETTINGS).json()
    assert body["overrides"] == {MIN: 70}
    assert body["effective"][MIN] == 70
    assert body["defaults"][MIN] == 50


def test_stored_keys_that_match_nothing_are_listed_but_not_effective(setup):
    setup.store.set(STALE, 3)
    body = setup.client.get(SETTINGS).json()
    assert body["overrides"] == {STALE: 3}
    assert STALE not in body["effective"]


def test_admin_responses_are_not_cacheable(setup):
    assert setup.client.get(SETTINGS).headers["cache-control"] == "no-store"
    assert setup.put({MIN: 70}).headers["cache-control"] == "no-store"


# --- who may call -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", SETTINGS, None),
        ("PUT", SETTINGS, {"changes": {MIN: 70}}),
        ("DELETE", f"{SETTINGS}/{MIN}", None),
    ],
)
def test_every_admin_route_refuses_anonymous_callers(setup, method, path, body):
    setup.store.set(MIN, 65)
    response = setup.anonymous.request(method, path, json=body)
    assert response.status_code == 401
    assert setup.store.all() == {MIN: 65}
    assert setup.invalidations == 0


def test_the_public_endpoint_needs_no_login(setup):
    assert setup.anonymous.get("/api/sky").status_code == 200


def test_the_router_cannot_be_built_without_an_authorize_function():
    parameters = inspect.signature(create_admin_router).parameters
    assert list(parameters) == ["store", "invalidate", "authorize"]
    assert all(p.default is inspect.Parameter.empty for p in parameters.values())


def test_there_are_no_admin_routes_unless_a_router_is_given():
    assert TestClient(create_app(FakeCache())).get(SETTINGS).status_code == 404


def test_the_settings_route_is_not_a_place_to_post(setup):
    assert setup.client.post(SETTINGS, json={"changes": {MIN: 70}}).status_code == 405


# --- PUT: saving ----------------------------------------------------------------------------


def test_put_saves_the_changes_and_returns_the_new_state(setup):
    response = setup.put({MIN: 70, WEIGHT: 2})
    assert response.status_code == 200
    body = response.json()
    assert body["overrides"] == {MIN: 70, WEIGHT: 2}
    assert body["effective"][MIN] == 70
    assert body["effective"][WEIGHT] == 2
    assert setup.store.all() == {MIN: 70, WEIGHT: 2}


def test_put_replaces_an_earlier_value(setup):
    setup.store.set(MIN, 65)
    setup.put({MIN: 70})
    assert setup.store.get(MIN) == 70


def test_put_invalidates_the_cache_once_however_many_keys_changed(setup):
    setup.put({MIN: 70, WEIGHT: 2})
    assert setup.invalidations == 1


def test_put_saves_nothing_if_one_write_fails(tmp_path):
    path = tmp_path / "sky.db"
    setup = Setup(path)
    connection = sqlite3.connect(path)  # the database refuses the second key
    connection.execute(
        f"CREATE TRIGGER refuse BEFORE INSERT ON settings WHEN NEW.key = '{WEIGHT}' "
        "BEGIN SELECT RAISE(ABORT, 'refused'); END"
    )
    connection.commit()
    connection.close()
    with pytest.raises(sqlite3.Error):
        setup.put({MIN: 70, WEIGHT: 2})
    assert setup.store.all() == {}
    assert setup.invalidations == 0
    setup.store.close()


def test_put_can_remove_a_limit_with_null(setup):
    response = setup.put({HARD_MAX: None})
    assert response.status_code == 200
    body = response.json()
    assert body["overrides"] == {HARD_MAX: None}
    assert body["effective"][HARD_MAX] is None


# --- PUT: refusing ---------------------------------------------------------------------------


def test_a_bad_value_saves_nothing_and_names_the_key(setup):
    response = setup.put({MIN: 70, FIRST: 99})
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert [error["key"] for error in errors] == [FIRST]
    assert isinstance(errors[0]["message"], str)
    assert setup.store.all() == {}
    assert setup.invalidations == 0


def test_every_bad_key_is_reported(setup):
    response = setup.put({MIN: 500, WEIGHT: "heavy", HARD_MAX: 70})
    assert response.status_code == 422
    assert [error["key"] for error in response.json()["errors"]] == [MIN, WEIGHT]


def test_an_unknown_key_is_refused(setup):
    response = setup.put({"alert.stargazing.minimum_scor": 70})
    assert response.status_code == 422
    assert "unknown setting" in response.json()["errors"][0]["message"]
    assert setup.store.all() == {}


@pytest.mark.parametrize(
    "changes",
    [
        {FIRST: 18, LAST: 22},
        {LAST: 22, FIRST: 18},
    ],
)
def test_a_batch_is_judged_as_it_would_end_up_together(setup, changes):
    response = setup.put(changes)
    assert response.status_code == 200
    assert setup.store.all() == {FIRST: 18, LAST: 22}


def test_a_batch_that_contradicts_itself_is_refused(setup):
    response = setup.put({FIRST: 20, LAST: 12})
    assert response.status_code == 422
    assert {error["key"] for error in response.json()["errors"]} == {FIRST, LAST}
    assert setup.store.all() == {}


def test_a_change_is_checked_against_settings_already_saved(setup):
    setup.store.set(FIRST, 12)
    response = setup.put({LAST: 11})
    assert response.status_code == 422
    assert [error["key"] for error in response.json()["errors"]] == [LAST]
    assert setup.store.all() == {FIRST: 12}


@pytest.mark.parametrize("body", [{}, {"changes": {}}, {"changes": []}, {"changes": "x"}, ["x"]])
def test_a_malformed_body_is_refused(setup, body):
    response = setup.client.put(SETTINGS, json=body)
    assert response.status_code == 422
    assert setup.store.all() == {}
    assert setup.invalidations == 0


# --- DELETE ---------------------------------------------------------------------------------


def test_delete_reverts_a_setting_to_its_default(setup):
    setup.store.set(MIN, 70)
    response = setup.client.delete(f"{SETTINGS}/{MIN}")
    assert response.status_code == 200
    body = response.json()
    assert body["overrides"] == {}
    assert body["effective"][MIN] == body["defaults"][MIN] == 50
    assert setup.store.all() == {}
    assert setup.invalidations == 1


def test_deleting_a_setting_that_is_already_the_default_is_fine(setup):
    response = setup.client.delete(f"{SETTINGS}/{MIN}")
    assert response.status_code == 200
    assert setup.invalidations == 0


def test_deleting_an_unknown_key_is_a_404(setup):
    response = setup.client.delete(f"{SETTINGS}/alert.meteor.minimum_score")
    assert response.status_code == 404
    assert "unknown setting" in response.json()["detail"]


def test_a_leftover_key_from_a_renamed_factor_can_be_deleted(setup):
    setup.store.set(STALE, 3)
    response = setup.client.delete(f"{SETTINGS}/{STALE}")
    assert response.status_code == 200
    assert setup.store.all() == {}


def test_a_delete_that_would_leave_contradicting_settings_is_refused(setup):
    setup.store.set(FIRST, 18)
    setup.store.set(LAST, 20)
    response = setup.client.delete(f"{SETTINGS}/{LAST}")  # last_hour would fall back to 16
    assert response.status_code == 422
    assert [error["key"] for error in response.json()["errors"]] == [FIRST]
    assert setup.store.all() == {FIRST: 18, LAST: 20}
    assert setup.invalidations == 0
