"""Locate and check the G1 Mode 15 and Stable-1000 deployment files offline."""

import os
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

URDF_REL = Path("g1_description/g1_29dof_mode_15_with_dex1_1.urdf")
POLICY_REL = Path("policy/hua_loco/stable1000")
_EXPECTED = {
    URDF_REL: "1a0a4f493d6686cd93952d8e67d6144d4c337929151c745e0440b8a28f08ed1a",
    POLICY_REL / "actor.onnx": "cf4067087eabfb6b8d56d514705ffb1f39f32cebdde7defad506ea9c8102b62a",
    POLICY_REL / "config.json": "7dbe26cfd3ea9da69e9214b5a2cdb6e59fcace5bd8e6cce30ee6dbbe6f74e054",
    POLICY_REL / "parity.npz": "604f7e1f8f8bdda0478dcb219625686ff380d615d07d764c786d318a83dfd99c",
}
_MESH_DIGEST = "429e35f0298e7e5cf080959bceb0c213b77763f3b83be87fe931b787a74171ae"
_HINT = (
    "Set HUA_G1_ASSETS to the directory containing g1_description/ and policy/. "
    "See docs/g1-assets.md."
)


def assets_root() -> Path:
    """Use exactly one root. Importing the protocol never requires installed assets."""
    configured = os.environ.get("HUA_G1_ASSETS")
    if configured:
        return Path(configured).expanduser().resolve()
    packaged = Path(__file__).resolve().parent / "resources"
    return packaged if packaged.is_dir() else Path(__file__).resolve().parents[2]


def _read(root: Path, relative: Path) -> bytes:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(f"Missing G1 asset {relative.as_posix()}. {_HINT}")
    return path.read_bytes()


def verify_assets() -> Path:
    """Check the exact model, meshes and controller before starting MuJoCo."""
    root = assets_root()
    meshes = set()
    for name, expected in _EXPECTED.items():
        raw = _read(root, name)
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"G1 asset SHA-256 mismatch for {name.as_posix()}. {_HINT}")
        if name == URDF_REL:
            # Only parse filenames from the digest-verified robot description.
            meshes = {
                URDF_REL.parent / link.attrib["filename"]
                for link in ElementTree.fromstring(raw).iter("mesh")
            }

    manifest = sha256()
    for name in sorted(meshes):
        digest = sha256(_read(root, name)).hexdigest()
        manifest.update(f"{digest}  {name.as_posix()}\n".encode("utf-8"))
    if manifest.hexdigest() != _MESH_DIGEST:
        raise ValueError(f"G1 mesh set SHA-256 mismatch. {_HINT}")
    return root
