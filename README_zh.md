[![HUA · 迈向通用人形机器人智能体。跨本体、跨任务、跨环境的零样本全身移动操作。](docs/media/cover-zh.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh)

<p align="center">
  <a href="https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh"><strong>项目官网</strong></a> ·
  <a href="#运行-g1">快速开始</a> ·
  <a href="docs/g1.md#drive-the-same-body-with-a-new-provider">接入模型</a> ·
  <a href="docs/protocol.md">动作协议</a> ·
  <a href="README.md">English</a>
</p>

**Humanoid-Use Agent（HUA）** 让多模态大模型直接操控人形机器人。用户用一句话说出目标，模型结合相机画面和本体状态生成数值动作。每执行一次，模型都会重新观察，再决定下一步。

## 同一个智能体，同一句指令，两副身体

> 把分拣台上的饮料纸盒移到塑料瓶旁，保持塑料瓶原位。

[![左侧 G1 夹起纸盒再放下，右侧 R2 推着纸盒沿桌面移动。两台机器人都让塑料瓶留在原位。](docs/media/bodies.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#bodies)

左侧的 **Unitree G1** 用平行夹爪把纸盒提起再放下。右侧的 **Openmind R2** 用五指手沿桌面推移纸盒。GPT-6.3 Astra 收到相同的系统提示和任务指令，结合各自的身体说明选了两种做法。两台机器人都在首次尝试中完成了任务。

## 同一间厨房，三条不同的指令

每场都把厨房和 G1 恢复到相同初态，只改变指令。留意红罐最后放在了哪里，还有哪一次 G1 又回来拿了纸盒。

[![从左到右，G1 把红罐放到料理台、把红罐放到上层架、把红罐送到料理台后再回来把纸盒放上架。](docs/media/kitchen.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

*从左到右依次为红罐送到料理台、红罐放上层架、红罐送到料理台后再把纸盒放上架。三场同步节选，2 倍速播放。*

## 从厨房到仓储间，再到实验室

[![G1 在厨房的餐桌前取物、在仓储间把红罐放上货架、在实验台上移动样品管。](docs/media/rooms.webp)](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)

在官网[观看完整演示](https://qiuqiucave.github.io/Humanoid-Use-Agent/?lang=zh#demos)。实验室任务还提供了[两台机器人的逐轮决策对照](docs/protocol.md#compare-two-bodies)，可以看到 G1 和 R2 如何把样品管移到矮罐旁。

## 运行 G1

仓库自带一套独立的 **G1 饮料上架演示**。机器人从桌上拿起饮料，转身，走到货架前，放稳后松手。MuJoCo 从初态开始，根据保存的 11 轮模型决策重新计算运动和接触。机体文件和 Stable-1000 权重已包含在仓库中，无需模型账号。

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

[查看示例并渲染视频](docs/g1.md) · [接入自己的模型，给 G1 下达新指令](docs/g1.md#drive-the-same-body-with-a-new-provider)

## System 2 → System 0

![模型观察环境、选择数值动作，身体执行后返回反馈。任务结束后独立验收。](docs/media/architecture-zh.svg)

[Agent](hua/agent.py) 直接将模型生成的相对位移、手部位姿和抓握指令交给[行走、逆运动学与手部控制器](docs/g1.md#control-path)。模型依靠 RGB、本体反馈与近期动作持续决策，无需训练任务专用 VLA。

---

[**引用 HUA**](CITATION.cff) · QiuQiuCave · [Apache-2.0](LICENSE) · [Unitree BSD-3-Clause](g1_description/LICENSE.unitree_ros) · [来源与致谢](NOTICE.md)
