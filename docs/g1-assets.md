# G1 simulation assets

The G1 runtime uses Unitree's Mode 15 body with the Dex1-1 parallel hands and the HUA Stable-1000 locomotion policy. One directory supplies the physical model and the matching controller files. The simulator reads them in place. The protocol and text replay work without them.

## Local setup

The checkout and wheel include all required files. Leave `HUA_G1_ASSETS` unset for a normal run. To use a separate verified copy, set it to a directory containing **both** subdirectories below. The loader never searches other checkouts or downloads files.

```text
<asset root>/
├── g1_description/
│   ├── g1_29dof_mode_15_with_dex1_1.urdf
│   └── meshes/                   37 files referenced by the URDF
└── policy/hua_loco/stable1000/
    ├── actor.onnx
    ├── config.json
    └── parity.npz
```

Run this check from the project root before starting the simulator.

```sh
python3 -c 'from hua.g1.assets import verify_assets; print(verify_assets())'
```

The command prints the resolved directory after checking the SHA-256 digests. Preserve filename case, including both `.STL` and `.stl` suffixes. Preserve the original URDF line endings. The digest includes every byte. A missing or modified file stops initialization.

## Kitchen scene

The single S1-A-T5 kitchen is bundled in `hua/g1/kitchen/` with its MJCF and seven procedural textures. It uses the same checked Unitree meshes. The scene files stay in the Python package even when `HUA_G1_ASSETS` redirects the robot and policy directories. The kitchen starts at seed 1401.

## Robot description

The physical description comes from [Unitree Robotics, unitree_ros at 42af0795](https://github.com/unitreerobotics/unitree_ros/tree/42af0795621533717003885bdcbe1c88266a1ce4/robots/g1_description). Use the [Mode 15 URDF](https://raw.githubusercontent.com/unitreerobotics/unitree_ros/42af0795621533717003885bdcbe1c88266a1ce4/robots/g1_description/g1_29dof_mode_15_with_dex1_1.urdf) and its referenced mesh files from that revision. Keep the upstream [BSD 3-Clause license and copyright notice](https://raw.githubusercontent.com/unitreerobotics/unitree_ros/42af0795621533717003885bdcbe1c88266a1ce4/LICENSE) with redistributed Unitree files.

The unmodified URDF compiles to 33 joints in MuJoCo 3.3.7. The kitchen MJCF includes the G1 body, finger pads, coupled jaw motion, cameras, actuators and the floating base. The original shelf scene builds these at runtime.

## Locomotion

The bundled HUA Stable-1000 export is pinned by digest. Its ONNX actor maps ten 54-value observations to 15 leg and waist commands at 50 Hz. The 14 arm joints and four finger slides use separate control targets. The matching configuration includes joint order, scaling, original gains and the 1 ms deployment step. The parity file supplies 32 input histories and reference outputs for checking ONNX inference.

| File or set | SHA-256 |
| --- | --- |
| Mode 15 URDF | `1a0a4f493d6686cd93952d8e67d6144d4c337929151c745e0440b8a28f08ed1a` |
| Mesh manifest | `429e35f0298e7e5cf080959bceb0c213b77763f3b83be87fe931b787a74171ae` |
| `actor.onnx` | `cf4067087eabfb6b8d56d514705ffb1f39f32cebdde7defad506ea9c8102b62a` |
| `config.json` | `7dbe26cfd3ea9da69e9214b5a2cdb6e59fcace5bd8e6cce30ee6dbbe6f74e054` |
| `parity.npz` | `604f7e1f8f8bdda0478dcb219625686ff380d615d07d764c786d318a83dfd99c` |

The [asset verifier](../hua/g1/assets.py) hashes one UTF-8 line per distinct referenced mesh in sorted path order. Each line contains the lowercase file digest, two spaces, the path relative to the asset root using forward slashes and a line feed. Other files in the directory are ignored.
