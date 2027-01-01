# Sky alerts: handoff (2027-01-01)

## Working method
- Claude writes failing tests first (red); I read and approve; then Claude writes the code (green).
- Short-lived branches, PR to main, main always green.
- Keep replies short. Ask only for specific files or lines, not whole dumps.
- Significant design decisions get a short ADR in `docs/adr/`.

## Live setup
- Runs on the Fujitsu Esprimo Q558 (headless Debian) with Docker Compose: `loop` and `api`,
  sharing the `/data` SQLite volume. The old Panther copy is stopped. Only one loop may run,
  or every alert is sent twice.
- Public API: `https://sky.145252.xyz`, through a Cloudflare tunnel to `http://localhost:8000`.
  The tunnel's routes are set in the Cloudflare dashboard, not in this repo.
- Public site: GitHub Pages, deployed on push to `main` when `site/` changes. The API hostname
  is in both `site/config.js` and the CSP in `site/index.html`; change them together and raise
  the `?v=` numbers.
- Admin: `/admin` on the API hostname, behind Cloudflare Access. The Access application covers
  the path `admin` only, so the public API stays open. The API also checks the Access token,
  and serves no admin routes at all if the Access variables are missing.

## Environment (`.env`, chmod 600, never committed)
- `SKYALERTS_NTFY_SERVER` (full address, `https://ntfy.sh`; without `https://` the loop starts
  normally but every alert fails), `SKYALERTS_NTFY_TOPIC`, optional `SKYALERTS_NTFY_TOKEN`.
- `SKYALERTS_API_ORIGINS`: the site's origin, `https://dyslexicdogo.github.io`.
- `SKYALERTS_CF_TEAM_DOMAIN`, `SKYALERTS_CF_AUD`, `SKYALERTS_ADMIN_EMAILS`.
- Compose sets `SKYALERTS_DB_PATH`, `SKYALERTS_API_HOST` and `SKYALERTS_API_PORT`.
- After editing `.env`, run `docker compose up -d`. A plain restart does not reload it.

## Useful commands
- Deploy: `git pull && docker compose up -d --build`
- Loop log: `docker compose logs --tail 50 loop`
- Why an hour scored what it did (local time, forecast hours only):
  `docker compose exec loop python -m skyalerts.explain "YYYY-MM-DDTHH:MM"`

## Next steps
1. Atomic settings saves: a batch is validated first, then saved one key at a time. Add
   `set_many` to the store.
2. Use `AlertDefinition.considers_hour` in `alerts.py`, `explain.py` and `api/payload.py`.
   The method exists, but all three still repeat the comparison.
3. Keep a history of hourly scores. Only the latest snapshot is stored, so there is nothing
   to compare with real conditions.
4. Tune the scoring numbers against real days (needs 3).

## Known gaps
- The loop's time zone is fixed at startup; a changed location time zone needs a restart.
- The API computes live and does not read the snapshots the loop saves.
- A failed ntfy send is only logged, and the loop still reports healthy. Accepted for now.
- CI runs `ruff check` but not `ruff format --check`.
- Rate limiting on the public API (see requirements) has not been confirmed in Cloudflare.
