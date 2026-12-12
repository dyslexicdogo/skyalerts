"""Explain one window's score factor by factor.

Same rules as score_window, but it never stops at the first problem: every factor is
listed with its reading, its curve quality and a status, so a 0 can be traced to a cause.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from skyalerts.scoring.engine import CURVES, Factor, _check_configuration, _is_switched_off

OK = "ok"
OFF = "off"
MISSING = "missing"
BELOW_MIN = "below_min"
ABOVE_MAX = "above_max"


@dataclass(frozen=True)
class FactorExplanation:
    name: str
    value: float | None  # the reading, or None if it was not measured
    quality: float | None  # the curve's 0..1 result, or None if off or missing
    weight: float
    status: str  # ok, off, missing, below_min or above_max


@dataclass(frozen=True)
class Explanation:
    score: float  # identical to score_window for the same input
    factors: tuple[FactorExplanation, ...]


def _explain_factor(factor: Factor, measurements: Mapping[str, float]) -> FactorExplanation:
    value = measurements.get(factor.name)
    if _is_switched_off(factor):
        return FactorExplanation(factor.name, value, None, factor.weight, OFF)
    if value is None:
        return FactorExplanation(factor.name, None, None, factor.weight, MISSING)
    quality = CURVES[factor.curve](value, **factor.params)
    if factor.hard_min is not None and value < factor.hard_min:
        status = BELOW_MIN
    elif factor.hard_max is not None and value > factor.hard_max:
        status = ABOVE_MAX
    else:
        status = OK
    return FactorExplanation(factor.name, value, quality, factor.weight, status)


def explain_window(measurements: Mapping[str, float], factors: Sequence[Factor]) -> Explanation:
    """Score one window and report every factor's reading, quality and status.

    Raises ValueError for a bad configuration, exactly like score_window.
    """
    _check_configuration(factors)
    explained = tuple(_explain_factor(factor, measurements) for factor in factors)
    if any(item.status not in (OK, OFF) for item in explained):
        return Explanation(0.0, explained)
    scored = [item for item in explained if item.status == OK]
    total_weight = sum(item.weight for item in scored)
    weighted_total = sum(item.weight * item.quality for item in scored)
    return Explanation(100.0 * weighted_total / total_weight, explained)
