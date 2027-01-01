# ADR-004: Public payload shape

Status: accepted (supersedes [the earlier ADR-0004 draft](0004-public-api.md))
Date: 2026-12-12

## Context
The public site is static and only displays data. It needs one small, stable JSON
document from the backend that works for charts and for a short "when to go" message.
The payload is public, so it must contain nothing private.

## Decision
`GET /api/sky` returns one JSON document built by a pure function
(`api/payload.py`, no web framework). All times are ISO 8601 in the local zone.

- `generated_at`: when the run was made.
- `timezone`: the local zone name.
- `problems`: list of fetch problems from the run.
- `hours`: one shared timeline. Each entry has `start`, `is_night` (sun below -6
  degrees, civil twilight) and `scores`, a score per alert. The score is `null`
  where the alert is unavailable or the hour is outside its allowed hours.
- `alerts`: per alert, `available`, `minimum_score`, `summary` (one line, "No window
  in the next 3 days" when there is none) and `periods`. Each period has `start`,
  `end`, `best_score` and `best_start`.

The loop saves the same payload as a snapshot wrapped with a `schema_version`
(currently 1). A snapshot that is damaged or has a different version is treated as
missing, never as an error. The API caches the payload and serves the stale copy if
a refresh fails.

## Rejected alternatives
- One list per alert: repeats the timeline and makes shared charts harder.
- Sending raw weather: the site would need to know the scoring rules.
- Strict night gate for `is_night`: at Inverness the sun barely gets below -9
  degrees at midsummer, so it would never say "night" then.

## Consequences
- The payload is the contract between backend and site. A breaking change means a
  new `schema_version` and a site update.
- `problems` is public. Keep the messages free of secrets.
- Scores are rounded to one decimal place.
- Adding a field is safe for existing readers. Renaming or removing one, or changing the
  meaning of `null`, is a breaking change.
- Stargazing and aurora need the sun below -12 degrees, so they can never fire in
  midsummer at Inverness.
