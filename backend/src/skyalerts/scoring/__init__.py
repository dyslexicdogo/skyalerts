"""Scoring engine: gates, hard limits, quality curves and weights. Pure functions, no I/O."""

from skyalerts.scoring.curves import ramp, sigmoid
from skyalerts.scoring.engine import Factor, score_window

__all__ = ["Factor", "ramp", "score_window", "sigmoid"]
