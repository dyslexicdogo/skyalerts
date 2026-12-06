"""Specification of the scoring curves, written before the implementation.

A curve turns a raw measurement (degrees, km/h, per cent...) into a score
between 0.0 (useless) and 1.0 (ideal).
"""

import pytest

from skyalerts.scoring import ramp, sigmoid


@pytest.mark.parametrize(
    "x, expected",
    [(5, 0.0), (12, 0.0), (14, 0.25), (16, 0.5), (20, 1.0), (30, 1.0)],
)
def test_rising_ramp(x, expected):
    # Feels-like temperature: useless at 12 degrees or below, ideal at 20 or above.
    assert ramp(x, zero_at=12, one_at=20) == pytest.approx(expected)


@pytest.mark.parametrize(
    "x, expected",
    [(0, 1.0), (10, 1.0), (15, 0.75), (20, 0.5), (30, 0.0), (45, 0.0)],
)
def test_falling_ramp(x, expected):
    # Wind speed in km/h: ideal at 10 or below, useless at 30 or above.
    assert ramp(x, zero_at=30, one_at=10) == pytest.approx(expected)


def test_ramp_never_leaves_zero_to_one():
    for x in range(-1000, 1000, 7):
        assert 0.0 <= ramp(x, zero_at=12, one_at=20) <= 1.0


def test_rising_ramp_never_decreases():
    scores = [ramp(x / 10, zero_at=12, one_at=20) for x in range(0, 400)]
    assert scores == sorted(scores)


def test_ramp_needs_two_different_end_points():
    with pytest.raises(ValueError):
        ramp(5, zero_at=10, one_at=10)


def test_sigmoid_is_half_way_at_its_midpoint():
    assert sigmoid(60, midpoint=60, width=10) == pytest.approx(0.5)


def test_sigmoid_matches_the_logistic_formula_one_width_above_the_midpoint():
    # 1 / (1 + e^-1) = 0.7311
    assert sigmoid(70, midpoint=60, width=10) == pytest.approx(0.7311, abs=1e-4)


def test_rising_sigmoid_saturates_at_both_ends():
    assert sigmoid(10, midpoint=60, width=10) < 0.01  # five widths below
    assert sigmoid(110, midpoint=60, width=10) > 0.99  # five widths above


def test_negative_width_makes_the_sigmoid_fall():
    # Cloud cover in per cent: good when low, falling away around 60 per cent.
    assert sigmoid(10, midpoint=60, width=-10) > 0.99
    assert sigmoid(110, midpoint=60, width=-10) < 0.01
    assert sigmoid(60, midpoint=60, width=-10) == pytest.approx(0.5)


def test_sigmoid_is_symmetric_around_its_midpoint():
    for distance in (1, 5, 17, 40):
        total = sigmoid(60 + distance, 60, 10) + sigmoid(60 - distance, 60, 10)
        assert total == pytest.approx(1.0)


def test_sigmoid_copes_with_extreme_values_without_overflow():
    assert sigmoid(1e9, midpoint=0, width=1) == pytest.approx(1.0)
    assert sigmoid(-1e9, midpoint=0, width=1) == pytest.approx(0.0)


def test_sigmoid_needs_a_nonzero_width():
    with pytest.raises(ValueError):
        sigmoid(5, midpoint=5, width=0)
