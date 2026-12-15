"""One persistent Anchor history and camera set per simulated world."""

from contextlib import contextmanager

from ..kitchen import SEED, kitchen
from ..kitchen_eval import WARMUP
from ..rgb import Cameras, png
from ..runtime import save
from .assets import root
from .bridge import CHECKPOINT, open_anchor
from .controller import DirectAnchor
from .protocol import Decisions


class AnchorBody:
    def __init__(self, robot, cameras):
        self.sim = robot
        self.model = robot.plant.model
        self.initial_qpos = robot.states[0]
        self.cameras = cameras
        self.decisions = Decisions()
        self.observation = None
        self.pending = False
        self.grip_at_ms = None

    def warmup(self):
        if self.sim.ms:
            raise RuntimeError("already warmed up")
        self.sim.hold(WARMUP // 20, trim=False)

    def request(self, task, remaining, dialogue=None):
        if not self.sim.ms:
            raise RuntimeError("warm up before observing")
        if self.observation is None:
            self.observation, photos = self.sim.observe(self.cameras, self.decisions.version)
            self.images = tuple(png(im) for im in photos)
        self.pending = True
        return self.decisions.request(task, remaining, self.observation, self.images, dialogue)

    def apply(self, raw, number):
        if not self.pending:
            raise RuntimeError("no pending decision")
        self.pending = False
        result, error, path = self.decisions.submit(raw, self.sim.ref)
        self.grip_at_ms = None
        if path is not None:
            self.grip_at_ms = self.sim.execute(path)
            self.observation = None
        return result, error

    def save(self, folder):
        self.sim.save(folder)


@contextmanager
def open_body(viewer, folder, *, metadata=None):
    model = kitchen()
    with open_anchor(root(), folder / "controller.log") as controller, Cameras(model) as cameras:
        save(
            folder / "scene.json",
            {
                "controller": "anchor",
                "checkpoint": CHECKPOINT,
                "binary_sha256": controller.binary_sha256,
                "scene": "kitchen",
                "seed": SEED,
                **(metadata or {}),
            },
        )
        body = AnchorBody(DirectAnchor(controller, model, viewer), cameras)
        try:
            yield body
        finally:
            body.save(folder)
