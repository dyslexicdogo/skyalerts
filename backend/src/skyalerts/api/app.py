"""The public read-only web API: a thin layer over the payload cache.

All the decisions about what the payload contains live in payload.py and about when it is
rebuilt in cache.py; this module only turns them into HTTP responses.
"""

from collections.abc import Sequence
from typing import Protocol

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from skyalerts.api.cache import CachedPayload, PayloadUnavailable

SKY_MAX_AGE_SECONDS = 60
RETRY_AFTER_SECONDS = 60


class PayloadSource(Protocol):
    """Anything with a get() that returns the current payload: normally a PayloadCache."""

    def get(self) -> CachedPayload: ...


def create_app(
    cache: PayloadSource,
    allowed_origins: Sequence[str] = (),
    admin: APIRouter | None = None,
) -> FastAPI:
    """Build the app. Browsers may call it only from `allowed_origins` (none by default)."""
    # The automatic documentation pages are switched off: one public route needs none.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(allowed_origins),
            allow_methods=["GET"],
            allow_headers=[],
        )
    if admin is not None:
        app.include_router(admin)

    # These are plain `def`, not `async def`, on purpose: cache.get() can block while it
    # fetches forecasts, and FastAPI runs plain `def` handlers in a worker thread so one slow
    # refresh cannot freeze every other request.
    @app.get("/api/sky")
    def sky() -> JSONResponse:
        try:
            cached = cache.get()
        except PayloadUnavailable:
            return JSONResponse(
                {"detail": "Sky data is not available right now"},
                status_code=503,
                headers={"Retry-After": str(RETRY_AFTER_SECONDS), "Cache-Control": "no-store"},
            )
        headers = {
            "Cache-Control": f"public, max-age={SKY_MAX_AGE_SECONDS}",
            "X-Payload-Fetched-At": cached.fetched_at.isoformat(),
        }
        if cached.stale:
            headers["X-Payload-Stale"] = "true"
        return JSONResponse(cached.payload, headers=headers)

    # For Docker's health check. It must not touch the cache: a weather source being down is
    # not a reason to restart the container.
    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
