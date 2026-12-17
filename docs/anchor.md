# HUA-5P · Five-Point Whole-Body Interface

Try the same kitchen instruction with HUA-Motion and HUA-5P on G1.

> Take the beverage can from the dining table and put it on the upper shelf of the pantry rack.

**HUA-Motion** lets the model command the base and hands separately. With **HUA-5P**, the model specifies one coordinated target for the pelvis, both wrists and both ankles. HUA validates and interpolates the poses. The optional Anchor 1 backend tracks them by generating 29 joint targets. G1's gripper closes or opens after reaching and settling.

For the same five-point commands with a different tracker, see [HUA-5P with SONIC](sonic.md).

## Setup

Select HUA-5P with `--controller hua-5p`. This guide installs its default tracker, Anchor 1. The [SONIC setup](sonic.md#setup) is independent. HUA-Motion uses `--controller hua-motion` and remains the default. The earlier `anchor` and `motion` selectors still work and are preserved in saved runs.

Tested with CPython 3.12 on Linux x86-64 and macOS arm64. On Ubuntu 24.04, install `python3.12-venv` and `g++` if needed. On Apple Silicon, use native arm64 Python and Apple Clang with the Xcode Command Line Tools. Video export also uses FFmpeg with libx264. The controller runs on CPU. The cameras use the system OpenGL implementation.

From a fresh checkout, create your environment and install the optional Python dependencies.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1,anchor]'
case "$(uname -s)" in
    Darwin) unset MUJOCO_GL PYOPENGL_PLATFORM ;;
    Linux) export MUJOCO_GL=egl ;;
esac
```

Read the [Anchor model terms](https://huggingface.co/ArchonRobotics/anchor) before setup. Archon Robotics' contributions to the policy and model-specific metadata use CC BY-NC 4.0. See [attribution](../NOTICE.md#optional-anchor-1-integration).

```sh
python -m hua.g1.anchor setup
python -m hua.g1 check --controller hua-5p
```

Setup checks SHA-256 before unpacking and compiles only the upstream offline CPU target. It fetches about 74 MB once. The build uses the [Anchor source revision](https://github.com/ArchonRobotics/anchor/tree/6d8f0db5fec4d8196706e3183ef208bf4c934307), [model revision](https://huggingface.co/ArchonRobotics/anchor/tree/b63cbc26d96be4726896afafa8b116852252eca0), ONNX Runtime 1.16.3 and nlohmann/json 3.11.3. [The installer](../hua/g1/anchor/__main__.py) contains the pinned URLs and digests.

The default installation is under `$XDG_CACHE_HOME/hua` or `~/.cache/hua`. Set `HUA_ANCHOR_ROOT` to an unused directory before setup to choose another location. Keep it set for subsequent commands. You may point it at a trusted existing build of that revision containing `deploy/target/release/anchor_offline_policy`, the binding script and `policy/anchor_1_release_v0`. Setup checks an existing installation in place. Use a new location if a previous build is incompatible.

The Mac build uses a separate `anchor-6d8f0db5fec4-darwin-arm64` directory. Its CPU process links `@rpath/libonnxruntime.1.16.3.dylib` relative to the executable. Python's Stable-1000 runtime remains at 1.29.0. On macOS arm64 with Python 3.11 or newer, the Anchor extra pins SciPy 1.17.1 for compatibility with macOS 27's dynamic loader. Linux keeps SciPy 1.15.3, its original cache directory and the `$ORIGIN` search path.

Run `bash tools/check_g1_offline.sh hua-5p` for the independent replay or `python -m hua.g1 chat --controller hua-5p --replay` for the [two-goal browser session](g1.md#chat-with-g1). See [Mac results and diagnostics](../MAC_HANDOFF.md).

## Replay and verify

Use a fresh output folder per episode. These commands work offline after setup.

```sh
python -m hua.g1 demo --controller hua-5p --output runs/anchor --video
python -m hua.g1 verify runs/anchor
python -m hua.g1 video runs/anchor --view hand --output runs/anchor/hand.mp4
python -m hua.g1 report runs/anchor --output runs/anchor/report.html
```

Open `runs/anchor/report.html` for a self-contained replay with two angles, synchronized model observations and every submitted action. To see the simulation running, use `python -m hua.g1 demo --controller hua-5p --viewer`, then click **Start**. The [live viewer](g1.md#live-viewer) supports stepping and SSH port forwarding.

| S1-A-T5 recording | HUA-Motion | HUA-5P (Anchor 1) |
| --- | ---: | ---: |
| Model decisions including finish | 25 | 14 |
| MuJoCo steps at 1 kHz | 82,500 | 55,800 |
| Recorded physical result | Strict pass | Strict pass |

Both recordings use the kitchen with seed 1401. The two runs use different body descriptions, action schemas and model responses. Each column describes a single episode. The [Anchor recording](../hua/g1/anchor/kitchen.json) contains 13 five-point actions and a terminal decision. Replay starts from a cold physics reset and recomputes controller outputs. The saved digests only serve comparison. The current controller smooths gripper commands over 25 control ticks and holds the target for another seven. This can change the trajectory relative to the original recording even on the same CPU. The archived decisions and physical acceptance criteria are unchanged.

- `summary.json` distinguishes recorded requests from live model calls. `matches_recording` compares states and torques to the reference machine. Numerical drift may affect this field on another CPU.
- `verification.json` contains the physical result. The verifier checks the command history, image hashes, action timing, nominal reference and saved stream digests. It then runs the recorded torques from cold reset and checks grasp, transport, release, support and withdrawal. The controller package is only needed to generate a new run.
- `public/trace.json` contains requests and receipts. Private physics and post-run task measurements stay outside the provider input. Review the task text, replies and images before sharing a report.

## Supply a new task

Configure a [multimodal provider](g1.md#drive-the-same-body-with-a-new-provider) with `HUA_CHAT_URL`, `HUA_CHAT_MODEL` and, where needed, `HUA_CHAT_KEY`. The following commands make live requests and may incur charges.

```sh
python -m hua.g1 run --controller hua-5p --provider hua.chat:Chat \
  --task "Move the red can next to the green carton on the dining table." \
  --limit 40 --output runs/anchor-custom --video
python -m hua.g1 chat --controller hua-5p --limit 40
```

`run` starts a new world, with no demonstration replies in the context. For a custom goal, verification reports physical diagnostics. `finish` records the model's declaration. The automatic upper-shelf score applies only to the original instruction. In Chat, follow-up goals keep the world and agent history until reset. The request cap spans the session.

The current HUA-5P backend supports the G1 kitchen, a single target per decision and the left parallel gripper. Use `--controller hua-motion` for the original shelf scene.

## Five-point interface

The [system prompt](../hua/g1/anchor/prompt.py) and [response schema](../hua/g1/anchor/protocol.py) specify the contract. A provider receives `request.system`, `request.payload`, `request.rgb` and can inspect `request.response_schema`. Input includes head, left wrist and side RGB, intrinsics and extrinsics, commanded and measured link poses, estimated jaw aperture, left pinch center, remaining requests and up to five recent actions. Simulation pauses while the model decides. The simulator supplies ideal robot localization. Object coordinates and contact forces stay on the simulator side.

Each reply contains `action`, `evidence` and `progress`. A `five_point` action includes the current `state_version`, `duration_s`, `support`, `grip` and five poses named `pelvis`, `left_wrist`, `right_wrist`, `left_ankle`, `right_ankle`. Each pose is six numbers in x, y, z, roll, pitch, yaw order, in meters and degrees. The ground frame sits below the previous commanded pelvis, with x forward, y left and z up. The left pinch center is 0.1525 m along the wrist's local x axis.

HUA checks the complete [reference path](../hua/g1/anchor/five_point.py) before advancing time. A rejected decision consumes one request and leaves the observation version and RGB unchanged. For each accepted target Anchor 1 receives five **time samples** of the five **body links** at 50 Hz. HUA uses a 1 kHz PD loop, then settles and applies the requested gripper change. Terminal actions are `finish` and `abort`.

The left jaw changes its target smoothly during the existing 32-tick window. A quintic ramp occupies 25 ticks and the final target is held for seven. The closed target has the same 0.05 mm clearance as HUA-Motion. This avoids a step change that could drive the empty finger pads through each other in simulation. The signed sensor reading is unchanged. These targets change recorded torques, so compare physical checks separately from archived trajectory hashes.

To run the integration tests from the repository after setup, use `HUA_TEST_ANCHOR=1 python -m unittest discover -s tests -p test_anchor.py -v`. The tests use recorded replies and a local test provider.
