"""The admin page: one HTML document served at /admin behind the same authorizer."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from skyalerts.api.admin_page import create_admin_page_router, load_admin_html, load_admin_script

HTML = "<!doctype html><title>Sky alerts admin</title><p>hello</p>"


def _allow(request: Request) -> None:
    return None


def _deny(request: Request) -> None:
    raise HTTPException(status_code=401)


def _client(authorize):
    app = FastAPI()
    app.include_router(create_admin_page_router(authorize, HTML))
    return TestClient(app)


def test_authorised_request_gets_the_page():
    response = _client(_allow).get("/admin")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == HTML


def test_page_is_never_cached():
    assert "no-store" in _client(_allow).get("/admin").headers["cache-control"]


def test_page_restricts_where_scripts_and_requests_can_go():
    csp = _client(_allow).get("/admin").headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp


def test_unauthorised_request_is_refused_and_gets_no_html():
    response = _client(_deny).get("/admin")
    assert response.status_code == 401
    assert "hello" not in response.text


def test_page_is_read_only():
    assert _client(_allow).post("/admin").status_code == 405


def test_bundled_page_is_a_real_document_that_calls_the_admin_api():
    html = load_admin_html()
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert "/admin/api/" in html


SCRIPT = "document.title = 'x';"


def _client(authorize):
    app = FastAPI()
    app.include_router(create_admin_page_router(authorize, HTML, SCRIPT))
    return TestClient(app)


def test_script_is_served_as_javascript_and_never_cached():
    response = _client(_allow).get("/admin/app.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "no-store" in response.headers["cache-control"]
    assert response.text == SCRIPT


def test_script_is_refused_without_authorisation():
    response = _client(_deny).get("/admin/app.js")
    assert response.status_code == 401
    assert SCRIPT not in response.text


def test_bundled_script_is_not_empty():
    assert load_admin_script().strip()
