# Sky alerts: handoff (2026-12-08)

## Working method
- Claude writes failing tests first (red); I read and approve; then Claude writes the code (green).
- Short-lived branches, PR to main, main always green.
- Give code inline to copy/paste. Keep replies short. Ask only for specific files or lines, not whole dumps. Warn me when the chat context is getting large (free plan, tight limit).

## Stack
Python 3.12, pytest, ruff, ephem, FastAPI/uvicorn, stdlib urllib and sqlite3. No other
dependencies until first needed. Backend is in `sky-alerts/backend`.

## Done
- Sun/moon windows, scoring engine, Open-Meteo and NOAA Kp fetchers, window assembler,
  alert definitions, alert service, scheduler/loop/runner, ntfy notifier.
- Public API: `GET /api/sky`, `GET /api/health`, TTL/stale cache, ADR-0004 payload.
- `SettingsStore` (SQLite: overrides plus snapshots), `build_settings` (lenient),
  `editable.py` (strict validation).
- Admin API `api/admin.py`: GET/PUT `/admin/api/settings`, DELETE `/admin/api/settings/{key}`.
  `create_admin_router(store, invalidate, authorize)` has no defaults, so auth cannot be
  forgotten. `create_app(cache, origins, admin=router)`.
- Slice 3e: `snapshot.py` (versioned JSON of the public payload, schema_version 1),
  `wiring.py` (`load_db_path`, `load_settings`, `make_runner`),
  `make_settings_builder` in `api/builder.py`. Both `python -m skyalerts` and
  `python -m skyalerts.api` now read saved settings from `SKYALERTS_DB_PATH`
  (default `skyalerts.db`) on every run/refresh.

## Status to verify first
Admin API is on `feature/admin-api` and slice 3e on `feature/wire-settings`. Check that both
are merged to `main` and green (`pytest -q && ruff check . && ruff format --check .`).

## Next steps
1. Cloudflare Access `authorize(request)` (validate the Cf-Access-Jwt-Assertion JWT: needs
   a JWT library, the first new dependency), then mount the admin router in
   `api/__main__.py`.
2. Admin page (static, same origin as the API if possible; otherwise CORS must allow PUT/DELETE).
3. Static website: hourly score graphs from `/api/sky`, "No window in the next 3 days",
   NOAA aurora map at night only (`is_night`).
4. Docker (loop and API share one volume, same `SKYALERTS_DB_PATH`), GitHub Actions CI,
   deploy to the mini PC, then tune the placeholder scoring numbers.

## Known gaps / open decisions
- Snapshots are saved only when the loop runs (07:00, 17:00); the API still computes live
  and does not read them yet.
- The loop's schedule time zone is fixed at startup; a changed location tz needs a restart.
- Batch saves are not atomic across keys (validated first, then set one by one). A
  `set_many` on the store would fix it.
- ADR-0004 leaves open whether fetch-error text (`problems`) is exposed publicly.
- The "hour inside allowed hours" rule is duplicated (good-period finding vs payload
  scoring); unify it as a method on `AlertDefinition`.
- Housekeeping: README still says "Phase 4 / no features yet"; `docs/adr/README.md` lacks
  ADR-0004; ADR-0002/0003 are still marked "to be added by the owner".
- Env vars: `SKYALERTS_NTFY_SERVER`, `SKYALERTS_NTFY_TOPIC`, optional `SKYALERTS_NTFY_TOKEN`,
  `SKYALERTS_API_ORIGINS`, `SKYALERTS_API_HOST`, `SKYALERTS_API_PORT`, `SKYALERTS_DB_PATH`.