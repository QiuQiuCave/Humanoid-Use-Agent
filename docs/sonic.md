# HUA-5P · G1 motion tracking with SONIC

Use the [same five poses](anchor.md#five-point-interface) for the pelvis, both wrists and both ankles. Choose a tracker with `--backend`. The current SONIC path runs locally in MuJoCo on Linux with CPU inference. The default HUA-5P tracker remains Anchor 1.

## Setup

Use the Python 3.12 environment from the [G1 quick start](../README.md#run-g1). Install the adapter and obtain the [NVIDIA GEAR-SONIC files](https://huggingface.co/nvidia/GEAR-SONIC/tree/6733128a3d8a523b1418b06bca3cdf61c8b0987f) under their upstream terms. The tracker runs independently of Anchor 1. Its weights stay outside the package.

```sh
python -m pip install '.[g1,sonic]'
export MUJOCO_GL=egl  # headless Linux
```

If you already have the three files, set `HUA_SONIC_ROOT` to their directory. Otherwise, download the tested revision once with the Hugging Face CLI.

```sh
python -m pip install 'huggingface_hub>=1'
export HUA_SONIC_ROOT="${XDG_CACHE_HOME:-$HOME/.cache}/hua/sonic"
hf download nvidia/GEAR-SONIC model_encoder.onnx model_decoder.onnx observation_config.yaml \
    --revision 6733128a3d8a523b1418b06bca3cdf61c8b0987f --local-dir "$HUA_SONIC_ROOT"
```

You can also set `HUA_SONIC_ROOT` to a GR00T-WholeBodyControl checkout with `gear_sonic_deploy/policy/release` populated. HUA checks all three [file hashes](../hua/g1/sonic/assets.py) before loading the graphs. The default, low-latency and v1.1 exports have different contracts. The check runs 1.8 seconds of simulated standing.

## Try it offline

Check the installation, then open the operator console. End the session before running the kitchen replay.

```sh
python -m hua.g1 check --controller hua-5p --backend sonic
python -m hua.g1 skydive --controller hua-5p --backend sonic
python -m hua.g1 demo --controller hua-5p --backend sonic --output runs/sonic --video
python -m hua.g1 verify runs/sonic
```

The keyboard console accepts direct motion commands. The demo executes the 14 archived HUA-5P decisions from the Anchor 1 kitchen run on a new simulation. It makes zero provider calls. A recorded finish decision only ends the replay. Check `verification.json` for the physical result. The same backend flags work with `chat --replay`, `run` and `chat`. The last two use your [configured model](g1.md#drive-the-same-body-with-a-new-provider).

In the Linux reference run, G1 grasped and lifted the can, then carried it 1.42 m before dropping it. The top-shelf check failed. Use this replay to compare tracking across backends. For the completed kitchen demo, run `python -m hua.g1 demo --viewer` with the default HUA-Motion interface.

For manual control, check the measured displacement after each command. A short step can produce little forward motion. In a console check, G1 walked 55.3 cm for `F50` and turned −9.9° for `T-15`. Both returned `PARTIAL` because the motions exceeded the tracking tolerances. You can issue another command from the new pose.

## Execution

HUA interpolates each accepted action and projects the poses onto 29 joint angles using IK in a robot-only kinematic model. The SONIC G1 encoder receives ten joint, velocity and relative orientation samples at 100 ms spacing. Lookahead repeats the terminal pose at action boundaries. The 50 Hz decoder uses the resulting token and ten proprioceptive samples, initially padded with the first measured sample.

Pelvis odometry adjusts stride. While stepping, HUA moderates large arm excursions in the encoder input and adds the displacement back to the decoded arm commands. Joint feedback during steps and wrist feedback at rest compensate for tracking error. The existing G1 plant applies 1 kHz PD control and Dex1-1 gripper commands. Scene geometry and contact measurements stay outside the tracker. The private log includes the encoder inputs, tokens, raw actions, motor targets and physical trajectory.

The adapter follows the [upstream G1 deployment contract](https://github.com/NVlabs/GR00T-WholeBodyControl/tree/1e1ec4f5f27e6c3e03048f693bd7c60cce04afda/gear_sonic_deploy). Run the optional integration test with `HUA_TEST_SONIC=1 python -m unittest discover -s tests -p 'test_sonic*.py' -v`.
