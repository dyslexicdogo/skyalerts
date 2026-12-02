"""Quality curves: turn a raw measurement into a score from 0.0 (useless) to 1.0 (ideal)."""


def ramp(x: float, zero_at: float, one_at: float) -> float:
    """Straight-line score: 0.0 at `zero_at`, 1.0 at `one_at`, flat beyond both ends.

    Works for rising factors (zero_at < one_at, e.g. radiation) and falling ones
    (zero_at > one_at, e.g. wind). The two end points must differ.
    """
    raise NotImplementedError


def sigmoid(x: float, midpoint: float, width: float) -> float:
    """Smooth S-shaped score: 0.5 at `midpoint`, saturating towards 0.0 and 1.0.

    A positive `width` rises with x; a negative `width` falls. A smaller |width| is a
    sharper transition. `width` must not be zero.
    """
    raise NotImplementedError