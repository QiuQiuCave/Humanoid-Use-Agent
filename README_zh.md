[![HUA · 迈向通用人形机器人智能体。跨本体、跨任务、跨环境的零样本全身移动操作。](docs/media/cover-zh.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh)

<!--
<p align="center">
  <img src="docs/media/university-crests.webp" width="112" height="32" align="middle" alt="The University of Hong Kong, Tsinghua University, Shanghai Jiao Tong University"><br>
  <strong>Ziyu Qiu<sup>1</sup> · Ziyan Wang<sup>1</sup> · Zhenxuan Ma<sup>2</sup> · Haochen Niu<sup>3</sup></strong><br>
  <strong>Zuxing Lu<sup>2</sup> · Feihong Zhang<sup>2</sup> · Yao Lyu<sup>2</sup> · Xintao Yan<sup>1,*</sup></strong><br>
  <sup>1</sup>The University of Hong Kong · <sup>2</sup>Tsinghua University · <sup>3</sup>Shanghai Jiao Tong University<br>
  <sup>*</sup> Corresponding author&emsp;·&emsp;项目联系邮箱 <a href="mailto:qiuziyu666@gmail.com">qiuziyu666@gmail.com</a>
</p>
-->

<p align="center">
  <a href="https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh"><strong>项目官网</strong></a> ·
  <a href="#运行-g1">快速开始</a> ·
  <a href="#hua-chat">HUA Chat</a> ·
  <a href="docs/g1.md#drive-the-same-body-with-a-new-provider">接入模型</a> ·
  <a href="docs/protocol.md">动作协议</a> ·
  <a href="README.md">English</a>
</p>

**Humanoid-Use Agent（HUA）** 让多模态大模型直接操控人形机器人。用户用一句话说出目标，模型结合相机画面和本体状态生成数值动作。每执行一次，模型都会重新观察，再决定下一步。

## 同一个智能体，同一句指令，两副身体

> 把分拣台上的饮料纸盒移到塑料瓶旁，保持塑料瓶原位。

[![左侧 G1 夹起纸盒再放下，右侧 R2 推着纸盒沿桌面移动。两台机器人都让塑料瓶留在原位。](docs/media/bodies.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#bodies)

左侧的 **Unitree G1** 用平行夹爪把纸盒提起再放下。右侧的 **Openmind R2** 用五指手沿桌面推移纸盒。GPT-6.3 Astra 收到相同的系统提示和任务指令，结合各自的身体说明选了两种做法。两台机器人都在首次尝试中完成了任务。

**动态** · 🔥 **2026.12.15** — HUA 现已支持人形机器人全身控制器 [Anchor 1](https://github.com/ArchonRobotics/anchor)。[快速上手 →](docs/anchor.md#setup)

## HUA Chat

在浏览器中输入指令，按 **Enter**，实时观看 G1 行动。第一项任务结束后，可以直接下达下一条指令。机器人保留当前站位、抓握状态和近期记忆，场景中的物体也留在原处。

[![输入第一条指令，G1 把红罐送到料理台。再输入第二条指令，G1 把绿纸盒放到蓝瓶旁。](docs/media/hua-chat.webp)](docs/g1.md#chat-with-g1)

*英文对话为交互示例，动作画面取自 S1-A-T7 厨房演示，节选以 3 倍速播放。*

[安装 G1 仿真环境](#运行-g1)并[接入多模态模型](docs/g1.md#drive-the-same-body-with-a-new-provider)后，运行以下命令。

```sh
python -m hua.g1 chat --limit 40
```

勾选 **One decision** 可以逐轮查看模型决策。执行中用 **Update** 更换目标，机器人会先做完当前动作。整个会话共用 40 次请求额度。[查看交互指南](docs/g1.md#chat-with-g1)

## 同一间厨房，三条不同的指令

每场都把厨房和 G1 恢复到相同初态，只改变指令。留意红罐最后放在了哪里，还有哪一次 G1 又回来拿了纸盒。

[![从左到右，G1 把红罐放到料理台、把红罐放到上层架、把红罐送到料理台后再回来把纸盒放上架。](docs/media/kitchen.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

*从左到右依次为红罐送到料理台、[红罐放上层架](#运行-g1)、红罐送到料理台后再把纸盒放上架。三场同步节选，2 倍速播放。*

## 从厨房到仓储间，再到实验室

[![G1 在厨房的餐桌前取物、在仓储间把红罐放上货架、在实验台上移动样品管。](docs/media/rooms.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

在官网[观看完整演示](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)。实验室任务还提供了[两台机器人的逐轮决策对照](docs/protocol.md#compare-two-bodies)，可以看到 G1 和 R2 如何把样品管移到矮罐旁。

## 运行 G1

> Take the beverage can from the dining table and put it on the upper shelf of the pantry rack.

**复现上方厨房三段视频中间的那一场。** 默认演示 S1-A-T5 从原始起点出发，G1 走到餐桌前，夹起饮料罐，转身走到储物架前，放上层后撤手。MuJoCo 根据保存的 25 轮决策重新仿真。仓库自带厨房场景、G1 和 Stable-1000 权重，无需模型账号。

使用 Ubuntu 24.04 系统自带的 Python 时，如果缺少虚拟环境组件，先运行 `sudo apt install python3.12-venv`。遇到 `ensurepip is not available` 报错时，安装后重新创建虚拟环境即可。

在支持 EGL、安装了 Python 3.12 的 Linux 环境中，从仓库根目录运行以下命令。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[g1]'
export MUJOCO_GL=egl
python -m hua.g1 check
python -m hua.g1 demo --viewer
```

打开[实时窗口](docs/g1.md#live-viewer)，点击**开始**观看完整的 82.5 秒仿真，或用**单步执行**逐轮查看模型看到的画面和给出的动作。靠近红罐时可以切到手部特写。也可以[导出 MP4](docs/g1.md#run-a-complete-episode)。

**接入自己的模型。** 按[模型接入指南](docs/g1.md#drive-the-same-body-with-a-new-provider) 设置 `HUA_CHAT_URL`、`HUA_CHAT_MODEL` 和可选的 `HUA_CHAT_KEY`。下方命令会重置厨房、机器人和记忆，由你的模型从第一帧开始自主决策。

```sh
python -m hua.g1 run --viewer --limit 40
```

**选择控制器。** G1 默认使用 HUA-Motion。[安装 Anchor 1](docs/anchor.md#setup) 后，运行 `python -m hua.g1 demo --controller anchor --viewer` 即可用它复现同一项厨房任务。`run` 和 `chat` 也支持 `--controller anchor`。

## System 2 → System 0

![模型观察环境、选择数值动作，身体执行后返回反馈。任务结束后独立验收。](docs/media/architecture-zh.svg)

使用 HUA-Motion 时，[Agent](hua/agent.py) 直接将模型生成的相对位移、手部位姿和抓握指令交给[行走、逆运动学与手部控制器](docs/g1.md#control-path)。模型依靠 RGB、本体反馈与近期动作持续决策，无需训练任务专用 VLA。

---

<!-- [**引用 HUA**](CITATION.cff) · [BibTeX](CITATION.bib) · -->

[Apache-2.0](LICENSE) · [Unitree BSD-3-Clause](g1_description/LICENSE.unitree_ros) · [来源与致谢](NOTICE.md)
