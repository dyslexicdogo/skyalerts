# sky-alerts

A personal website with three alerts for one location:

- **Sun bathing** windows (daytime), briefing at 7am
- **Stargazing** windows (dark, clear sky), briefing at 5pm
- **Aurora** windows (stargazing conditions plus Kp), briefing at 5pm

An alert is only sent when at least one one-hour window scores well enough.
Full scope and decisions: [docs/requirements.md](docs/requirements.md),
[docs/architecture.md](docs/architecture.md) and [docs/adr/](docs/adr/).

## Status

Working end to end and deployed.

- **Backend**: fetches Open-Meteo weather and the Kp forecast, computes sun and moon
  positions locally (ephem), scores each one-hour window, and merges good windows into
  periods.
- **Scheduler**: sun bathing at 07:00, stargazing and aurora at 17:00. An alert is sent
  through ntfy only when at least one window qualifies. No catch-up after downtime.
- **Public API**: `GET /api/sky` (cached, stale on failure) and `GET /api/health`.
  The payload shape is in [ADR-0004](docs/adr/0004-public-payload.md).
- **Public site**: static page on GitHub Pages, with score charts, best-window shading,
  a hover/tap readout, and a night-only NOAA aurora map.
- **Admin**: settings overrides stored in SQLite, edited on `/admin`, served by the API
  and protected by Cloudflare Access (fails closed if Access is not configured).
- **Health**: the loop writes a snapshot after each run. The compose healthcheck and an
  in-loop watchdog restart the loop if the snapshot goes stale (more than 16 hours old).
- **Deploy**: Docker compose (loop and API from one image, shared `/data` volume) on a
  mini PC behind a Cloudflare tunnel. CI runs ruff and pytest.

Next steps and known gaps: [docs/HANDOFF.md](docs/HANDOFF.md).

## Layout

| Folder | Purpose |
|---|---|
| `backend/src/skyalerts/` | Python package: fetch, score, store, notify, scheduler, API, health |
| `backend/tests/` | Test suite (test-first) |
| `site/` | Public static site (GitHub Pages) |
| `docs/` | Requirements, architecture diagrams, decision records |

The admin page lives in `backend/src/skyalerts/api/static/admin/`.

## Deploy

- API and loop: on the server, `git pull && docker compose up -d --build`.
- Site: GitHub Pages deploys on push to `main`.

## Getting started (backend)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "backend[dev]"
cd backend
pytest        # run the tests
ruff check .  # lint
```

## Working rules

- `main` always works: tests pass and it can be deployed.
- Every change happens on a short-lived branch (`feature/...`, `fix/...`, `docs/...`),
  then is merged into `main` through a pull request, even working alone.
- Commit messages: a short imperative summary, e.g. `Add moon illumination calculation`.
- Add a dependency only at the moment the code first needs it.
- Every significant design decision gets a short record in `docs/adr/`.
