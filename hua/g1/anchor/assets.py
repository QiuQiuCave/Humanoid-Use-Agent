"""Locate a local installation without downloading anything during a run."""

import os
from pathlib import Path

REVISION = "6d8f0db5fec4d8196706e3183ef208bf4c934307"


def root():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    default = cache / "hua" / f"anchor-{REVISION[:12]}"
    return Path(os.environ.get("HUA_ANCHOR_ROOT", default)).expanduser().resolve()
