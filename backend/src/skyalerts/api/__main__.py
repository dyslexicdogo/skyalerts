"""Serve the public API: python -m skyalerts.api

Uses the built-in defaults. Settings come from environment variables (see api/env.py).
"""

import logging
from datetime import datetime, timezone

import uvicorn

from skyalerts.api.app import create_app
from skyalerts.api.builder import make_payload_builder
from skyalerts.api.cache import PayloadCache
from skyalerts.api.env import ApiConfigError, load_allowed_origins, load_server_settings
from skyalerts.config import DEFAULT_LOCATION, default_alerts
from skyalerts.service import RunResult, run_alerts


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
    except ApiConfigError as error:
        raise SystemExit(f"Configuration error: {error}") from error

    location = DEFAULT_LOCATION
    alerts = default_alerts()

    def run() -> RunResult:
        return run_alerts(location.lat, location.lon, location.tz, _now(), alerts)

    cache = PayloadCache(make_payload_builder(run, alerts, location.tz), _now)
    uvicorn.run(create_app(cache, origins), host=server.host, port=server.port)


if __name__ == "__main__":
    main()
