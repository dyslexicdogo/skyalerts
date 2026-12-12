# ADR-003: Notifications (ntfy)

Status: accepted
Date: 2026-12-02

## Context
Alerts must reach a phone at fixed times, with no message when nothing qualifies.

## Decision
Use ntfy (public ntfy.sh server, a private topic) behind a small Notifier
interface. Alerts go out only at fixed times: sun bathing at 07:00, stargazing and
aurora at 17:00. A later Android app can replace ntfy without changing the rest.

## Rejected alternatives
- Instant or live alerts (for example OVATION): need cooldowns, quiet hours and
  frequent API calls. Too complex for now.
- Email or SMS: slower to set up and less suited to testing.

## Consequences
- The forecast can change between the alert time and the actual time (a 07:00
  alert versus 16:00 weather). This is accepted.
- The ntfy server and topic come from environment variables.
- Anyone who knows the topic name can read it, so keep it unguessable.