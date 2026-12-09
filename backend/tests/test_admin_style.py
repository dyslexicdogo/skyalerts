"""The admin stylesheet: served at /admin/app.css behind the same authorizer, like the page."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from skyalerts.api.admin_page import create_admin_page_router, load_admin_style

HTML = "<!doctype html><title>t</title>"
CSS = "body { margin: 0; }"


def _allow(request: Request) -> None:
    return None


def _deny(request: Request) -> None:
    raise HTTPException(status_code=401)


def _client(authorize):
    app = FastAPI()
    app.include_router(create_admin_page_router(authorize, HTML, "", CSS))
    return TestClient(app)


def test_stylesheet_is_served_as_css_and_never_cached():
    response = _client(_allow).get("/admin/app.css")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.text == CSS


def test_stylesheet_is_refused_without_authorisation():
    response = _client(_deny).get("/admin/app.css")
    assert response.status_code == 401
    assert CSS not in response.text


def test_stylesheet_is_not_in_the_api_schema():
    assert "/admin/app.css" not in _client(_allow).get("/openapi.json").text


def test_packaged_stylesheet_exists_and_has_no_remote_urls():
    css = load_admin_style()
    assert css.strip()
    assert "url(" not in css and "@import" not in css
