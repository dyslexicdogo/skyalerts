"""Serve the public API: python -m skyalerts.api

Saved settings are read from the database at SKYALERTS_DB_PATH (default skyalerts.db), afresh
on every cache refresh. Server settings come from environment variables (see api/env.py).
"""

import logging
from datetime import datetime, timezone

import uvicorn

from skyalerts.api.access_env import load_access_settings
from skyalerts.api.assembly import build_app
from skyalerts.api.builder import make_settings_builder
from skyalerts.api.cache import PayloadCache
from skyalerts.api.env import ApiConfigError, load_allowed_origins, load_server_settings
from skyalerts.store.db import SettingsStore
from skyalerts.wiring import load_db_path


def _now() -> datetime:
    return datetime.now(timezone.utc)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        origins = load_allowed_origins()
        server = load_server_settings()
        access = load_access_settings()

    except ApiConfigError as error:
        raise SystemExit(f"Configuration error: {error}") from error

    logging.getLogger(__name__).info(
        "Admin API %s",
        "enabled (Cloudflare Access)" if access is not None else "disabled (no Access settings)",
    )

    store = SettingsStore(load_db_path())
    cache = PayloadCache(make_settings_builder(store, _now), _now)
    try:
        app = build_app(store=store, cache=cache, allowed_origins=origins, access=access)
        uvicorn.run(app, host=server.host, port=server.port)
    finally:
        store.close()


if __name__ == "__main__":
    main()
