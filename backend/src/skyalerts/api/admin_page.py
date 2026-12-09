"""The admin page and its script, served behind the same authorizer as the admin API."""

from collections.abc import Callable
from importlib import resources

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse

_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
}


def _read(name: str) -> str:
    return (
        resources.files("skyalerts.api")
        .joinpath("static", "admin", name)
        .read_text(encoding="utf-8")
    )


def load_admin_html() -> str:
    return _read("index.html")


def load_admin_script() -> str:
    return _read("app.js")


def load_admin_style() -> str:
    return _read("app.css")


def create_admin_page_router(
    authorize: Callable[[Request], None], html: str, script: str = "", style: str = ""
) -> APIRouter:
    router = APIRouter(dependencies=[Depends(authorize)])

    @router.get("/admin", include_in_schema=False)
    def page() -> HTMLResponse:
        return HTMLResponse(html, headers=_HEADERS)

    @router.get("/admin/app.js", include_in_schema=False)
    def app_js() -> Response:
        return Response(script, media_type="text/javascript", headers=_HEADERS)

    @router.get("/admin/app.css", include_in_schema=False)
    def app_css() -> Response:
        return Response(style, media_type="text/css", headers=_HEADERS)

    return router
