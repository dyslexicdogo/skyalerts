# sky-alerts

A personal website with three alerts for one location:

- **Sun bathing** windows (daytime), briefing at 7am
- **Stargazing** windows (dark, clear sky), briefing at 5pm
- **Aurora** windows (stargazing conditions plus Kp), briefing at 5pm

An alert is only sent when at least one one-hour window scores well enough.
Full scope and decisions: [docs/requirements.md](docs/requirements.md),
[docs/architecture.md](docs/architecture.md) and [docs/adr/](docs/adr/).

## Status

Phase 4 (project setup). No features yet, only the skeleton.

## Layout

| Folder | Purpose |
|---|---|
| `backend/` | Python service: fetch, score, store, notify, API |
| `site/` | Public static site (GitHub Pages) |
| `admin/` | Admin page for settings (behind Cloudflare login) |
| `docs/` | Requirements, architecture diagrams, decision records |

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
