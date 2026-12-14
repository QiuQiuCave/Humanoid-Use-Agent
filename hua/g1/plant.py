"""MuJoCo floating plant with proprioception and 1 kHz joint PD control."""

import mujoco as mj
import numpy as np

from .arm import SUBSTEPS
from .model import ARM, BODY, FINGERS, SIDES
from .motion import pose

LEFT = [BODY.index(f"left_{part}_joint") for part in ARM]


def soles(model):
    feet = []
    for side in SIDES:
        ankle = model.body(f"{side}_ankle_roll_link").id
        sites = np.flatnonzero(
            (model.geom_bodyid == ankle)
            & (model.geom_contype != 0)
            & (model.geom_type == mj.mjtGeom.mjGEOM_SPHERE)
        )
        if len(sites) != 4:
            raise ValueError("expected four sole contacts per foot")
        feet.append(sites)
    return np.array(feet)


def heading(rotation):
    yaw = yaw_of(rotation)
    c, s = np.cos(yaw), np.sin(yaw)
    return np.array([[c, -s], [s, c]])


def yaw_of(rotation):
    return float(np.arctan2(rotation[1, 0], rotation[0, 0]))


class Floating:
    """Private plant. Torque inputs and proprioception use named motor order."""

    def __init__(self, model, initial):
        self.model, self.data = model, mj.MjData(model)
        self.record = None
        m, d = self.model, self.data
        self.pelvis = m.body("pelvis").id
        names = BODY + FINGERS
        joints = [m.joint(name).id for name in names]
        self.q, self.v = m.jnt_qposadr[joints], m.jnt_dofadr[joints]
        self.act = [m.actuator(name).id for name in names]
        self.limits = m.actuator_ctrlrange[self.act].T.copy()
        self.root = m.joint("floating_base").dofadr[0]
        d.qpos[self.q] = initial
        # Spawn with the lowest sole tangent to the floor. No pose writes after reset.
        mj.mj_fwdPosition(m, d)
        feet = soles(m)
        d.joint("floating_base").qpos[2] -= np.min(d.geom_xpos[feet, 2] - m.geom_size[feet, 0])
        mj.mj_forward(m, d)

    def sensors(self):
        m, d = self.model, self.data
        mj.mj_kinematics(m, d)
        mj.mj_comPos(m, d)
        mj.mj_comVel(m, d)
        pelvis = d.body(self.pelvis)
        velocity = np.empty(6)
        mj.mj_objectVelocity(m, d, mj.mjtObj.mjOBJ_BODY, self.pelvis, velocity, 1)
        return (
            pose(pelvis.xmat.reshape(3, 3), pelvis.xpos),
            velocity[3:],
            d.qvel[self.root + 3 : self.root + 6].copy(),
            d.qpos[self.q],
            d.qvel[self.v],
        )


class StandingPlant(Floating):
    """Same physical plant. Slew left-arm effort across the 20 inner steps."""

    def transition(self, previous, current):
        d, m = self.data, self.model
        q0, p0, d0 = previous
        q1, p1, d1 = current
        for k in range(1, SUBSTEPS + 1):
            q, v = d.qpos[self.q], d.qvel[self.v]
            tau = p1 * (q1 - q) - d1 * v
            before = p0 * (q0 - q) - d0 * v
            tau[LEFT] = before[LEFT] + (k / SUBSTEPS) * (tau[LEFT] - before[LEFT])
            d.ctrl[self.act] = np.clip(tau, *self.limits)
            mj.mj_step(m, d)
            if self.record is not None:
                self.record(d.ctrl.copy(), d.qpos.copy(), d.qvel.copy())
        if not np.isfinite(d.qpos).all() or np.any(d.warning.number):
            raise RuntimeError("unstable standing simulation")
