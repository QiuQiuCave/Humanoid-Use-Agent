"""Strict, object-independent short-horizon TCP action protocol."""

import hashlib
import json
from dataclasses import dataclass

import mujoco as mj
import numpy as np

from ..action import Rejected as Rejected
from ..action import number as number
from ..action import require as require

# Preserve the original P2/P3 base-frame bounds for existing callers.
DEFAULT_WORKSPACE = ((0.08, -0.15, -0.05), (0.70, 0.58, 0.48))
TCP_MPS = 0.20
TCP_RAD_S = 0.90


def pose(rotation, xyz):
    result = np.eye(4)
    result[:3, :3], result[:3, 3] = rotation, xyz
    return result


def rotation_vector(R):
    q = np.empty(4)
    mj.mju_mat2Quat(q, np.ascontiguousarray(R).ravel())
    v = np.empty(3)
    mj.mju_quat2Vel(v, q, 1.0)
    return v


def interpolate(start, end, t):
    t = min(1.0, max(0.0, t))
    u = t * t * (3 - 2 * t)
    return _between(start, end, u, u)


def _between(start, end, linear, angular):
    q = np.empty(4)
    mj.mju_mat2Quat(q, np.ascontiguousarray(start[:3, :3]).ravel())
    mj.mju_quatIntegrate(q, rotation_vector(start[:3, :3].T @ end[:3, :3]), angular)
    mat = np.empty(9)
    mj.mju_quat2Mat(mat, q)
    return pose(mat.reshape(3, 3), start[:3, 3] * (1 - linear) + end[:3, 3] * linear)


def vector(x, n):
    require(isinstance(x, list) and len(x) == n)
    return np.array([number(v) for v in x])


def rotation(q):
    result = np.empty(9)
    mj.mju_quat2Mat(result, np.asarray(q) / np.linalg.norm(q))
    return result.reshape(3, 3)


def describe(t):
    q = np.empty(4)
    mj.mju_mat2Quat(q, np.ascontiguousarray(t[:3, :3]).ravel())
    return {"xyz_m": t[:3, 3].tolist(), "quat_wxyz": q.tolist()}


def distance(a, b):
    return (
        float(np.linalg.norm(a[:3, 3] - b[:3, 3])),
        float(np.linalg.norm(rotation_vector(a[:3, :3] @ b[:3, :3].T))),
    )


def within_hold(length, angle):
    return length <= 0.0001 and angle <= np.deg2rad(0.05)


@dataclass(frozen=True)
class Action:
    tcp: np.ndarray
    grip: int
    ticks: int
    requested_tcp: np.ndarray | None = None
    limit: str | None = None


def parse(
    reply,
    version,
    start,
    grip,
    *,
    relative=False,
    workspace=DEFAULT_WORKSPACE,
    hand="left",
    saturate=False,
):
    """Validate all targets and return the executable prefix in base_at_obs.

    The backend chooses the active hand and the optional (lower, upper) bounds
    in metres. With workspace=None it must check reachability during preflight.
    """
    require(isinstance(reply, dict))
    require(type(reply.get("state_version")) is int)
    require(reply["state_version"] == version, "stale")
    common = {"state_version", "type"}
    kind = reply.get("type")
    if kind == "finish":
        require(set(reply) == common)
        return []
    if kind == "abort":
        reason = reply.get("reason")
        require(
            set(reply) == common | {"reason"}
            and isinstance(reason, str)
            and 0 < len(reason.strip()) <= 512
        )
        return []
    require(kind == "motion" and set(reply) == common | {"hand", "frame", "actions"})
    require(
        hand in ("left", "right") and reply["hand"] == hand and reply["frame"] == "base_at_obs",
        "frame",
    )
    actions = reply["actions"]
    require(isinstance(actions, list) and 1 <= len(actions) <= 4)
    prev = start
    prefix = []
    keys = {"delta_xyz_m", "delta_rotvec_rad"} if relative else {"xyz_m", "quat_wxyz"}
    stopped = False
    for a in actions:
        require(isinstance(a, dict) and set(a) == keys | {"duration_s", "grip"})
        seconds = number(a["duration_s"])
        ticks = round(seconds * 50)
        require(10 <= ticks <= 250 and abs(seconds * 50 - ticks) < 1e-8, "duration")
        new = a["grip"]
        require(type(new) is int and new in (0, 1))
        if relative:
            xyz = prev[:3, 3] + vector(a["delta_xyz_m"], 3)
            v = vector(a["delta_rotvec_rad"], 3)
            require(np.linalg.norm(v) <= np.pi, "speed")
            q = np.array([1.0, 0.0, 0.0, 0.0])
            mj.mju_quatIntegrate(q, v, 1.0)
            matrix = rotation(q) @ prev[:3, :3]
        else:
            xyz = vector(a["xyz_m"], 3)
            q = vector(a["quat_wxyz"], 4)
            require(abs(np.linalg.norm(q) - 1) <= 0.001, "quaternion")
            matrix = rotation(q)
        if workspace is not None:
            lower, upper = workspace
            require(np.all(xyz >= lower) and np.all(xyz <= upper), "workspace")
        target = pose(matrix, xyz)
        length, angle = distance(target, prev)
        if new != grip:
            require(within_hold(length, angle) and ticks >= 85, "grip_hold")
        # Cap mean translation and rotation separately. Keep the original
        # clock and pose for feedback. Validate even the unexecuted suffix
        # against the *requested* chain (especially its grip transitions).
        linear = seconds * TCP_MPS / length if length > seconds * TCP_MPS + 1e-8 else 1
        angular = seconds * TCP_RAD_S / angle if angle > seconds * TCP_RAD_S + 1e-8 else 1
        limited = min(linear, angular) < 1
        require(saturate or not limited, "speed")
        if not stopped:
            if limited:
                reason = "tcp_linear_speed" if linear <= angular else "tcp_angular_speed"
                prefix.append(
                    Action(
                        _between(prev, target, linear, angular),
                        new,
                        ticks,
                        target,
                        reason,
                    )
                )
            else:
                prefix.append(Action(target, new, ticks))
            stopped = limited or len(prefix) == 2 or new != grip
        prev, grip = target, new
    return prefix


class Gate:
    def __init__(self, *, saturate=False):
        self.seen = set()
        self.saturate = saturate

    def validate(
        self,
        reply,
        version,
        start,
        grip,
        *,
        relative=False,
        workspace=DEFAULT_WORKSPACE,
        hand="left",
    ):
        try:
            raw = json.dumps(reply, sort_keys=True, allow_nan=False)
        except (ValueError, TypeError):
            raise Rejected("format") from None
        key = hashlib.sha256(raw.encode()).digest()
        require(key not in self.seen, "duplicate")
        self.seen.add(key)
        return parse(
            reply,
            version,
            start,
            grip,
            relative=relative,
            workspace=workspace,
            hand=hand,
            saturate=self.saturate,
        )
