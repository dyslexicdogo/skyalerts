"""Scoring engine: gates, hard limits, quality curves and weights. Pure functions, no I/O."""

from skyalerts.scoring.curves import ramp, sigmoid

__all__ = ["ramp", "sigmoid"]