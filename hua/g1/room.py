"""One free drink, a table and a two-tier shelf. Only the simulator builds this room."""

import mujoco as mj
import numpy as np

from .model import _camera, fixture

TABLE_Z = 0.86
LOW = (0.374, 0.17)
HIGH = (0.422, 0.255)


def _can(xy):
    # The original free cylinder determines inertia and contact. Decorative
    # surfaces are procedural, massless and excluded from all collisions.
    x, y = xy
    return mj.MjSpec.from_string(f"""
    <mujoco model="drink">
      <worldbody>
        <body name="test_cylinder" pos="{x} {y} {TABLE_Z + 0.06}">
          <freejoint name="cylinder_free"/>
          <geom name="cylinder_geom" type="cylinder" size=".02 .06" mass=".1"
                rgba=".78 .04 .035 1" friction="1 .005 .0001" condim="3"
                priority="1" solref=".008 1" solimp=".95 .99 .001"/>
          <geom type="cylinder" size=".0201 .001" pos="0 0 .0591" mass="0"
                contype="0" conaffinity="0" rgba=".8 .83 .84 1"/>
          <geom type="cylinder" size=".0201 .001" pos="0 0 -.0591" mass="0"
                contype="0" conaffinity="0" rgba=".8 .83 .84 1"/>
          <geom type="cylinder" size=".02005 .006" mass="0" contype="0"
                conaffinity="0" rgba="1 .86 .58 1"/>
        </body>
      </worldbody>
    </mujoco>""")


def room(seed):
    rng = np.random.default_rng(seed)
    spec = fixture()
    spec.strippath = False
    spec.body("pelvis").add_freejoint(name="floating_base")
    spec.option.cone = mj.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10
    world = spec.worldbody
    floor = world.geoms[0]
    floor.name = "floor"
    floor.contype = floor.conaffinity = 1
    spec.camera("side").name = "overview"
    _camera(world, "side", [1.60, 1.28, 1.70], [-1.42, -1.78, -0.92], 53)

    def box(name, x, y, z, dx, dy, dz, color):
        world.add_geom(
            name=name,
            type=mj.mjtGeom.mjGEOM_BOX,
            pos=[x, y, z],
            size=[dx, dy, dz],
            rgba=[*color, 1],
        )

    wood = [0.66, 0.52, 0.38]
    steel = [0.21, 0.33, 0.37]
    box("table", 0.58, 0.12, TABLE_Z - 0.02, 0.28, 0.44, 0.02, wood)
    for i, x in enumerate((0.34, 0.82)):
        for j, y in enumerate((-0.28, 0.52)):
            box(f"leg_{i}_{j}", x, y, 0.41, 0.02, 0.02, 0.41, steel)
    for i, z in enumerate((0.37, 0.84)):
        box(f"shelf_{i}", 0.08, -1.39, z - 0.018, 0.51, 0.19, 0.018, [0.52, 0.68, 0.67])
    for i, x in enumerate((-0.415, 0.575)):
        for j, y in enumerate((-1.56, -1.22)):
            box(f"post_{i}_{j}", x, y, 0.48, 0.015, 0.015, 0.48, steel)
    spec.attach(_can(rng.uniform(LOW, HIGH)), prefix="", frame=world.add_frame())
    return spec.compile()
