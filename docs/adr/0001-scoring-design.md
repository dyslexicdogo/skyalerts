# ADR-001: Scoring design

Status: accepted
Date: 2026-12-02

## Context
Three alerts need a score for each one-hour window that reflects how people
judge conditions. A disqualifying factor (for example, too cold) must not be
cancelled out by good values elsewhere.

## Decision
One generic scoring engine. Each factor has an optional hard limit, a quality
curve (ramp, sigmoid or trapezoid) and a weight. If any hard limit is broken
the window scores 0, otherwise the score is 100 x the weighted average of the
curves. All parameters are configuration, editable behind login.

## Rejected alternatives
- Plain weighted sum: strengths could offset a disqualifying factor.
- Product of all factors: many near-1 factors drag good hours down.

## Consequences
- Needs a test suite with worked examples.
- Parameters must be tuned against real weather.
- The three alerts differ only in configuration, not in code.
