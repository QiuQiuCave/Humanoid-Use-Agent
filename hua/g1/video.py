"""Offline G1 spectator cameras. Only recorded joint and base poses are rendered."""

import json
import subprocess
import textwrap
from pathlib import Path
from tempfile import TemporaryDirectory

import mujoco as mj
import numpy as np

from .room import room

WIDTH, HEIGHT, FPS = 960, 540, 25


def _camera_path(model, data, poses, hand):
    """Smooth the viewing position and angle, keeping the recorded movement intact."""
    track = np.empty((len(poses), 4))
    pelvis = data.body("pelvis")
    tcp = data.site("left_tcp")
    for row, pose in zip(track, poses, strict=True):
        data.qpos[:] = pose
        mj.mj_kinematics(model, data)
        row[:3] = tcp.xpos if hand else pelvis.xpos
        row[3] = np.arctan2(pelvis.xmat[3], pelvis.xmat[0])
    track[:, 3] = np.rad2deg(np.unwrap(track[:, 3]))
    radius = 2 if hand else 8
    padded = np.pad(track, ((radius, radius), (0, 0)), mode="edge")
    path = np.lib.stride_tricks.sliding_window_view(padded, 2 * radius + 1, axis=0).mean(-1)
    if hand:
        path[:, 3] += 151
    else:
        # Share the frame between the moving robot and both work surfaces.
        path[:, 0] = 0.10 + 0.50 * path[:, 0]
        path[:, 1] = -0.36 + 0.32 * path[:, 1]
        path[:, 2] = 0.54
        path[:, 3] = 153 + 0.14 * path[:, 3]
    return path


def _caption(task, directory):
    # Use a private text file and disable drawtext expansion. The instruction never
    # enters either the filter language or the subprocess argument list.
    lines = textwrap.wrap(task, width=70)
    header = 22 + 26 * len(lines)
    if not lines or header > HEIGHT // 2:
        raise ValueError("expected a nonempty task fitting a video caption")
    (directory / "task.txt").write_text("\n".join(lines), encoding="utf-8")
    return header, (
        f"pad={WIDTH}:{HEIGHT}:0:{header}:color=0x10262e,"
        "drawtext=font='DejaVu Sans Bold':text='HUA  /  G1':fontcolor=0x7ef1ca:"
        f"fontsize=17:x=20:y=({header}-text_h)/2,"
        "drawtext=font='DejaVu Sans Mono':textfile=task.txt:expansion=none:"
        f"fontcolor=white:fontsize=18:line_spacing=5:x=146:y=({header}-text_h)/2"
    )


def render(folder: Path, output: Path, *, view: str = "follow") -> None:
    """Encode a 1× MP4 from the 1 kHz physics log without stepping the simulator."""
    folder, output = Path(folder), Path(output)
    if output.exists():
        raise FileExistsError(output)
    if view not in ("follow", "hand"):
        raise ValueError("expected follow or hand")
    if output.suffix.lower() != ".mp4":
        raise ValueError("expected an .mp4 destination")
    scene = json.loads((folder / "scene.json").read_bytes())
    model = room(scene["seed"])
    with np.load(folder / "physics.npz", allow_pickle=False) as archive:
        qpos = archive["qpos"]
    if qpos.ndim != 2 or qpos.shape[1] != model.nq or len(qpos) < 2:
        raise ValueError("incompatible G1 physics log")
    # Row zero is the initial pose. The last row marks the end of the final interval.
    poses = qpos[: -1 : 1000 // FPS]
    if not np.isfinite(poses).all():
        raise ValueError("non-finite G1 pose")
    hand = view == "hand"
    data = mj.MjData(model)
    path = _camera_path(model, data, poses, hand)
    camera = mj.MjvCamera()
    camera.type = mj.mjtCamera.mjCAMERA_FREE
    camera.distance = 0.52 if hand else 2.64
    camera.elevation = -18 if hand else -24
    model.vis.global_.fovy = 39 if hand else 44
    model.vis.global_.offwidth, model.vis.global_.offheight = WIDTH, HEIGHT
    options = mj.MjvOption()
    options.geomgroup[3:] = 0
    options.sitegroup[:] = 0

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        directory = Path(tmp)
        header, overlay = _caption(scene["task"], directory)
        height = HEIGHT - header
        command = [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{height}",
            "-framerate",
            str(FPS),
            "-i",
            "pipe:0",
            "-vf",
            overlay,
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "movie.mp4",
        ]
        with (
            mj.Renderer(model, height=height, width=WIDTH) as renderer,
            subprocess.Popen(command, stdin=subprocess.PIPE, cwd=directory) as writer,
            writer.stdin as stream,
        ):
            for i, (pose, position) in enumerate(zip(poses, path, strict=True)):
                data.time, data.qpos[:] = i / FPS, pose
                mj.mj_kinematics(model, data)
                mj.mj_comPos(model, data)
                mj.mj_camlight(model, data)
                camera.lookat[:] = position[:3]
                camera.azimuth = position[3]
                renderer.update_scene(data, camera=camera, scene_option=options)
                pixels = renderer.render()
                pixels[:3, : round(WIDTH * (i + 1) / len(poses))] = [126, 241, 202]
                stream.write(pixels.tobytes())
        if writer.returncode:
            raise RuntimeError(f"ffmpeg failed with exit code {writer.returncode}")
        (directory / "movie.mp4").replace(output)
