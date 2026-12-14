# HUA · Humanoid-Use Agent

**From Computer Use to Humanoid Use**　·　[English](README.md)　·　[G1 运行指南](docs/g1.md)　·　[动作协议](docs/protocol.md)　·　[引用 HUA](CITATION.cff)

给人形机器人一句自然语言指令。多模态模型结合相机图像和本体状态，判断站在哪里、手伸向何处、何时抓握，再直接向行走、逆运动学和手部控制器发送数值动作。每次行动后，模型重新观察并修正判断。整个过程无需训练任务专用 VLA。

![G1 抓起饮料、持物转身、走到货架前并松手。右侧为同步夹爪特写。](docs/media/g1.webp)

*同一场 G1 仿真，全景与夹爪同步播放。原长 29.44 秒，预览为 3 倍速。*

## 运行 G1 上架演示

> Put the drink on the top shelf.

把饮料放到货架最上层。示例将原实验的 **11 轮模型决策**交给新启动的 MuJoCo 仿真，重新计算电机指令、机器人和饮料罐运动、相机图像与物理接触。仓库自带 G1 机体和行走权重，复现无需模型账号。

在支持 EGL 的 Linux 环境下，使用 Python 3.12，从仓库根目录运行以下命令。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
export MUJOCO_GL=egl
python -m hua.g1 check
python -m hua.g1 demo --output runs/g1
python -m hua.g1 verify runs/g1
```

| 参考实验 | 实测结果 |
| --- | ---: |
| 持物移动与转身 | 0.849 m · 87.76° |
| 最终漂移与倾角 | 0.50 mm · 0.24° |
| 上层搁板独立承重 | 通过 |
| 严格执行质量 | 10/11 项通过 |

机器人松开夹爪并撤手后，罐子直立在上层搁板上。唯一未通过的严格指标是收臂距离，实测 16.75 mm，门槛为大于 25 mm。

<details>
<summary><b>生成双视角视频和逐轮决策回放</b></summary>

安装带 libx264、drawtext 的 FFmpeg 和 DejaVu 字体，在演示结束后运行以下命令。

```sh
python -m hua.g1 video runs/g1 --output runs/g1/replay.mp4
python -m hua.g1 video runs/g1 --view hand --output runs/g1/hand.mp4
python -m hua.g1 report runs/g1 --output runs/g1/report.html
```

打开 `runs/g1/report.html`，点击任一轮即可同时查看两段视频、当时的相机画面、提示、回复和动作。整份报告可以离线阅读。

</details>

## HUA 怎样控制身体

![System 2 根据观测生成数值动作，System 0 执行。下一轮使用新图像与实测反馈，结束后独立验收。](docs/media/architecture-zh.svg)

**System 2** 接收指令、标定后的 RGB 画面、本体状态与短期记忆。[Agent](hua/agent.py) 逐条校验动作和观测版本。若动作在执行前被拒绝，模型可以在同一帧上修正提案。机器人实际移动后，模型获得新观测。

**System 0** 跟踪相对位移和手部目标。在 G1 上，[Stable-1000](hua/g1/policy.py) 负责腿和腰，[IK](hua/g1/arm.py) 与 Dex1-1 夹爪负责操作。任务结束后，[独立验收器](hua/g1/evaluate.py) 重新施加已记录的关节力矩，核对实际物理结果。物体位姿和接触力不进入模型输入或运动规划。

要尝试**新指令**，请参考[模型接入指南](docs/g1.md#drive-the-same-body-with-a-new-provider)。`run` 命令将向你指定的模型请求新动作。内置物理验收针对把饮料放到上层货架这一目标。

## 同一条指令，两种身体

> Move the sample tube on the lab bench next to the short tin. Leave the short tin where it is.

把实验台上的样品管移到矮罐旁边，保持矮罐原位。两场首次尝试共用英文系统提示和任务，各自提供身体能力参数。以下回放仅需 Python 标准库。

| 身体 | 操作手 | 决策轮数 | 执行前拒绝次数 | 原始物理验收 |
| --- | --- | ---: | ---: | --- |
| [G1](examples/S6-D-T6/g1.json) | 平行夹爪 | 15 | 3 | 通过 |
| [R2](examples/S6-D-T6/r2v2.json) | 五指手 | 9 | 0 | 通过 |

```sh
python3 -m hua replay examples/S6-D-T6/g1.json examples/S6-D-T6/r2v2.json --verbose
python3 -m hua.viewer examples/S6-D-T6 --output replay.html
```

打开 `replay.html`，比较 G1 第 2、3 轮。仿真进行到 4.80 秒时，第一次手部目标不可达，模型用同一帧观测重新生成了动作。在 R2 的第 3 轮，模型选择了该身体支持的姿态切换动作。

两份样例选自 HUA-Bench S6-D-T6。文字回放核对动作协议和记忆，物理结果来自原实验。R2 的代码标识为 `r2v2`，本次发布范围包含其决策接口与样例，不含该机体的物理资产和策略权重。

## 引用与许可

**QiuQiuCave** · *Humanoid-Use Agent (HUA)* · v0.1.0 · [软件引用](CITATION.cff)

HUA 自研代码、Stable-1000 和项目自有示例采用 [Apache-2.0](LICENSE)。Unitree G1 文件保留 [BSD-3-Clause](g1_description/LICENSE.unitree_ros)。详见[来源与致谢](NOTICE.md)。
