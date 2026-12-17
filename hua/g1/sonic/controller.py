"""HUA-5P adapter for SONIC's joint-motion encoder."""

import numpy as np

from ..anchor.controller import FivePointPlant
from ..anchor.five_point import HZ, rot
from ..model import fixture
from .feedback import StrideFeedback, arm_error
from .ik import ReferenceIK
from .policy import Policy

OFFSETS = np.arange(10) * 5


class SonicPlant(FivePointPlant):
    def __init__(self, model, viewer=None):
        super().__init__(Policy(), model, viewer)
        self.ik = ReferenceIK(fixture().compile(), self.plant.sensors()[3][:29])
        self.stride = None
        self.arm_trim = np.zeros(14)
        self.inputs = []
        self._prepare(self.ref[None])

    def _prepare(self, poses):
        # Project only the current accepted action. Lookahead never spans a decision.
        self.joints = np.array([self.ik.solve(frame) for frame in poses])
        self.velocity = np.zeros_like(self.joints)
        if len(poses) > 2:
            self.velocity[1:-1] = (self.joints[2:] - self.joints[:-2]) * (HZ / 2)
        self.rotation = rot(poses[:, 0]).as_matrix()
        self.index = 0

    def execute(self, path):
        if not np.array_equal(path.poses[0], self.ref):
            raise ValueError("reference changed")
        self.stride = StrideFeedback(path) if path.steps > 1 else None
        self._prepare(path.poses)
        return super().execute(path)

    def _track(self, window, measured, omega, q, dq, settling, moving_arms):
        ids = np.minimum(self.index + OFFSETS, len(self.joints) - 1)
        base = rot(measured[0]).as_matrix()
        joints = self.joints[ids]
        velocities = self.velocity[ids]
        rotations = self.rotation[ids]
        walking = self.stride is not None and self.index < len(self.joints)
        if walking:
            self.stride.apply(
                window[1, 0, :2] - measured[0, :2], ids, rotations, joints, velocities
            )

        # Large arm excursions can suppress stepping in the motion encoder.
        # Temper the arm reference during walking, then restore the displacement
        # on the decoded targets. Keep the original reference for arm feedback.
        arm = joints[0, 15:].copy()
        offset = np.zeros(14)
        if walking:
            excursion = np.linalg.norm(self.joints[0, 15:] - self.ik.rest[15:])
            weight = 0.6 * np.clip((excursion - 0.1) / 0.5, 0, 1)
            offset = weight * (arm - self.ik.rest[15:])
            joints[:, 15:] += weight * (self.ik.rest[15:] - joints[:, 15:])
            velocities[:, 15:] *= 1 - weight
        targets, raw, token = self.controller.step(
            base, omega, q, dq, joints, velocities, rotations
        )
        self.index += 1
        # Body-relative arms while stepping, absolute wrist tracking at rest.
        if (
            not moving_arms
            and not settling
            and self.index <= len(self.joints)
            and len(self.joints) > 1
        ):
            error = arm - q[15:]
        else:
            error = arm_error(self.ik, base, q, window[1], measured)
        error = np.clip(error, -0.5, 0.5)
        self.arm_trim = np.clip(self.arm_trim + 3.0 / HZ * error, -0.95, 0.95)
        targets[15:] += offset
        targets[15:] += self.arm_trim + 0.6 * error
        self.inputs.append(self.controller.packet)
        return window, targets, raw, token

    def save(self, folder):
        super().save(folder, sonic_encoder=self.inputs[: self.ticks])
