"""Free-pelvis HUA-Loco control. No world model or prop state enters this module."""

from collections import deque

import mujoco as mj
import numpy as np

from .arm import G1, ArmSamples
from .model import BODY, FINGERS, OPEN_M, fixture
from .motion import Rejected, describe, distance, interpolate, number, require
from .plant import LEFT, heading, yaw_of
from .session import Profile

PROFILE = Profile(
    "g1_dex1_1_mobile",
    "left",
    "parallel_jaw",
    ("turn", "forward", "adjust", "motion", "finish", "abort"),
    OPEN_M,
)


def planar(packet):
    kind = packet["type"]
    keys = {"turn": {"yaw_rad"}, "forward": {"distance_m"}, "adjust": {"dx_m", "dy_m"}}[kind]
    require(
        set(packet) == keys | {"frame", "type", "state_version"}
        and packet["frame"] == "base_at_obs",
        "frame",
    )
    if kind == "turn":
        a = number(packet["yaw_rad"])
        require(0 < abs(a) <= np.pi / 2, "turn_angle")
        return np.array([0.0, 0.0, a])
    if kind == "forward":
        x = number(packet["distance_m"])
        require(0 < x <= 0.5, "forward_distance")
        return np.array([x, 0.0, 0.0])
    xy = np.array([number(packet[k]) for k in ("dx_m", "dy_m")])
    require(0 < np.linalg.norm(xy) <= 0.15, "adjust_distance")
    return np.r_[xy, 0.0]


class ForwardBrake:
    """One positive straight segment, in the horizontal frame at observation."""

    def __init__(self, distance, ticks):
        self.distance = distance
        self.cruise = distance / (ticks / 50)
        self.history = deque(maxlen=7)  # 120 ms of pelvis odometry at 50 Hz
        self.previous = None

    def command(self, offset, *, settling):
        self.history.append(offset)
        speed = (offset - self.history[0]) * 50 / max(1, len(self.history) - 1)
        target = np.clip(2 * (self.distance - offset - 0.25 * speed), 0, self.cruise)
        if self.previous is None:
            self.previous = target
        # Limit changes after launch to 0.8 m/s². Reserve the last 0.5 s of
        # feedback for ramping down before the common 1 s zero-command hold.
        dv = 0.8 / 50
        self.previous += np.clip((0 if settling else target) - self.previous, -dv, dv)
        return self.previous


class Mobile:
    """Use the same actor at every tick, including during arm movements."""

    # Only an interactive session installs these hooks. Autonomous runs retain
    # the original command schedule and segment semantics.
    allow_tail = None
    operator_move = None

    def __init__(self, policy, sensors, transition, *, predictive_forward=True):
        self.policy, self.sensors, self.transition = policy, sensors, transition
        self.predictive_forward = predictive_forward
        # Let MuJoCo resolve physical contact in mobile simulations. A predicted
        # overlap in this robot-only IK copy must not veto the movement.
        self.r = G1(fixture().compile(), "left", check_self_collision=False)
        self.order = [self.r.m.joint(n).id for n in BODY + FINGERS]
        self.r.ref[self.order] = policy.initial
        self.r.ref[self.r.ik.q] = sensors()[3][LEFT]
        self.before = None
        self.trace = []
        self.previous = []

    def base(self):
        return self.sensors()[0]

    def sync(self, s):
        base, _, _, q, dq = s
        r = self.r
        r.d.qpos[self.order] = q
        r.d.qvel[self.order] = dq
        r.m.opt.gravity[:] = base[:3, :3].T @ [0, 0, -9.81]
        mj.mj_forward(r.m, r.d)
        return r.base() @ np.linalg.inv(base)

    def state(self, version, base, cameras):
        self.sync(self.sensors())
        return self.r.state(version, self.r.base(), cameras)

    def prepare(self, packet, version, base):
        if packet["type"] in ("turn", "forward", "adjust"):
            return planar(packet)
        self.sync(self.sensors())
        return self.r.prepare(packet, version, self.r.base())

    def tick(self, cmd, goal=None, slides=None, samples=None):
        s = self.sensors()
        to_local = self.sync(s)
        if s[0][2, 3] < 0.52 or s[0][2, 2] < 0.7:
            raise RuntimeError("lost balance")
        r = self.r
        ik = r.ik
        old = r.ref[ik.q].copy()
        if goal is not None:
            ik.d.qpos[:] = r.d.qpos
            ik.d.qpos[ik.q] = old
            if samples is None:
                samples = ArmSamples(stage="execution")
            try:
                value = ik.step(to_local @ goal, samples)
            except Rejected as exc:
                # Already actuated ticks cannot be rolled back. Stop the arm
                # and request fresh visual feedback on the next observation.
                samples.info.update(status="partial", reason=str(exc))
                return False
            r.ref[ik.q] = value
            r.ref[r.jaws["left"]] = slides
        target = self.policy.target(s, cmd, r.ref[self.order][15:])
        kp, kd = self.policy.kp.copy(), self.policy.kd.copy()
        kp[LEFT] = r.kp[ik.q]
        kd[LEFT] = r.kd[ik.q]
        target[LEFT] += (r.d.qfrc_bias[ik.v] + 25 * kd[LEFT] * (r.ref[ik.q] - old)) / kp[LEFT]
        now = (target, kp, kd)
        self.trace.append(
            (
                self.policy.lower.history.ravel().copy(),
                self.policy.lower.raw.copy(),
                cmd.copy(),
                target.copy(),
            )
        )
        self.transition(self.before or now, now)
        self.before = now
        return True

    def move(self, base, desired):
        if self.operator_move and self.operator_move(self, base, desired):
            return
        # Desired displacement originates in the action packet. Only relative
        # body odometry is used to close the loop outside the actor.
        ticks = max(
            25,
            int(np.ceil(50 * max(np.linalg.norm(desired[:2]) / 0.30, abs(desired[2]) / 0.44))),
        )
        brake = None
        if self.predictive_forward and desired[0] > 0 and not desired[1:].any():
            brake = ForwardBrake(desired[0], ticks)
        for i in range(ticks + 125):
            now = self.base()
            goal = desired * min(1, i / ticks)
            delta = heading(base).T @ (now[:2, 3] - base[:2, 3])
            local = heading(now).T @ heading(base)
            error = np.r_[goal[:2] - delta, goal[2] + yaw_of(local)]
            demand = (desired * (50 / ticks) if i < ticks else np.zeros(3)) + np.clip(
                2 * error, [-0.26, -0.26, -0.52], [0.26, 0.26, 0.52]
            )
            if brake is not None:
                demand[0] = brake.command(delta[0], settling=i >= ticks + 50)
            command = np.r_[local @ demand[:2], demand[2]]
            if i >= ticks + 75:
                command[:] = 0
            self.tick(np.clip(command, *self.policy.bounds))

    def execute(self, base, plan, request):
        self.r.previous = []
        if isinstance(plan, np.ndarray):
            self.move(base, plan)
            return
        r = self.r
        self.sync(self.sensors())
        start = np.linalg.inv(r.base()) @ r.tcp()
        for index, (action, points) in enumerate(plan):
            count = 0
            # Base motion changes the IK solution. Measure the actual clipping
            # separately from the nominal fixed-pelvis preflight.
            samples = ArmSamples(action.limit, stage="execution")
            for k, point in enumerate(points, 1):
                goal = base @ interpolate(start, action.tcp, k / (0.8 * action.ticks))
                if not self.tick(np.zeros(3), goal, point[r.jaws["left"]], samples):
                    break
                count += 1
                r.grip = action.grip
            if count == len(points) < action.ticks:
                samples.info.update(status="partial", reason=points.info["reason"])
            # Prefer measured limits over predictions. If only the nominal path
            # clipped, retain that diagnostic with its distinct preflight stage.
            info = {**points.info, **samples.info}
            to_local = self.sync(self.sensors())
            actual = np.linalg.inv(to_local @ base) @ r.tcp()
            requested = action.tcp if action.requested_tcp is None else action.requested_tcp
            length, angle = distance(actual, requested)
            r.previous.append(
                {
                    "actual": describe(actual),
                    "duration_s": count / 50,
                    "grip": r.grip,
                    "error_mm": 1000 * length,
                    "error_deg": float(np.rad2deg(angle)),
                    **info,
                }
            )
            if count < action.ticks or samples.last_clipped or action.limit:
                break
            if (
                self.allow_tail
                and index + 1 < len(plan)
                and (info.get("status") or not self.allow_tail(start, requested, actual))
            ):
                break
            start = action.tcp
