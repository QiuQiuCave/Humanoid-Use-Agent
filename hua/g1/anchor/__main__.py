"""Install only the pinned Anchor offline CPU target in the user's cache."""

import argparse
import hashlib
import platform
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

from .assets import REVISION, root

ORT = "onnxruntime-linux-x64-1.16.3"
RESOURCES = {
    "source.tgz": (
        f"https://codeload.github.com/ArchonRobotics/anchor/tar.gz/{REVISION}",
        "d8e3b38a1b183aeee924c6195617d37afa35d760e657c0849c23874829fd690b",
    ),
    "ort.tgz": (
        f"https://github.com/microsoft/onnxruntime/releases/download/v1.16.3/{ORT}.tgz",
        "b072f989d6315ac0e22dcb4771b083c5156d974a3496ac3504c77f4062eb248e",
    ),
    "json.hpp": (
        "https://raw.githubusercontent.com/nlohmann/json/v3.11.3/single_include/nlohmann/json.hpp",
        "9bea4c8066ef4a1c206b2be5a36302f8926f7fdc6087af5d20b417d0cf103ea6",
    ),
    "policy.tgz": (
        "https://huggingface.co/ArchonRobotics/anchor/resolve/"
        "b63cbc26d96be4726896afafa8b116852252eca0/anchor_1_release_v0_policy.tar.gz",
        "c748503517cc7835870d6bcd411ddd3ba2cf09ebf7b3d9dee41a12242376498a",
    ),
}


def fetch(folder, filename):
    url, expected = RESOURCES[filename]
    path = folder / filename
    print(f"Downloading {url}", flush=True)
    with urlopen(url, timeout=120) as src, path.open("wb") as out:
        shutil.copyfileobj(src, out)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {filename}")
    return path


def unpack(archive, dest):
    # Only pinned regular files, never archive-provided links or permissions.
    with tarfile.open(archive) as tar:
        for item in tar:
            if not item.isfile():
                continue
            out = dest / item.name
            if not out.resolve().is_relative_to(dest.resolve()):
                raise ValueError("unsafe archive path")
            out.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(item) as src, out.open("wb") as target:
                shutil.copyfileobj(src, target)


def build(target):
    from .bridge import open_anchor

    if target.exists():
        with tempfile.TemporaryDirectory() as tmp, open_anchor(target, Path(tmp) / "check.log"):
            return
    if (platform.system(), platform.machine()) != ("Linux", "x86_64") or not shutil.which("c++"):
        raise ValueError("Use Linux x86-64 with a C++20 compiler (Ubuntu: install g++).")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)
        unpack(fetch(work, "source.tgz"), work)
        tree = work / f"anchor-{REVISION}"
        deploy = tree / "deploy"
        unpack(fetch(work, "ort.tgz"), deploy / "thirdparty")
        include = work / "headers/nlohmann"
        include.mkdir(parents=True)
        fetch(work, "json.hpp").rename(include / "json.hpp")
        unpack(fetch(work, "policy.tgz"), tree)
        # Same sources, floating-point settings and ORT as the upstream CPU build.
        ort = deploy / "thirdparty" / ORT
        src = deploy / "src/g1/g1_deploy_onnx_ref"
        binary = deploy / "target/release/anchor_offline_policy"
        binary.parent.mkdir(parents=True, exist_ok=True)
        print("Building Anchor 1 CPU tracker...", flush=True)
        subprocess.run(
            [
                "c++",
                "-O3",
                "-DNDEBUG",
                "-std=gnu++20",
                "-fno-fast-math",
                "-I",
                include.parent,
                "-I",
                src / "include",
                "-I",
                deploy / "src",
                "-isystem",
                ort / "include",
                deploy / "offline/offline_policy.cpp",
                *(
                    src / "src" / f"{f}.cpp"
                    for f in ("fk", "sparse_observation", "state_logger", "file_sink")
                ),
                ort / "lib/libonnxruntime.so.1.16.3",
                f"-Wl,-rpath,$ORIGIN/../../thirdparty/{ORT}/lib",
                "-o",
                binary,
            ],
            check=True,
        )

        with open_anchor(tree, work / "check.log"):
            pass
        tree.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["setup"])
    parser.parse_args()
    target = root()
    print("Anchor 1 model: CC BY-NC 4.0. See https://huggingface.co/ArchonRobotics/anchor")
    try:
        build(target)
    except (
        ValueError,
        OSError,
        subprocess.CalledProcessError,
        tarfile.TarError,
        RuntimeError,
    ) as exc:
        parser.error(str(exc))
    print(f"Installed Anchor 1 in {target}")


if __name__ == "__main__":
    main()
