"""Static crouch handoff for the frozen G1 walking policy. Robot state only."""

from dataclasses import dataclass, replace

import mujoco as mj
import numpy as np

from .mobile import PROFILE, Mobile
from .model import fixture
from .motion import number, require, rotation_vector
from .plant import StandingPlant
from .policy import HuaLoco
from .session import Session

MAX_DROP_M = 0.206
SQUAT = replace(PROFILE, skills=(*PROFILE.skills, "squat"))


def ease(u):
    x = np.clip(u, 0.0, 1.0)
    return x * x * (3 - 2 * x)


class Stance:
    """Ankle-anchored inverse kinematics with quasi-static feedforward.

    The anchors live in a private *kinematics* model. No constraints or forces
    are applied to the floating base or feet in the physical simulator.
    """

    def __init__(self, sensors, order):
        base, _, _, q, _ = sensors
        m = self.m = fixture().compile()
        d = self.d = mj.MjData(m)
        d.qpos[order] = q
        mj.mj_forward(m, d)
        self.jac = np.zeros((6, m.nv))
        self.gravity = base[:3, :3].T @ [0.0, 0.0, 1.0]
        self.axis = np.cross(self.gravity, [0.0, 1.0, 0.0]) * -1
        self.axis /= np.linalg.norm(self.axis)
        self.feet = [m.body(f"{side}_ankle_roll_link").id for side in ("left", "right")]
        self.feet_ref = np.asarray([d.xpos[i] for i in self.feet]).copy()
        self.rot = d.xmat[self.feet].reshape(-1, 3, 3).copy()
        self.start = q[:15].copy()
        self.work = self.start.copy()
        self.center = self.feet_ref.mean(0)
        self.com0 = (d.subtree_com[1] - self.center) @ self.axis
        self.x = 0.0
        m.opt.gravity[:] = -9.81 * self.gravity
        self.kp = np.array([430.0, 400, 250, 480, 370, 180] * 2 + [250.0, 220, 280])
        self.kd = np.array([16.0, 16, 10, 18, 13, 6] * 2 + [10.0, 10, 11])

    def reference(self, drop):
        m, d = self.m, self.d
        w = drop / MAX_DROP_M
        d.qpos[:15] = self.work
        d.qpos[12:15] = self.start[12:15] * (1 - w) + np.array([0.0, 0.0, 0.49]) * w
        com = (1 - w) * self.com0 + w * 0.026
        for _ in range(10):
            offset = self.x * self.axis - drop * self.gravity
            mj.mj_fwdPosition(m, d)
            error = com - (d.subtree_com[1] - self.center + offset) @ self.axis
            self.x += error * 1.08
            offset += error * 1.08 * self.axis
            peak = abs(error)
            for k, b in enumerate(self.feet):
                idx = slice(k * 6, k * 6 + 6)
                mj.mj_jacBody(m, d, self.jac[:3], self.jac[3:], b)
                delta = np.r_[
                    self.feet_ref[k] - offset - d.xpos[b],
                    rotation_vector(self.rot[k] @ d.xmat[b].reshape(3, 3).T),
                ]
                d.qpos[idx] += np.clip(np.linalg.solve(self.jac[:, idx], delta), -0.09, 0.09)
                peak = max(peak, np.linalg.norm(delta))
            if peak < 1.0e-5:
                break
        mj.mj_forward(m, d)
        require(peak < 0.0001, "unreachable")
        require(
            np.all((m.jnt_range[:15, 0] <= d.qpos[:15]) & (d.qpos[:15] <= m.jnt_range[:15, 1])),
            "unreachable",
        )
        self.work = d.qpos[:15].copy()
        tau = d.qfrc_bias[:15].copy()
        for b in self.feet:
            p = d.xpos[b] + com * self.axis
            mj.mj_jac(m, d, self.jac[:3], None, p, b)
            tau -= 9.81 * m.body_subtreemass[1] * 0.5 * (self.gravity @ self.jac[:3, :15])
        return self.work.copy(), tau


class SquatPolicy(HuaLoco):
    stance = None
    blend = 0.0
    ref = None

    def target(self, sensors, command, upper=None):
        t = super().target(sensors, command, upper)
        if self.stance is not None:
            a = self.blend
            kp, kd, ref = self.ref
            p, d = self.gains
            self.kp[:15] = a * kp + (1 - a) * p
            self.kd[:15] = a * kd + (1 - a) * d
            t[:15] = ((1 - a) * p * t[:15] + a * kp * ref) / self.kp[:15]
        return t


@dataclass
class SquatPlan:
    drop: float
    stance: Stance
    initial: tuple | None
    path: list


class SquatMobile(Mobile):
    drop = 0.0

    def prepare(self, packet, version, base):
        if packet["type"] == "squat":
            require(set(packet) == {"type", "state_version", "drop_m"}, "format")
            drop = number(packet["drop_m"])
            require(0 <= drop <= MAX_DROP_M, "squat_depth")
            require(self.drop != drop, "duplicate")
            sensors = self.sensors()
            r = self.policy.stance or Stance(sensors, self.order)
            # Simulate physical contacts in the plant. Only solve the stance
            # kinematics here, with no predictive body-damage veto.
            old_state = r.work, r.x
            initial = None
            path = []
            try:
                if not self.drop:
                    home, tau = r.reference(0.0)
                    initial = (r.kp, r.kd, home + tau / r.kp)
                ticks = round(100 * abs(drop - self.drop) / MAX_DROP_M) + 10
                for i in range(1, ticks + 1):
                    depth = self.drop + (drop - self.drop) * ease(i / ticks)
                    q, tau = r.reference(depth)
                    path.append((r.kp, r.kd, q + tau / r.kp))
            except Exception:
                r.work, r.x = old_state
                raise
            return SquatPlan(drop, r, initial, path)
        if packet["type"] in ("forward", "adjust", "turn"):
            require(not self.drop, "wrong_mode")
        return super().prepare(packet, version, base)

    def execute(self, base, plan, request):
        if not isinstance(plan, SquatPlan):
            return super().execute(base, plan, request)
        self.r.previous = []
        p = self.policy
        if plan.initial is not None:
            p.stance = plan.stance
            p.gains = p.kp[:15].copy(), p.kd[:15].copy()
            p.ref = plan.initial
            for i in range(1, 26):
                p.blend = ease(i / 25)
                self.tick(np.zeros(3))
        for reference in plan.path:
            p.ref = reference
            self.tick(np.zeros(3))
        if not plan.drop:
            for i in range(1, 26):
                p.blend = 1 - ease(i / 25)
                self.tick(np.zeros(3))
            p.stance = None
        self.drop = plan.drop
        for _ in range(40):
            self.tick(np.zeros(3))


def open_squat(model, folder, *, predictive_forward=True):
    policy = SquatPolicy(folder)
    plant = StandingPlant(model, policy.initial)
    robot = SquatMobile(
        policy, plant.sensors, plant.transition, predictive_forward=predictive_forward
    )
    return Session(SQUAT, robot, plant)
