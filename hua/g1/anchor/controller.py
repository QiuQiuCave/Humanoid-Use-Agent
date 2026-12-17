"""Free-base G1 plant driven by HUA-5P requests at 50 Hz."""

import json

import numpy as np
from scipy.spatial.transform import Rotation as R

from ..arm import CLOSE_M
from ..assets import POLICY_REL, assets_root
from ..kitchen import kitchen
from ..model import CLOSED_SLIDE_M, OPEN_M, slide
from ..plant import StandingPlant
from .bridge import LINKS
from .five_point import FLOOR_Z, HZ, Frame, Path, packet, quat, rot, tcp


class FivePointPlant:
    def __init__(self, controller, model=None, viewer=None):
        self.controller = controller
        self.viewer = viewer
        # Use only the kitchen reset and Dex gains. No locomotion weights.
        cfg = json.loads((assets_root() / POLICY_REL / "config.json").read_bytes())
        ext = cfg["external"]
        self.plant = StandingPlant(
            kitchen() if model is None else model, cfg["default"] + ext["default"]
        )
        self.kp = np.r_[controller.kp, ext["kp"][-4:]]
        self.kd = np.r_[controller.kd, ext["kd"][-4:]]
        self.data = self.plant.data
        self.origin = np.r_[self.data.joint("floating_base").qpos[:2], 0.0]
        self.ref = self.read()
        self.ref[3:, 2:] = [FLOOR_Z, 1.0, 0.0, 0.0, 0.0]
        self.prev = self.ref.copy()
        self.before = None
        self.grip = 0
        self.left_slide = slide(OPEN_M)
        self.adjust = np.zeros((2, 6))
        self.torques = []
        self.states = [self.data.qpos.copy()]
        self.velocities = [self.data.qvel.copy()]
        self.plant.record = self.record
        self.logs = []
        self.ticks = 0

    def record(self, ctrl, qpos, qvel):
        self.torques.append(ctrl)
        self.states.append(qpos)
        self.velocities.append(qvel)
        if self.viewer and len(self.torques) % 20 == 0:
            self.viewer.tick(len(self.torques), qpos)

    def read(self):
        self.plant.sensors()
        links = [self.data.body(name) for name in LINKS]
        return np.array([np.r_[link.xpos - self.origin, link.xquat] for link in links])

    def observe(self, cameras, version):
        f = Frame.at(self.ref)
        actual = f.local(self.read())
        ref = f.local(self.ref)
        photos, cal = cameras.frames(self.data, (f.origin + self.origin, f.yaw.as_matrix()))
        q = self.plant.sensors()[3]
        return {
            "state_version": version,
            "frame_in_start_xy_yaw_deg": [
                *f.origin[:2],
                np.rad2deg(f.yaw.as_rotvec()[2]),
            ],
            "reference": packet(ref),
            "measured": packet(actual),
            "left_tcp_xyz": tcp(actual).round(5).tolist(),
            "left_jaw_width": round(float(q[29:31].sum() - 2 * CLOSED_SLIDE_M), 5),
            "grip": self.grip,
            "cameras": cal,
        }, photos

    def _tick(self, window, settling=False, *, moving_arms=False):
        measured = self.read()
        base, _, omega, q, dq = self.plant.sensors()
        if measured[0, 2] < 0.51 or base[2, 2] < 0.65:
            raise RuntimeError("lost balance")
        desired = window[1]
        feed, joints, raw, token = self._track(
            window, measured, omega, q[:29], dq[:29], settling, moving_arms
        )
        g = self.left_slide
        now = (np.r_[joints, g, g, slide(OPEN_M), slide(OPEN_M)], self.kp, self.kd)
        self.plant.transition(self.before or now, now)
        self.logs.append((desired, feed, measured, now[0], raw, token))
        self.before = now
        self.ticks += 1

    @property
    def ms(self):
        return self.ticks * 20

    def hold(self, n, *, trim=True, grip=None):
        if grip is not None:
            self.grip = grip
            # Zero endpoint speed and acceleration limit overshoot at full closure.
            # Use the previous command, so holding an object keeps the closing effort.
            start = self.left_slide
            goal = slide(CLOSE_M if grip else OPEN_M)
        for i in range(n):
            if grip is not None:
                t = min(1.0, (i + 1) / (HZ / 2))
                u = t**3 * (10 - 15 * t + 6 * t**2)
                self.left_slide = start + (goal - start) * u
            self._tick(np.stack([self.prev] + [self.ref] * 4), trim and i >= 9)
            self.prev = self.ref

    def execute(self, path: Path):
        frames = path.poses
        if not np.array_equal(frames[0], self.ref):
            raise ValueError("reference changed")
        block = np.concatenate(([self.prev], frames, [frames[-1]] * 2))
        for i in range(len(frames) - 1):
            self._tick(block[i : i + 5], moving_arms=path.steps == 0)
        self.prev = frames[-2]
        self.ref = frames[-1]
        self.hold(78 if path.steps == 0 else 46)
        if path.grip != self.grip:
            at = self.ms
            self.hold(32, grip=path.grip)
            return at
        return None

    def save(self, folder, **extra):
        names = ("nominal", "windows", "measured", "targets", "raw", "token")
        streams = dict(zip(names, zip(*self.logs, strict=True), strict=True)) if self.logs else {}
        np.savez(
            folder / "physics.npz",
            qpos=self.states,
            ctrl=self.torques,
            qvel=self.velocities,
            **streams,
            **extra,
        )


class DirectAnchor(FivePointPlant):
    def _track(self, window, measured, omega, q, dq, settling, moving_arms):
        desired = window[1]
        if settling or moving_arms:
            # Compare with the delayed reference during double-support reaches
            # to avoid integrating normal tracking latency as a spatial error.
            # Freeze the bias during stepping. No Jacobian or joint injection.
            previous = self.logs[-4][0] if moving_arms and len(self.logs) >= 4 else desired
            gain = 5.0 if moving_arms else 2.5
            e = previous[1:3, :3] - measured[1:3, :3]
            r = (rot(previous[1:3]) * rot(measured[1:3]).inv()).as_rotvec()
            limits = np.array([0.045] * 3 + [0.09] * 3)
            self.adjust = np.clip(self.adjust + gain / HZ * np.c_[e, r], -limits, limits)
        feed = window.copy()
        feed[:, 1:3, :3] += self.adjust[:, :3]
        bias = R.from_rotvec(np.tile(self.adjust[:, 3:], (5, 1)))
        feed[:, 1:3, 3:] = quat(bias * rot(feed[:, 1:3].reshape(-1, 7))).reshape(5, 2, 4)
        joints, raw, token, _, _ = self.controller.step(
            measured[0], omega, q, dq, feed[:, :, :3], feed[:, :, 3:]
        )
        return feed, joints, raw, token
