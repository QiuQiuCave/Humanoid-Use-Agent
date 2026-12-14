"""Build the G1 mode 15 / Dex1-1 fixed-pelvis test fixture from Unitree's URDF."""

import mujoco as mj
import numpy as np

from .assets import URDF_REL, assets_root

SIDES = ("left", "right")
ARM = (
    "shoulder_pitch",
    "shoulder_roll",
    "shoulder_yaw",
    "elbow",
    "wrist_roll",
    "wrist_pitch",
    "wrist_yaw",
)
LEG = ("hip_pitch", "hip_roll", "hip_yaw", "knee", "ankle_pitch", "ankle_roll")
BODY = (
    tuple(f"{side}_{part}_joint" for side in SIDES for part in LEG)
    + (
        "waist_yaw_joint",
        "waist_roll_joint",
        "waist_pitch_joint",
    )
    + tuple(f"{side}_{part}_joint" for side in SIDES for part in ARM)
)
FINGERS = tuple(f"{side}_dex1_finger_joint_{i}" for side in SIDES for i in (1, 2))
OPEN_M = 0.085
CLOSED_SLIDE_M = -0.020
TCP_X_M = 0.111  # Mid-pad, measured along +X from dex1_base_link.
DT = 0.001
PAD_PROFILE = "grip"


def slide(opening_m):
    if not 0 <= opening_m <= OPEN_M:
        raise ValueError("opening_m outside Dex1-1 travel")
    return CLOSED_SLIDE_M + opening_m / 2


def _camera(body, name, pos, forward, fovy):
    forward = np.array(forward, dtype=float)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    axes = np.column_stack((right, np.cross(right, forward), -forward))
    q = np.empty(4)
    mj.mju_mat2Quat(q, axes.ravel())
    body.add_camera(name=name, pos=pos, quat=q, fovy=fovy)


def _tool(spec, side, pad_profile):
    mount = spec.body(f"{side}_dex1_base_link")
    mount.add_site(name=f"{side}_tcp", pos=[TCP_X_M, 0, 0], size=[0.002] * 3)
    # Engineering camera pose. The URDF does not include wrist camera calibration.
    _camera(mount, f"{side}_wrist", [0.067, 0, 0.053], [TCP_X_M - 0.067, 0, -0.053], 87)
    for index, sign in ((1, -1), (2, 1)):
        finger = spec.body(f"{side}_dex1_finger_link_{index}")
        # The stock collision mesh starts at |Y|=22.94 mm at q=0.
        # Model a thin contact pad whose inner face is at |Y|=20 mm.
        # Equal priority lets the pad's torsional friction participate. Preserve
        # the opposing surface's solver parameters at that priority.
        grip = pad_profile == "grip"
        finger.add_geom(
            name=f"{side}_pad_{index}",
            type=mj.mjtGeom.mjGEOM_BOX,
            pos=[TCP_X_M, sign * 0.0215, 0],
            size=[0.030, 0.0015, 0.013],
            rgba=[0.09, 0.24, 0.29, 1],
            friction=[1.5 if grip else 1.0, 0.005, 0.0001],
            priority=int(grip),
            solmix=0.0 if grip else 1.0,
            solref=[0.005, 1],
            condim=4,
            density=0,
        )
        finger.joints[0].range[:] = [slide(0), slide(OPEN_M)]
    # Two mirrored slides, one aperture command per tool.
    spec.add_equality(
        type=mj.mjtEq.mjEQ_JOINT,
        name=f"{side}_drive",
        name1=f"{side}_dex1_finger_joint_1",
        name2=f"{side}_dex1_finger_joint_2",
        solref=[0.004, 1],
    )


def fixture(*, pad_profile=PAD_PROFILE):
    """Robot and static calibration scenery only. Preserve named fixed frames."""
    if pad_profile not in ("legacy", "grip"):
        raise ValueError("unknown Dex1-1 contact profile")
    spec = mj.MjSpec.from_file(str(assets_root() / URDF_REL))
    spec.compiler.fusestatic = False
    spec.option.timestep = DT
    spec.option.integrator = mj.mjtIntegrator.mjINT_IMPLICITFAST
    spec.body("pelvis").pos[:] = [0, 0, 0.793]
    for geom in spec.geoms:
        if geom.contype:
            geom.group = 3  # Hide collision hulls in RGB, retain their contacts.
    for side in SIDES:
        _tool(spec, side, pad_profile)
    for joint in spec.joints:
        joint.armature = 0.01
        joint.damping = 0.1
        spec.add_actuator(
            name=joint.name,
            target=joint.name,
            trntype=mj.mjtTrn.mjTRN_JOINT,
            ctrllimited=True,
            ctrlrange=joint.actfrcrange,
        )
    _camera(spec.body("d435_link"), "head", [0, 0, 0], [1, 0, 0], 68)
    _camera(spec.worldbody, "side", [1.10, 1.11, 1.60], [-0.94, -1.11, -0.85], 53)
    spec.visual.map.znear = 0.001
    spec.visual.headlight.ambient[:] = [0.48, 0.48, 0.48]
    spec.worldbody.add_light(pos=[0.3, -1, 2.6], dir=[0, 0.3, -1], diffuse=[0.55, 0.55, 0.55])
    spec.add_texture(
        name="sky",
        type=mj.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mj.mjtBuiltin.mjBUILTIN_GRADIENT,
        width=256,
        height=256,
        rgb1=[0.20, 0.30, 0.42],
        rgb2=[0.65, 0.74, 0.81],
    )
    spec.add_texture(
        name="tiles",
        type=mj.mjtTexture.mjTEXTURE_2D,
        builtin=mj.mjtBuiltin.mjBUILTIN_CHECKER,
        width=256,
        height=256,
        rgb1=[0.29, 0.37, 0.42],
        rgb2=[0.32, 0.40, 0.45],
    )
    mat = spec.add_material(name="floor", texrepeat=[2, 2], texuniform=True)
    mat.textures[mj.mjtTextureRole.mjTEXROLE_RGB] = "tiles"
    # The robot-only IK copy has no floor contact. The floating room enables it.
    spec.worldbody.add_geom(
        type=mj.mjtGeom.mjGEOM_PLANE,
        size=[0, 0, 0.05],
        material="floor",
        contype=0,
        conaffinity=0,
    )
    return spec


def reset_pose(model):
    """Symmetric empty-space ready posture, independent of any task or object."""
    q = model.qpos0.copy()
    for side, sign in (("left", 1), ("right", -1)):
        for part, angle in zip(ARM, [-0.24, sign * 0.38, 0, 0.52, -sign * 0.35, 0, 0], strict=True):
            q[model.joint(f"{side}_{part}_joint").qposadr[0]] = angle
    for name in FINGERS:
        q[model.joint(name).qposadr[0]] = slide(OPEN_M)
    return q
