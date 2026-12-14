"""Independent 1 kHz torque replay and contact scoring after the interaction."""

import json
from pathlib import Path

import mujoco as mj
import numpy as np

from .room import room

TASK = "Put the drink on the top shelf."


def upper_support(samples, weight):
    """Require the top shelf alone to bear the load for the final 500 ms."""
    tail = samples[-500:]
    return bool(
        len(tail) == 500
        and tail[:, 11].min() > 0.75 * weight
        and tail[:, [10, 12, 13]].max() < 1e-5
        and not tail[:, 14].any()
    )


def longest(mask):
    edges = np.diff(np.r_[0, mask.astype(int), 0])
    return max(
        zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True),
        key=lambda pair: pair[1] - pair[0],
        default=(0, 0),
    )


def audit(folder: Path, outcome, *, compare=False):
    """Re-integrate recorded torques on a new plant before inspecting contact forces."""
    spec = json.loads((folder / "scene.json").read_text())
    m = room(spec["seed"])
    with np.load(folder / "physics.npz") as z:
        states, torque = z["qpos"], z["ctrl"]
    if len(torque) == 0 or states.shape != (1 + len(torque), m.nq) or torque.shape[1:] != (m.nu,):
        raise ValueError("truncated recording")
    d = mj.MjData(m)
    d.qpos[:] = states[0]
    mj.mj_forward(m, d)
    bottle = m.geom("cylinder_geom").id
    fingers = [m.geom("left_pad_" + str(i)).id for i in (1, 2)]
    shelf = [m.geom("shelf_" + str(i)).id for i in (0, 1)]
    weight = 9.81 * m.body("test_cylinder").mass[0]
    root = m.body("pelvis").id
    force = np.zeros(6)
    records = []
    bucket = fingers + shelf + [m.geom("table").id]
    for i, ctrl in enumerate(torque):
        d.ctrl[:] = ctrl
        mj.mj_step(m, d)
        if not np.array_equal(d.qpos, states[i + 1]):
            raise ValueError(f"physics mismatch at {i}")
        loads = np.zeros(6)
        robot_touch = False
        for j, c in enumerate(d.contact):
            if bottle not in c.geom:
                continue
            other = c.geom2 if c.geom1 == bottle else c.geom1
            mj.mj_contactForce(m, d, j, force)
            robot_touch |= m.body_rootid[m.geom_bodyid[other]] == root

            loads[bucket.index(other) if other in bucket else 5] += force[0]
        can = d.body("test_cylinder")
        base = d.body(root)
        records.append(
            np.r_[
                base.xpos,
                np.arctan2(base.xmat[3], base.xmat[0]),
                can.xpos,
                can.xmat[8],
                loads,
                float(robot_touch),
                np.linalg.norm(d.site("left_tcp").xpos - can.xpos),
            ]
        )
    r = np.asarray(records)
    if compare:
        with np.load(folder / "audit.npz") as saved:
            if not np.array_equal(saved["samples"], r):
                raise ValueError("independent contact replay differs")
    else:
        np.savez(folder / "audit.npz", samples=r)
    opposed = (r[:, 8:10].min(1) > 0.05) & (r[:, 10:14].sum(1) < 1e-5)
    start, end = longest(opposed)
    held = r[start:end]
    travel = heading = rise = tuck = 0.0
    if len(held):
        travel = np.linalg.norm(held[:, :2] - held[0, :2], axis=1).max()
        heading = np.rad2deg(np.abs(np.unwrap(held[:, 3]) - held[0, 3])).max()
        rise = held[:, 6].max() - r[0, 6]
        radius = np.linalg.norm(held[:, 4:6] - held[:, :2], axis=1)
        tuck = radius[0] - radius.min()
    tail = r[-500:]
    support = tail[:, 10:12].sum(1)
    gates = {
        "finish": outcome == "finish",
        "upright": r[:, 2].min() > 0.52,
        "initial_table": r[:500, 12].mean() > 0.8 * weight,
        "lifted": len(held) >= 500 and rise > 0.025,
        "tucked": tuck > 0.025,
        "carried": travel > 0.45,
        "turned": heading > 30,
        "independent_shelf": len(tail) == 500
        and support.min() > 0.75 * weight
        and tail[:, 12:14].max() < 1e-5,
        "withdrawn": not tail[:, 14].any() and tail[:, 15].min() > 0.09,
        "stable": tail[:, 7].min() > np.cos(np.deg2rad(8))
        and np.linalg.norm(tail[:, 4:7] - tail[-1, 4:7], axis=1).max() < 0.005,
    }
    gates["upper_alone"] = upper_support(r, weight)
    report = {
        "evaluated_goal": TASK,
        "placement_complete": bool(all(v for k, v in gates.items() if k != "tucked")),
        "upper_min_N": float(tail[:, 11].min()),
        "lower_max_N": float(tail[:, 10].max()),
        "withdrawal_min_m": float(tail[:, 15].min()),
        "final_tilt_max_deg": float(np.rad2deg(np.arccos(np.clip(tail[:, 7].min(), -1, 1)))),
        "drift_mm": float(1000 * np.linalg.norm(tail[:, 4:7] - tail[-1, 4:7], axis=1).max()),
        "passed": bool(all(gates.values())),
        "checks": {k: bool(v) for k, v in gates.items()},
        "steps": len(torque),
        "held_ms": len(held),
        "lift_m": float(rise),
        "travel_m": float(travel),
        "tuck_m": float(tuck),
        "turn_deg": float(heading),
        "support_N": float(support.mean()),
    }
    if spec["task"] != TASK:
        # Shelf-specific checks cannot establish completion of an arbitrary instruction.
        report["diagnostics_only"] = True
        del report["placement_complete"], report["passed"]
    result = folder / "verification.json"
    if compare:
        if result.read_text() != json.dumps(report, indent=2):
            raise ValueError("independent score differs")
    else:
        result.write_text(json.dumps(report, indent=2))
    return report
