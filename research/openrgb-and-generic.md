# OpenRGB 与通用 HID / RGB 协议调查（AULA 狼蛛 F75）

- 调查对象：AULA（狼蛛）F75 机械键盘在 OpenRGB 中的支持现状，以及可复用的通用 HID/RGB 协议资料
- 调查时间：2026-12-01
- 方法：只读抓取（web_fetch / 网页与 raw 文件、GitLab REST API），**未 clone 仓库、未运行任何 HID 程序、未接触键盘硬件**
- 抓取说明：GitLab 资源通过 `/api/v4` 端点读取（与网页同一资源）；源码正文优先取 GitHub 镜像 `raw.githubusercontent.com`；GitLab 在调查后段触发限流，个别页面（wiki 正文、部分 issue 评论区）未能完整抓取，已在文中标注

**结论标签**：`[源码确认]` 直接读到源码/设备表｜`[官网确认]` openrgb.org 页面或官方 CSV｜`[issue 讨论]` 仅出现在 issue/MR 讨论与抓包中｜`[未找到证据]` 检索后无任何支撑｜`[推测]` 由间接证据推断

---

## 0. 结论速览

| 问题 | 结论 | 标签 |
|---|---|---|
| OpenRGB 是否有 AULA F75 支持 | **有，已合并进主线**，位于 SinoWealth 控制器下的 PID 010C 子控制器，型号码 `0xCD` | [源码确认] |
| 控制器文件 | `Controllers/SinowealthController/SinowealthKeyboard10cController/` 共 6 个文件 | [源码确认] |
| 是否已随正式版发布 | `release_1.0`、`release_1.1` 两个 tag 中均含 `0xCD → "AULA F75"` | [源码确认] |
| 官网设备表是否列出 AULA F75 | **没有 "AULA"/"F75" 字样**；表是"控制器级"，只列 `Sinowealth Keyboard`（Direct ✔ / Effects ✗） | [官网确认] |
| 是否有抓包/协议资料 | **有，且相当完整**：wired 258A:010C 的 520B 报表与 report descriptor、wireless 3554:FA09 的 20B 帧格式均在 issue 中出现 | [issue 讨论] |
| 无线接收器 3554:FA09 是否被 OpenRGB 支持 | **不支持**，仓库内无 3554 检测器 | [源码确认] + [issue 讨论] |
| SinoWealth 0x06 feature report 块读写是否有公开文档 | 无厂商文档；但至少有 3 个独立开源实现可交叉验证 | [未找到证据]（官方）/ [源码确认]（实现） |

---

## 1. OpenRGB 源码中的 AULA 支持

### 1.1 控制器文件清单 [源码确认]

AULA 没有独立控制器目录（`Controllers/` 下 201 个目录中无 AULA/Telink 命名）。F75 的支持位于 SinoWealth 控制器家族：

```
Controllers/SinowealthController/
├── SinowealthControllerDetect.cpp                      # 检测入口/注册表
└── SinowealthKeyboard10cController/
    ├── RGBController_SinowealthKeyboard10c.cpp/.h      # RGBController 层（模式/分区/keepalive）
    ├── SinowealthKeyboard10cController.cpp/.h          # 底层 HID 协议（feature report）
    └── SinowealthKeyboard10cDevices.cpp/.h             # 型号表 + 75%/98 键 keymap
```

同目录下另有历史控制器：`SinowealthKeyboard16Controller`（PID 0016，ZUOYA X51）、`SinowealthKeyboard90Controller`（Genesis Thor 300）、`SinowealthController`（Glorious 鼠标）等。

### 1.2 设备表条目 [源码确认]

`SinowealthKeyboard10cDevices.cpp` 中 `sinowealth_10c_keyboards`（键为型号字节）：

| 型号码 | 设备名 | 布局变量 |
|---|---|---|
| 0xBE | Kreo Swarm | `kreo_swarm75_layout` |
| **0xCD** | **AULA F75** | `aula_f75_layout` |
| 0xA4 | AULA F99 | `aula_f99_layout` |
| 0x0B | AULA F87 Pro | `aula_f87_layout` |
| 0xA3 | LEOBOG Hi75C Pro | `leobog_hi75c_pro_layout` |
| 0x20 / 0x05 | Redragon K686 Eisa Pro | `redragon_k686_eisa_pro` |

F75 的 keymap 为 `KEYBOARD_SIZE_SEVENTY_FIVE`，LED 索引**稀疏**（0…87，中间有空洞），例如 F12=78、Del=85、PgUp=86、PgDn=87、空格=35。[源码确认]

### 1.3 检测与枚举逻辑 [源码确认]

`SinowealthControllerDetect.cpp`：

```cpp
#define SINOWEALTH_VID        0x258A
#define RGB_KEYBOARD_010CPID  0x010C
REGISTER_HID_DETECTOR_IPU("Sinowealth Keyboard", DetectSinowealthKeyboard10c,
                          SINOWEALTH_VID, RGB_KEYBOARD_010CPID, 1, 0xFF00, 1);
```

关键点（对自研工具很有参考价值）：

1. **匹配条件**：VID 0x258A + PID 0x010C + **interface 1** + **usage_page 0xFF00** + **usage 1**。
2. **同一设备会多次回调**：SinoWealth 在同一个接口上暴露多个 collection，检测器会被多次调用，因此用 `sinowealth_claimed_devices` 集合按 HID path "认领"，避免重复枚举。
3. **要求同时存在 3 个匹配 path**（`DetectUsages(info, name, 3, reports)`）才继续。
4. **型号识别**：发送 520 字节 feature report `06 82 01 00 01 00 06`（其余补 0），从响应第 14 字节（`response[13]`）取型号码；不在表内则直接 `hid_close` 放弃。

### 1.4 有线直推协议（这是 F75 有线可控的关键）[源码确认]

`SinowealthKeyboard10cController::SetLEDsDirect()`：

- 缓冲区 **520 字节**，`buf[0]=0x06`（report ID），`buf[1]=0x08`，`buf[4]=0x01`，`buf[6]=0x7A`，`buf[7]=0x01`
- 从 `buf[0x08]` 开始按 **RGB 三元组**连续排布，顺序即硬件 LED 索引
- 通过 `hid_send_feature_report()` 下发，每次间隔 1 ms

`RGBController_SinowealthKeyboard10c.cpp` 的模式能力（同时是官网表格的数据来源）：

```
@save :x:          # 不支持保存到板载
@direct :white_check_mark:   # 仅 Direct
@effects :x:
```

并且**必须持续发包**才不会退回硬件内置灯效——控制器为此启动了一个 keepalive 线程循环刷新。[源码确认]

### 1.5 版本状态 [源码确认]

| 位置 | 状态 |
|---|---|
| `master` | 含 10c 控制器与 `0xCD → AULA F75` |
| `release_1.1`（2026-10-16 发布） | 含，设备表 7 条 |
| `release_1.0` | 含，设备表 6 条（无 Kreo Swarm） |
| MR !3062 "Add support for Aula F99 and Aula F75" | **已合并**，2025-11-28T19:51Z，作者 rodrigost23，Closes #4232、#5166 |

MR !3062 描述中的自述值得注意：作者当时"尚未在 F75 上实测"，且提到更早的 !3027 试图做无线模式支持但表现不佳（原文被截断，且本次因限流未核实 !3027 最终状态）。[issue 讨论]

### 1.6 关键词逐项核查

| 关键词 | 结果 | 标签 |
|---|---|---|
| AULA / 狼蛛 | 命中：设备表 3 条（F75/F99/F87 Pro），均在 SinoWealth 10c | [源码确认] |
| F75 | 命中：`0xCD`、`aula_f75_layout` | [源码确认] |
| 258a | 命中：`SINOWEALTH_VID 0x258A` | [源码确认] |
| 0x010c | 命中：`RGB_KEYBOARD_010CPID 0x010C` | [源码确认] |
| 3554 / fa09 | **未命中**：Controllers/ 下无 3554 检测器，10c 只认 258A:010C | [源码确认] |
| SinoWealth | 命中：整个控制器家族（10c/16/90/1007/GMOW/鼠标） | [源码确认] |
| Telink | **未命中**：无 Telink 控制器目录 | [未找到证据] |
| GamingKeyboard | 仅命中无关的 `WinbondGamingKeyboardController`；F75 的 USB 产品串恰为 "Gaming Keyboard"（见 §3 #6073） | [源码确认] / [issue 讨论] |

---

## 2. 官网 / wiki 设备列表

- `https://openrgb.org/devices.html` 只是跳转页，实际数据在 `devices_1.1.html`，表格由 CSV 渲染：`/data/supported_devices_1.1.csv`。[官网确认]
- 在该 CSV（591 行）中全文检索 `AULA` / `F75` / `258A` / `Sinowealth(不区分大小写)`：**AULA 与 F75 均为 0 次命中**。[官网确认]
- 但存在 3 条 Sinowealth 键盘行，其中
  `"","Keyboard","USB","Sinowealth Keyboard","","","","","❌","✔️","❌"`
  的 Save ❌ / Direct ✔ / Effects ❌ 与 10c 控制器源码注释完全一致——**即 F75 所用的控制器已在表中，只是表按"控制器"而非"具体型号"列出，所以不会出现 AULA F75 字样**。[官网确认] + [推测]（行↔控制器对应关系由能力位推断）
- 结论：**官网没有 "AULA F75" 这个名字，但对应控制器已列入官方支持表**。这是"官网确认支持"与"官网确认列出型号"的差别，写文档时不要混用。
- Wiki（`gitlab.com/OpenRGBDevelopers/OpenRGB-Wiki`）与设备表同源，本次因 GitLab 全站限流（HTTP 429）未能抓取正文，未纳入证据链。[未找到证据]（指"未取得"）

---

## 3. Issue 追踪

| Issue | 标题 | 状态 | 关键内容 | 链接 |
|---|---|---|---|---|
| #4232 | [New Device] AULA F75 Keyboard | closed（2024-07-17 创建，2025-11-28 关闭） | 提交了 **HID\VID_258A&PID_010C&MI_01&COL04** 路径；标签含 `Vendor - Sinowealth`、"Missing Info or Captures"；被 MR !3062 关闭 | https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/4232 |
| #5166 | [New Device] AULA F99 Keyboard | closed | **同时给出两种连接方式的 ID**：无线 `VID 0x3554 / PID 0xfa09 / page 0xff02 / usage 0x0002`；有线 `VID 0x258a / PID 0x010c / page 0xff00 / usage 0x0001` | https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5166 |
| #5945 | [New Device] MARVO Titan 98 (KG986W) via 2.4G receiver 3554:FA09 | **open** | **最有价值的抓包级资料**：完整 20 字节帧格式、0x44/0x04/0x0a/0x09 命令、10 片配置回读样例、37 帧单色模板、校验和算法；明确指出该接收器"也是无线 AULA F75 的接收器"，并称协议与 `harshvats17/f75-linux-manager` 实现一致 | https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5945 |
| #5981 | [New Device] Kreo Swarm (258a:010c, Sinowealth model BE) | closed | 给出 010C 的**身份查询帧** `06 82 01 00 01 00 06 00` 与 14 字节响应样例（`... 01 BE`），确认 `response[13]` 即型号码；直推前缀 `06 08 00 00 01 00 7A 01` | https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5981 |
| #6073 | [New Device] Redragon K649CT-RGB-PRO (258A:010C, model 0x41) | open | 给出 010C 的**完整接口与 report descriptor**：Interface 0 启动键盘 8B；Interface 1 厂商页 0xFF00/usage 0x01，feature 0x05(5B)/0x06(519B+ID)；并贴出型号码探测返回 `... 00 41` | https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/6073 |

要点：

1. **F75 的抓包/协议资料确实存在**，但分散在别人（F99、Kreo、Redragon、MARVO）的 issue 里，因为大家共用 010C/FA09 两套协议。[issue 讨论]
2. 3554:FA09 目前**没有任何 OpenRGB 控制器**，多份 issue（#5945、#6073、#5076、#4941、#4388 均提及同一接收器）在排队等实现。[issue 讨论]
3. #4232 的评论区本次因 GitLab 限流无法抓取，不能断言其附件里有无 pcap；但其描述只给了 HID 路径，未见抓包附件说明。[未找到证据]（指"评论区内的抓包证据"）

---

## 4. 通用开源项目可借鉴点

### 4.1 OpenRGB 的 HID 枚举方式 [源码确认]

- 统一注册表：`DetectionManager` + 宏 `REGISTER_HID_DETECTOR_{I,IP,IPU,P,PU,B,...}`，把 (vid, pid, interface, usage_page, usage, bus) 作为声明式匹配条件，支持热插拔重检测。
- 匹配粒度做到 **interface + usage_page + usage**，而不是只靠 VID/PID——这对"一个键盘多个 collection"的国产方案是必需的。
- 检测函数返回 `DetectedControllers`（可 0..N 个），支持一个物理设备产生多个逻辑设备。
- 宏定义见 `DetectionManager.h`（`HID_VID_ANY / HID_USAGE_ANY / HID_BUS_ANY` 等通配常量）。

### 4.2 SignalRGB 插件 [官网确认]

- 插件用 `export function Type() { return "hid" | "raw" | "usb" | "hybrid" | "serial" }` 选择通信后端；选错是插件失败的最常见原因。
- 官方教程把流程拆成"抓 USB 包 → 分离 RGB 数据 → 建插件 → 选端点 → 找初始化包 → 映射 LED"。
- 对 F75 Atelier 的启示：设备抽象层（transport）与灯效层解耦，"直推/硬件效果"两条路径分开建模。

### 4.3 SinoWealth 协议公开资料现状

**没有厂商文档**。可交叉验证的开源实现有三类：

| 项目 | 覆盖 | 与 F75 的关系 | 标签 |
|---|---|---|---|
| OpenRGB `SinowealthKeyboard10cController` | 有线 258A:010C 的**直推**（只写不读配置） | F75 官方支持来源 | [源码确认] |
| `RustamSheoran/aula-f75`（WebHID） | 有线 258A:010C **全功能**：0x84 读配置 / 0x04 写配置 / 0x8a 读色表 / 0x0a 写色表 / 0x08 直推 122 LED / 0x03 改键 / 0x39 初始化 | 直接对标 F75/F87 家族，含 18 种灯效枚举表 | [源码确认] |
| `harshvats17/f75-linux-manager` | 无线 3554:FA09：report 0x13、0x44 读、0x04 写、0x0a 保存、0x09 单色、校验和 | 明确针对 AULA F75 2.4G | [源码确认] |
| `carlossless/sinowealth-kb-tool`（现名 sinowisp） | **ISP 刷机**（0x05 命令报表 + 0x06 传输报表），非 RGB | 证明 0x05/0x06 报表是 SinoWealth 通用约定 | [源码确认] |

### 4.4 "0x06 feature report + 0x44/0x49/0x84/0x8a" 逐条核查

| 命令 | 是否真实存在 | 证据 |
|---|---|---|
| 0x06 feature report（520B） | ✔ 有线标配 | OpenRGB 10c 直推、aula-f75 `FEATURE_REPORT_ID=0x06`、#5981/#6073 |
| 0x84 | ✔ 有线"读配置区"（0x00000100，128B） | aula-f75 `CMD_READ_REGION=0x84` |
| 0x8a | ✔ 有线"读色表"（512B） | aula-f75 `CMD_READ_COLORS=0x8a` |
| 0x44 | ✔ 无线"读配置"（20B 帧，10 片回读） | f75-linux-manager `COMMAND_READ=0x44`、#5945 |
| 0x49 | ✘ **未找到任何实现** | 三套代码与 OpenRGB 中均无 0x49 命令用法；仅在按键码表里偶然出现数值 0x49 |

补充：写侧对应关系是 0x84→0x04、0x8a→0x0a、0x44→0x04，另有 0x0a 保存、0x09 单色、0x08 直推、0x88 无线流式。**"0x49"应视为讹传或其它厂商变体，建议不要写进设计文档。** [未找到证据] + [推测]

---

## 5. 对 F75 Atelier 的直接启示

1. **有线（258A:010C）是主战场**：520B feature report 0x06 既能直推（0x08）也能读写配置（0x84/0x04、0x8a/0x0a），意味着"读回当前灯效"可做——OpenRGB 反而没做这一步，可作为差异化能力。[源码确认]
2. **直推必须常驻刷新**：OpenRGB 用 keepalive 线程，停发即回落到硬件灯效；频率约 1ms/帧、20FPS 量级。[源码确认]
3. **LED 索引是稀疏的**，必须按型号 keymap 映射，不能假设 0..N-1 连续；F75 为 75% 配列，索引上限 87。[源码确认]
4. **无线（3554:FA09）是另一套协议**：20B 帧 + 校验和 + 10 片配置 + 保存帧；#5945 已把格式写到可实现程度，但 OpenRGB 仍未支持，属于空白区。[issue 讨论]
5. **保存语义不同**：10c 控制器不支持保存（改动掉电即失），无线侧有 0x0a 保存帧。产品设计上要区分"临时预览"与"写入板载"。[源码确认] + [issue 讨论]
6. **风险点**：多款键盘共用 258A:010C，OpenRGB 用"型号码白名单"避免误伤（#6073 就是型号码不在表内被拒的例子）；自研工具同样应先读型号码再决定 keymap。[源码确认]

---

## 6. 证据强度总表（明确区分三档）

**A. 已在源码/官网确认**
- OpenRGB 主线与 1.0/1.1 均含 AULA F75（型号码 0xCD），控制器文件与检测条件明确
- 有线协议：520B / report 0x06 / 直推前缀 `06 08 00 00 01 00 7A 01` / RGB 自 0x08 起
- 官网设备表不含 "AULA"/"F75" 字样，只列控制器级 "Sinowealth Keyboard"
- 3554:FA09 无任何 OpenRGB 检测器；Telink 无相关控制器

**B. 仅在 issue 讨论/第三方实现中出现（未进 OpenRGB）**
- 3554:FA09 的 20B 帧协议（0x44/0x04/0x0a/0x09/0x88、校验和、10 片配置、37 帧色表）
- 有线配置区/色表读取（0x84/0x8a）与改键（0x03）、初始化（0x39）
- 0x88 无线逐键流式（aula-f75 `wireless-mode.ts` 描述，MARVO issue 明确说"未在 KG986W 上验证"）
- F75 的 2.4G 逐键 RGB 能力

**C. 未找到任何证据**
- "0x49" 命令
- SinoWealth RGB 协议的厂商官方文档
- OpenRGB wiki 中针对 AULA/F75 的独立条目（wiki 正文本次未取得，设备表已证否）
- Telink 方案与 F75 的关联（F75 的 MCU 具体型号未核实，仅知属 SinoWealth 8051 家族——此点为 [推测]）

---

## 参考链接（均为本次实际访问过的资源）

**OpenRGB 源码 / 仓库**
- https://gitlab.com/CalcProgrammer1/OpenRGB
- https://github.com/CalcProgrammer1/OpenRGB （镜像）
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/master/Controllers/SinowealthController/SinowealthControllerDetect.cpp
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/master/Controllers/SinowealthController/SinowealthKeyboard10cController/SinowealthKeyboard10cDevices.cpp
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/master/Controllers/SinowealthController/SinowealthKeyboard10cController/SinowealthKeyboard10cController.cpp
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/raw/master/Controllers/SinowealthController/SinowealthKeyboard10cController/RGBController_SinowealthKeyboard10c.cpp
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/master/DetectionManager.h
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/release_1.0/Controllers/SinowealthController/SinowealthKeyboard10cController/SinowealthKeyboard10cDevices.cpp
- https://raw.githubusercontent.com/CalcProgrammer1/OpenRGB/release_1.1/Controllers/SinowealthController/SinowealthKeyboard10cController/SinowealthKeyboard10cDevices.cpp

**OpenRGB MR / Issue**
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/merge_requests/3062
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/4232
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5166
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5945
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/5981
- https://gitlab.com/CalcProgrammer1/OpenRGB/-/work_items/6073

**OpenRGB 官网**
- https://openrgb.org/devices.html
- https://openrgb.org/devices_1.1.html
- https://openrgb.org/data/supported_devices_1.1.csv
- https://openrgb.org/releases.html

**通用 / 第三方实现**
- https://docs.signalrgb.com/developer/plugins/determining-device-type/
- https://github.com/carlossless/sinowealth-kb-tool
- https://raw.githubusercontent.com/carlossless/sinowealth-kb-tool/master/src/isp_device.rs
- https://github.com/RustamSheoran/aula-f75
- https://raw.githubusercontent.com/RustamSheoran/aula-f75/main/README.md
- https://cdn.jsdelivr.net/gh/RustamSheoran/aula-f75@main/web/src/lib/protocol.ts
- https://raw.githubusercontent.com/RustamSheoran/aula-f75/main/web/src/lib/wireless-mode.ts
- https://github.com/harshvats17/f75-linux-manager
- https://raw.githubusercontent.com/harshvats17/f75-linux-manager/main/aula_f75/protocol.py
- https://raw.githubusercontent.com/harshvats17/f75-linux-manager/main/docs/WINDOWS_USB_CAPTURE.md

> 未能访问：OpenRGB wiki 正文与部分 issue 评论区（GitLab 返回 429 限流）；Codeberg 发布页（JS 反爬挑战）。二者均未用于支撑结论。
