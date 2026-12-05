"""Scoring engine: turn a window's measurements into a 0-100 score from configurable factors."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Factor:
    """One thing that matters for an alert, described as data so it can be stored and edited.

    name: the measurement it reads (for example "wind_kmh").
    curve: "ramp" or "sigmoid".
    params: the curve's settings (for example {"zero_at": 30, "one_at": 10}).
    weight: how much it counts in the average. Weight 0 with no hard limits switches it off.
    hard_min / hard_max: a reading below / above these scores the whole window 0.
        A reading exactly on a limit is acceptable.
    """

    name: str
    curve: str
    params: dict
    weight: float
    hard_min: float | None = None
    hard_max: float | None = None


def score_window(measurements: Mapping[str, float], factors: Sequence[Factor]) -> float:
    """Score one window from 0 to 100.

    0 if any hard limit is broken or a needed measurement is missing; otherwise 100 times
    the weighted average of the curves. Raises ValueError for a bad configuration.
    """
    raise NotImplementedError