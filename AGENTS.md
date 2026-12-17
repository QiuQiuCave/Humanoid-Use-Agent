# HUA · Humanoid-Use Agent

## Project identity

**From Computer Use to Humanoid Use.** HUA studies how a general multimodal model can use a humanoid body. A model observes the environment and its body, decides what to do, generates numerical body targets and adjusts its next decision from feedback.

Lead with HUA's capabilities and interfaces. Apply this rule in both languages to the READMEs, website, papers, diagrams, videos, user interfaces, examples, release notes and future agent handoffs.

- Keep the project identity independent of any model, robot, simulator or control backend. Describe interchangeability as a design goal. Identify the configurations actually tested when reporting results.
- Use **System 2 → System 0** to explain the division of work. The model decides the action and its numerical parameters. The harness organizes observations and history, validates commands, routes them to the body and returns execution feedback. Low-level controllers track the targets and maintain balance.
- Describe the absence of task-specific VLA training precisely. Credit trained locomotion policies and whole-body trackers. Keep direct body targets distinct from raw joint torques.

## Canonical body interfaces

| Public name | English | 中文 | What the model specifies |
| --- | --- | --- | --- |
| **HUA-Motion** | Motion Control Interface | 运动控制接口 | Relative base motion, posture, hand poses and gripper commands |
| **HUA-5P** | Five-Point Whole-Body Interface | 五点式全身控制接口 | Coordinated poses for the pelvis, both wrists and both ankles. Timing, support and grip are separate fields. |

- Always use these spellings as interface names. Describe what the user can accomplish before naming a controller. For example, write “HUA-5P lets the model coordinate the pelvis, wrists and ankles in one action.”
- In setup instructions, experiment records, citations and licenses, identify the actual backend and upstream authors. HUA-5P offers Anchor 1 and SONIC as optional execution backends. Describe SONIC as a robot-motion tracker with HUA’s IK projection and feedback. Identify the original backend when replaying decisions across trackers. Claim a working backend only after its adapter and verification exist in this repository.
- Use `--controller hua-motion` and `--controller hua-5p` in new examples. Keep existing `motion` and `anchor` selectors, package paths, `five_point` action type, recorded controller IDs and archived prompts compatible. Keep original measurements, model replies and replay digests intact.
- Describe direct keyboard and screen operation as the HUA operator console. A computer-use agent such as Skydive can operate that console. Distinguish manual, automated browser, recorded and live model runs.

## Changes and releases

- Update [English](README.md) and [Chinese](README_zh.md) together. Keep examples, architecture diagrams and visible labels consistent. Preserve upstream attribution in [NOTICE.md](NOTICE.md).
- Keep the software version in `pyproject.toml`, `CITATION.cff` and `CITATION.bib` synchronized. Check both distribution formats, local links, interface names and legacy CLI selectors.
- Use `python -m unittest discover -s tests -v` for offline tests. With G1 dependencies installed, enable `HUA_TEST_G1=1`. Enable `HUA_TEST_ANCHOR=1` and `HUA_TEST_SONIC=1` for each installed tracker. Use `OPENBLAS_NUM_THREADS=1` for replay comparisons.
- Keep model inputs and control limited to task, robot specifications, RGB, calibration, proprioception, history and public feedback. Keep scene truth in simulation and independent evaluation. Report physical success separately from model declarations.
- Keep credentials, private development material, run directories and restricted assets out of distributions. Online model experiments require a separately confirmed request budget.
