"""Short operator displacements using only the frozen actor and pelvis odometry."""

from collections import deque

import numpy as np

from .plant import heading, yaw_of


def _launch(direction, length):
    # Short constant-speed launches can initiate a stride where a slow ramp only
    # shifts weight. Blend the directional fits for diagonals. The left and right
    # launches differ because the actor starts its gait on a preferred foot.
    x, y = direction
    weights = np.square([max(x, 0), max(-x, 0), max(y, 0), max(-y, 0)])
    speed = weights @ [0.18, 0.215, 0.20, 0.23]
    ticks = weights @ [9, 12, 9, 13]
    extra_cm = max(0.0, 100 * length - 2)
    speed += min(0.05, 0.015 * extra_cm) * max(x, 0) ** 2
    speed += min(0.03, 0.01 * extra_cm) * max(y, 0) ** 2
    ticks += min(7, extra_cm * (weights @ [0.35, 0.50, 0.35, 0.80]))
    # Interpolate launch speed and pulse duration separately. At the finest
    # setting, a slower sustained forward cue is less prone to lateral sway.
    blend = np.clip((0.02 - length) / 0.015, 0.0, 1.0)
    speed += blend * (weights @ [0.15, 0.19, 0.15, 0.15] - speed)
    ticks += blend * (weights @ [9, 11, 7, 9] - ticks)
    if length < 0.01:
        fine = min(1.0, (0.01 - length) / 0.005)
        speed += fine * (weights @ [0.14, 0.18, 0.16, 0.15] - speed)
        ticks += fine * (weights @ [11, 12, 7, 9] - ticks)
    return speed * min(1.0, length / 0.005), round(ticks)


def short_move(robot, base, desired):
    """Handle one operator translation within adjust range, no retries or pose writes."""
    target = desired[:2]
    length = np.linalg.norm(target)
    if desired[2] or not 0 < length <= 0.15:
        return False
    direction = target / length
    speed, launch = _launch(direction, length)
    frame = heading(base)
    history = deque(maxlen=7)  # 120 ms of relative odometry at 50 Hz
    # Use the same 150 ticks as a native short move. Predict coasting for a
    # quarter second, then taper the correction before the zero-command hold.
    for i in range(95):
        now = robot.base()
        xy = frame.T @ (now[:2, 3] - base[:2, 3])
        local = heading(now).T @ frame
        history.append(xy)
        if i < launch:
            demand = direction * speed
        else:
            velocity = (xy - history[0]) * 50 / (len(history) - 1)
            demand = 3.5 * (target - xy - 0.25 * velocity)
            demand *= min(1.0, (95 - i) / 25)
            magnitude = np.linalg.norm(demand)
            if magnitude > speed:
                demand *= speed / magnitude
        # The uncorrected gait consistently drifts to the left during settling.
        yaw = np.clip(2 * yaw_of(local) - 0.07 * min(1.0, length / 0.005), -0.25, 0.25)
        robot.tick(np.r_[local @ demand, yaw])
    for _ in range(55):
        robot.tick(np.zeros(3))
    return True
