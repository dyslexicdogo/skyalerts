# ADR-002: Config storage (SQLite)

Status: accepted
Date: 2026-12-02

## Context
Settings (forecast location, hard limits, ranges and weights per factor) must be
editable on the admin page and must survive a reboot of the mini PC.

## Decision
Store settings in a local SQLite database. The database holds only the owner's
saved overrides. Defaults stay in code, so an empty database still works and a
single setting can be reverted to its default.

## Rejected alternatives
- Config file edited by hand: no admin page, easy to break the syntax.
- Environment variables: need a restart and are poor for many numeric parameters.
- A hosted database: more cost and moving parts for one user.

## Consequences
- The database file must live on a persistent volume (`/data` in Docker).
- Every saved key is validated before it is written.
- The same database also holds the latest-result snapshot.