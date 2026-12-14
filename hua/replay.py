"""Verify recorded action decisions by rebuilding the public side of a HUA episode."""

import hashlib
import json
import math
import re
from pathlib import Path

from .action import Rejected, canonical
from .agent import Agent
from .prompt import SUFFIX, SYSTEM


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _compare_memory(actual, expected):
    # The original controller used BLAS. Only transformed point coordinates
    # may differ by rounding when recomputed with Python arithmetic.
    for p, q in zip(actual["landmarks"], expected["landmarks"], strict=True):
        for a, b in zip(p["xyz_m"], q["xyz_m"], strict=True):
            if not math.isclose(a, b, rel_tol=0, abs_tol=1e-12):
                raise ValueError("landmark transform drift")
        p["xyz_m"] = q["xyz_m"]
    if canonical(actual) != canonical(expected):
        raise ValueError("memory drift")


def verify(data: dict, media: Path | None = None) -> list[dict]:
    """Replay a trace with no inference, physics, clock delays or network calls."""
    agent = Agent(data["body"], data["task"], data["limit"])
    steps = []
    last_ms, last_images = -1, None
    for index, turn in enumerate(data["turns"], 1):
        recorded = turn["input"]
        version = agent.version
        at = turn["at_ms"]
        fresh = agent.observation is None
        if type(at) is not int or at < 0 or (index > 1 and at < last_ms):
            raise ValueError("invalid simulation clock")
        images = turn["rgb_sha256"]
        if len(images) != 3 or not all(re.fullmatch("[0-9a-f]{64}", k) for k in images):
            raise ValueError("invalid image digests")
        if media is not None:
            for key in images:
                if digest((media / (key + ".png")).read_bytes()) != key:
                    raise ValueError("RGB digest mismatch")
        if fresh:
            agent.capture(recorded["observation"])
        elif at != last_ms or images != last_images:
            raise ValueError("rejection changed the frame")
        last_ms, last_images = at, images
        # Restore the original prompt from stored fields and the common profile.
        expected = {**recorded, "body": agent.body, "task": agent.task}
        prompt = SYSTEM + SUFFIX + canonical(expected)
        if digest(prompt.encode()) != turn["prompt_sha256"]:
            raise ValueError(f"round {index}: prompt digest mismatch")
        actual = json.loads(agent.payload())
        _compare_memory(actual.pop("memory"), expected.pop("memory"))
        if canonical(actual) != canonical(expected):
            raise ValueError(f"round {index}: public input drift")
        if digest(turn["reply"].encode()) != turn["reply_sha256"]:
            raise ValueError(f"round {index}: response digest mismatch")

        def recorded_execution(_action, turn=turn):
            if turn["result"] == "rejected":
                raise Rejected(turn["error"])

        result = agent.submit(turn["reply"], recorded_execution)
        if result != turn["result"] or turn["error"] != agent.error:
            raise ValueError(f"round {index}: inconsistent recorded receipt")
        if result == "rejected" and agent.error == "format":
            action = {"type": "invalid"}
        else:
            action = json.loads(turn["reply"])["action"]
        steps.append(
            {
                "round": index,
                "state_version": version,
                "at_ms": at,
                "action": action["type"],
                "status": result,
                "error": agent.error,
            }
        )
    if agent.outcome not in ("finish", "abort", "request_limit"):
        raise ValueError("incomplete episode")
    return steps
