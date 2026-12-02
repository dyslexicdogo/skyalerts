# Requirements and data model

Status: agreed in Phases 1 and 2. Change this file when a decision changes.

## Purpose

A personal, mostly static website for one configurable location. It shows
and announces good windows for sun bathing, stargazing and aurora.

## Scope (version 1)

| Priority | Requirement |
|---|---|
| Must | Status for the three alerts, for one location, over the next 3 days |
| Must | A notification when at least one window qualifies |
| Must | Only the owner can change settings and location |
| Should | Public read-only page that stays fast under bot traffic |
| Should | Adjustable limits, ranges and weights per factor |
| Could | Android app or installable web app, history of past alerts |
| Won't (v1) | Instant (live) aurora alerts, public accounts, several locations |

## Windows

- A window is one hour.
- Sun bathing: 10:00-11:00 through 16:00-17:00 by default (a setting).
- Stargazing and aurora: hourly windows from dusk to dawn. Weather is fetched
  for 4 days so the last night of the 3-day forecast, which runs into the early
  hours of day 4, is covered.

## Scoring (see ADR-001)

Each factor has an optional hard limit, a quality curve and a weight.
If any hard limit is broken, the window scores 0. Otherwise the score is
100 x the weighted average of the curves. Radiation is linear (W/m2).

| Alert | Gate | Hard limits | Quality factors |
|---|---|---|---|
| Sun bathing | Daylight | Feels-like temperature, wind, gusts, radiation, cloud | Same curves, UV index (soft, optional) |
| Stargazing | Dark enough (nautical or astronomical night) | Total cloud, fog and visibility | High cloud, humidity, dew-point spread, moon (altitude and illumination) |
| Aurora | Same as stargazing | Same, plus a minimum Kp | Same, plus Kp |

No "too hot" penalty for sun bathing.

## Notifications

- Sun bathing at 07:00, stargazing and aurora at 17:00.
- Only sent when at least one window qualifies. Silence is the default.
- Sent through ntfy behind a notifier interface (see ADR-003).

## API and site

- The API returns data suitable for graphs, a short "when to go out" text, or
  "no window in the next 3 days".
- The public site is static, reads the cached public API and draws graphs.
- At night the site shows the NOAA 30-minute aurora forecast map; by day it
  says it is daytime. The backend supplies the `is_night` flag.

## Security

- Public API: read-only, cached, rate limited at Cloudflare.
- Admin page and admin API: separate hostname, behind Cloudflare Access.

## Open items

- Sun and moon library choice.
- Exact default parameters for every factor (tune against real days).
- Minimum Kp for the aurora limit.
- Rule for "night" on the map versus the scoring darkness gate.
