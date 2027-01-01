# 0004. Public API payload

Date: 2026-12-06

## Status

Superseded by [ADR-0004: Public payload shape](0004-public-payload.md), which describes the
same payload. Kept for history.

## Context

The website needs one read-only view of the latest run: hourly scores to draw graphs, each
alert's good periods, and a clear statement when there is no window. The same data is already
produced for notifications (ADR-003), so the website should show exactly what the alerts used.

The payload will be read by a static site, cached, and possibly by other clients later, so its
shape is a contract that is expensive to change once the site depends on it.

## Decision

The backend builds the payload with a pure function, `build_public_payload(result, alerts, tz)`
in `skyalerts/api/payload.py`. It takes a `RunResult` and returns a dictionary containing only
JSON-safe values. It does not depend on a web framework, so the contract is tested without one.

To make that possible, `RunResult` carries the hourly windows it scored (`windows`, default
empty). They are empty when the weather forecast could not be fetched.

The shape:

```json
{
  "generated_at": "2026-12-07T17:00:00+00:00",
  "timezone": "Europe/London",
  "problems": [],
  "hours": [
    {
      "start": "2026-12-07T17:00:00+00:00",
      "is_night": true,
      "scores": {"sun_bathing": null, "stargazing": 71.5, "aurora": 12.0}
    }
  ],
  "alerts": {
    "stargazing": {
      "available": true,
      "minimum_score": 60,
      "summary": "Mon 21:00–23:00 (best 82)",
      "periods": [
        {
          "start": "2026-12-07T21:00:00+00:00",
          "end": "2026-12-07T23:00:00+00:00",
          "best_score": 82.4,
          "best_start": "2026-12-07T21:00:00+00:00"
        }
      ]
    }
  }
}
```

Rules:

1. **One shared timeline.** `hours` is a single list with a `scores` object per hour, keyed by
   alert name, in the order of the alert definitions. Graphs plot every alert on one x-axis.
2. **`null` means no value.** A score is `null` when the alert is unavailable (a source failed)
   or the hour is outside the alert's allowed hours (`first_hour` to `last_hour`). Graphs draw
   a gap. `alerts.<name>.available` tells the two causes apart where it matters.
3. **No window is stated in words.** An alert with nothing to report has an empty `periods`
   list and `summary` set to "No window in the next 3 days", the same text the notifications
   use. The site does not recompute it.
4. **Times are ISO 8601 with the local UTC offset**, and `timezone` names the zone. This is
   unambiguous across clock changes.
5. **Scores are rounded to one decimal place.** Scores come from the scoring engine unchanged.
6. **`is_night`** is true when the sun's altitude is below -6 degrees (civil twilight), and
   false when the altitude is missing. It decides when the website shows the NOAA aurora map.
   It is deliberately not the -12 degrees of the stargazing gate: at Inverness the sun barely
   gets below -9 degrees at midsummer, so a stricter value would never say "night". The
   threshold is a named constant (`NIGHT_SUN_ALTITUDE_DEG`).
7. **`minimum_score`** is included for each alert so a graph can draw the threshold the alert
   actually uses.

## Consequences

- The contract is covered by tests that need no network, no framework and no clock.
- The website can be built against a static example of this JSON before the API exists.
- Adding fields is safe for existing readers (for example raw measurements for tooltips).
  Renaming or removing a field, or changing the meaning of `null`, is a breaking change and
  needs a new ADR.
- The "is this hour inside the alert's allowed hours" rule is now applied in two places
  (finding good periods and scoring the timeline). They must stay in step; the planned fix is a
  single method on `AlertDefinition` used by both.
- `problems` contains the text of fetch errors and is part of the public payload. Whether
  error text should be shown publicly is undecided and will be settled when the HTTP endpoint
  is built.
- Because the stargazing and aurora gate requires the sun below -12 degrees, those alerts can
  never fire in midsummer at Inverness. That follows from the placeholder numbers and is to be
  reviewed when they are tuned.