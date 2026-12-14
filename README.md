# HUA · Humanoid-Use Agent

**From Computer Use to Humanoid Use**　·　[简体中文](README_zh.md)　·　[G1 guide](docs/g1.md)　·　[Action protocol](docs/protocol.md)　·　[Cite HUA](CITATION.cff)

Give a humanoid a goal in plain language. A multimodal model reads camera images and body state, decides where to move, and sends numerical commands to locomotion, arm IK and hand controllers. HUA repeats this loop after each action, without training a task-specific vision-language-action policy.

![G1 picks up a drink, turns, carries it to a shelf and releases it. The synchronized right panel shows the gripper.](docs/media/g1.webp)

*One G1 episode at 3× speed. Both views show the same 29.44 seconds of simulation.*

## Run the G1 demo

> Put the drink on the top shelf.

The demo takes **11 recorded model decisions** and runs them in a new MuJoCo simulation. It recomputes motor commands, robot and object motion, camera images and physical contacts. Everything needed for the G1 body is included. No model account is required.

On Linux with Python 3.12 and EGL, run the following from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
export MUJOCO_GL=egl
python -m hua.g1 check
python -m hua.g1 demo --output runs/g1
python -m hua.g1 verify runs/g1
```

| Reference result | Measured value |
| --- | ---: |
| Carry distance and turn | 0.849 m · 87.76° |
| Final drift and tilt | 0.50 mm · 0.24° |
| Top shelf independently supports the drink | Yes |
| Strict quality | 10 of 11 checks |

The arm moved inward by 16.75 mm during the grasp. The strict quality target was more than 25 mm. The can remained upright on the top shelf after release and withdrawal.

<details>
<summary><b>Make a two-angle replay with the model's inputs and actions</b></summary>

With FFmpeg, libx264, drawtext and DejaVu fonts installed, run the following commands after the demo.

```sh
python -m hua.g1 video runs/g1 --output runs/g1/replay.mp4
python -m hua.g1 video runs/g1 --view hand --output runs/g1/hand.mp4
python -m hua.g1 report runs/g1 --output runs/g1/report.html
```

Open `runs/g1/report.html`. Select a decision to see its camera views, prompt, reply and action alongside the two videos. The file works offline.

</details>

## How HUA uses a body

![System 2 selects a numerical action based on the current observation. System 0 controls the body and returns measured feedback. A separate evaluator checks the episode.](docs/media/architecture.svg)

**System 2** receives the instruction, calibrated RGB views, proprioception and short-term memory. The [agent](hua/agent.py) validates one versioned action at a time. A proposal rejected before motion can be corrected on the same images. Once the body moves, the model receives a new observation.

**System 0** tracks relative base goals and tool poses. On G1, [Stable-1000](hua/g1/policy.py) controls the legs and waist while [IK](hua/g1/arm.py) and the Dex1-1 gripper handle manipulation. The [independent evaluator](hua/g1/evaluate.py) replays torques after the episode. Object poses and contact forces stay out of the model's input and motion planner.

To try a **new instruction**, see [Connect a model](docs/g1.md#drive-the-same-body-with-a-new-provider). The `run` command requests fresh decisions from a provider you choose. The built-in evaluation measures the top-shelf task.

## One instruction, two bodies

> Move the sample tube on the lab bench next to the short tin. Leave the short tin where it is.

These two first attempts share a prompt and task. Each body supplies its own profile. The trace viewer uses only the Python standard library.

| Body | Hand | Decisions | Proposals rejected before motion | Original physical check |
| --- | --- | ---: | ---: | --- |
| [G1](examples/S6-D-T6/g1.json) | Parallel gripper | 15 | 3 | Passed |
| [R2](examples/S6-D-T6/r2v2.json) | Five fingers | 9 | 0 | Passed |

```sh
python3 -m hua replay examples/S6-D-T6/g1.json examples/S6-D-T6/r2v2.json --verbose
python3 -m hua.viewer examples/S6-D-T6 --output replay.html
```

Open `replay.html` and compare G1 rounds 2 and 3. At 4.80 s, the proposed hand pose was unreachable. The model changed its target using the same observation. In R2 round 3, the model chose a body-specific posture change.

These are selected HUA-Bench S6-D-T6 examples. The text replay checks the recorded protocol and memory. The physical results come from the original evaluations. The R2 profile uses the identifier `r2v2`. Its robot assets and policy weights are separate from this distribution.

## Citation and license

**QiuQiuCave** · *Humanoid-Use Agent (HUA)* · v0.1.0 · [Software citation](CITATION.cff)

HUA code, Stable-1000 and project-authored examples use [Apache-2.0](LICENSE). Unitree's G1 files retain [BSD-3-Clause](g1_description/LICENSE.unitree_ros). See [notices and acknowledgments](NOTICE.md).
