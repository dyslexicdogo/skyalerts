"""Scoring engine: turn a window's measurements into a 0-100 score from configurable factors."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from skyalerts.scoring.curves import ramp, sigmoid

CURVES = {"ramp": ramp, "sigmoid": sigmoid}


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


def _check_configuration(factors: Sequence[Factor]) -> None:
    """Fail loudly on a broken set-up, before looking at any measurement."""
    if not factors:
        raise ValueError("at least one factor is needed")
    for factor in factors:
        if factor.curve not in CURVES:
            raise ValueError(f"unknown curve {factor.curve!r} for factor {factor.name!r}")
        if factor.weight < 0:
            raise ValueError(f"factor {factor.name!r} has a negative weight")
    if not any(factor.weight > 0 for factor in factors):
        raise ValueError("at least one factor needs a positive weight")


def _is_switched_off(factor: Factor) -> bool:
    return factor.weight == 0 and factor.hard_min is None and factor.hard_max is None


def score_window(measurements: Mapping[str, float], factors: Sequence[Factor]) -> float:
    """Score one window from 0 to 100.

    0 if any hard limit is broken or a needed measurement is missing; otherwise 100 times
    the weighted average of the curves. Raises ValueError for a bad configuration.
    """
    _check_configuration(factors)

    weighted_total = 0.0
    total_weight = 0.0
    for factor in factors:
        if _is_switched_off(factor):
            continue
        if factor.name not in measurements:
            return 0.0
        value = measurements[factor.name]
        if factor.hard_min is not None and value < factor.hard_min:
            return 0.0
        if factor.hard_max is not None and value > factor.hard_max:
            return 0.0
        weighted_total += factor.weight * CURVES[factor.curve](value, **factor.params)
        total_weight += factor.weight
    return 100.0 * weighted_total / total_weight
