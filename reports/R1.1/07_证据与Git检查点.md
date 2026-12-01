# 07 证据与 Git 检查点（R1.1）

日期：2026-12-01　仓库：<repo>

---

## 1 原始证据文件

| 文件 | 内容 | 生成方式 |
|---|---|---|
| evidence/r11-palette-probe.json | 0x8A 的等待时间 / 长度 / 地址三维扫描 | tools/palette_probe.py |
| evidence/r11-palette-probe2.json | 严格命令回显校验下的三块 × 三种地址交叉表 | tools/palette_probe2.py |
| evidence/r11-palette-stability.json | 20 次 / 43 秒稳定性 + 灯光块/配色块对照 | tools/palette_stability.py |
| evidence/r11-dongle-enum.json | 3554:FA09 的 7 个接口完整枚举 | tools/r11_dongle_id.py |
| evidence/r11-dongle-probe.json | 无线在线查询结果（online=false） | tools/r11_dongle_probe.py |
| evidence/r11-direct-tests.json | 7 种直推帧 + 10 秒保活 + 前后逐字节对比 | tools/r11_direct_tests.py |
| evidence/r11-direct-latency.json | 单帧耗时 13.04 ms / 理论上限 76.7 fps | tools/direct_latency.py |
| evidence/r11-gui-screenshot.png | 检测工具界面截图（1440×900 桌面） | 系统截图 |
| evidence/led-scan-r11.json | **扫描结果（待用户运行工具后生成）** | tools/led_scan_gui.py |
| evidence/r11-strip-led.json | **竖条专项回答（待用户运行工具后生成）** | tools/led_scan_gui.py |

标注"待生成"的两项是本轮唯一尚未产出的证据，因为它们必须由用户目视作答；程序不会伪造。

## 2 工具清单（tools/）

| 文件 | 作用 |
|---|---|
| led_scan_gui.py | 可视化检测器（本轮主交付） |
| r11_layout.py | 真实 F75 键位几何（80 键 + 空位 + 旋钮） |
| palette_probe.py / palette_probe2.py / palette_stability.py | 调色板异常调查三件套 |
| r11_dongle_id.py / r11_dongle_probe.py / dongle_minimal.py | 2.4G 识别与只读探测 |
| r11_direct_tests.py / direct_latency.py | 直推客观验证 |
| make_led_csv_r11.py | 生成 02 号 CSV |
| f75hid.py / f75proto.py / f75_tool.py / gui.py | R1 已有的 HID 核心与工具（本轮扩展：重叠 I/O、块选择器、调色板守卫） |

## 3 代码变更要点

| 文件 | 变更 | 原因 |
|---|---|---|
| f75hid.py | 新增 OverlappedHid（重叠 I/O + 超时 + CancelIoEx） | 2.4G 接口同步写会卡死 |
| f75proto.py | DongleLink 全面改用重叠 I/O；读抖动容错 | 同上 |
| f75proto.py | 新增 read_palette_verified（三次一致） | 写入后窗口不可信 |
| f75proto.py | WiredLink.write_palette 改为抛异常 | 执行"禁止写回调色板"要求 |
| f75proto.py | DirectEngine 增加可选互斥锁 | 防止直推帧与读取请求交错 |
| f75_tool.py | Session 打开 dongle 用 OverlappedHid；调色板读三次校验；写调色板禁止 | 同上 |
| led_scan_gui.py / r11_layout.py | 新增 | 可视化检测工具 |

## 4 Git 检查点

仓库：<repo>（分支 master）

R1 的 3 个提交保持不变，R1.1 在其上追加：

- R1 阶段：7eb2492 / 3414058 / 811ab76
- R1.1 阶段：见 git-checkpoints.txt（与本文件同目录）

提交信息约定：R1.1 的提交以 "R1.1:" 开头，便于对照审核。

## 5 复现方式

    cd <repo>
    python tools\f75_tool.py --diag              # 有线只读自检（含调色板一致性）
    python tools\palette_stability.py            # 调色板稳定性（只读，40 秒）
    python tools\r11_dongle_probe.py             # 2.4G 只读探测（需键盘在 2.4G）
    python tools\r11_direct_tests.py             # 直推客观测试（约 20 秒，不写配置）
    python tools\led_scan_gui.py                 # 可视化检测器

## 6 数据可信度说明

- 所有 json 均为程序直接落盘，未经人工编辑。
- 所有"已实测"结论都能在对应 json 里找到原始数值。
- 所有"目视待确认"项在文档中统一标注为未验证，不写"看起来正常"这类模糊说法。
- R1 文档保持原样作为历史记录；结论变更只在 R1.1 的 01 号文档中声明，不回头改写 R1 原文。
