"""Shape operator wrist requests using public proprioception and a robot-only fixture."""

import math
from functools import cache

import mujoco as mj
import numpy as np

from . import motion
from .arm import MAX_ARM_STEP_RAD, ArmIK, frame
from .model import BODY, fixture


@cache
def _geometry():
    # Cache only immutable geometry. Each proposal gets private IK scratch data.
    model = fixture().compile()
    addresses = [model.joint(name).qposadr[0] for name in BODY]
    pair = {model.body(name).id for name in ("left_shoulder_roll_link", "torso_link")}
    return model, addresses, pair


def wrist_ticks(start, end, observation):
    """Keep the requested pose. A native rejection or partial move still takes precedence."""
    length, angle = motion.distance(start, end)
    seconds = max(length / motion.TCP_MPS, angle / motion.TCP_RAD_S)
    # Mobile.execute uses smoothstep (maximum slope 1.5) in the first 80% of a segment.
    ticks = min(250, max(10, math.ceil(seconds * 50 * 1.5 / 0.8 - 1e-9)))
    if "joints_rad" not in observation or motion.within_hold(length, angle):
        return ticks

    model, addresses, pair = _geometry()
    ik = ArmIK(model, "left")
    d = ik.d
    d.qpos[addresses] = observation["joints_rad"]
    mj.mj_fwdPosition(model, d)
    base = frame(d.body("pelvis"))

    def clearance():
        return min(
            (c.dist for c in d.contact if set(model.geom_bodyid[c.geom]) == pair),
            default=0.0,
        )

    # A measured starting pose may already be in contact. Permit retreat and use
    # the fixed-arm IK's 0.1 mm collision tolerance for additional penetration.
    minimum = clearance() - 0.0001
    peak = 0.0
    for k in range(1, math.ceil(0.8 * ticks) + 1):
        old = d.qpos[ik.q]
        try:
            ik.solve(base @ motion.interpolate(start, end, k / (0.8 * ticks)))
        except motion.Rejected:
            # Leave unreachable targets to the native gate, including prefix and grip rules.
            return ticks
        if clearance() < minimum:
            raise ValueError("Left shoulder would press into torso. Retract or move outward.")
        peak = max(peak, np.max(np.abs(d.qpos[ik.q] - old)))

    # Leave one fifth of each joint's rate budget for measured base movement.
    return min(250, max(ticks, math.ceil(ticks * peak / (0.8 * MAX_ARM_STEP_RAD))))
