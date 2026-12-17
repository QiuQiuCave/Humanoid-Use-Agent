"""Replay the 14-decision recording or drive a new G1 from a user's provider."""

import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np

from ...action import canonical
from ...replay import digest
from .. import kitchen_eval
from ..kitchen import SEED
from ..runtime import Recording, save
from .body import open_body


def reference():
    return json.loads(Path(__file__).with_name("kitchen.json").read_bytes())


class AnchorReplay:
    def __init__(self):
        self.data = reference()
        self.replies = iter(self.data["replies"])

    def respond(self, request):
        reply = next(self.replies, None)
        if reply is None:
            raise ValueError("Anchor recording exhausted before finish")
        return canonical(reply)


def _digests(folder):
    with np.load(folder / "physics.npz", allow_pickle=False) as z:
        return {k: digest(z[k].tobytes()) for k in sorted(z.files)}


def _comparison(folder, doc):
    with np.load(folder / "physics.npz", allow_pickle=False) as z:
        states = np.column_stack((z["qpos"], z["qvel"]))
        return {
            "states": digest(states.tobytes()) == doc["states_sha256"],
            "torques": digest(z["ctrl"].tobytes()) == doc["ctrl_sha256"],
        }


def demo(output, *, scene="kitchen", viewer=None, backend="anchor"):
    provider = AnchorReplay()
    return simulate(
        provider, output, task=provider.data["task"], scene=scene, viewer=viewer, backend=backend
    )


def simulate(
    provider,
    output,
    *,
    task=None,
    limit=40,
    seed=None,
    scene="kitchen",
    viewer=None,
    backend="anchor",
):
    if scene != "kitchen" or (seed is not None and (type(seed) is not int or seed != SEED)):
        raise ValueError(f"HUA-5P supports the G1 kitchen (seed {SEED})")
    task = kitchen_eval.TASK if task is None else task
    if not isinstance(task, str) or not task.strip() or type(limit) is not int or limit < 1:
        raise ValueError("expected an instruction and a positive decision budget")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    recorded = isinstance(provider, AnchorReplay)
    metadata = {
        "provider": type(provider).__name__,
        "task": task,
        "limit": limit,
        "python": platform.python_version(),
        "versions": {k: version(k) for k in ("numpy", "mujoco", "scipy")},
    }
    if backend == "sonic":
        metadata["versions"]["onnxruntime"] = version("onnxruntime")
    with open_body(viewer, output, metadata=metadata, backend=backend) as body:
        sim = body.sim
        if viewer:
            viewer.start(
                body.model,
                body.initial_qpos,
                scene=scene,
                task=task,
                limit=limit,
                recorded=recorded,
            )
        recorder = Recording(output, provider, sim, task, limit, system=body.decisions.system)
        outcome = "interrupted"
        try:
            body.warmup()
            for i in range(limit):
                request = body.request(task, limit - i)
                result, error = body.apply(recorder.respond(request), i + 1)
                if body.grip_at_ms is not None:
                    recorder.turn["grip_at_ms"] = body.grip_at_ms
                recorder.receipt(result, error)
                if result in ("finish", "abort"):
                    if result == "finish":
                        sim.hold(kitchen_eval.WINDOW // 20)
                    outcome = result
                    break
            else:
                outcome = "request_limit"
        finally:
            if viewer and outcome != "interrupted":
                viewer.verifying()
            (output / "outcome.txt").write_text(outcome, encoding="utf-8")
            turns = recorder.trace["turns"]
            summary = {
                "controller": backend,
                "outcome": outcome,
                "requests": len(turns),
                "model_calls": 0 if recorded else len(turns),
                "rejected": sum(t["result"] == "rejected" for t in turns),
                "provider_seconds": sum(t.get("wait_s", 0) for t in turns),
                "simulation_seconds": sim.ms / 1000,
            }
            save(output / "summary.json", summary)
    report = kitchen_eval.audit(output, outcome)
    if task == kitchen_eval.TASK:
        summary.update(
            placement_complete=report["placement_complete"],
            strict=report["passed"],
            checks_passed=sum(report["checks"].values()),
        )
    if recorded and backend == "sonic":
        summary["replay_source"] = "anchor"
    elif recorded:
        matches = _comparison(output, provider.data)
        save(output / "comparison.json", matches)
        summary["matches_recording"] = all(matches.values())
    save(output / "summary.json", {**summary, "physics_sha256": _digests(output)})
    return summary
