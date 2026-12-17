"""External GEAR-SONIC default release. Do not load a variant by file name alone."""

import hashlib
import os
from pathlib import Path

FILES = {
    "model_encoder.onnx": "013ab0287236aa2721e13f1e936d699db982302d0de0bfcdae76d5c3245362d3",
    "model_decoder.onnx": "c7241a123eaa36b5d64bad19540efde93cac1ad443bd4572fd12ca99898118ed",
    "observation_config.yaml": "466d05947c78af6c76388adfb86e3a2a77b2a1d921a64883ed3d085ebf58de1b",
}
CHECKPOINT = "nvidia/GEAR-SONIC"


def root():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    base = Path(os.environ.get("HUA_SONIC_ROOT", cache / "hua" / "sonic")).expanduser()
    for folder in (base, base / "gear_sonic_deploy/policy/release"):
        if (folder / "model_encoder.onnx").is_file():
            return folder
    raise ValueError("Set HUA_SONIC_ROOT to the GEAR-SONIC default release. See docs/sonic.md.")


def verified_files():
    folder = root()
    result = {}
    for name, expected in FILES.items():
        entry = folder / name
        if not entry.is_file():
            raise ValueError(f"Missing SONIC file {name} under {folder}")
        data = entry.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"SONIC default release SHA-256 mismatch: {name}")
        result[name] = data
    return result
