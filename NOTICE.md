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

The crests in the README belong to [The University of Hong Kong](https://www.hku.hk/en/about-hku/university-identity), [Tsinghua University](https://vi.tsinghua.edu.cn/gk/xxbz/xh.htm) and [Shanghai Jiao Tong University](https://vi.sjtu.edu.cn/index.php/articles/bulletin/13). Each institution sets its own terms for use of its mark.
