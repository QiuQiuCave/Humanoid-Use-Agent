# HUA 键鼠控制台与 Skydive 操作指南

[English](skydive_en.md)

在 Apple Silicon Mac 或 Linux 上打开一个本地网页，用键盘或鼠标直接控制 MuJoCo 里的 G1。控制台没有模型客户端。你可以亲手操作，也可以让能看屏幕和使用键鼠的 Skydive 决定每一步。原有 `demo`、Viewer、`chat` 和 `chat --astra` 仍是独立入口。

[![HUA 键鼠控制台的三路相机、身体读数和微调按键](media/console.png)](media/console.png)

*浏览器自动化测试截图。HUA-Motion 执行 `L 8 0 0` 后，左手向前移动了 7.92 厘米。*

## 亲手试用

本机已有环境时，双击 [HUA-Console.command](../tools/HUA-Console.command) 即可打开 HUA-Motion。新机器先按 [G1 快速开始](../README_zh.md#运行-g1) 或 [Mac 安装说明](../MAC_HANDOFF.md) 准备环境。下面三条启动指令任选其一，运行时保留终端，浏览器未自动打开时复制它打印的完整本机链接。

```sh
# 在仓库根目录执行
source .venv/bin/activate
case "$(uname -s)" in
    Darwin) unset MUJOCO_GL PYOPENGL_PLATFORM ;;
    Linux) export MUJOCO_GL=egl ;;
esac
python -m hua.g1 skydive
python -m hua.g1 skydive --controller hua-5p
python -m hua.g1 skydive --task "Turn left and lift your left hand."
```

默认使用原始 S1-A-T5 指令和种子 1401。HUA-5P 默认使用 [Anchor 1](anchor.md#setup)。在 Linux 上也可以[配置 SONIC](sonic.md) 后执行 `python -m hua.g1 skydive --controller hua-5p --backend sonic`。Linux 无显示器时默认使用 EGL。只监听 127.0.0.1，端口和网址路径默认随机生成。可指定 `--viewer-port`，或用 `--no-browser` 仅打印地址。

等到 **READY**，试着输入 `L 0.5 0 0` 并按 Return。查看右侧实测变化和误差，再决定下一个动作。点击小图切换主视角，点击主图查看标定，**Details** 查看本体、动作及反馈，**History** 查看最近 30 条。↑ 调回上次输入供修改。未输入时世界静止，首次观测为站立预热后的 1.80 s。动作期间提供三路预览，读数保持在上一个完整快照。画面时间以主图上的仿真时间为准。默认按 1× 节奏推进，渲染或执行较慢时墙钟耗时会更长。

## 双屏演示

[![仿真时间 37.62 秒，与上图同步的左前方只读跟随视角](media/spectator.png)](media/spectator.png)

双击 [HUA-Dual.command](../tools/HUA-Dual.command) 或运行 `python -m hua.g1 skydive --spectator`。控制台在默认浏览器打开，macOS 会将跟随画面放在系统编号为 2 的显示器上。用 `--spectator 1` 可改到主屏。若指定屏幕或原生窗口不可用，会尝试在浏览器打开观众页。Linux 使用浏览器窗口。终端的 `Console` 和 `Spectator` 分别是两个本机地址，关闭观众窗口后可以重新打开同一个观众链接。

第二个窗口只读，从左前方约 55° 跟随机器人，显示 1280×720 的 MuJoCo 画面、当前指令和仿真时间。双击画面或按 **F** 切换全屏，按 **H** 隐藏或恢复信息。指令仍在控制台输入。等待下一步时画面保持静止。重置后两个窗口跟随同一个新世界。

开启双屏时，`scene.json` 的 `spectator` 为 `front`。使用独立的渲染副本和地址，观众页不会发送动作或维持控制页心跳。它只接收 JPEG 和显示状态。只给 Skydive 三路 RGB 时用原单屏入口，允许它看跟随视角时用下面的双屏命令。若客户端可见两块屏幕，可把下方英文说明的第二句替换为以下内容。

> You may use both HUA windows. Observe the three robot cameras and body readings on the console, and the live front three-quarter view on the second display. Issue commands only in the console. Wait for a fresh snapshot before your next action.

```sh
python -m hua.g1 skydive --operator skydive --no-sequences --spectator
```

## 交给 Skydive

1. 亲手试用结束后点 **End session** 并确认。使用下方命令单独开始一轮，避免把人工输入计入 Skydive 记录。可附加英文 `--task`。用 `--controller hua-5p` 切换身体接口。
2. 保留控制页和本轮允许的跟随窗口，收起终端、通知、资料、场后回放及验收报告。保持控制页在前台。不要将日志或录像提供给执行任务的模型。
3. 在 ChatGPT 桌面端把下面这段操作说明和你的任务交给 Skydive，允许它在这个控制页操作键鼠。任务由你单独给出。HUA 无需 Skydive API 或 Astra 密钥。只有操作员标记发生变化，启动命令本身不会连接或唤起 Skydive。
4. 让它一次决定一条动作。若你要中止，点击 **Stop** 或在控制页按 Esc。结束后点击 **End session**，等待后台完成录像和审计，再打开记录。

```sh
python -m hua.g1 skydive --operator skydive --no-sequences
```

> Operate the simulated G1 through the visible HUA console. Use only the three RGB views, robot readings, action feedback and on-screen controls. I will give you the task separately. In Command mode, enter one command and press Return. Wait until the status is READY, REJECTED or PARTIAL. Check the receipt and the current images before deciding again. A rejected command can leave the snapshot unchanged. Distances are in centimeters and angles in degrees. +X is forward, +Y left, +Z up. Use Guide for the syntax. Switch to Jog only for a single adjustment, then switch back. Check the images and measured jaw width after gripping. Enter END only when the goal looks complete, or ABORT followed by a reason if you cannot continue. Do not reset, leave the console, inspect files or developer tools, use external APIs, or ask another model to act.

## 指令

数值可带小数和正负号。腕部位置是相对本次实测 TCP 的增量。角增量按固定轴以 `Rz(yaw) Ry(pitch) Rx(roll) R_start` 合成。运动与抓取均经过原生协议校验。

| 输入 | 效果 |
| --- | --- |
| `F30`、`A -5 3`、`T-15` | 前进 30 cm，或后退 5 cm 并左移 3 cm，或右转 15° |
| `S5`、`S0` | 目标下蹲深度 5 cm，或回到直立目标 |
| `L 2 0 -1` | 左手向前 2 cm、向下 1 cm，保持朝向和夹爪指令 |
| `L 0 0 0 0 5 -2` | 绕固定轴旋转，保持 TCP 位置 |
| `LC`、`LO` | 维持手位并闭合、张开左夹爪 |
| `L 2 0 1 C` | 先移动，有需要时再闭爪。后缀 O 表示张开 |
| `R 0 0 2` | 仅 HUA-5P 支持右腕。两套后端均拒绝 RC、RO 及右手夹爪后缀 |
| `END`、`ABORT reason` | 声明完成或记录放弃原因，关闭本轮并开始场后审核 |

**Jog** 每次按键推进一步，按住不连发。键盘与可点击按钮等价。选择 Left 或 Right 后，I/K、J/L、U/O 控制手前后、左右、上下，C/V 控制夹爪。W/S、A/D、Q/E 控制底座前后、左右、左右转。1、2、3 分别选择 0.5 cm 和 1°、2 cm 和 5°、8 cm 和 15°。默认第 2 档。Command 下输入这些字母不会触发微调。

| 身体 | 行走与转向 | 控制坐标和姿态 |
| --- | --- | --- |
| HUA-Motion | F ≤ 50 cm，A 向量长度 ≤ 15 cm，T ≤ ±90° | 当前完整骨盆系 `base_at_obs`，左腕和左夹爪。S 为 0–20.6 cm，蹲下后需显式 S0 才能行走 |
| HUA-5P | F 和 A ≤ 250 cm，T ≤ ±95°，受原生足迹约束 | 上一次参考骨盆下方的地面系。双腕、左夹爪，当前模型的 S 为 0–9.7 cm。Details 分列五点参考与实测 |

## 如何判断动作是否到位

先读实测位移与误差，再决定是否继续。READY 表示这一输入已执行完且未触发警告。抓取时还需核对三路画面、夹爪开度和物体是否随手一起移动。控制台的偏差提醒只用于交互，不参与厨房任务的物理判分。

- HUA-Motion 的短距离平移沿用 50 Hz 步态策略。15 cm 以内先按方向起步，再根据骨盆相对位移、速度和朝向减速纠偏，最后站定。转向在原生 ±90° 范围内补偿小角度欠转和稳定偏航，误差仍按输入目标计算。0.5 cm 档受步态和起始姿态影响较大。需要挪动身体时建议先用 2 cm 档，靠近物体后优先微调手腕。
- HUA-Motion 的左腕按实际插值峰速和关节速度余量分配时间，每段 0.2–5 s，按 20 ms 向上取整。控制台只用公开关节读数和机器人自身模型预检肩部。预计会进一步压入躯干的动作会被拒绝。此时可尝试向外退让，再调整站位。预检不能判断桌面或物体的位置。
- HUA-Motion 的独立夹爪段持续 1.7 s。若前面的腕部动作反向或明显偏离目标，控制台取消尚未开始的夹爪段。HUA-5P 的五点动作包含夹爪变化，整包执行后才返回回执。要在合爪前确认手位，可分两条发送腕部动作和 LC。Anchor 在原有 640 ms 窗口内平滑改变夹爪目标。

### 控制台提示阈值

| 测量项 | 触发 PARTIAL 的条件 |
| --- | --- |
| 水平位移 | 沿请求方向无进展，或平面误差超过目标长度的 35%（阈值下限 3 mm、上限 30 mm） |
| 转向 | 方向相反、未转动，或绝对误差超过目标的 30%（阈值下限 0.5°、上限 3°） |
| 腕部 | 平移方向无进展，或位置误差超过指令位移的 25%（阈值下限 3 mm、上限 10 mm），或姿态误差超过 3° |

原生限幅、不可达、暂停和夹爪异常仍单独报告。输入超差时不会自动重新执行。HUA-Motion 的兼容性回归可用 `HUA_TEST_G1=1 python -m unittest discover -s tests -p 'test_skydive*.py'`，Anchor 夹爪的逐毫秒复核见 [Anchor 测试](anchor.md)。

## 停止、修正和保存

- **REJECTED** 保持位置和版本，允许改正后直接重试。**PARTIAL** 表示截断、限幅、跟踪偏差或夹爪读数异常，先观察实测变化。夹爪目标、开度和实际物体状态需分开判断。身体失稳或仿真故障进入 **ERROR**，保留记录并等待明确重置或结束。
- 首轮建议保持单条输入。勾选 **Allow | sequence** 后可一次显式写入最多 8 步。执行前会检查整行语法、手腕与夹爪是否可用，以及步长、转角和下蹲深度是否超限。例如，HUA-Motion 收到 `F2 | R 1 0 0` 会整行拒绝，机器人不会先走 2 cm。每一步仍按最新观测检查可达性。遇到拒绝、限幅、部分执行、停止或失去提交页连接，未开始的尾部作废。服务器不接受忙时排队、旧会话、过期版本或重复 ID。用 `--no-sequences` 从服务端关闭序列。此时输入框下方会显示 **One command at a time**。
- **Stop** 在当前动作边界暂停，**Resume** 只恢复输入。HUA-Motion 能取消尚未开始的独立夹爪段。HUA-5P 的单个五点动作包含夹爪变化，会执行到该动作结束。每个后续步骤都等原提交页重新请求状态，约 2 秒无心跳则取消。刷新页面不会重新提交。**Reset** 保存并创建独立新世界。**End session** 保存并关闭整个服务。直接关掉标签页只会断开浏览器。
- 每轮目录为 `runs/<时间>-skydive-<随机值>/<会话ID>/`。输入原文、按键、来源、动作和回执在 `events.jsonl`。身体、种子和代码摘要在 `scene.json`。任务、请求、RGB、最后观测在 `public/`。输入数、原生提交数、执行段数、模型调用数与耗时在 `summary.json`。客户端用量未知，记为 null。操作员类型由启动参数声明，默认 human，测试脚本用 automation。
- 独立子进程重放 `physics.npz`，输出 `audit.npz`、`verification.json`、第三人称 `replay.mp4` 和文件摘要。场后再查看这些文件，控制页无法读取它们。END 后的 500 ms 保持窗口只用于验收。原始任务看 `passed`，自定义任务只看诊断。系统 FFmpeg 不可用时自动选择 imageio-ffmpeg。场后只读复核命令如下。

```sh
python -m hua.g1.skydive_review "$WORLD" --check
```

将 `WORLD` 设为包含 `scene.json` 的目录。若导出异常，先查 `review.log`，修复后去掉 `--check` 重新生成审核文件。日志可能包含用户任务和操作原文，默认留在本机。

## 2026-12-16 本机验收

MacBook Pro M1 Pro，原生 arm64 Python 3.12.13、MuJoCo 3.3.7、CGL、Chrome。控制台直接复用两个对话身体的 request/apply 和原有 System Prompt。HUA-Motion 的段间回调仅在控制台启用，其他路径维持原来的执行行为。原始判分器、PD、IK、策略、模型参数和动作协议未改。

以下结果来自真实物理后端和浏览器自动化。没有让 Skydive 执行任务，也没有调用在线模型。归档 S1-A-T5 的通过记录仅用于验证既有身体和评分器。

| 验证 | 结果 |
| --- | --- |
| Chrome 与 HUA-Motion | 3 轮 17 次输入。验证输入法、单行与多行粘贴、重按、历史调回、焦点、相机交换、Jog 与按钮、重载、Stop、Resume、Reset 和 End session |
| 走、转、再动手 | F10 实测向前 9.30 cm、横移 −1.42 cm。T-15 实测 −12.9°。随后左手前进 2.27 cm，TCP 误差 3.7 mm |
| 蹲下与恢复 | S5 实测下蹲 4.99 cm，F10 被拒，版本 7 和 10.48 s 保持不变。显式 S0 后继续。空夹爪闭合、张开实测约 0.05 和 85.00 mm |
| 序列与拒绝 | 整行非法时零步。Esc 取消了第二、三步，Resume 和刷新均未重放。另一次三步序列按版本 12、13、14 依次执行 |
| 部分执行 | 初态大幅移动附带闭爪时，首段 0.64 s 后报告 unreachable，取消闭爪及后续行走，实测开度约 85 mm。提前 END 后独立验收未通过 |
| Chrome 与 HUA-5P（Anchor 1） | 10 次输入。F10 实测向前 9.50 cm，T-15 实测 −15.0°，双脚固定时左、右腕对应 TCP 误差 0.3、1.0 mm。右夹爪指令被拒。自定义目标放弃后只产生诊断 |
| 留档与隔离 | 两后端均保存连续 MP4。HUA-Motion 三轮、HUA-5P 一轮和演示一轮的文件摘要与冷启动独立物理复核一致。控制页只提供指定三路 PNG、白名单状态和受限操作接口 |

HUA-5P 的 Anchor 1 后端在初版空夹爪测试中曾出现负开度。当前版本用 0.5 秒平滑改变夹爪目标，再保持 0.14 秒，并用[回归测试](../tests/test_anchor.py)检查空夹爪连续开合。控制台仍保留有符号的原始读数，负值或开爪目标下不足 1 mm 会使该次开合显示 PARTIAL，并取消后续序列。该提示不改变物理判分。

### 一次微调的输入耗时

每种方式各 6 个新世界，交替顺序，固定相同身体、初态、视角和 1× 节奏。动作同为左手前进 0.5 cm。先选择输入模式和档位，再从首个键盘操作开始计时。脚本按最快速度发出事件。整行用浏览器一次插入文本再回车，逐字用普通按键事件再回车。首轮也计入统计。所有 18 次都生成同一原生动作，每轮一次提交、一个执行段，控制力矩和位置轨迹逐字节一致。下表为中位数。

| 操作 | 到浏览器发出请求 | 到新画面 READY |
| --- | ---: | ---: |
| 整行输入并回车 | 3.69 ms | 735.05 ms |
| 逐字键入并回车 | 17.71 ms | 757.79 ms |
| 精细档 I | 1.59 ms | 728.42 ms |

单键减少了这次小修正的输入操作。仿真、渲染和网页轮询占了大部分墙钟时间，测量期间另有回归和视频导出并行运行。样本不足以推断真人、Skydive 或完整抓放任务的速度。正式研究应把首次使用和熟练重试分开，记录干预、误输入、拒绝、纠错次数、任务耗时和最终物理结果。

### 重跑

```sh
OPENBLAS_NUM_THREADS=1 HUA_TEST_G1=1 HUA_TEST_ANCHOR=1 python -m unittest discover -s tests -v
python -m hua.g1 skydive --operator automation --no-browser
```

浏览器测试使用已安装的 Chrome 和 `playwright-core`。在另一个终端的同一仓库中，将完整控制台地址赋给 `URL`。每个脚本都需要独立的新 automation 会话，会重置并结束测试世界。第一个脚本也可用于以 `--controller hua-5p` 启动的测试会话。单独加上 `--no-sequences` 启动测试会话，可验证单条输入模式。

```sh
npm install --prefix runs/browser-test playwright-core
export NODE_PATH="$PWD/runs/browser-test/node_modules"
node tools/check_skydive_browser.cjs "$URL" runs/browser-test/screens
# Restart HUA-Motion in another terminal and update URL before measuring.
node tools/measure_skydive_input.cjs "$URL" runs/browser-test/timings.json
```

要同时验证跟随画面，启动测试会话时加上 `--spectator`。把终端打印的两个链接分别赋给 `URL` 和 `SPECTATOR_URL`，再在第二个终端运行以下命令。

```sh
node tools/check_skydive_browser.cjs "$URL" runs/browser-test/screens "$SPECTATOR_URL"
```
