# Run HUA on Apple Silicon

Use the same G1 kitchen, Stable-1000 policy, inverse kinematics and Dex1-1 gripper as the Linux HUA-Motion demo. Start with an archived rollout, then choose a live input method. The offline demo, two-goal replay and keyboard console work without a model account.

## Install and check the simulation

Use a native arm64 build of Python 3.12. From the root of your checkout, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -c 'import platform; print(platform.machine())'
python -m pip install -e '.[g1]'
unset MUJOCO_GL PYOPENGL_PLATFORM
bash tools/check_g1_offline.sh
```

Check that Python prints `arm64`. MuJoCo uses CGL on the Mac. Leave the Linux EGL settings unset. In each new terminal, activate the environment and unset those variables again.

The check runs the kitchen task S1-A-T5 from seed 1401 and independently replays the saved torques. Look for `PASS` and inspect the new `runs/check-motion.*/verified.json`. Each run gets its own directory. For a browser replay, run `python -m hua.g1 demo --viewer` and press **Start**.

## Choose how to control G1

| Input | Command | First action |
| --- | --- | --- |
| Archived two-goal chat | `python -m hua.g1 chat --replay` | Send “Pick up the red can.” Wait for the pause, then send “Now put it on the upper shelf.” |
| Keyboard and mouse | `python -m hua.g1 skydive` | At **READY**, enter `L 0.5 0 0` to move the left hand forward 0.5 cm. |
| Console with a second display | `python -m hua.g1 skydive --spectator` | The front follow view opens on display 2. Use `--spectator 1` for the main display. |
| Local vision model | `bash tools/chat_local.sh` | [Download the model once](docs/g1.md#local-vision-chat-on-apple-silicon), then enter your own task. |
| Optional online model | [Astra via Codex CLI](docs/g1.md#astra-via-codex-cli) | Set a request cap before starting the session. |

You can also double-click [HUA-Console.command](tools/HUA-Console.command) or [HUA-Dual.command](tools/HUA-Dual.command) after creating the local `.venv`. The second display is read-only. If the native window is unavailable, use the spectator URL printed in the terminal. Keep the terminal open during the session and use **End session** to close it.

The [operator guide](docs/skydive_en.md) covers numerical controls, the English operator instructions, stop and resume, and offline review. For a screen-using agent, start a fresh session with `python -m hua.g1 skydive --operator skydive --no-sequences`. This marks the operator and limits input to one command at a time. The console does not launch an agent. Decide which displays the operator may see before starting.

## HUA-5P on Apple Silicon

The Mac replay below uses the default HUA-5P backend, Anchor 1. Install the Xcode Command Line Tools and read the [setup notes and model terms](docs/anchor.md#setup) before downloading the optional controller. With the same environment active, run

```sh
python -m pip install -e '.[g1,anchor]'
python -m hua.g1.anchor setup
python -m hua.g1 check --controller hua-5p
bash tools/check_g1_offline.sh hua-5p
```

Append `--controller hua-5p` to the demo, chat or console command to switch to a five-point target for the pelvis, wrists and ankles. The native CPU controller uses an architecture-specific cache. For a build failure, check the interpreter architecture, Apple Clang and [the runtime library paths](docs/anchor.md#setup).

HUA-5P also offers [SONIC](docs/sonic.md) through `--backend sonic`. Its CPU adapter has been tested on Linux. The Mac results below cover the default trackers only.

## Reference results

Archived decisions on an M1 Pro with native Python 3.12, MuJoCo 3.3.7 and CGL passed the independent kitchen checks on both controllers. These are simulation results. The public demo replays the decisions and recomputes the physics.

| S1-A-T5 | HUA-Motion | HUA-5P (Anchor 1) |
| --- | ---: | ---: |
| Decisions / rejected | 25 / 0 | 14 / 0 |
| Physics steps | 82,500 | 55,800 |
| Simulated duration | 82.50 s | 55.80 s |
| Task checks / quality checks | 13/13 and 2/2 | 13/13 and 2/2 |

Use `placement_complete` and `passed` for the physical verdict. The archived trajectory hashes describe the recording machine. CPU differences and the updated Anchor gripper interpolation can change those hashes. See [what the demo reproduces](docs/g1.md#what-the-demo-reproduces) and [Anchor replay](docs/anchor.md#replay-and-verify).

To run offline tests including both controllers after setup, use

```sh
OPENBLAS_NUM_THREADS=1 HUA_TEST_G1=1 HUA_TEST_ANCHOR=1 python -m unittest discover -s tests -v
```
