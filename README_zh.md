[![HUA · 迈向通用人形机器人智能体。跨本体、跨任务、跨环境的零样本全身移动操作。](docs/media/cover-zh.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh)

<!--
<p align="center">
  <img src="docs/media/hku-seal.png" height="32" alt="The University of Hong Kong"><br>
  <strong>Ziyu Qiu <em>et al.</em> · Xintao Yan</strong><br>
  The University of Hong Kong<br>
  项目联系邮箱 <a href="mailto:qiuziyu666@gmail.com">qiuziyu666@gmail.com</a>
</p>
-->

<p align="center">
  <a href="https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh"><strong>项目官网</strong></a> ·
  <a href="#运行-g1">快速开始</a> ·
  <a href="#macos-与-apple-silicon">Mac</a> ·
  <a href="#hua-chat">HUA Chat</a> ·
  <a href="docs/g1.md#drive-the-same-body-with-a-new-provider">接入模型</a> ·
  <a href="#身体接口">身体接口</a> ·
  <a href="#hua-键鼠控制台">键鼠控制台</a> ·
  <a href="README.md">English</a>
</p>

**From Computer Use to Humanoid Use.** 给人形机器人一句自然语言指令，**Humanoid-Use Agent（HUA）** 让通用多模态模型结合相机画面和本体状态，自己决定走多远、手伸向哪里，再根据执行反馈调整下一步。

**v0.4.0** · 在 [Mac（Apple Silicon）](#macos-与-apple-silicon) 或 [Linux](#运行-g1) 上运行 G1。现在可以通过 **HUA-5P**，让两种全身控制器执行同一组五点指令。

## 同一个智能体，同一句指令，两副身体

> 把分拣台上的饮料纸盒移到塑料瓶旁，保持塑料瓶原位。

[![左侧 G1 夹起纸盒再放下，右侧 R2 推着纸盒沿桌面移动。两台机器人都让塑料瓶留在原位。](docs/media/bodies.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#bodies)

左侧的 **Unitree G1** 用平行夹爪把纸盒提起再放下。右侧的 **Openmind R2** 用五指手沿桌面推移纸盒。GPT-6.3 Astra 收到相同的系统提示和任务指令，结合各自的身体说明选了两种做法。两台机器人都在首次尝试中完成了任务。

## 身体接口

同一句“把饮料罐放到货架上层”，模型可以通过两种接口给出数值目标，协调行走与操作。

| 接口 | 模型给出什么 | 身体如何执行 |
| --- | --- | --- |
| [**HUA-Motion**](docs/protocol.md) · 运动控制接口 | 身体相对位移、转角、身体姿态、手部位姿和抓握指令 | 步态策略控制行走，手臂逆运动学和手部控制器完成操作。 |
| [**HUA-5P**](docs/anchor.md#five-point-interface) · 五点式全身控制接口 | 同时指定骨盆、双腕和双踝的五个位姿，另给时长、支撑方式和抓握指令 | 全身控制器协调跟踪五个目标，手部控制器执行抓握。 |

G1 默认使用 **HUA-Motion**。选择 **HUA-5P** 后，可用 `--backend` 切换[默认跟踪器](docs/anchor.md#setup)和 [SONIC](docs/sonic.md)。两者都可以回放用默认跟踪器录制的 14 轮厨房决策，每次都重新运行物理仿真，独立验收结果。

## HUA Chat

在浏览器中输入指令，按 **Enter**，实时观看 G1 行动。第一项任务结束后，可以直接下达下一条指令。机器人保留当前站位、抓握状态和近期记忆，场景中的物体也留在原处。

[![输入第一条指令，G1 把红罐送到料理台。再输入第二条指令，G1 把绿纸盒放到蓝瓶旁。](docs/media/hua-chat.webp)](docs/g1.md#chat-with-g1)

*英文对话为交互示例，动作画面取自 S1-A-T7 厨房演示，节选以 3 倍速播放。*

[安装 G1 仿真环境](#运行-g1)后，运行 `python -m hua.g1 chat --replay` 体验两步离线回放。先发送「拿起红罐」，等 G1 停下来，再发送「把它放到上层」。机器人会保持抓握，接着完成上架。

要自由输入任务，先[接入多模态模型](docs/g1.md#drive-the-same-body-with-a-new-provider)，再运行 `python -m hua.g1 chat --limit 40`。整个会话共用 40 次请求额度。勾选 **One decision** 可以逐轮查看决策，点击 **Update** 可以在当前动作完成后切换目标。

[本地视觉模型](docs/g1.md#local-vision-chat-on-apple-silicon) · [通过 Codex CLI 接入 Astra](docs/g1.md#astra-via-codex-cli) · [交互指南](docs/g1.md#chat-with-g1)

## HUA 键鼠控制台

你可以亲手用键鼠控制 G1，也可以让 Skydive 等能操作电脑的智能体使用同一个浏览器界面。控制台在本机运行，显示三路相机画面、身体读数和每一步的执行结果，无需模型账号。

[![HUA-Motion 控制面板。头部、左腕和侧面相机同时显示 G1 伸手靠近红罐的过程，右侧显示实测位移和误差。](docs/media/console.png)](docs/media/console.png)

*截图来自 G1 厨房仿真的浏览器自动化测试。指令要求左手前移 8 厘米，实测前移 7.92 厘米。[查看同一时刻的跟随视角](docs/media/spectator.png)。*

[安装 G1 仿真环境](#运行-g1)后运行 `python -m hua.g1 skydive`。等到 **READY**，输入 `L 0.5 0 0` 并按回车，让左手向前移动 0.5 厘米。在 **Last action** 查看实测结果，再决定下一步。

要交给 Skydive 操作，运行 `python -m hua.g1 skydive --operator skydive --no-sequences` 新开一轮。该命令会标记操作员并限制每次只提交一条指令。Skydive 需单独启动。

[操作指南](docs/skydive.md) · [交给 Skydive](docs/skydive.md#交给-skydive) · [独立控制台仓库](https://github.com/QiuQiuCave/HUA-Skydive)

## 同一间厨房，三条不同的指令

每场都把厨房和 G1 恢复到相同初态，只改变指令。留意红罐最后放在了哪里，还有哪一次 G1 又回来拿了纸盒。

[![从左到右，G1 把红罐放到料理台、把红罐放到上层架、把红罐送到料理台后再回来把纸盒放上架。](docs/media/kitchen.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

*从左到右依次为红罐送到料理台、[红罐放上层架](#运行-g1)、红罐送到料理台后再把纸盒放上架。三场同步节选，2 倍速播放。*

## 从厨房到仓储间，再到实验室

[![G1 在厨房的餐桌前取物、在仓储间把红罐放上货架、在实验台上移动样品管。](docs/media/rooms.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

在官网[观看完整演示](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)。实验室任务还提供了[两台机器人的逐轮决策对照](docs/protocol.md#compare-two-bodies)，可以看到 G1 和 R2 如何把样品管移到矮罐旁。

## 运行 G1

> Take the beverage can from the dining table and put it on the upper shelf of the pantry rack.

默认演示复现上方厨房视频中间的那一场。仓库自带 G1、厨房场景和 Stable-1000 权重。MuJoCo 从初始状态重新仿真 S1-A-T5 的 25 轮归档决策，无需模型账号。

用 Python 3.12 在仓库根目录执行以下命令。[Apple Silicon](MAC_HANDOFF.md) 请使用原生 arm64 Python。Ubuntu 24.04 系统 Python 缺少 `ensurepip` 时，先安装 `python3.12-venv`。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
case "$(uname -s)" in
    Darwin) unset MUJOCO_GL PYOPENGL_PLATFORM ;;
    Linux) export MUJOCO_GL=egl ;;
esac
python -m hua.g1 check
python -m hua.g1 demo --viewer
```

打开[实时窗口](docs/g1.md#live-viewer)，点击 **Start** 观看 82.5 秒的完整回放，或用 **Step** 逐轮查看决策。抓取时可以切到手部特写，也可以[导出 MP4](docs/g1.md#run-a-complete-episode)。

| 接下来可以尝试 | 命令 |
| --- | --- |
| [配置 HUA-5P](docs/anchor.md#setup) 后复现同一任务 | `python -m hua.g1 demo --controller hua-5p --viewer` |
| 用 [SONIC](docs/sonic.md) 执行同一组五点指令 | `python -m hua.g1 demo --controller hua-5p --backend sonic --viewer` |
| 让[自己的模型](docs/g1.md#drive-the-same-body-with-a-new-provider)重新完成厨房任务 | `python -m hua.g1 run --viewer --limit 40` |
| 打开[键鼠控制台](docs/skydive.md)和只读跟随视角 | `python -m hua.g1 skydive --spectator` |

## macOS 与 Apple Silicon

使用原生 arm64 Python 3.12，按[快速开始](#运行-g1)在 Mac 本地运行。保持 `MUJOCO_GL` 和 `PYOPENGL_PLATFORM` 未设置。建好 `.venv` 后，在访达中双击 [HUA-Console.command](tools/HUA-Console.command) 就能用键鼠操作 G1。双击 [HUA-Dual.command](tools/HUA-Dual.command) 还可以在第二块屏幕打开跟随视角。

**HUA-Motion** 和 **HUA-5P**（默认跟踪器）均已在 M1 Pro 上通过厨房回放验收。SONIC 后端目前在 Linux 上完成了测试。

[Mac 安装与回放自检](MAC_HANDOFF.md) · [接入本地视觉模型](docs/g1.md#local-vision-chat-on-apple-silicon)

## System 2 → System 0

![HUA-Motion 和 HUA-5P 将模型决策传给底层控制器，执行后返回新观测。](docs/media/architecture-zh.svg)

模型根据 RGB、相机标定、本体状态和近期动作自主拆解任务、计算数值目标。HUA Harness 校验指令并返回执行反馈，底层控制器跟踪目标、维持平衡。整个闭环无需训练任务专用 VLA。任务结束后，通过独立物理回放验收结果。

---

<!-- [**引用 HUA**](CITATION.cff) · [BibTeX](CITATION.bib) · -->

[Apache-2.0](LICENSE) · [Unitree BSD-3-Clause](g1_description/LICENSE.unitree_ros) · [来源与致谢](NOTICE.md)
