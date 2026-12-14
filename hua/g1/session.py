"""Observation-bound skill dispatch. No provider, credentials or trial budget here."""

from dataclasses import asdict, dataclass
from typing import Protocol

import numpy as np

from .motion import require
from .rgb import Cameras


@dataclass(frozen=True)
class Profile:
    name: str
    hand: str
    tool: str
    skills: tuple[str, ...]
    max_opening_m: float | None = None


class Backend(Protocol):
    def base(self) -> np.ndarray: ...
    def state(self, version, base, cameras) -> dict: ...
    def prepare(self, packet, version, base): ...
    def execute(self, base, plan, request): ...


class Session:
    """Only state and raw RGB are policy inputs. Finish requests are not verdicts."""

    def __init__(self, profile: Profile, robot: Backend, plant):
        self.profile, self.robot, self.plant = profile, robot, plant
        names = ("head", f"{profile.hand}_wrist", "side")
        self.cameras = Cameras(plant.model, names)
        self.version = 1
        self._base = None
        self.outcome = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.cameras.close()

    def observe(self):
        require(self.outcome is None, "ended")
        base = self.robot.base()
        rgb, calibration = self.cameras.frames(self.plant.data, (base[:3, 3], base[:3, :3]))
        state = self.robot.state(self.version, base, calibration)
        state["platform"] = asdict(self.profile)
        self._base = base.copy()
        return state, rgb

    def submit(self, packet, *, request=None):
        """A rejected proposal consumes a request, but keeps the observation version."""
        require(self.outcome is None, "ended")
        require(self._base is not None, "observe_first")
        require(request is None or (type(request) is int and request >= self.version))
        require(isinstance(packet, dict) and type(packet.get("state_version")) is int)
        require(packet["state_version"] == self.version, "stale")
        require(packet.get("type") in self.profile.skills, "unsupported")
        plan = self.robot.prepare(packet, self.version, self._base)
        base, self._base = self._base, None
        if packet["type"] in ("abort", "finish"):
            self.outcome = packet["type"]
            return
        try:
            self.robot.execute(base, plan, self.version if request is None else request)
        except Exception:
            # A partly executed movement must never be retried on an old frame.
            self.outcome = "interrupted"
            raise
        self.version += 1
