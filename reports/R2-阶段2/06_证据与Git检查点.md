# 06 证据与 Git 检查点（R2 阶段 2）

日期：2026-12-01

---

## 1 Git

| 项 | 值 |
|---|---|
| 仓库 | <repo> |
| 本轮提交 | **f382fbb**（R2 阶段2: 块选择器修正 + 55条协议单测 + 写入门禁 + 托盘API安全与缓存） |
| 完整 SHA | f382fbb35d1980bd113e5fc55391c9a550e5e4b2 |
| 历史 | R1 三个提交 + R1.1 + R1.2/R2阶段1 + 本轮 |

## 2 本轮证据文件

| 文件 | 内容 | 生成方式 |
|---|---|---|
| evidence/r2-dongle-direct-read.json | 绕过 0x07 门禁直接读 0x44/0x42/0x4a 的 5 轮结果（全部 0 回包） | tools/dongle_read_direct.py |
| evidence/r2-input-vs-online.json | 497 次采样：在线位 vs 系统空闲时间 | tools/input_vs_online.py |
| evidence/r2-rawinput-online.json | Raw Input 旁路监听（0 个 WM_INPUT） | tools/rawinput_online.py |
| evidence/r2-kb-hook-online.json | 键盘钩子尝试（钩子安装失败 126） | tools/kb_hook_online.py |
| evidence/r2-dongle-wake-probe.json | 100 秒在线守候（未捕捉到） | tools/dongle_wake_probe.py |
| evidence/r2-soak.json | 30 分钟托盘资源采样 | tools/soak_monitor.ps1 |
| evidence/r11-dongle-enum.json | 接收器 7 接口枚举（沿用） | tools/r11_dongle_id.py |
| evidence/led-scan-r11.json、r11-strip-led.json | 用户目视原始数据（沿用，未改写） | tools/led_scan_gui.py |

待生成（守候脚本自动补）：evidence/r2-dongle-capture.json、evidence/r2-wired-capture.json。

## 3 代码变更清单

| 文件 | 变更 |
|---|---|
| src/F75.Core/Protocol/WireFormat.cs | **新增**：BlockSelector（0x8A→0x00）+ 请求构造 + 应答解析（回显/长度校验） |
| src/F75.Core/WriteGuard.cs | **新增**：持久化写入门禁（默认拒绝、授权窗口、原因记录） |
| src/F75.Core/DeviceGate.cs | **新增**：跨进程设备互斥 + 状态快照 |
| src/F75.Core/Transports.cs | 有线传输改用 WireFormat，按命令取选择器 |
| src/F75.Core/F75Device.cs | 新增 Snapshot()，离线/超时不抛异常 |
| src/F75.Tests/ | **新增**：55 条协议断言 |
| src/F75.Cli/Program.cs | 新增 bench 命令；离线时优雅退出 |
| src/F75.Tray/Program.cs | **重写**：单实例、设备门禁、3 秒缓存、Host/Origin/Token 校验、预设存储、自动重连 |
| src/F75.Tray/wwwroot/index.html | 预设区、缓存过期提示 |
| tools/f75proto.py | BLOCK_SELECTOR、按命令选块、WriteGuard、显式块方法 |
| tools/f75_tool.py | 读写走门禁与显式方法 |
| tools/demo_direct.py | 去掉 0x04 写回 |
| tools/r2_dongle_suite.py、r2_auto_capture.py、dongle_read_direct.py、input_vs_online.py、rawinput_online.py、dkro… 等 | 新增调查/守候脚本 |

## 4 复现命令

    # 协议单元测试（不需要键盘）
    $dotnet = "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    & $dotnet run --project src\F75.Tests -c Release

    # 托盘（含本地网页）
    src\F75.Tray\bin\Release\net8.0-windows\F75.Tray.exe

    # 有线全链路（需键盘在有线状态）
    & $dotnet run --project src\F75.Cli -- diag
    & $dotnet run --project src\F75.Cli -- bench 30 10

    # 2.4G（需键盘唤醒）
    python tools\r2_dongle_suite.py 120

## 5 交付校验

- 单元测试：55/55 通过
- 安全：4 类非法请求 403，监听 127.0.0.1
- 单实例：第二实例退出；强杀后端口/设备锁释放
- 资源：见 05 号报告与 evidence/r2-soak.json
