# HUA-Motion decision protocol

HUA-Motion gives the model separate commands for movement, posture and manipulation. For coordinated whole-body targets, see the [HUA-5P action schema](anchor.md#five-point-interface).

A new `Agent(body, task, limit)` owns one episode. The initial state version is 1. The driver takes two Python objects that implement [Provider and Backend](../hua/agent.py). The [G1 runtime](../hua/g1/runtime.py) implements the body adapter. The [tests](../tests/test_agent.py) also show an adapter that supplies recorded responses.

```python
from hua import profile, run, schema

def evaluate_once(backend, provider, instruction: str, body: str, limit: int):
    return run(backend, provider, body=body, task=instruction, limit=limit)

response_contract = schema(profile("g1"))
```

Inspect the provider-facing schema with `python3 -m hua schema g1` or `python3 -m hua schema r2v2`. The body profile describes additional constraints. Keep credentials and simulator state inside the corresponding adapters.

## From observation to action

1. `Backend.observe()` returns a state dictionary and three nonempty byte strings containing encoded RGB images. For these profiles the images are 640 × 480, ordered head, left wrist, fixed external side. The first turn's `input.observation` in either example is a concrete state packet.
2. The [projection](../hua/observation.py) selects allowed fields. `Provider.respond(request)` receives `request.rgb` and the text available as `request.prompt`. This combines `system`, the English output instructions, and the canonical JSON `payload`. The payload contains exactly `task`, `body`, `observation`, `memory`, `error`, and `remaining`. The last field includes the current request.
3. The provider returns one JSON string with `action`, `evidence`, `progress`, and `landmarks`. The latter three contain model estimates. The parser rejects duplicate keys and invalid numerical or structural values. A matching integer `state_version` is required.
4. `Backend.execute(action)` receives only the proposed action after validation. Return normally for an accepted command and report measured feedback in the next observation. Raise `Rejected("unreachable")` or another approved error code **only if no motion occurred**. A rejection spends one request and keeps the same images, observation, and state version. An unknown execution exception propagates to the caller. Never retry a partly executed motion as if the state were unchanged.
5. `finish` and `abort` end the interaction without calling the actuator. A depleted budget returns `request_limit`. An independent evaluator determines physical success.

The projection restricts fields and values. It cannot determine how a caller obtained numbers or produced pixels. Backends must keep object and furniture coordinates, target IDs, contact truth, depth, segmentation, and evaluation labels out of observation and control. Never use the recorded replies as demonstrations for a zero-shot evaluation.

## Coordinate frames and actions

The image-time frame is `base_at_obs`, with X forward, Y left, Z up. G1 uses full pelvis pose. R2V2 uses a horizontal base with yaw only. `T_base_at_obs_camera` maps optical coordinates into this frame. The optical axes point right, down, and forward. `K` uses pixel centers. Use meters, radians, seconds, and unit quaternions in wxyz order.

| Action | Parameters in addition to type and state version | Availability |
| --- | --- | --- |
| `forward` | `frame`, positive `distance_m` up to 0.5 | Both |
| `turn` | `frame`, nonzero `yaw_rad` up to π/2 in magnitude, positive left | Both |
| `adjust` | `frame`, `dx_m`, `dy_m` with nonzero norm up to 0.15 m | Both |
| `motion` | `frame`, `hand`, one to four absolute TCP targets in `actions` | Both in operate mode |
| `squat` | Absolute `drop_m` in [0, 0.206] | G1 |
| `posture` | `mode` in walk, operate, carry | R2V2 |
| `finish` | None | Both |
| `abort` | Nonempty `reason` | Both |

The TCP is the tool center point. Each target contains `xyz_m`, `quat_wxyz`, `grip` (0 open or 1 closed), and `duration_s` (0.2–5 seconds, 0.02-second increments). Both recorded profiles use the left hand. The original execution adapters stop a motion packet at the first grip change or after two segments. A new adapter must implement its profile's reachability, grip holds, speed behavior, mode transitions, and execution limits. The Python gate performs protocol checks only.

## Memory and replay

The memory retains up to six accepted commands with feedback, eight estimated landmarks, and five well-formed rejected proposals. The latter clear on acceptance. `T_current_previous` maps the last observed frame into the current frame. `T_current_initial` maps the initial frame into the current one. A zero-confidence landmark removes the matching label. Every call to `run` starts with empty memory.

A trace stores a body name, instruction, budget, and ordered rounds. Each round includes the elapsed simulation time in milliseconds, public input fields, three RGB digests, the original response string, message digests, and a recorded receipt. The verifier reconstructs the full prompt and checks the saved SHA-256 digests. It also recomputes memory, allowing an absolute tolerance of 1e-12 m only on transformed landmark coordinates. Receipt consistency checks use saved results. Digests detect accidental changes relative to the supplied record. They do not authenticate the source or certify a physical outcome.

## Compare two bodies

> Move the sample tube on the lab bench next to the short tin. Leave the short tin where it is.

Run these commands from the repository root with the Python standard library.

```sh
python3 -m hua replay examples/S6-D-T6/g1.json examples/S6-D-T6/r2v2.json --verbose
python3 -m hua.viewer examples/S6-D-T6 --output replay.html
```

Open `replay.html` and compare rounds 2 and 3. At 4.80 s, G1 proposed an unreachable hand pose and revised the target on the same camera images. In round 3, R2 chose a posture change specific to its body.

| Body | Hand | Decisions | Rejected before motion | Original physical check |
| --- | --- | ---: | ---: | --- |
| [G1](../examples/S6-D-T6/g1.json) | Parallel gripper | 15 | 3 | Passed |
| [R2](../examples/S6-D-T6/r2v2.json) | Five fingers | 9 | 0 | Passed |

The two first attempts on HUA-Bench S6-D-T6 share the same system prompt and task. The viewer replays public decision records. Physical checks come from the original experiments. The R2 profile uses the identifier `r2v2`. Its physical assets and policy weights are separate from this distribution.

## Media

For G1 simulation runs, use the [single-episode report command](g1.md). The directions below apply to the paired trace examples.

The default viewer embeds the two text records. With an optional media directory it also embeds matching PNGs and four synchronized H.264 MP4s. Name each PNG `<sha256>.png` using lowercase hex. Name the videos `g1-video.mp4`, `g1-hand.mp4`, `r2v2-video.mp4`, and `r2v2-hand.mp4`. The viewer uses simulation time starting at zero. PNG hashes are checked, videos are for inspection only.

```sh
python3 -m hua.viewer examples/S6-D-T6 --media /path/to/media --output replay.html
```

Opening the generated file requires no server. Anyone with that HTML file can extract all embedded data. Review the media before sharing.
