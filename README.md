[![HUA · Towards General-Purpose Humanoid-Use Agents. Zero-shot whole-body loco-manipulation across embodiments, tasks, and environments.](docs/media/cover-en.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/)

<!--
<p align="center">
  <img src="docs/media/university-crests.webp" width="112" height="32" align="middle" alt="The University of Hong Kong, Tsinghua University, Shanghai Jiao Tong University"><br>
  <strong>Ziyu Qiu<sup>1</sup> · Ziyan Wang<sup>1</sup> · Zhenxuan Ma<sup>2</sup> · Haochen Niu<sup>3</sup></strong><br>
  <strong>Zuxing Lu<sup>2</sup> · Feihong Zhang<sup>2</sup> · Yao Lyu<sup>2</sup> · Xintao Yan<sup>1,*</sup></strong><br>
  <sup>1</sup>The University of Hong Kong · <sup>2</sup>Tsinghua University · <sup>3</sup>Shanghai Jiao Tong University<br>
  <sup>*</sup> Corresponding author&emsp;·&emsp;Project contact <a href="mailto:qiuziyu666@gmail.com">qiuziyu666@gmail.com</a>
</p>
-->

<p align="center">
  <a href="https://qiuqiucave.github.io/Humanoid-Use-Agent/"><strong>Project website</strong></a> ·
  <a href="#run-g1">Quick start</a> ·
  <a href="#hua-chat">HUA Chat</a> ·
  <a href="docs/g1.md#drive-the-same-body-with-a-new-provider">Connect a model</a> ·
  <a href="docs/protocol.md">Action protocol</a> ·
  <a href="README_zh.md">简体中文</a>
</p>

**Humanoid-Use Agent (HUA)** lets a multimodal model use a humanoid body. Give it a goal in plain language. The model reads camera images and body state, chooses numerical actions, then sees what happened and adjusts its next move.

## One agent. One prompt. Different bodies.

> Move the drink carton on the sorting table next to the plastic bottle. Leave the plastic bottle where it is.

[![Left, Unitree G1 lifts the carton. Right, Openmind R2 slides it across the table. Both leave the bottle in place.](docs/media/bodies.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#bodies)

**Unitree G1** lifts the carton with its parallel gripper. **Openmind R2** slides it with its five-finger hand. GPT-6.3 Astra received the same system prompt and instruction with each robot’s own body description. Both succeeded on the first attempt.

**News** · 🔥 **2026.12.15** — HUA now supports [Anchor 1](https://github.com/ArchonRobotics/anchor) for whole-body humanoid control. [Get started →](docs/anchor.md#setup)

## HUA Chat

Enter an instruction in the browser and press **Enter** to watch G1 act in real time. When the task ends, issue a follow-up instruction in the same scene. G1 retains its pose, grasp and recent action history between instructions.

[![Two successive instructions in HUA Chat. G1 moves the red can to the kitchen counter, then places the green carton beside the blue bottle.](docs/media/hua-chat.webp)](docs/g1.md#chat-with-g1)

*Illustrative dialogue with excerpts from the S1-A-T7 kitchen demonstration at 3× speed.*

[Install the G1 simulator](#run-g1) and [connect a multimodal model](docs/g1.md#drive-the-same-body-with-a-new-provider), then launch HUA Chat.

```sh
python -m hua.g1 chat --limit 40
```

Select **One decision** to inspect a single model response. Use **Update** to change the goal after the current action. The 40-request limit applies to the entire session. [View chat controls](docs/g1.md#chat-with-g1)

## Same kitchen. Three instructions.

G1 starts in the same kitchen, in the same pose. Only the instruction changes. Watch where the red can ends up and when the robot comes back for the carton.

[![From left to right, G1 carries a can to the counter, puts a can on the upper shelf, then in the third run delivers the can to the counter and the carton to the shelf.](docs/media/kitchen.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos)

*Left to right · Can to counter · [Can to upper shelf](#run-g1) · Can to counter and carton to shelf. Synchronized excerpts at 2×.*

## Across environments

[![G1 at a kitchen table, placing a can on a storage rack and handling a sample tube at a lab bench.](docs/media/rooms.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos)

[Watch the full runs](https://qiuqiucave.github.io/Humanoid-Use-Agent/#demos) in the kitchen, storage room and lab. In the lab, you can also [compare G1 and R2 decision by decision](docs/protocol.md#compare-two-bodies) as they move a sample tube beside a tin.

## Run G1

> Take the beverage can from the dining table and put it on the upper shelf of the pantry rack.

**Reproduce the middle kitchen video.** The default S1-A-T5 demo runs all 25 recorded decisions in a fresh MuJoCo simulation. The room, G1 and Stable-1000 are included. No model account is needed.

On Ubuntu 24.04 with the system Python, install the virtual environment package with `sudo apt install python3.12-venv` if it is missing. This also fixes the `ensurepip is not available` error.

From the repository root on Linux with Python 3.12 and EGL, run

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
export MUJOCO_GL=egl
python -m hua.g1 check
python -m hua.g1 demo --viewer
```

In the [live viewer](docs/g1.md#live-viewer), press **Start** to watch the 82.5-second episode or **Step** to inspect one decision at a time. Switch to the hand camera as G1 reaches for the can. You can also [save the run as an MP4](docs/g1.md#run-a-complete-episode).

**Try your own model.** Set `HUA_CHAT_URL`, `HUA_CHAT_MODEL` and, if needed, `HUA_CHAT_KEY` for a [compatible multimodal endpoint](docs/g1.md#drive-the-same-body-with-a-new-provider). Start a new run in the same kitchen with the same instruction and empty memory.

```sh
python -m hua.g1 run --viewer --limit 40
```

**Controller selection.** G1 uses HUA-Motion by default. After [setting up Anchor 1](docs/anchor.md#setup), run `python -m hua.g1 demo --controller anchor --viewer` to replay the same kitchen task. The `run` and `chat` commands also accept `--controller anchor`.

## System 2 → System 0

![The model observes, selects a numerical action and receives feedback from the body. Physical evaluation runs separately.](docs/media/architecture.svg)

With HUA-Motion, the [agent](hua/agent.py) sends relative base goals, hand poses and grip commands directly to [locomotion, inverse kinematics and hand controllers](docs/g1.md#control-path). The model works from RGB, proprioception and recent actions. No task-specific VLA training is required.

---

<!-- [**Cite HUA**](CITATION.cff) · [BibTeX](CITATION.bib) · -->

[Apache-2.0](LICENSE) · [Unitree BSD-3-Clause](g1_description/LICENSE.unitree_ros) · [Acknowledgments](NOTICE.md)
