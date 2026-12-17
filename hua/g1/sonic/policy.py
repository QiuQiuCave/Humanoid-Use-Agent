"""GEAR-SONIC default release, G1 robot-motion encoder and 50 Hz policy.

Contract: NVlabs/GR00T-WholeBodyControl at 1e1ec4f, gear_sonic_deploy,
observation_config.yaml, g1_deploy_onnx_ref.cpp and policy_parameters.hpp.
All public joint vectors use HUA's G1 motor order. Only graph I/O uses Isaac Lab order.
"""

import numpy as np
import onnxruntime as ort

from .assets import verified_files

TO_LAB = np.array(
    [
        0,
        6,
        12,
        1,
        7,
        13,
        2,
        8,
        14,
        3,
        9,
        15,
        22,
        4,
        10,
        16,
        23,
        5,
        11,
        17,
        24,
        18,
        25,
        19,
        26,
        20,
        27,
        21,
        28,
    ]
)
TO_MOTOR = np.argsort(TO_LAB)
DEFAULT = np.array(
    [-0.312, 0, 0, 0.669, -0.363, 0] * 2
    + [0, 0, 0]
    + [0.2, 0.2, 0, 0.6, 0, 0, 0]
    + [0.2, -0.2, 0, 0.6, 0, 0, 0]
)
# Motor families, from high-torque leg joints to the small wrist motors.
_MOTORS = [0, 0, 1, 0, 2, 2] * 2 + [1, 2, 2] + [2, 2, 2, 2, 2, 3, 3] * 2
_INERTIA = np.array([0.025101925, 0.010177520, 0.003609725, 0.00425])[_MOTORS]
_EFFORT = np.array([139, 88, 25, 5])[_MOTORS]
_OMEGA = 20 * np.pi
# The compound ankle and waist drives double both PD gains, not action scaling.
_MULTIPLIER = np.ones(29)
_MULTIPLIER[[4, 5, 10, 11, 13, 14]] = 2
SCALE = 0.25 * _EFFORT / (_INERTIA * _OMEGA**2)


def encoder_input(base, joints, velocities, rotations):
    """Mode 0. Ten samples 100 ms apart. No absolute position or scene input."""
    packet = np.zeros((1, 1762), np.float32)
    packet[0, 4:294] = joints[:, TO_LAB].ravel()
    packet[0, 294:584] = velocities[:, TO_LAB].ravel()
    # The unused root height and single-frame fields occupy 17 entries.
    packet[0, 601:661] = (base.T @ rotations)[:, :, :2].ravel()
    return packet


class Policy:
    kp = _INERTIA * _OMEGA**2 * _MULTIPLIER
    kd = 4 * _INERTIA * _OMEGA * _MULTIPLIER

    def __init__(self):
        files = verified_files()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        self.encoder, self.decoder = (
            ort.InferenceSession(files[name], sess_options=opts, providers=["CPUExecutionProvider"])
            for name in ("model_encoder.onnx", "model_decoder.onnx")
        )
        self.history = None
        self.action = np.zeros(29, dtype=np.float32)

    def step(self, base, omega, q, dq, joints, velocities, rotations):
        packet = encoder_input(base, joints, velocities, rotations)
        sample = np.concatenate((omega, (q - DEFAULT)[TO_LAB], dq[TO_LAB], self.action, -base[2]))
        if not np.isfinite(sample).all() or not np.isfinite(packet).all():
            raise ValueError("nonfinite SONIC input")
        token = self.encoder.run(["encoded_tokens"], {"obs_dict": packet})[0][0]
        if self.history is None:
            # A cold simulation has no previous motion. Pad with its measured first pose.
            self.history = np.tile(sample, (10, 1))
        else:
            self.history[:-1] = self.history[1:]
            self.history[-1] = sample
        # Concatenate by sensor, then by time (oldest to newest, including this tick).
        fields = np.split(self.history, [3, 32, 61, 90], axis=1)
        obs = np.concatenate([token, *(x.ravel() for x in fields)], dtype=np.float32)
        raw = self.decoder.run(["action"], {"obs_dict": obs[None]})[0][0]
        if not np.isfinite(token).all() or not np.isfinite(raw).all():
            raise RuntimeError("nonfinite SONIC inference")
        self.packet = packet[0]
        self.action = raw
        return DEFAULT + SCALE * raw[TO_MOTOR], raw, token
