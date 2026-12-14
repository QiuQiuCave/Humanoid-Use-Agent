"""G1 fixed-base arm control. The controller owns only an empty kinematic model."""

import mujoco as mj
import numpy as np

from .model import ARM, BODY, DT, FINGERS, OPEN_M, SIDES, reset_pose, slide
from .motion import (
    Gate,
    Rejected,
    describe,
    interpolate,
    pose,
    require,
    rotation_vector,
)

SUBSTEPS = round(1 / (50 * DT))
MAX_ARM_RATE_RAD_S = 3.5
MAX_ARM_STEP_RAD = MAX_ARM_RATE_RAD_S / 50  # Per joint, per 20 ms update.
# Avoid numerical contact between exactly coincident box faces at full closure.
# Leave 25 micrometres per slide inside the mechanical limit.
CLOSE_M = 0.00005


def frame(body):
    return pose(body.xmat.reshape(3, 3), body.xpos)


class ArmSamples(list):
    """One segment of 50 Hz references and its controller-only diagnostics."""

    def __init__(self, limit=None, *, stage="preflight"):
        super().__init__()
        self.stage = stage
        self.info = {}
        self.last_clipped = False
        if limit:
            # IK may encounter another joint limit later in this same segment.
            self.info.update(status="saturated", reason=limit, tcp_limit=limit)

    def limit(self, old, value, names):
        """Bound each reference independently. Never stretch the segment clock."""
        delta = value - old
        i = int(np.argmax(abs(delta)))
        peak = float(abs(delta[i]))
        if peak <= MAX_ARM_STEP_RAD:
            return value
        self.last_clipped = True
        if 50 * peak > self.info.get("peak_requested_rad_s", 0):
            self.info.update(
                status="saturated",
                reason="joint_velocity_limit",
                joint=names[i],
                joint_limit_stage=self.stage,
                peak_requested_rad_s=50 * peak,
                limit_rad_s=MAX_ARM_RATE_RAD_S,
            )
        return np.clip(value, old - MAX_ARM_STEP_RAD, old + MAX_ARM_STEP_RAD)


class ArmIK:
    """Damped 6D Jacobian at the pad center. Solve in private scratch data."""

    def __init__(self, model, hand, *, check_self_collision=True):
        self.m = model
        self.check_self_collision = check_self_collision
        self.d = mj.MjData(model)
        self.site = model.site(f"{hand}_tcp").id
        self.names = [f"{hand}_{part}_joint" for part in ARM]
        joints = [model.joint(name).id for name in self.names]
        self.q = model.jnt_qposadr[joints]
        self.v = model.jnt_dofadr[joints]
        lo, hi = model.jnt_range[joints].T
        self.lo, self.hi = lo + 0.015, hi - 0.015
        self.jac = np.empty((6, model.nv))

    def solve(self, target):
        m, d = self.m, self.d
        for _ in range(35):
            mj.mj_fwdPosition(m, d)
            actual = frame(d.site(self.site))
            dp = target[:3, 3] - actual[:3, 3]
            dr = rotation_vector(target[:3, :3] @ actual[:3, :3].T)
            if np.linalg.norm(dp) < 0.00015 and np.linalg.norm(dr) < 0.001:
                return
            mj.mj_jacSite(m, d, self.jac[:3], self.jac[3:], self.site)
            jac = self.jac[:, self.v]
            jac[3:] *= 0.18  # orientation weight, m/rad
            step = jac.T @ np.linalg.solve(jac @ jac.T + 0.009**2 * np.eye(6), np.r_[dp, 0.18 * dr])
            q = d.qpos[self.q] + np.clip(step, -0.075, 0.075)
            d.qpos[self.q] = np.clip(q, self.lo, self.hi)
        raise Rejected("unreachable")

    def step(self, target, samples):
        """Seed the next IK solve from the reachable reference, never a skipped pose."""
        samples.last_clipped = False
        old = self.d.qpos[self.q]
        self.solve(target)
        value = samples.limit(old, self.d.qpos[self.q], self.names)
        if samples.last_clipped:
            self.d.qpos[self.q] = value
            if self.check_self_collision:
                mj.mj_fwdPosition(self.m, self.d)
        if self.check_self_collision:
            require(all(c.dist >= -0.0001 for c in self.d.contact), "collision")
        return value

    def path(self, initial, reference, fingers, base, actions):
        """Plan at the requested cadence, returning the reached prefix on saturation."""
        m, d = self.m, self.d
        d.qpos[:] = initial
        mj.mj_fwdPosition(m, d)
        start = frame(d.site(self.site))
        segments = []
        for action in actions:
            goal = base @ action.tcp
            current = d.qpos[fingers].copy()
            # Preserve closing effort if contact keeps the pads apart. Use
            # measured slides for self-collision checks, commanded slides for PD.
            command = reference[fingers]
            goal_slide = slide(CLOSE_M if action.grip else OPEN_M)
            # A blocked close keeps the measured aperture through the entire
            # carry sweep. The motor reference still exerts closing effort.
            carrying = action.grip and np.allclose(command, goal_slide, atol=1e-8)
            initial_offset = reference[self.q] - d.qpos[self.q]
            points = ArmSamples(action.limit)
            for k in range(1, action.ticks + 1):
                t = min(1.0, k / (action.ticks * 0.8))
                u = t * t * (3 - 2 * t)
                d.qpos[fingers] = current if carrying else current + (goal_slide - current) * u
                try:
                    actual = self.step(interpolate(start, goal, t), points)
                    point = reference.copy()
                    # Blend away the tracking error while respecting the same
                    # per-tick bound at the actual servo command.
                    prior = points[-1] if points else reference
                    point[self.q] = points.limit(
                        prior[self.q], actual + (1 - u) * initial_offset, self.names
                    )
                    require(
                        np.all((point[self.q] >= self.lo) & (point[self.q] <= self.hi)),
                        "unreachable",
                    )
                    if (
                        self.check_self_collision
                        and np.max(np.abs(point[self.q] - actual)) > 0.0001
                    ):
                        d.qpos[self.q] = point[self.q]
                        mj.mj_fwdPosition(m, d)
                        require(all(c.dist >= -0.0001 for c in d.contact), "collision")
                        d.qpos[self.q] = actual
                except Rejected as exc:
                    if not points or not points.info:
                        raise
                    # Reaching a hard limit after rate saturation should not
                    # discard earlier samples or chain an unearned grasp.
                    points.info.update(status="partial", reason=str(exc))
                    break
                point[fingers] = command + (goal_slide - command) * u
                points.append(point)
            segments.append((action, points))
            # A transient limit may have caught up during the endpoint hold.
            # A final clipped reference cannot authorize a following grip change.
            if len(points) < action.ticks or points.last_clipped or action.limit:
                break
            start, reference = goal, points[-1]
        return segments


class G1:
    """One selected 7-axis arm. The other arm holds its ready posture."""

    def __init__(self, model, hand, *, check_self_collision=True):
        if hand not in SIDES:
            raise ValueError("unknown arm")
        # A table or rack can have no joints. Keep even fixed environment
        # geometry out of the IK collision pass. Only the visual floor is allowed.
        world = model.geom_bodyid == 0
        if (
            model.nq != model.nv
            or model.nv != model.nu
            or np.any(model.body_rootid[1:] != model.body("pelvis").id)
            or np.any(model.geom_type[world] != mj.mjtGeom.mjGEOM_PLANE)
            or np.any(model.geom_contype[world] | model.geom_conaffinity[world])
            or {j.name for j in map(model.joint, range(model.njnt))} != set(BODY + FINGERS)
        ):
            raise ValueError("expected a robot-only G1 mode 15 model")
        self.m, self.d = model, mj.MjData(model)
        self.hand = hand
        self.gate = Gate(saturate=True)
        self.ik = ArmIK(model, hand, check_self_collision=check_self_collision)
        self.grip, self.previous = 0, []
        self.body = [model.joint(name).id for name in BODY]
        links = [model.body(f"{hand}_{part}_link") for part in ARM]
        self.shoulder = links[0].id
        # Conservative geometric upper bound, not a reachability decision.
        self.chain_m = float(sum(np.linalg.norm(link.pos) for link in links[1:]))
        self.jaws = {
            side: [model.joint(f"{side}_dex1_finger_joint_{i}").id for i in (1, 2)]
            for side in SIDES
        }
        self.kp, self.kd = np.full(model.nv, 600.0), np.full(model.nv, 38.0)
        for side in SIDES:
            for part in ARM:
                j = model.joint(f"{side}_{part}_joint").id
                self.kp[j], self.kd[j] = (145, 3.4) if "wrist" in part else (350, 16)
            self.kp[self.jaws[side]], self.kd[self.jaws[side]] = 2600, 33
        self.ref = reset_pose(model)
        self.d.qpos[:] = self.ref
        mj.mj_forward(model, self.d)

    def base(self):
        return frame(self.d.body("pelvis"))

    def tcp(self):
        return frame(self.d.site(f"{self.hand}_tcp"))

    def opening(self, side):
        # Use measured slides. A close command alone says nothing about grasp success.
        return float(self.d.qpos[self.jaws[side]].sum() - 2 * slide(0))

    def state(self, version, base, cameras):
        tcp = self.tcp()
        wrist = frame(self.d.body(f"{self.hand}_wrist_yaw_link"))
        shoulder = np.linalg.inv(base) @ frame(self.d.body(self.shoulder))
        return {
            "state_version": version,
            "mode": "operate",
            "cameras": cameras,
            "tcp": describe(np.linalg.inv(base) @ tcp),
            "T_wrist_tcp": (np.linalg.inv(wrist) @ tcp).tolist(),
            "arm_geometry": {
                "shoulder_xyz_m": shoulder[:3, 3].tolist(),
                "shoulder_wrist_upper_bound_m": self.chain_m,
                "tcp_origin": "midpoint_between_pad_centers",
                "approach_axis_tcp": [1, 0, 0],
                "aperture_axis_tcp": [0, 1, 0],
            },
            "grip": {s: self.grip if s == self.hand else 0 for s in SIDES},
            "opening_m": {s: self.opening(s) for s in SIDES},
            "joint_names": list(BODY),
            "joints_rad": self.d.qpos[self.body].tolist(),
            "limits_rad": self.m.jnt_range[self.body].tolist(),
            "previous": self.previous.copy(),
        }

    def prepare(self, packet, version, base):
        actions = self.gate.validate(
            packet,
            version,
            np.linalg.inv(base) @ self.tcp(),
            self.grip,
            workspace=None,
            hand=self.hand,
        )
        return self.ik.path(self.d.qpos, self.ref, self.jaws[self.hand], base, actions)
