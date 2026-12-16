"""Operator yaw compensation for HUA-Motion's frozen walking policy."""

import math


def turn_radians(degrees: float) -> float:
    """Convert a requested signed turn to one bounded native turn.

    Measured pelvis yaw from bidirectional sweeps in standing and walking
    sequences shows two regimes. Small turns undershoot, especially to the
    right. After stepping begins, both directions end about 2° too far left.
    Intersect the fitted lines to keep the response continuous and monotone.
    The caller keeps the original target for feedback.
    """
    angle = abs(degrees)
    if not 0 < angle <= 90:
        raise ValueError("Motion turn must be nonzero and within ±90°")
    if degrees > 0:
        small = 1.4 * angle
        transition = 0.5 * angle + 3.2
        walking = angle - 1.85
    else:
        # Bound the extra rightward command even near the step transition.
        small = min(2.75 * angle, angle + 3.25)
        transition = 0.75 * angle + 4.5
        walking = angle + 2.25
    native = min(90.0, small, max(transition, walking))
    radians = math.radians(native)
    if not radians:
        raise ValueError("Turn is too small to represent in radians")
    return math.copysign(radians, degrees)
