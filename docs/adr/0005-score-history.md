# ADR-0005: Score history

Status: accepted
Date: 2027-01-01

## Context
The scoring numbers must be tuned against real days, but only the latest snapshot is kept.
To judge new numbers we need what was forecast for past hours, and the owner's own view of
what the sky was really like.

## Decision
- After each scheduled run, the loop saves one row per forecast hour in a new SQLite table,
  `history`: run time, hour, location, readings (JSON) and scores (JSON).
- Readings are saved as well as scores, so past hours can be scored again with new numbers.
- All hours of a run are saved in one transaction. A failure is logged and never stops a
  notification, as with the snapshot.
- Rows are kept for 365 days; older rows are deleted after each save. That is about 70,000
  rows, roughly 80 MB (about 1.1 KB per row, measured on a real run).
- History is private: it is not added to the public API.
- It is read with a command first: `python -m skyalerts.history "YYYY-MM-DDTHH:MM"` shows
  how the forecast and scores for that hour changed from run to run.

## Rejected alternatives
- Scores only: smaller, but useless for trying new numbers.
- Saving on every API refresh: many near-identical rows, driven by site traffic.
- One JSON document per run: simple to write, but awkward to look up a single hour.
- Keeping everything forever: little extra value after a full year of seasons.

## Consequences
- The data is a forecast, not an observation. The last run before an hour is the closest to
  what happened, but tuning still needs the owner's rating of real days. That is a later
  decision.
- Runs happen at 07:00 and 17:00 only, and a run missed during downtime leaves a gap.
- The `/data` volume becomes worth backing up.
