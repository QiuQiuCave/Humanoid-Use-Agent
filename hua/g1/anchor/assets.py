"""Locate a local installation without downloading anything during a run."""

import os
import platform
from pathlib import Path

REVISION = "6d8f0db5fec4d8196706e3183ef208bf4c934307"


def root():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    # Preserve the original Linux x86-64 installation on shared home directories.
    system, machine = platform.system(), platform.machine()
    suffix = "" if (system, machine) == ("Linux", "x86_64") else f"-{system.lower()}-{machine}"
    default = cache / "hua" / f"anchor-{REVISION[:12]}{suffix}"
    return Path(os.environ.get("HUA_ANCHOR_ROOT", default)).expanduser().resolve()
