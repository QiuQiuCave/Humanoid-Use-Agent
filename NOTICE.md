# Humanoid-Use Agent (HUA)

Copyright 2026 Ziyu Qiu (QiuQiuCave)

HUA's original software, documentation, Stable-1000 export and project-authored examples are available under the [Apache License, Version 2.0](LICENSE). The accompanying Unitree files retain their own license.

## Robot description

The Mode 15 Dex1-1 URDF and 37 referenced meshes under `g1_description/` come from [Unitree Robotics, unitree_ros at 42af0795](https://github.com/unitreerobotics/unitree_ros/tree/42af0795621533717003885bdcbe1c88266a1ce4/robots/g1_description). The [BSD 3-Clause copyright notice, conditions and disclaimer](g1_description/LICENSE.unitree_ros) accompany these files. HUA adds actuator, camera, finger-pad and scene definitions at runtime.

## Software and data

The development project evolved from QiuQiuCave/Postman_Deploy at revision `542a3272b503363484ca0891ac32dd0f819fab1f`. Earlier Postman documentation credits `ccrpRepo/RoboMimic_Deploy` for the original deployment framework.

The [Stable-1000 export](docs/g1-assets.md) contains an ONNX actor, controller configuration and numerical parity data. MuJoCo, NumPy, ONNX Runtime and FFmpeg are external dependencies.

The kitchen demo includes HUA's S1-A-T5 room and seven project-generated textures. The robot portion of its MJCF adapts the Unitree Mode 15 description credited above, with HUA's floating base, actuators, cameras and gripper pads. The 25 kitchen decisions and 11 original shelf decisions include reference digests of the respective physics streams.

The laboratory examples are two selected HUA-Bench decision traces. Names of third-party products and projects identify the configurations used in research.

## University marks

The HKU seal and the archived graphics in `docs/media/` include marks belonging to [The University of Hong Kong](https://www.hku.hk/en/about-hku/university-identity), [Tsinghua University](https://vi.tsinghua.edu.cn/gk/xxbz/xh.htm) and [Shanghai Jiao Tong University](https://vi.sjtu.edu.cn/index.php/articles/bulletin/13). Each institution sets its own terms for use of its mark.

## Optional Anchor 1 integration

The HUA-5P backend uses [Archon Robotics Anchor 1](https://github.com/ArchonRobotics/anchor/tree/6d8f0db5fec4d8196706e3183ef208bf4c934307). The external installation retains the upstream LICENSE, NOTICE and third-party notices. Archon Robotics' original software is Apache-2.0. Its contributions to the [anchor_1_release_v0 policy weights and model-specific deployment metadata](https://huggingface.co/ArchonRobotics/anchor) are covered by [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Other contributors' terms continue to apply. See the upstream [NOTICE](https://github.com/ArchonRobotics/anchor/blob/6d8f0db5fec4d8196706e3183ef208bf4c934307/NOTICE).

The user-initiated setup fetches the upstream sources, model package, Microsoft ONNX Runtime 1.16.3 (MIT, with its third-party notices) and nlohmann/json 3.11.3 (MIT). HUA distributes the adapter and 14 recorded HUA model replies. The third-party downloads, model weights and compiled CPU tracker live outside the HUA distribution.

## Optional SONIC execution

The HUA-5P adapter follows the G1 observation layout, joint order and motor parameters in NVIDIA’s [GR00T-WholeBodyControl](https://github.com/NVlabs/GR00T-WholeBodyControl/tree/1e1ec4f5f27e6c3e03048f693bd7c60cce04afda/gear_sonic_deploy). The encoder, decoder and observation configuration are obtained separately from [NVIDIA GEAR-SONIC](https://huggingface.co/nvidia/GEAR-SONIC) under the upstream terms.
