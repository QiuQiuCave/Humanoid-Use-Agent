[![HUA · Towards General-Purpose Humanoid-Use Agents. Zero-shot whole-body loco-manipulation across embodiments, tasks, and environments.](docs/media/cover-en.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/)

<!--
<p align="center">
  <img src="docs/media/hku-seal.png" height="32" alt="The University of Hong Kong"><br>
  <strong>Ziyu Qiu <em>et al.</em> · Xintao Yan</strong><br>
  The University of Hong Kong<br>
  Project contact <a href="mailto:qiuziyu666@gmail.com">qiuziyu666@gmail.com</a>
</p>
-->

<p align="center">
  <a href="https://qiuqiucave.github.io/Humanoid-Use-Agent/"><strong>Project website</strong></a> ·
  <a href="#run-g1">Quick start</a> ·
  <a href="#macos-on-apple-silicon">Mac</a> ·
  <a href="#hua-chat">HUA Chat</a> ·
  <a href="docs/g1.md#drive-the-same-body-with-a-new-provider">Connect a model</a> ·
  <a href="#body-interfaces">Body interfaces</a> ·
  <a href="#hua-operator-console">Operator console</a> ·
  <a href="README_zh.md">简体中文</a>
</p>

**From Computer Use to Humanoid Use.** Give a humanoid a goal in plain language. With **Humanoid-Use Agent (HUA)**, a multimodal model reads camera images and body state, decides how far to walk and where to reach, then uses fresh feedback to adjust its next move.

**v0.4.0** · Run G1 on [Mac (Apple Silicon)](#macos-on-apple-silicon) or [Linux](#run-g1). **HUA-5P** now lets you replay the same five-point commands with two different whole-body trackers.

## One agent. One prompt. Different bodies.

> Move the drink carton on the sorting table next to the plastic bottle. Leave the plastic bottle where it is.

[![Left, Unitree G1 lifts the carton. Right, Openmind R2 slides it across the table. Both leave the bottle in place.](docs/media/bodies.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#bodies)

**Unitree G1** lifts the carton with its parallel gripper. **Openmind R2** slides it with its five-finger hand. GPT-6.3 Astra received the same system prompt and instruction with each robot’s own body description. Both succeeded on the first attempt.

## Body interfaces

How does a model turn “put the can on the upper shelf” into motion? HUA gives it two ways to specify numerical targets.

| Interface | What the model specifies | How the body moves |
| --- | --- | --- |
| [**HUA-Motion**](docs/protocol.md) · Motion Control Interface | Base displacement, turns, posture, hand poses and grip | A locomotion policy moves the base. Arm IK and hand control track the manipulation commands. |
| [**HUA-5P**](docs/anchor.md#five-point-interface) · Five-Point Whole-Body Interface | Five poses for the pelvis, wrists and ankles, plus timing, support and grip | A whole-body tracker coordinates all five targets. The hand controller applies the grip command. |

G1 uses **HUA-Motion** by default. With **HUA-5P**, use `--backend` to choose the [default tracker](docs/anchor.md#setup) or [SONIC](docs/sonic.md). Both replay the same 14 kitchen decisions recorded with the default tracker. Each replay computes its own physics and checks the outcome independently.

## HUA Chat

Enter an instruction in the browser and press **Enter** to watch each action as it runs. When the task ends, issue a follow-up instruction in the same scene. G1 retains its pose, grasp and recent action history between instructions.

[![Two successive instructions in HUA Chat. G1 moves the red can to the kitchen counter, then places the green carton beside the blue bottle.](docs/media/hua-chat.webp)](docs/g1.md#chat-with-g1)

*Illustrative dialogue with excerpts from the S1-A-T7 kitchen demonstration at 3× speed.*

[Install G1](#run-g1), then try two goals offline. Run `python -m hua.g1 chat --replay`, send **Pick up the red can.** and wait until G1 pauses. Send **Now put it on the upper shelf.** to continue from the same grasp.

For your own instructions, [connect a model](docs/g1.md#drive-the-same-body-with-a-new-provider) and run `python -m hua.g1 chat --limit 40`. The cap spans the entire session. Use **One decision** to inspect a response or **Update** to change the goal after the current action.

[Local vision chat](docs/g1.md#local-vision-chat-on-apple-silicon) · [Astra via Codex CLI](docs/g1.md#astra-via-codex-cli) · [Chat controls](docs/g1.md#chat-with-g1)

## HUA operator console

Drive G1 with the keyboard and mouse, or let a computer-use agent such as Skydive operate the same browser window. The console shows three camera views, body measurements and the result of each command. It runs locally without a model account.

[![HUA-Motion console with head, left wrist and side views of G1 reaching toward a red can. The right panel shows the measured movement and error.](docs/media/console.png)](docs/media/console.png)

*Browser automation in the G1 kitchen. The left hand moved 7.92 cm forward for an 8 cm request. [See the same moment from the follow camera.](docs/media/spectator.png)*

[Install G1](#run-g1), then run `python -m hua.g1 skydive`. At **READY**, enter `L 0.5 0 0` and press **Return** to move the left hand forward 0.5 cm. Check **Last action** before the next move.

To hand control to Skydive, start a fresh session with `python -m hua.g1 skydive --operator skydive --no-sequences`. This labels the run and limits input to one command at a time. Start the agent separately.

[Operator guide](docs/skydive_en.md) · [Skydive instructions](docs/skydive_en.md#let-skydive-operate-the-console) · [Standalone console](https://github.com/QiuQiuCave/HUA-Skydive)

## Same kitchen. Three instructions.

G1 starts in the same kitchen, in the same pose. Only the instruction changes. Watch where the red can ends up and when the robot comes back for the carton.

[![From left to right, G1 carries a can to the counter, puts a can on the upper shelf, then in the third run delivers the can to the counter and the carton to the shelf.](docs/media/kitchen.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos)

*Left to right · Can to counter · [Can to upper shelf](#run-g1) · Can to counter and carton to shelf. Synchronized excerpts at 2×.*

## Across environments

[![G1 at a kitchen table, placing a can on a storage rack and handling a sample tube at a lab bench.](docs/media/rooms.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos)

[Watch the full runs](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos) in the kitchen, storage room and lab. In the lab, you can also [compare G1 and R2 decision by decision](docs/protocol.md#compare-two-bodies) as they move a sample tube beside a tin.

## Run G1

> Take the beverage can from the dining table and put it on the upper shelf of the pantry rack.

The default demo replays the middle kitchen video in a fresh MuJoCo simulation. G1, the kitchen and Stable-1000 are included. All 25 decisions come from the archived S1-A-T5 run. You can watch it without a model account.

Use Python 3.12 from the repository root. On [Apple Silicon](MAC_HANDOFF.md), use native arm64 Python. On Ubuntu 24.04, install `python3.12-venv` if the system Python lacks `ensurepip`.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
case "$(uname -s)" in
    Darwin) unset MUJOCO_GL PYOPENGL_PLATFORM ;;
    Linux) export MUJOCO_GL=egl ;;
esac
python -m hua.g1 check
python -m hua.g1 demo --viewer
```

Press **Start** to watch the 82.5-second [replay](docs/g1.md#live-viewer), or **Step** to inspect one decision at a time. Switch to the hand camera for the grasp, or [export an MP4](docs/g1.md#run-a-complete-episode).

| Try next | Command |
| --- | --- |
| Replay the same goal after [HUA-5P setup](docs/anchor.md#setup) | `python -m hua.g1 demo --controller hua-5p --viewer` |
| Try the same five-point commands with [SONIC](docs/sonic.md) | `python -m hua.g1 demo --controller hua-5p --backend sonic --viewer` |
| Run the kitchen task with [your own model](docs/g1.md#drive-the-same-body-with-a-new-provider) | `python -m hua.g1 run --viewer --limit 40` |
| Open the [operator console](docs/skydive_en.md) with a read-only follow view | `python -m hua.g1 skydive --spectator` |

## macOS on Apple Silicon

The [quick start](#run-g1) runs locally on a Mac with native arm64 Python 3.12. Keep `MUJOCO_GL` and `PYOPENGL_PLATFORM` unset. After creating `.venv`, double-click [HUA-Console.command](tools/HUA-Console.command) in Finder to drive G1, or [HUA-Dual.command](tools/HUA-Dual.command) to add a follow camera on a second display.

Both **HUA-Motion** and **HUA-5P** (default tracker) passed the kitchen replay on an M1 Pro. The SONIC backend has been tested on Linux.

[Mac setup and replay checks](MAC_HANDOFF.md) · [Chat with a local vision model](docs/g1.md#local-vision-chat-on-apple-silicon)

## System 2 → System 0

![HUA-Motion and HUA-5P connect model decisions to body control. New observations close the loop.](docs/media/architecture.svg)

The model plans the task and computes numerical targets from RGB, calibration, body state and recent actions. The HUA harness checks each command and returns execution feedback. Low-level controllers track the targets and maintain balance. The loop requires no task-specific VLA training. Independent physics replay evaluates the result.

---

<!-- [**Cite HUA**](CITATION.cff) · [BibTeX](CITATION.bib) · -->

[Apache-2.0](LICENSE) · [Unitree BSD-3-Clause](g1_description/LICENSE.unitree_ros) · [Acknowledgments](NOTICE.md)
