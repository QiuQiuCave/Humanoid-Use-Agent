"""Spectator-only kitchen cinematography. Called after physics and decisions are saved."""

from typing import NamedTuple

import mujoco as mj
import numpy as np

try:
    from PIL import Image, ImageFilter
except ImportError:
    Image = None  # The close-ups still render, with the background in focus.


class Shot(NamedTuple):
    start_s: int
    anchor: str
    offset: tuple[float, float, float]
    azimuth: float
    pitch: float
    distance: float
    arc: float
    zoom: float


# The website's continuous edit. Coordinates describe the observer, never body commands.
SHOTS = (
    Shot(0, "fixed", (-1.25, 0, 0.86), 126, 20, 4.94, -4, 0.96),
    Shot(6, "base", (0.45, 0, 0.85), -138, 24, 2.85, 19, 0.95),
    Shot(16, "base", (0.22, 0, 0.85), 50, 10, 2.56, 18, 0.90),
    Shot(26, "fixed", (0.22, 0.03, 0.95), 122, 40, 1.95, -16, 0.84),
    Shot(32, "fixed", (0.29, 0.12, 1.0), 52, 28, 1.68, 15, 0.80),
    Shot(37, "detail", (-0.025, 0, 0.045), 126, 48, 0.92, -23, 0.90),
    Shot(42, "fixed", (0.11, -0.25, 0.93), -55, 23, 2.67, 18, 0.92),
    Shot(49, "fixed", (-0.08, -1, 0.64), -169, 58, 2.44, -14, 0.95),
    Shot(58, "base", (0, -0.13, 0.85), 168, 10, 2.62, 24, 0.89),
    Shot(67, "fixed", (0.55, -2, 0.91), 80, 34, 2.49, 16, 0.94),
    Shot(74, "fixed", (0.92, -2, 1.15), 119, 12, 1.51, -27, 0.87),
    Shot(78, "detail", (-0.08, 0, 0.045), 88, 17, 0.84, 13, 1.20),
)


def _smooth(track, sigma):
    """Filter the camera only. Poses sent to MuJoCo are always the original samples."""
    radius = 3 * sigma
    weights = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    kernel = weights / weights.sum()
    return np.column_stack(
        [np.convolve(np.pad(c, radius, mode="edge"), kernel, mode="valid") for c in track.T]
    )


def _edit(model, poses, fps):
    # Match the 50 Hz tracking clock used by the website, including the terminal sample.
    samples = poses[::20]
    base = samples[:, :3].copy()
    base[:, 2] = 0
    can = model.body("prop_0").id
    start = model.jnt_qposadr[model.body_jntadr[can]]
    centers = {
        "base": _smooth(base, 18),
        "detail": _smooth(samples[:, start : start + 3], 9),
    }
    stops = [shot.start_s * fps for shot in SHOTS[1:]] + [len(samples) // 2]
    for shot, stop in zip(SHOTS, stops, strict=True):
        first = shot.start_s * fps
        for i in range(first, stop):
            t = (i - first) / (stop - first)
            t = t * t * (3 - 2 * t)
            center = shot.offset
            if shot.anchor != "fixed":
                center = centers[shot.anchor][i * 2] + shot.offset
            distance = shot.distance * (1 + (shot.zoom - 1) * t)
            azimuth = shot.azimuth - 180 + shot.arc * t
            yield center, azimuth, -shot.pitch, distance, 41, shot.anchor == "detail"


def _follow(model, poses, hand):
    """New rollouts have their own timing and route. Track the base or the gripper."""
    w, x, y, z = poses[:, 3:7].T
    heading = np.unwrap(np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    yaw = _smooth(heading[:, None], 6 if hand else 10)[:, 0]
    if hand:
        data = mj.MjData(model)
        tcp = data.site("left_tcp")
        centers = np.empty((len(poses), 3))
        for q, xyz in zip(poses, centers, strict=True):
            data.qpos[:] = q
            mj.mj_kinematics(model, data)
            xyz[:] = tcp.xpos
        # Keep the spectator behind the lowered hand so the table edge cannot
        # block the approach. Orbit toward the fingertips as the gripper rises.
        height = _smooth(centers[:, 2:3], 9)[:, 0]
        raised = np.clip((height - 0.775) / 0.245, 0, 1)
        raised = raised**2 * (3 - 2 * raised)
        for center, angle, t in zip(_smooth(centers, 2), yaw, raised, strict=True):
            center[2] -= 0.025
            yield center, np.degrees(angle) - 55 - 70 * t, -16 - 15 * t, 0.51, 48, False
        return

    # Wide establishing view, then a closer side view. Shorten the camera boom
    # near the kitchen walls to keep the spectator inside the room.
    xy = _smooth(poses[:, :2], 6)
    wide = np.clip(1 - np.linalg.norm(xy - xy[0], axis=1) / 2.7, 0, 1)
    wide = wide**2 * (3 - 2 * wide)
    center = xy + (0.24 + 1.43 * wide[:, None]) * np.column_stack((np.cos(yaw), np.sin(yaw)))
    az = yaw + np.radians(90 - 15 * wide)
    direction = np.column_stack((np.cos(az), np.sin(az))) * np.cos(np.radians(35))
    bounds = np.array([4.30, 4.15]) - 0.76
    limits = (bounds - np.sign(direction) * center) / np.maximum(abs(direction), 1e-8)
    distance = np.clip(limits.min(axis=1), 0.72, 2.65 + 1.35 * wide)
    distance = np.minimum(distance, _smooth(distance[:, None], 6)[:, 0])
    fovy = 2 * np.degrees(np.arctan((1.04 + 0.40 * wide) / distance))
    for i, (x, y) in enumerate(center):
        yield (x, y, 0.76), np.degrees(az[i]) - 180, -35, distance[i], fovy[i], False


def camera_path(model, qpos, fps, recorded, hand):
    if recorded and not hand and len(qpos) == 82501:
        return _edit(model, qpos, fps)
    return _follow(model, qpos[: -1 : 1000 // fps], hand)


def closeup(renderer, pixels, distance):
    """Post-process only the saved-run spectator image. No depth is sent to the agent."""
    if Image is None:
        return pixels
    rgb = Image.fromarray(pixels)
    renderer.enable_depth_rendering()
    try:
        depth = renderer.render()[::4, ::4]
    finally:
        renderer.disable_depth_rendering()
    alpha = np.clip((depth - 1.22 * distance) / 0.62, 0, 1)
    mask = Image.fromarray((255 * alpha).astype("uint8")).filter(ImageFilter.GaussianBlur(0.72))
    far = rgb.resize(mask.size, Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(1.45))
    rgb.paste(
        far.resize(rgb.size, Image.Resampling.BILINEAR),
        mask=mask.resize(rgb.size, Image.Resampling.BILINEAR),
    )
    return rgb
