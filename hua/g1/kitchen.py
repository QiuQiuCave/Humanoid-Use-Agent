"""Build the single furnished G1 kitchen on the simulation side of the interface."""

from pathlib import Path
from xml.etree import ElementTree

import mujoco as mj

from .assets import URDF_REL, assets_root

SEED = 1401
_SCENE = Path(__file__).resolve().with_name("kitchen")


def kitchen(seed: int = SEED) -> mj.MjModel:
    """Compile the registered mobile start, without a scene generator or a pose reset."""
    if type(seed) is not int or seed != SEED:
        raise ValueError(f"The kitchen has a fixed seed ({SEED})")

    # The MJCF is directly viewable in a source checkout. In a wheel or with
    # HUA_G1_ASSETS set, the same Unitree meshes live under a different root.
    root = ElementTree.parse(_SCENE / "scene.xml").getroot()
    root.find("compiler").attrib.update(
        meshdir=str(assets_root() / URDF_REL.parent / "meshes"),
        texturedir=str(_SCENE),
    )
    return mj.MjModel.from_xml_string(ElementTree.tostring(root, encoding="unicode"))
