"""Preserve the public G1 observation, memory and controllers between chat goals."""

import json
from contextlib import contextmanager

from ..action import canonical
from ..agent import Agent, Request
from ..prompt import SYSTEM
from ..replay import digest
from .assets import POLICY_REL, verify_assets
from .kitchen import SEED, kitchen
from .runtime import Simulation, save
from .squat import open_squat


class DialogueBody:
    def __init__(self, session, viewer):
        self.model = session.plant.model
        self.sim = Simulation(session, viewer)
        self.initial_qpos = self.sim.positions[0]
        self.agent = self.images = None
        self.pending = False

    def warmup(self):
        if self.sim.torques:
            raise RuntimeError("already warmed up")
        self.sim.hold(90)

    def request(self, task, remaining, dialogue):
        if not self.sim.torques:
            raise RuntimeError("warm up before observing")
        if self.agent is None:
            self.agent = Agent("g1", task, remaining)
        agent = self.agent
        if task != agent.task or agent.outcome in ("finish", "abort"):
            # Terminal declarations close a goal only. They do not consume
            # the pose held by Session or advance the observation version.
            agent.task, agent.outcome, agent.error = task, None, None
            agent.memory.refusals.clear()
        agent.remaining = remaining
        if agent.observation is None:
            state, self.images = self.sim.observe()
            agent.capture(state)
        payload = agent.payload()
        if dialogue:
            fields = json.loads(payload)
            fields["memory"]["dialogue"] = dialogue
            payload = canonical(fields)
        self.pending = True
        return Request(SYSTEM, payload, self.images)

    def save(self, folder):
        self.sim.save_physics(folder / "physics.npz")

    def apply(self, raw, number):
        if not self.pending:
            raise RuntimeError("no pending request")
        self.pending = False
        result = self.agent.submit(raw, self.sim.execute)
        return result, self.agent.error


@contextmanager
def open_body(viewer, folder):
    policy = verify_assets() / POLICY_REL
    save(
        folder / "scene.json",
        {
            "scene": "kitchen",
            "seed": SEED,
            "checkpoint": policy.name,
            "actor_sha256": digest((policy / "actor.onnx").read_bytes()),
            "predictive_forward": True,
        },
    )
    with open_squat(kitchen(), policy, predictive_forward=True) as session:
        body = DialogueBody(session, viewer)
        try:
            yield body
        finally:
            body.save(folder)
