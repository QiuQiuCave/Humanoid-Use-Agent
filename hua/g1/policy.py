"""HUA-Loco v1. The 15-axis policy cannot send targets to either arm."""

import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort

from .assets import URDF_REL, assets_root
from .model import BODY, DT, FINGERS


class LowerPolicy:
    def __init__(self, folder):
        root = Path(folder)
        cfg = self.cfg = json.loads((root / "config.json").read_text())
        if (
            cfg["version"] != "hua-loco.v1"
            or cfg["policy_hz"] != 50
            or cfg["deployment_dt"] != DT
            or cfg["motor_names"] != list(BODY[:15])
            or cfg["external"]["motor_names"] != list(BODY[15:] + FINGERS)
            or (cfg["history"], cfg["frame"], cfg["order"], cfg["reset"])
            != (10, 54, "oldest_first", "repeat_first")
            or cfg["observation"]
            != [
                "omega_body*0.25",
                "gravity_body",
                "twist_local",
                "q-default",
                "dq*0.05",
                "previous_action",
            ]
            or cfg["urdf_sha256"]
            != hashlib.sha256((assets_root() / URDF_REL).read_bytes()).hexdigest()
        ):
            raise ValueError("incompatible G1 contract")
        for axes, parameters in ((15, cfg), (18, cfg["external"])):
            for key in ("kp", "kd", "default"):
                values = np.asarray(parameters[key], dtype=float)
                if (
                    values.shape != (axes,)
                    or not np.isfinite(values).all()
                    or (key != "default" and np.any(values <= 0))
                ):
                    raise ValueError("invalid motor parameters")
        scale = np.asarray(cfg["scale"], dtype=float)
        if (
            scale.shape != (15,)
            or not np.isfinite(scale).all()
            or np.any(scale <= 0)
            or cfg["action_clip"] != 5
            or cfg["frame_clip"] != 10
            or cfg["command_min"] != [-0.5, -0.4, -0.8]
            or cfg["command_max"] != [0.8, 0.4, 0.8]
        ):
            raise ValueError("invalid policy scaling")
        payload = (root / "actor.onnx").read_bytes()
        if hashlib.sha256(payload).hexdigest() != cfg["onnx_sha256"]:
            raise ValueError("invalid HUA-Loco actor hash")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        self.net = ort.InferenceSession(payload, options, providers=["CPUExecutionProvider"])
        (entry,) = self.net.get_inputs()
        (result,) = self.net.get_outputs()
        if (entry.name, result.name, entry.shape, result.shape) != (
            "history",
            "action",
            [1, 540],
            [1, 15],
        ):
            raise ValueError("expected only a 10x54 history and a 15-action output")
        with np.load(root / "parity.npz") as check:
            actual = np.concatenate([self.infer(x[None]) for x in check["history"]])
            np.testing.assert_allclose(actual, check["torch"], rtol=2e-5, atol=3e-5)
        self.default = np.array(cfg["default"])
        self.scale = np.array(cfg["scale"])
        self.bounds = np.array([cfg["command_min"], cfg["command_max"]])
        self.history = np.zeros((10, 54), np.float32)
        self.last = np.zeros(15, np.float32)
        self.cold = True

    def infer(self, x):
        return self.net.run(["action"], {"history": x})[0]

    def reset(self):
        self.cold = True
        self.last.fill(0)
        self.history.fill(0)

    def step(self, omega, gravity, command, q, dq):
        if [np.shape(x) for x in (omega, gravity, command, q, dq)] != [
            (3,),
            (3,),
            (3,),
            (15,),
            (15,),
        ]:
            raise ValueError("expected IMU, twist and 15-axis encoders only")
        x = np.concatenate(
            [
                omega * 0.25,
                gravity,
                np.clip(command, *self.bounds),
                q - self.default,
                dq * 0.05,
                self.last,
            ]
        )
        if not np.isfinite(x).all():
            raise ValueError("invalid proprioception")
        x = np.clip(x, -self.cfg["frame_clip"], self.cfg["frame_clip"])
        if self.cold:
            self.history[:] = x
            self.cold = False
        else:
            self.history[:-1] = self.history[1:]
            self.history[-1] = x
        self.raw = self.infer(self.history.reshape(1, 540))[0]
        if not np.isfinite(self.raw).all():
            raise RuntimeError("non-finite actor")
        limit = self.cfg["action_clip"]
        self.last = np.clip(self.raw, -limit, limit)
        return self.default + self.scale * self.last


class HuaLoco:
    """Adapter to the existing 33 motor interface. Upper targets are independent."""

    def __init__(self, folder):
        self.lower = LowerPolicy(folder)
        c = self.lower.cfg
        self.initial, self.kp, self.kd = [
            np.array(c[k] + c["external"][k]) for k in ("default", "kp", "kd")
        ]
        self.bounds = self.lower.bounds

    def target(self, sensors, command, upper=None):
        base, _, omega, q, dq = sensors
        legs = self.lower.step(omega, -base[2, :3], command, q[:15], dq[:15])
        ext = self.initial[15:] if upper is None else np.asarray(upper)
        if ext.shape != (18,) or not np.isfinite(ext).all():
            raise ValueError("expected 14 external arm joints and four slides")
        return np.concatenate([legs, ext])
