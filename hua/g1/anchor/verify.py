"""Check the public decision stream against the saved 50 Hz reference and 1 kHz physics."""

import json
import re

import numpy as np

from ...action import canonical
from ...replay import digest
from .. import kitchen_eval
from ..kitchen import SEED
from .bridge import CHECKPOINT
from .episode import AnchorReplay, _comparison, _digests
from .five_point import Frame, packet
from .prompt import system_for
from .protocol import Decisions


def _check(condition, message):
    if not condition:
        raise ValueError(f"HUA-5P verification failed: {message}")


def _check_media(public, keys):
    _check(len(keys) == 3, "expected three images")
    for key in keys:
        _check(re.fullmatch("[0-9a-f]{64}", key), "invalid image name")
        _check(
            digest((public / "media" / (key + ".png")).read_bytes()) == key, "RGB digest mismatch"
        )


def _verify_turns(public, log, recorded, nominal, outcome, backend):
    turns = log["turns"]
    budget = log["limit"]
    _check(bool(turns) and len(turns) <= budget, "empty or over budget")
    decisions = Decisions(backend)
    ref = nominal[0]
    grip = 0
    at = kitchen_eval.WARMUP
    last_rejection = None
    terminal = None
    for i, row in enumerate(turns):
        _check(terminal is None and row["at_ms"] == at, "unexpected round or start time")
        keys = row["rgb_sha256"]
        _check_media(public, keys)
        obs = row["input"]["observation"]
        _check(
            obs["state_version"] == decisions.version and obs["grip"] == grip,
            "observation version or grip",
        )
        _check(obs["reference"] == packet(Frame.at(ref).local(ref)), "reference pose")
        if last_rejection is not None:
            _check(last_rejection == (obs, keys), "observation changed after rejection")
        req = decisions.request(log["task"], budget - i, obs, ())
        _check(canonical({**row["input"], "task": log["task"]}) == req.payload, "history or budget")
        reply = row["reply"]
        for name, text in (("prompt", req.prompt), ("reply", reply)):
            raw = (public / f"{i + 1:03}" / (name + ".txt")).read_bytes()
            _check(
                raw == text.encode() and digest(raw) == row[name + "_sha256"],
                f"round {i + 1} {name}",
            )
        if recorded:
            _check(reply == recorded.respond(req), "changed demonstration decision")
        result, error, path = decisions.submit(reply, ref)
        _check((row["result"], row["error"]) == (result, error), "receipt")
        last_rejection = (obs, keys) if result == "rejected" else None
        gripped = None
        if path is not None:
            count = len(path.poses) - 1
            _check(
                np.array_equal(nominal[at // 20 : at // 20 + count], path.poses[:-1]), "trajectory"
            )
            end = at + 20 * (count + (78 if path.steps == 0 else 46))
            if path.grip != grip:
                gripped = end
                end += 32 * 20
            ref = path.poses[-1]
            grip = path.grip
            _check(np.all(nominal[at // 20 + count : end // 20] == ref), "settling reference")
            at = end
        elif result in ("abort", "finish"):
            terminal = result
        _check(row["end_ms"] == at and row.get("grip_at_ms") == gripped, "execution time")
    if terminal is None:
        _check(len(turns) == budget, "premature stop")
    _check((terminal or "request_limit") == outcome, "outcome")
    if recorded:
        _check(len(recorded.data["replies"]) == len(turns), "truncated demonstration")
    return at + (kitchen_eval.WINDOW if terminal == "finish" else 0)


def verify_five_point(folder, scene, outcome):
    public = folder / "public"
    log = json.loads((public / "trace.json").read_bytes())
    summary = json.loads((folder / "summary.json").read_bytes())
    backend = scene["controller"]
    _check(summary["controller"] == backend, "controller")
    if backend == "sonic":
        from ..sonic.assets import CHECKPOINT as SONIC_CHECKPOINT
        from ..sonic.assets import FILES

        _check(
            scene["checkpoint"] == SONIC_CHECKPOINT and scene["sonic_files"] == FILES,
            "SONIC checkpoint",
        )
    else:
        _check(backend == "anchor" and scene["checkpoint"] == CHECKPOINT, "Anchor checkpoint")
    _check(
        scene["scene"] == "kitchen" and scene["seed"] == SEED,
        "checkpoint or scene",
    )
    _check(
        log["body"] == "g1" and all(log[k] == scene[k] for k in ("limit", "task")), "configuration"
    )
    _check((public / "system.txt").read_text() == system_for(backend), "system prompt")
    _check(_digests(folder) == summary["physics_sha256"], "physical streams")
    recorded = None
    comp = folder / "comparison.json"
    if scene["provider"] == AnchorReplay.__name__ or comp.exists():
        recorded = AnchorReplay()
        _check(log["task"] == recorded.data["task"] and log["limit"] == 40, "demo task or budget")
    if backend == "sonic":
        _check(not comp.exists() and "matches_recording" not in summary, "cross-backend comparison")
        _check(summary.get("replay_source") == ("anchor" if recorded else None), "replay source")
        _check(summary["model_calls"] == (0 if recorded else len(log["turns"])), "model calls")
    elif recorded:
        expected = _comparison(folder, recorded.data)
        _check(
            json.loads(comp.read_bytes()) == expected
            and summary["matches_recording"] is all(expected.values()),
            "demo comparison",
        )
    with np.load(folder / "physics.npz", allow_pickle=False) as data:
        nominal = data["nominal"]
        steps = _verify_turns(public, log, recorded, nominal, outcome, backend)
        _check(steps == len(nominal) * 20 == len(data["ctrl"]), "physics duration")
    _check(
        summary["requests"] == len(log["turns"])
        and summary["outcome"] == outcome
        and summary["simulation_seconds"] == steps / 1000,
        "summary",
    )
    return kitchen_eval.audit(folder, outcome, compare=True)
