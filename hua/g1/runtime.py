"""Run a provider against a fresh floating G1 and log the public and physical streams."""

import json
import platform
import time
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import numpy as np

from ..action import Rejected, canonical
from ..agent import Provider, Request, run
from ..prompt import SYSTEM
from ..replay import digest
from . import evaluate, kitchen_eval
from .assets import POLICY_REL, verify_assets
from .kitchen import SEED as KITCHEN_SEED
from .kitchen import kitchen
from .motion import distance, pose, rotation, within_hold
from .rgb import png
from .room import room
from .squat import open_squat


@dataclass(frozen=True)
class Scenario:
    build: Callable
    audit: Callable
    task: str
    seed: int
    finish_ticks: int
    recording: str


SCENARIOS = {
    "kitchen": Scenario(
        kitchen, kitchen_eval.audit, kitchen_eval.TASK, KITCHEN_SEED, 25, "s1_a_t5.json"
    ),
    "shelf": Scenario(room, evaluate.audit, evaluate.TASK, 1659343387, 50, "g1m04en.json"),
}


def _scenario(name):
    if name not in SCENARIOS:
        raise ValueError(f"unknown G1 scene: {name}")
    return SCENARIOS[name]


def save(path, value):
    path.write_text(canonical(value) + "\n", encoding="utf-8")


class Simulation:
    """One backend per episode. Only synchronized images and body state cross to the agent."""

    def __init__(self, session, viewer=None):
        self.viewer = viewer
        self.session = session
        self.origin = self.previous = None
        self.positions = [session.plant.data.qpos.copy()]
        self.torques = []
        session.plant.record = self._tick

    def _tick(self, ctrl, q, _velocity):
        self.positions.append(q)
        self.torques.append(ctrl)
        if self.viewer and len(self.torques) % 20 == 0:
            self.viewer.tick(len(self.torques), q)

    def hold(self, ticks):
        for _ in range(ticks):
            self.session.robot.tick(np.zeros(3))

    def observe(self):
        state, images = self.session.observe()
        base = self.session.robot.base().copy()
        if self.origin is None:
            self.origin = base
        if self.previous is not None:
            state["T_current_previous"] = (np.linalg.inv(base) @ self.previous).tolist()
        state["T_current_initial"] = (np.linalg.inv(base) @ self.origin).tolist()
        self.previous = base
        state.update(state.pop("arm_geometry"))
        return state, tuple(png(image) for image in images)

    def execute(self, action):
        try:
            self.session.submit(action)
        except Rejected as exc:
            if self.session.outcome == "interrupted":
                raise RuntimeError("actuation interrupted") from exc
            raise

    def save_physics(self, path):
        trace = self.session.robot.trace
        streams = {}
        if trace:
            history, raw, commands, targets = zip(*trace, strict=True)
            streams.update(history=history, raw=raw, commands=commands, targets=targets)
        np.savez(path, qpos=self.positions, ctrl=self.torques, **streams)


class Recording:
    """The provider receives only Request. Write evidence before awaiting its next response."""

    def __init__(self, folder, provider, sim, task, limit, *, system=SYSTEM):
        self.root = folder / "public"
        self.root.mkdir()
        (self.root / "media").mkdir()
        (self.root / "system.txt").write_text(system, encoding="utf-8")
        self.sim, self.provider = sim, provider
        self.trace = {"body": "g1", "limit": limit, "task": task, "turns": []}
        self.turn = None

    def respond(self, request: Request) -> str:
        # A paused step must not count a future request if the operator stops here.
        if self.sim.viewer:
            self.sim.viewer.request(request.rgb)
        directory = self.root / f"{len(self.trace['turns']) + 1:03d}"
        directory.mkdir()
        (directory / "prompt.txt").write_text(request.prompt, encoding="utf-8")
        payload = json.loads(request.payload)
        payload.pop("task")
        payload.pop("body", None)
        keys = []
        for frame in request.rgb:
            key = digest(frame)
            keys.append(key)
            dst = self.root / "media" / (key + ".png")
            if not dst.exists():
                dst.write_bytes(frame)
        self.turn = {
            "at_ms": len(self.sim.torques),
            "input": payload,
            "rgb_sha256": keys,
            "prompt_sha256": digest(request.prompt.encode()),
            "result": "interrupted",
        }
        self.trace["turns"].append(self.turn)
        save(self.root / "trace.json", self.trace)
        start = time.monotonic()
        try:
            raw = self.provider.respond(request)
            if not isinstance(raw, str):
                raise TypeError("provider must return a JSON string")
            encoded = raw.encode()
            (directory / "reply.txt").write_bytes(encoded)
            self.turn.update(reply=raw, reply_sha256=digest(encoded))
        finally:
            self.turn["wait_s"] = time.monotonic() - start
            save(self.root / "trace.json", self.trace)
        if self.sim.viewer:
            self.sim.viewer.reply(raw)
        return raw

    def receipt(self, result, error):
        self.turn.update(result=result, error=error, end_ms=len(self.sim.torques))
        if self.sim.viewer:
            self.sim.viewer.receipt(result, error)
        save(self.root / "trace.json", self.trace)


def simulate(
    provider: Provider,
    output: Path,
    *,
    scene: str = "kitchen",
    task: str | None = None,
    seed: int | None = None,
    limit: int = 40,
    viewer=None,
):
    """Start a fresh episode. The live path never loads demonstration replies."""
    scenario = _scenario(scene)
    task = scenario.task if task is None else task
    seed = scenario.seed if seed is None else seed
    if type(limit) is not int or limit < 1 or not isinstance(task, str) or not task.strip():
        raise ValueError("expected a positive limit and an instruction")
    policy = verify_assets() / POLICY_REL
    model = scenario.build(seed)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "scene": scene,
        "seed": seed,
        "task": task,
        "limit": limit,
        "provider": type(provider).__name__,
        "predictive_forward": True,
        "checkpoint": "stable1000",
        "actor_sha256": digest((policy / "actor.onnx").read_bytes()),
        "python": platform.python_version(),
        "versions": {k: version(k) for k in ("numpy", "mujoco", "onnxruntime")},
        "sources": {
            str(p.relative_to(Path(__file__).parents[1])): digest(p.read_bytes())
            for folder in (Path(__file__).parent, Path(__file__).parents[1])
            for p in sorted(folder.glob("*.py"))
        },
    }
    save(output / "scene.json", metadata)
    with open_squat(model, policy, predictive_forward=True) as session:
        sim = Simulation(session, viewer)
        if viewer:
            viewer.start(
                model,
                sim.positions[0],
                scene=scene,
                task=task,
                limit=limit,
                recorded=isinstance(provider, RecordedDecisions),
            )
        recorder = Recording(output, provider, sim, task, limit)
        outcome = "interrupted"
        try:
            sim.hold(90)
            reason = run(
                sim, recorder, body="g1", task=task, limit=limit, on_decision=recorder.receipt
            )
            if reason == "finish":
                sim.hold(scenario.finish_ticks)
            outcome = reason
        finally:
            if viewer and outcome != "interrupted":
                viewer.verifying()
            sim.save_physics(output / "physics.npz")
            (output / "outcome.txt").write_text(outcome, encoding="utf-8")
            turns = recorder.trace["turns"]
            summary = {
                "outcome": outcome,
                "requests": len(turns),
                "rejected": sum(t["result"] == "rejected" for t in turns),
                "provider_seconds": sum(t.get("wait_s", 0) for t in turns),
                "simulation_seconds": len(sim.torques) / 1000,
            }
            save(output / "summary.json", summary)
            if sim.torques:
                scenario.audit(output, outcome)
    if task == scenario.task:
        report = json.loads((output / "verification.json").read_bytes())
        summary.update(
            placement_complete=report["placement_complete"],
            strict=report["passed"],
            checks_passed=sum(report["checks"].values()),
        )
        save(output / "summary.json", summary)
    return summary


def _demo_reply(reference, turn, observation):
    """Resolve only explicitly recorded in-place gripper changes, using public proprioception."""
    raw = reference["replies"][turn - 1]
    if turn not in reference["hold_current_tcp"]:
        return raw
    proposal = json.loads(raw)
    action = proposal["action"]
    (waypoint,) = action["actions"]
    if (
        action["state_version"] != observation["state_version"]
        or waypoint["grip"] == observation["grip"][action["hand"]]
    ):
        return raw
    tcp = observation["tcp"]
    start = pose(rotation(tcp["quat_wxyz"]), tcp["xyz_m"])
    target = pose(rotation(waypoint["quat_wxyz"]), waypoint["xyz_m"])
    if within_hold(*distance(target, start)):
        return raw  # Preserve every byte of the original proposal when it is still valid.
    waypoint.update(xyz_m=tcp["xyz_m"], quat_wxyz=tcp["quat_wxyz"])
    return canonical(proposal)


class RecordedDecisions:
    """Replay packaged proposals. No object pose, control trace or online model."""

    def __init__(self, reference):
        self.reference = reference
        self.turn = 0
        self.adjusted_holds = []

    def respond(self, request):
        return self.next_reply(json.loads(request.payload)["observation"])

    def next_reply(self, observation):
        self.turn += 1
        if self.turn > len(self.reference["replies"]):
            raise ValueError("recorded decisions exhausted without a terminal action")
        reply = _demo_reply(self.reference, self.turn, observation)
        if reply != self.reference["replies"][self.turn - 1]:
            self.adjusted_holds.append(self.turn)
        return reply


def _reference(scenario):
    return json.loads(Path(__file__).with_name(scenario.recording).read_bytes())


def _compare_streams(folder, reference):
    expected = reference["physics_sha256"]
    names = {"qpos", "ctrl", "history", "raw", "commands", "targets"}
    if set(expected) != names:
        raise ValueError("incomplete demo reference")
    with np.load(folder / "physics.npz", allow_pickle=False) as data:
        if set(data.files) != names:
            raise ValueError("incomplete demo physics streams")
        hashes = {k: digest(data[k].tobytes()) for k in expected}
    return hashes, {k: hashes[k] == v for k, v in expected.items()}


def demo(output, *, scene="kitchen", viewer=None):
    """Re-execute archived decisions through the same agent and physics as a new model."""
    output = Path(output)
    scenario = _scenario(scene)
    reference = _reference(scenario)
    if reference["task"] != scenario.task or reference["seed"] != scenario.seed:
        raise ValueError("demo and scene configuration differ")
    provider = RecordedDecisions(reference)
    result = simulate(
        provider,
        output,
        scene=scene,
        task=reference["task"],
        seed=reference["seed"],
        limit=reference["limit"],
        viewer=viewer,
    )
    hashes, matches = _compare_streams(output, reference)
    save(output / "comparison.json", matches)
    result["matches_recording"] = all(matches.values())
    result["adjusted_holds"] = provider.adjusted_holds
    # Separate numerical variation on another CPU from changes after recording.
    save(output / "summary.json", {**result, "physics_sha256": hashes})
    return result


def _verify_demo(folder, scene, log):
    reference = _reference(_scenario(scene.get("scene", "shelf")))
    turns = log["turns"]
    same_config = all(scene.get(key) == reference[key] for key in ("task", "seed", "limit"))
    if not same_config or len(turns) != len(reference["replies"]):
        raise ValueError("episode inputs differ from the packaged demonstration")
    provider = RecordedDecisions(reference)
    for i, row in enumerate(turns, 1):
        expected = provider.next_reply(row["input"]["observation"])
        if row.get("reply") != expected:
            raise ValueError(f"round {i}: reply differs from the packaged demonstration")
    hashes, matches = _compare_streams(folder, reference)
    summary = json.loads((folder / "summary.json").read_bytes())
    if summary.get("adjusted_holds", []) != provider.adjusted_holds:
        raise ValueError("demo adjusted holds do not match the recorded replies")
    # The original replay format omitted local hashes and matched the reference.
    if hashes != summary.get("physics_sha256", reference["physics_sha256"]):
        raise ValueError("demo physics stream digest mismatch")
    recorded = json.loads((folder / "comparison.json").read_bytes())
    if canonical(matches) != canonical(recorded) or (
        "matches_recording" in summary and summary["matches_recording"] is not all(matches.values())
    ):
        raise ValueError("demo comparison does not match the recorded streams")


def verify_episode(folder: Path):
    """Correlate every prompt, action receipt and timestamp with the physical recording."""
    from ..replay import verify

    folder = Path(folder)
    public = folder / "public"
    scene = json.loads((folder / "scene.json").read_bytes())
    # Episodes before the kitchen release used the single-can shelf without a scene key.
    scenario = _scenario(scene.get("scene", "shelf"))
    outcome = (folder / "outcome.txt").read_text().strip()
    if outcome == "interrupted":
        raise ValueError(
            "interrupted episode cannot be verified as complete. "
            "Inspect the partial evidence in public/, physics.npz and summary.json."
        )
    if scene.get("controller") in ("anchor", "sonic"):
        from .anchor.verify import verify_five_point

        return verify_five_point(folder, scene, outcome)
    policy = verify_assets() / POLICY_REL
    if (
        scene.get("checkpoint") != "stable1000"
        or scene.get("actor_sha256") != digest((policy / "actor.onnx").read_bytes())
        or scene.get("predictive_forward") is not True
    ):
        raise ValueError("Stable-1000 checkpoint or controller configuration mismatch")
    log = json.loads((public / "trace.json").read_bytes())
    for i, row in enumerate(log["turns"], 1):
        if row.get("result") == "interrupted" or "reply" not in row:
            raise ValueError(
                f"round {i} is incomplete. Inspect public/{i:03d}/ and public/trace.json."
            )
    if scene.get("provider") == RecordedDecisions.__name__ or (folder / "comparison.json").exists():
        _verify_demo(folder, scene, log)
    if log["task"] != scene["task"] or log["limit"] != scene["limit"] or log["body"] != "g1":
        raise ValueError("episode configuration mismatch")
    if (public / "system.txt").read_text() != SYSTEM:
        raise ValueError("system prompt mismatch")
    steps = verify(log, public / "media")
    expected = steps[-1]["status"]
    if outcome != (expected if expected in ("finish", "abort") else "request_limit"):
        raise ValueError("episode outcome mismatch")
    at = 1800
    for i, row in enumerate(log["turns"], 1):
        path = public / f"{i:03d}"
        for name in ("reply", "prompt"):
            if digest((path / (name + ".txt")).read_bytes()) != row[name + "_sha256"]:
                raise ValueError(f"round {i}: saved {name} mismatch")
        if row["at_ms"] != at or row["end_ms"] < at or row["end_ms"] % 20:
            raise ValueError("inconsistent execution clock")
        if row["result"] != "accepted" and row["end_ms"] != at:
            raise ValueError("unexpected movement")
        at = row["end_ms"]
    report = scenario.audit(folder, outcome, compare=True)
    if report["steps"] != at + 20 * scenario.finish_ticks * (outcome == "finish"):
        raise ValueError("physics duration mismatch")
    return report
