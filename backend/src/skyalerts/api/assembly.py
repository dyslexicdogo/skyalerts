"""Assemble the FastAPI app. The admin router exists only when Access is configured."""

from collections.abc import Callable, Sequence
from typing import Any

from fastapi import APIRouter, FastAPI

from skyalerts.api.access import make_cf_access_authorizer
from skyalerts.api.access_env import AccessSettings
from skyalerts.api.admin import create_admin_router
from skyalerts.api.admin_page import (
    create_admin_page_router,
    load_admin_html,
    load_admin_script,
    load_admin_style,
)
from skyalerts.api.app import create_app
from skyalerts.api.cache import PayloadCache
from skyalerts.api.jwks import make_jwks_key_provider
from skyalerts.store.db import SettingsStore


def build_app(
    *,
    store: SettingsStore,
    cache: PayloadCache,
    allowed_origins: Sequence[str] = (),
    access: AccessSettings | None,
    key_provider: Callable[[str], Any] | None = None,
) -> FastAPI:
    """No Access settings means no admin routes at all (fail closed)."""
    router = None
    if access is not None:
        authorize = make_cf_access_authorizer(
            team_domain=access.team_domain,
            audience=access.audience,
            key_provider=key_provider or make_jwks_key_provider(access.team_domain),
            allowed_emails=access.allowed_emails,
        )
        router = APIRouter()
        router.include_router(create_admin_router(store, cache.invalidate, authorize))
        router.include_router(
            create_admin_page_router(
                authorize, load_admin_html(), load_admin_script(), load_admin_style()
            )
        )
    return create_app(cache, allowed_origins, admin=router)
