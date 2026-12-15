"""Simulation-only bridge to Archon Robotics Anchor 1's offline CPU process.

The boundary is intentionally small. Only robot proprioception and sparse pose
references cross it. The simulator, camera stream and scene never enter the child.
"""

import hashlib
import json
import select
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import numpy as np

from ..model import BODY

CHECKPOINT = "4a7c229dd43d80c8c3633cbe21bdebbac949cc15052e589b9176d7082207d533"
LINKS = (
    "pelvis",
    "left_wrist_yaw_link",
    "right_wrist_yaw_link",
    "left_ankle_roll_link",
    "right_ankle_roll_link",
)


def _array(values, shape):
    a = np.asarray(values, dtype=float)
    if a.shape != shape or not np.isfinite(a).all():
        raise ValueError(f"expected finite Anchor array {shape}")
    return a


def _quat(values, shape):
    q = _array(values, shape)
    if np.any(np.abs(np.linalg.norm(q, axis=-1) - 1) > 1e-4):
        raise ValueError("Anchor requires unit WXYZ quaternions")
    return q


def observation(root, omega, q, dq, positions, orientations):
    """Hardware joint order. Five frames [k−1, k, k+1, k+2, k+3], five links."""
    root = _array(root, (7,))
    return {
        "root_pos": root[:3].tolist(),
        "root_quat": _quat(root[3:], (4,)).tolist(),
        "ang_vel": _array(omega, (3,)).tolist(),
        "q": _array(q, (29,)).tolist(),
        "dq": _array(dq, (29,)).tolist(),
        "positions": _array(positions, (5, 5, 3)).reshape(25, 3).tolist(),
        "orientations": _quat(orientations, (5, 5, 4)).reshape(25, 4).tolist(),
    }


def _receive(child):
    if not select.select([child.stdout], [], [], 30)[0]:
        raise TimeoutError("Anchor CPU timeout, inspect controller.log")
    line = child.stdout.readline()
    if not line:
        raise RuntimeError("Anchor CPU closed the pipe, inspect controller.log")
    return json.loads(line)


class Anchor:
    def __init__(self, child, source):
        self.child = child
        meta = self.meta = _receive(child)
        expected = {
            "schema": "anchor_offline_policy_v1",
            "backend": "onnxruntime_cpu",
            "deployment_contract": "anchor_feedback_v1",
            "decoder_width": 1319,
            "error_source": source,
        }
        if any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError("incompatible Anchor offline policy")
        self.kp = _array(meta["kp"], (29,))
        self.kd = _array(meta["kd"], (29,))
        if min(self.kp.min(), self.kd.min()) <= 0:
            raise ValueError("invalid Anchor PD gains")

    def step(self, root, omega, q, dq, positions, orientations):
        msg = observation(root, omega, q, dq, positions, orientations)
        self.child.stdin.write(json.dumps(msg, allow_nan=False) + "\n")
        self.child.stdin.flush()
        result = _receive(self.child)
        # The native adapter already clipped, remapped, scaled and offset action.
        return (
            _array(result["q_target"], (29,)),
            _array(result["action"], (29,)),
            _array(result["token"], (64,)),
            _array(result["robot_positions"], (5, 3)),
            _array(result["target_positions"], (5, 3)),
        )


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify(package, fk):
    path = package / "model_manifest.json"
    if not path.is_file():
        raise ValueError(
            "Missing Anchor 1. Run python -m hua.g1.anchor setup or set HUA_ANCHOR_ROOT."
        )
    if _sha(path) != "e00da8250519e1e3ed70f3bf356c5028635b8010211ea39fa06ddf7cda15678b":
        raise ValueError("Anchor 1 model manifest mismatch")
    manifest = json.loads(path.read_bytes())
    if manifest["checkpoint_sha256"] != CHECKPOINT or manifest["control_hz"] != 50:
        raise ValueError("expected anchor_1_release_v0")
    for name in (
        "encoder.onnx",
        "decoder.onnx",
        "observation_config.yaml",
        "feedback_contract.json",
        fk.name,
    ):
        if _sha(fk if name == fk.name else package / name) != manifest["files"][name]["sha256"]:
            raise ValueError(f"Anchor resource mismatch: {name}")
    joints = ElementTree.parse(fk).findall("./worldbody//joint")
    if len(joints) != 30 or tuple(j.get("name") for j in joints[1:]) != BODY:
        raise ValueError("HUA and Anchor joint orders differ")


@contextmanager
def open_anchor(root, log):
    """One process and one history per rollout. No DDS, network or hardware."""
    frame, source = "global", "reference"
    root = Path(root).resolve()
    package = root / "policy/anchor_1_release_v0"
    binary = root / "deploy/target/release/anchor_offline_policy"
    fk = package / "g1_29dof_validated_v1.xml"
    _verify(package, fk)
    if not binary.is_file():
        raise ValueError(f"Missing Anchor CPU binary under {root}. Check HUA_ANCHOR_ROOT.")
    with TemporaryDirectory() as tmp, Path(log).open("w") as stderr:
        # Upstream sim2sim.py uses the 'tensorrt' binding for both native
        # backends. The executable and its handshake above select CPU ORT.
        subprocess.run(
            [
                sys.executable,
                "-I",
                "deploy/scripts/bind_feedback_runtime.py",
                "--config",
                package / "observation_config.yaml",
                "--output-dir",
                tmp,
                "--encoder-backend",
                "tensorrt",
                "--checkpoint",
                package,
                "--repo-root",
                root,
            ],
            cwd=root,
            stdout=stderr,
            stderr=stderr,
            check=True,
            timeout=60,
        )
        (config,) = Path(tmp).glob("*.yaml")
        args = [
            binary,
            package / "encoder.onnx",
            package / "decoder.onnx",
            fk,
            config,
            frame,
            source,
        ]
        with subprocess.Popen(
            args,
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            text=True,
            bufsize=1,
        ) as child:
            try:
                controller = Anchor(child, source)
                controller.binary_sha256 = _sha(binary)
                yield controller
                child.stdin.close()
                if child.wait(timeout=5):
                    raise RuntimeError("Anchor CPU exited with an error")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
