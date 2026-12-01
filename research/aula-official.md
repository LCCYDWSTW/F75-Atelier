# 狼蛛 AULA F75 官方驱动与说明书 · 资料调查报告

- 项目：F75 Atelier / <workspace> ｜ 调查人：aula-official（子代理）｜ 调查时间：2026-12-01（Asia/Tokyo）
- 调查范围：仅资料调查。**未安装任何驱动、未运行任何安装包、未连接或刷写任何硬件**。
- 证据标签：**[官网确认]** 官方站点文字 / **[说明书确认]** AULA 官方说明书 PDF（2026-10-29 版）原文 / **[说明书确认\*]** 纸质说明书照片转录（存在 OCR 误差，需实机复核）/ **[评测旁证]** 媒体、电商、拆解、社区逆向 / **[未找到证据]** / **[推测]**

## 0. 结论速览

| 问题 | 结论 | 标签 |
|---|---|---|
| 当前有效官网 | www.aulacn.com（中文）、www.aulagaming.com（国际自营）、www.aulastar.com（国际支持/下载/说明书） | [官网确认] |
| cn.aulacn.com | **已失效**，连接直接失败 | 失败记录 |
| F75 驱动（中文站） | AULA F75 Setup v2.0 20240520.exe，2,454,816 B（≈2.34 MB） | [官网确认] |
| F75 驱动（国际站） | 下载页把 F75 归入 **F75 Pro** 卡片，文件 AULA F75 Setup v2.0 20260514.exe（MediaFire） | [官网确认] |
| F75 驱动（aulastar） | AULA F75 driver.exe，2,465,632 B（≈2.35 MB） | [官网确认] |
| 是否区分有线/2.4G/蓝牙三套通道 | 官方按**硬件版本**分档（有线RGB版 / 三模RGB版 / 有线单色光版）；**未见按连接通道分档的官方说明** | [官网确认] + [未找到证据] |
| 驱动是否含固件升级 | **含**。说明书原文列出 “Firmware upgrade”；国际站另有 Firmware 分类，但 F75 无固件文件 | [说明书确认] |
| 灯效数量 | 官方 “a total of sixteen RGB lighting modes”；实物说明书：16 种 + 关闭 = 17 种 | [官网确认] / [说明书确认\*] |
| 单键独立 RGB | 官方未出现“单键/per-key”表述；社区逆向证实支持逐键上色 | [未找到证据] + [评测旁证] |
| 侧灯 / 氛围灯 | 官方与说明书**均无**“侧灯/氛围灯/灯带”表述 | [未找到证据] |
| Esc 与 F1 之间竖条 | **存在**，且官方产品图中该条在发光 | [官网确认] |
| 右上角旋钮带灯 | 官方仅称金属旋钮（aluminum alloy / polished metal），无灯光表述 | [未找到证据] + [推测] 不带灯 |
| 外壳材质 | 官方只明确键帽为 PBT 双色注塑，外壳材质未公开 | [未找到证据] |
| 雪杉绿 | 国内配色名；国际站无此色名 | [评测旁证] |

## 1. 官方站点核实
### 1.1 域名状态

| 域名 | 状态 | 说明 |
|---|---|---|
| https://www.aulacn.com | **有效** | 狼蛛中文官网。含在线驱动、驱动下载、产品说明书/技术支持、/product/81.html（F75）。备案 粤ICP备15109273号-4，主体“东莞市索艾电子科技有限公司”。 |
| https://cn.aulacn.com | **失效** | 请求直接失败（fetch failed），无响应。 |
| https://www.aulagaming.com | **有效** | 国际官方自营站（Shopify）。Contact 页自述：“AULAGAMING is AULA's official self-operated website. Here you'll find official product listings, purchasing options, after-sales support, driver downloads…” |
| https://www.aulastar.com | **有效** | AULA 国际支持站（AULA HUB / Downloads / Web Drive / Driver / Manual / Inspection / FAQ）。aulagaming 的 AULA HUB.zip 也指向该域名，可视为官方。 |
| https://hub.aulacn.com、https://hed.aulacn.com | 有效 | AULA HUB 网页驱动入口。 |
### 1.2 F75 产品页

- 中文产品页：https://www.aulacn.com/index/index/product?goods_id=81（canonical：https://www.aulacn.com/product/81.html）
  - 标题：**狼蛛 F75 客制化机械键盘**；keywords：“F75,客制化机械键盘,板簧Gasket结构，五层填充消音”。
  - **该页正文为图片化营销页，HTML 内无文字参数表**（整页仅 41 KB，无商品详情 JSON），因此中文站拿不到文字版规格。 [官网确认]
- 国际商品页：https://www.aulagaming.com/products/aula-f75-pro → **AULA F75 Pro Knob Side-Printed Mechanical Keyboard**
  - **国际站已无“无后缀 F75”商品**（站内搜索只返回 F75 Pro / F75 HE / S75 Pro / Hero75 HE）。 [官网确认]
- 国际支持站产品页：https://www.aulastar.com/mechanical-keyboard/176.html → **AULA F75 Gasket Mechanical Keyboard**（有完整文字规格，见 §5）。

## 2. 官方驱动 / 软件下载页
### 2.1 中文官网驱动下载 [官网确认]

来源：https://www.aulacn.com/index/index/driverdownload.html 与 /index/index/webdriver.html（同一份内嵌 JSON）。
记录项：id=237，post_title=“狼蛛F75 电竞游戏机械键盘”，post_name=“F75”，meta 原文（已解码）：
> 有线RGB版 / 三模RGB版：AULA F75 Setup v2.0 20240520.exe
> 有线单色光版：AULA F75有线单色光 setup 1.0.3.4.exe

| 驱动名称 | 版本 | 文件名日期 | 文件大小（HTTP HEAD 元数据） | 适用 |
|---|---|---|---|---|
| AULA F75 Setup | **v2.0** | 2024-05-20 | **2,454,816 B ≈ 2.34 MB** | 有线RGB版 / 三模RGB版 |
| AULA F75 有线单色光 setup | **1.0.3.4** | — | **8,440,168 B ≈ 8.05 MB** | 有线单色光版 |

- 直链（仅记录，**未下载**）：https://cdn2.aulacn.com/apps/keyboard/AULA F75 Setup v2.0 20240520.exe
- 页面**不显示**发布日期与大小字段；版本号/日期只能读文件名，大小取自 HEAD 响应头（Content-Length），**未取包体**。
- 同页提供 AULA HUB 网页驱动（Chrome/Edge）与 Windows 客户端入口。

### 2.2 国际官网驱动下载 [官网确认]

来源：https://www.aulagaming.com/pages/download （整页 936 KB，卡片式驱动库）

- 卡片 **F75 Pro**（Keyboard / Driver / Windows），按钮 aria-label = “Download for Windows — F75 Pro”，指向：
  https://www.mediafire.com/file/5whrw6wr1bdpst0/AULA+F75+Setup+v2.0+20260514.exe/file
  → **版本 v2.0，日期 2026-05-14（比中文站 20240520 新）**。
- 同页另有 **F75HE**（Web Driver）、S99 Pro、F87、F99、S75 Pro、F108、F2088、H108…
- **没有“F75（无后缀）”独立卡片**；F75 **也没有 Firmware 卡片**（有 Firmware 卡的是 Win60HE Pro、F98 pro v3 等）。 [官网确认]
- MediaFire 托管，页面不显示大小；未下载，故大小 [未找到证据]。

### 2.3 aulastar.com 驱动库 [官网确认]

来源：https://www.aulastar.com/driver/

- 列表项 **F75** → /index.php?m=home&c=View&a=custom_download_file&aid=548&…
- HEAD 响应头：Content-Disposition: attachment; filename=AULA F75 driver.exe；Content-Length: **2,465,632**（≈2.35 MB）。
- 同列表还有 F75MAX、F75HE（F75HE 指向 AULA HUB 网页驱动）。该站无独立 Firmware 分类。

### 2.4 官方描述中的灯光功能

国际自营站 F75 Pro 卖点（原文逐条）：
> 75% layout, 81 keys
> Gasket mount, soft typing
> Hot-swappable 3/5-pin switches
> Pre-lubed Reaper switches
> Tri-mode: 2.4G, BT, USB-C
> **Multifunction metal control knob**
> **South-facing RGB, 16 effects**
> Five-layer sound dampening
Features 段原文：
> **Customizable RGB with 16 static & 10 dynamic modes**
> **Metal control knob for media & lighting**
> **South-facing RGB for better shine-through & compatibility**
> **Polished metal knob blends function with aesthetics**
> Compact 75% layout with PBT side-printed keycaps
aulastar F75 页原文：
> **16.8 million color, RGB cool backlight**
> **Always on, breathing, colorful waterfall, rotating windmill**
> **a total of sixteen RGB lighting modes are available, FN+/ adjusts the backlight mode.**
> **Multifunctional metal knob dual mode adjustment** — The unique knob design can switch between entertainment or office modes, adjust the volume and quickly switch light effects, **and is made of aluminum alloy to enhance the texture.**

| 官方描述项 | 结论 | 标签 |
|---|---|---|
| 单键独立 RGB | 官方文字**未出现** per-key / 单键字样，只有 “South-facing RGB, 16 effects”；社区逆向支持逐键上色 | [未找到证据] + [评测旁证] |
| 侧灯 / 氛围灯 / 竖条灯 | 官方**没有任何** side light / ambient / light bar 表述。关键词 “Side-Printed” 指**键帽侧刻字符**，**不是侧灯**，切勿混淆 | [官网确认] |
| 2.4G 下可调节 | 官方未明确“三种连接方式均可调光”；社区 WebHID 方案在 2.4G 接收器（3554:fa09）下成功调光调色 | [未找到证据] + [评测旁证] |
> 注意：同一页同时出现 “16 effects” 与 “16 static & 10 dynamic modes”，官方文案自相矛盾，**不能作为灯效数量的最终依据**。

## 3. 官方说明书 PDF（核心证据）
### 3.1 文件位置 [官网确认]

来源：https://www.aulastar.com/manual （Downloads → Manual）

| 日期 | 标题 | 直链 | 大小 |
|---|---|---|---|
| 2026-10-29 | **F75（FN CRTL—）-Manual** | /uploads/soft/20261029/1-26102Z9430HU.pdf | 18,919,855 B |
| 2026-10-29 | **F75（AIT+FN）-Manual** | /uploads/soft/20261029/1-26102Z94255608.pdf | 18,819,024 B |

- 两版为**键位差异版**（Fn/Ctrl 侧、Alt/Fn 侧），版面与文字基本一致。
- 文件性质：**Adobe Illustrator 26 导出的单页印刷拼版**（170 mm × 80 mm，风琴折四色双面）。**文字已转曲线，PDF 无文字层（可提取字符数为 0）**，本报告中文引文来自 2.2× 渲染（2494×6507 px）后逐块目视转录。
- 语言：EN / RU / TH / KO / JP / FR / UK / PT / ES / IT / DE / **中文（繁体）** / VI / ID / MS / TR。

### 3.2 产品规格（说明书英文页原文）
> Number of keys : 80 key
> Product size : 322.7 (L) x 143.2 (W) x 43.1 (H) ±1mm
> Product weight : 1029g (including wire/receiver)
> Charging voltage/current : DC 5V/700mA; Rated voltage: DC 3.7V
> Battery life : about 17.5 hours (default lighting effect) about 266.5 hours (turn off all lights)
> Charging interface : Type-C
> Battery capacity : 4000mAh
> Computer System Requirements : Windows WIN XP, WIN7, WIN8, WIN10 / Driver may be required under Win98 and WIN8 systems
> Style/design: 80 key layout, Gasket structure, delicate and soft touch, … two-color injection molded keycaps …

### 3.3 灯光相关 Fn 组合键 [说明书确认]

说明书采用“键位图 + 引线标注”，中文（繁体）标注原文照录：

| 说明书标注原文 | 键位（引线所指） | 说明 |
|---|---|---|
| **燈光模式切換** | Fn + **PgUp** | 循环切换灯效 |
| **顏色切換** | Fn + **Tab** | 切换灯色 |
| **亮度 +** | Fn + **↑** | 亮度加 |
| **亮度 -** | Fn + **↓** | 亮度减 |
| **速度 +** | Fn + **→** | 灯效速度加 |
| **速度 -** | Fn + **←** | 灯效速度减 |
| **切換指示燈效** | Fn + **左 Shift** | 切换指示灯效果（说明书独有的第 7 项灯光快捷键） |
| **復原預設** | 长按 **Esc** | 恢复出厂 |
| **2.4G 對碼** | Fn + **4** | 2.4G 重新对码 |
| **BT 裝置 1# / 2# / 3#** | Fn + **1 / 2 / 3** | 蓝牙通道 1/2/3 |
| **Android 系統 / Windows 系統 / Mac 系統** | Fn + **Q / W / E** | 系统模式切换 |
| **鎖定 WIN** | Fn + **Win** | Win 键锁 |
| **滾輪模式切換** | **旋钮**（非 Fn） | 滚轮在“多媒体/灯光”模式间切换 |
| INS | Fn + Delete | — |
| HOME | Fn + End | — |
| PRTSC / SCRLK / PAUSE | Fn + F 区（引线所指，具体键未逐一确认） | [推测] |

**关键差异（务必记录）**：同一 F75 的**其他批次/版本**说明书写法不同：
> （EPOMAKER × AULA F75 版，第三方转录）Toggle Backlight Effects or Turn Off Backlights — **FN + Backspace**；Change backlight color — FN + 对应键；Brightness + — **FN + =**；Brightness - — **FN + -**
> （日文版）**FN + \| = ライト効果モード**；Fn+7 = 明るさ+；Fn+\| = 明るさ-；Fn+< = 速度-；Fn+> = 速度+
> （中文实物说明书，照片转录）**FN+\| 组合键和滚轮键切换 16 种 RGB 灯效和关闭共 17 种灯效**
→ **F75 至少存在 3 套灯光快捷键映射（PgUp 版 / Backspace 版 / \| 版）**，实现时必须按实机固件判定，不能只照一份说明书硬编码。 [说明书确认] + [评测旁证]

### 3.4 灯效数量与亮度/速度档位

- 灯效数量（官方）：aulastar F75 页 “a total of sixteen RGB lighting modes”。 [官网确认]
- 灯效数量（实物说明书）：“16 种 RGB 灯效和关闭共 17 种灯效”。 [说明书确认\*]
- 亮度档位：官方说明书**未给出**数量。 [未找到证据]
- 速度档位：同上。 [未找到证据]
- 社区逆向实现：亮度 0–9（10 级）、速度 0–4（5 级），另有睡眠定时。 [评测旁证]，不可当官方规格。

### 3.5 指示灯行为

- **官方说明书 PDF 无文字描述**，仅有 “切換指示燈效” 一个快捷键标注。 [未找到证据]（限于“官方文字描述”）
- 电商详情（EPOMAKER × AULA F75，Newegg）列出 **5 类指示灯**：
> 5 Keyboard Indicator Lights: **Charging Indicator + Connection Mode + Operating System + Caps Lock + WIN Lock**
> Pressing and holding “FN” can check the connection mode and operating system of the keyboard.
> Connection Mode: 反引号/波浪键 = 2.4G wireless mode，1/2/3 = BT1/BT2/BT3；OS: Q=Android, W=Windows, E=MAC，通过 FN+Q/W/E 切换
  [评测旁证]
- 中文实物说明书（照片转录，与上条互证）：
> 按住 FN 后可查看 2.4G / 当前蓝牙通道（通道 1、2、3…）
> **当前状态指示灯说明**
> FN+WIN = 锁定/解锁 WIN 键（在 WIN 系统下，锁定 WIN 键时指示灯常亮）
  [说明书确认\*]
- 拆解评测（外设天下，2023-10）对竖条灯行为描述最具体：
> “键盘左上角的**电量指示灯**，充电的时候灯光会**由下到上闪烁**，充满电灯光会**自动熄灭**，使用的时候灯光会**由上到下闪烁**。使用快捷键还可以把这个指示灯给关闭掉。”
> “键盘左侧还有一个**大小写的指示灯**。”
  [评测旁证]

## 4. 通道与固件升级
### 4.1 是否区分三套通道

- 官方按**硬件版本**分档，而非按连接通道：
  - 中文站：“有线RGB版 / 三模RGB版” 共用 AULA F75 Setup v2.0；“有线单色光版” 单独一套 setup 1.0.3.4。 [官网确认]
  - 国际站：F75 归入 “F75 Pro” 单一 Windows 驱动卡。 [官网确认]
- **未见任何官方文字说明驱动内分为「有线 / 2.4G / 蓝牙」三套独立配置或三套灯效写入通道**。 [未找到证据]
- 已知通道相关事实（非“三套配置”）：三模机型用 Fn+1/2/3（蓝牙 1/2/3）、Fn+4（2.4G 对码）、Fn+Q/W/E（系统）切换；驱动为单一 Windows 应用，硬件经 USB-C 或 2.4G 接收器（社区记录 VID:PID = 3554:fa09，HID usagePage 0xff02）通信。 [说明书确认] + [评测旁证]
- 实务提示：能否“在 2.4G 下写灯效”取决于固件是否接受 HID 调光命令；社区 WebHID 项目在 2.4G 接收器下完成了逐键上色与灯效写入，说明该链路可用。 [评测旁证]

### 4.2 固件升级（本项目禁止刷固件，此处仅作标注）

- **说明书明确列出驱动具备固件升级能力**（英文页原文）：
> Please visit the AULA official website to download the driver to use this product.
> AULA driver software provides a customizable user experience, …
> This application is used to perform the following functions:
> • Customize key assignments and FN layers • Factory reset • **Adjust lighting colors and effects**
> • **Firmware upgrade** • Performance tuning • Macro programming
  [说明书确认]
- **F75 目前没有公开发布的固件文件**：aulagaming.com/pages/download 的 Firmware 分类只有 Win60HE Pro、F98 pro v3 等，**无 F75**；aulastar.com/driver 也无固件分类。 [官网确认]
- 风险结论：官方驱动 UI 内**存在**固件升级入口。本项目集成/自动化时必须：① 不调用任何固件升级命令字；② 若复用官方驱动进程，屏蔽 Firmware 页；③ 任何“升级提示”不得自动确认。[推测]（依据说明书功能列表）

## 5. 产品规格（针对本项目关注点）

| 规格项 | 值 | 标签 |
|---|---|---|
| 配列/键数 | 75% 配列；**80 键**（说明书与 aulastar 原文）；国际 F75 Pro 商品页写 **81 keys**（口径不一致） | [说明书确认] / [官网确认] |
| 尺寸 | 322.7 × 143.2 × 43.1 mm ±1 | [说明书确认] |
| 重量 | 1029 g（含线/接收器） | [说明书确认] |
| 电池 | 4000 mAh；约 17.5 h（默认灯效）/ 266.5 h（全关灯） | [说明书确认] |
| 充电 | Type-C，DC 5V/700mA，额定 3.7V | [说明书确认] |
| 连接 | 三模：BT 5.0 / 2.4G / USB-C 有线（“Triple-mode wireless: 2.4GHz, Bluetooth 5.0, and USB-C wired”） | [官网确认] |
| 结构 | 板簧 Gasket、五层填充（PORON 消音棉 + 8 倍发泡 IXPE 轴下垫 + PET 声学垫 + 开模硅胶底垫 + PORON 底棉）、PC 定位板开槽 | [官网确认] |
| 轴体 | 收割者轴（Reaper，45±3 gf）/ 灰木轴 V3（Gray wood V3，40±3 gf），线性、出厂润滑 | [官网确认] |
| 键帽 | **PBT 双色注塑**（Pro 版为 side-printed 侧刻） | [官网确认] |
| **灯位数量** | 官方**未公布** LED 数量 [未找到证据]；社区逆向：80 键、灯索引 0–89（90 个槽位），Esc(0) → F1(12) 之间空出 **11 个灯索引** → [推测] 约 90 颗（80 键 + 约 11 颗竖条灯） | [未找到证据] / [推测] |
| **Esc 与 F1 之间竖条** | **存在且发光**：官方产品图中该位置可见竖向发光条（呈粉红/品红），说明书键位图同样绘出该竖向构件 | [官网确认] |
| 竖条性质 | 是**状态指示灯（电量/连接）**，非 RGB 氛围灯带：拆解评测描述其“由下到上/由上到下闪烁”表示充电/电量，可被快捷键关闭 | [评测旁证] |
| **侧边氛围灯** | **无**。官方无任何侧灯/灯带表述；键帽为侧刻（side-printed），易被误读为侧灯 | [未找到证据] |
| **右上角旋钮带灯** | 官方仅称 Polished metal knob / aluminum alloy / Multifunction metal control knob，**无灯光表述**；官方产品图中为金属银灰，未见发光 | [未找到证据] + [推测] 不带灯 |
| 旋钮功能 | 双模式：多媒体（音量）↔ 灯光（灯效/亮度）；说明书标注“滾輪模式切換” | [说明书确认] + [官网确认] |
| **外壳材质（雪杉绿）** | 官方**只明确键帽 PBT**，上盖/底壳未公开。[推测] 上盖 ABS 塑料 + PC 定位板（需实物确认） | [未找到证据] / [推测] |
| **雪杉绿配色** | 国内配色名（京东标题：“AULA 狼蛛 F75 80键 2.4G蓝牙 多模无线机械键盘 **雪杉绿** 收割者轴 RGB”）；评测：“提供云光白、雷霆黑、**雪杉绿**、冰川蓝 4 种配色”。国际站无此色名（英文为 Gradient Black / Emerald / Glacial Blue 等） | [评测旁证] |

## 6. 社区逆向资料（对驱动开发最有用，但**非官方**）

工作区已有 research/_trueig/AULA-F75-configurator-main（trueig/AULA-F75-configurator，WebHID 第三方实现）。要点（全部 [评测旁证]）：

- 设备：**VID 0x3554 / PID 0xfa09**，usagePage 0xff02，usage 0x02，Report ID 0x13，分包 14 B，LED 表 LED_SIZE = 128。
- 命令字：SET_MATRIX 0x01 / SET_COLORS 0x02 / SET_LED 0x04 / SET_RGBTAB 0x09；读：0x41/0x42/0x44/0x49/0x4a；实时 0x88；自定义模式 MODE_CUSTOM = 21。
- 偏移：CUSTOM 0x09、MODE 0x0a、SLEEP 0x18、SLOTS 0x3a。
- 灯效表 mode 1–17（9=Shadow、14=Scanning 标记 missing），与“16 灯效 + 关闭”吻合。
- 亮度 0–9、速度 0–4。
- **仅测试过 2.4G 接收器通道**；有线/蓝牙通道 README 明确写“尚未测试”。
> 可作协议切入点，但必须实机验证，且不得据此推断官方驱动的通道划分。

## 7. 访问失败 / 受限记录（实际尝试过的 URL 与原因）

| URL | 结果 | 原因 |
|---|---|---|
| https://cn.aulacn.com/ | 失败 | fetch failed，域名无响应（已停用） |
| https://www.aulagaming.com/products/aula-f75-pro.json （多次） | 429 | Shopify 频控 “You have sent too many requests” |
| https://www.aulagaming.com/products/aula-f75-pro （HTML，多次） | 429 | 同上；改用 PowerShell + 浏览器 UA 后 200 成功 |
| https://www.aulagaming.com/products/aula-f75 | 连接被重置 | 该 handle 不存在（国际站无无后缀 F75 商品） |
| https://www.aulagaming.com/pages/manuals | 连接被重置 | 页面不存在 |
| https://www.aulacn.com/index/index/product?goods_id=81 | 200 但无正文 | 详情为图片/JS 渲染，HTML 内无文字参数 |
| https://www.aulastar.com/manual/（带尾斜杠） | 无法连接 | 与无斜杠路径行为不同；/manual 正常 |
| https://manuals.plus/aula/f75-wireless-mechanical-keyboard-gradient-grey-manual | 403 | Cloudflare 人机校验 |
| https://www.xiaohongshu.com/discovery/item/68c25978000000001c008933 | 200 但需登录 | 正文/图为 JS 渲染，仅能取到搜索摘要中的 OCR 片段 |
| https://drive.google.com/drive/folders/18Jd6EEPT_U0MugJHM3-x84dD20fio9w0 （aulastar F75 页 DOWNLOAD） | 200 但空 | Drive 目录 JS 渲染，未取到文件清单 |
| exe 直链（AULA F75 Setup v2.0 等） | **仅 HEAD** | 按任务要求不下载安装包本体，只取响应头（大小/类型） |
> 说明：**没有下载、解压或执行任何 exe/zip/rar**；对 exe 仅做 HTTP HEAD（响应头）。对 PDF 说明书做了正常下载与本地渲染阅读（说明书不是安装包）。

## 8. 对本项目的直接影响（建议）

1. **灯效快捷键不要硬编码**：官方至少存在 PgUp / Backspace / \| 三套映射，必须先识别实机型号或做能力探测。 [说明书确认]
2. **“17 种灯效”是国内文案口径**（16 + 关闭）；国际文案“16 effects”与“16 static + 10 dynamic”自相矛盾，UI 不要写死数字。 [官网确认]
3. **竖条灯是状态指示灯（电量/连接）**，不是可自由配色的氛围灯；若要做“竖条 RGB”，需先确认固件是否给该段 LED 独立寻址（社区数据给出 11 个索引空档，暗示可寻址）。 [评测旁证] + [推测]
4. **必须屏蔽固件升级**：官方驱动自带 Firmware upgrade 入口。 [说明书确认]
5. **驱动版本并存**：中文站 v2.0/20240520 与 2026-05-14 版；以目标机器实际安装版本为准，并记录版本号。

## 9. 参考链接清单（均为本次实际访问）

**官方（中文）**
1. https://www.aulacn.com/ — 狼蛛中文官网 ｜ 2. https://www.aulacn.com/sitemap.xml — 站点地图（107 条）
3. https://www.aulacn.com/index/index/driverdownload.html — 驱动下载（F75 记录来源） ｜ 4. https://www.aulacn.com/index/index/webdriver.html — 在线/Web 驱动页
5. https://www.aulacn.com/index/index/afterSales.html — 产品说明书 / 技术支持 ｜ 6. https://www.aulacn.com/index/index/keyboard.html — 键盘品类页
7. https://www.aulacn.com/product/81.html （= /index/index/product?goods_id=81）— 狼蛛 F75 客制化机械键盘 ｜ 8. https://hed.aulacn.com/ — 狼蛛在线驱动系统
9. https://hub.aulacn.com — AULA HUB 网页驱动入口

**官方（国际）**
10. https://www.aulagaming.com/pages/contact-us — 官方自营站自述 ｜ 11. https://www.aulagaming.com/pages/download — 驱动/固件下载库（F75 Pro 卡）
12. https://www.aulagaming.com/products/aula-f75-pro — AULA F75 Pro 产品页 ｜ 13. https://www.aulagaming.com/search/suggest.json?q=F75&resources[type]=product — 站内搜索（确认无无后缀 F75）
14. https://www.aulastar.com/mechanical-keyboard/176.html — AULA F75 Gasket Mechanical Keyboard ｜ 15. https://www.aulastar.com/driver/ — 驱动索引（F75 → AULA F75 driver.exe）
16. https://www.aulastar.com/manual — 说明书索引（两个 F75 PDF） ｜ 17. https://www.aulastar.com/aula-hub/ — AULA HUB 支持机型：F75 / F75 MAX / F87 PRO V2 / F99 / F108 PRO / F108 PRO V2
18. https://www.aulastar.com/uploads/soft/20261029/1-26102Z94255608.pdf — F75（AIT+FN）-Manual（已下载并渲染阅读） ｜ 19. https://www.aulastar.com/uploads/soft/20261029/1-26102Z9430HU.pdf — F75（FN CRTL—）-Manual（已下载并渲染阅读）

**旁证（电商 / 评测 / 社区）**
20. https://diy.zol.com.cn/954/9548792_all.html — ZOL：雪杉绿、80 键、16 种 RGB、金属旋钮、4000mAh ｜ 21. https://www.smzdm.com/p/108265714/ — 什么值得买（京东百亿补贴）雪杉绿 RGB 版
22. https://bbs.wstx.com/thread-830520-1-1.html — 外设天下开箱：电量指示灯行为、Caps Lock 指示灯、旋钮调灯效/亮度 ｜ 23. https://www.newegg.com/p/32N-00J6-00477 — EPOMAKER×AULA F75：5 类指示灯、FN 查看连接/系统
24. https://ja.manuals.plus/aula/f75-wireless-mechanical-keyboard-gradient-grey-manual — F75 说明书第三方转录（FN+\| / 亮度± / 速度±），403 拦截，仅取摘要 ｜ 25. https://ja.manuals.plus/epomaker/x-aula-f75-bluetooth-type-c-mechanical-keyboard-manual — EPOMAKER 版（FN+Backspace 切灯效）
26. 工作区：research/_trueig/AULA-F75-configurator-main（trueig/AULA-F75-configurator，WebHID 逆向）

## 10. 待实机确认清单

1. 实机 F75 的灯效切换走 **Fn+PgUp** 还是 **Fn+\|** 或 **Fn+Backspace**（决定性差异）；亮度/速度实际档位数（社区称 10 级/5 级，官方未公布）。
2. 竖条灯（Esc–F1 之间）是否独立可寻址 RGB，还是仅电量/连接指示（拆解评测倾向后者）。
3. 官方驱动内是否真的**按通道**保存不同灯效（GUI 内切通道观察，切勿刷固件）；雪杉绿实机上盖材质与表面处理。

