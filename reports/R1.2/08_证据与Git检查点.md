# 08 证据与 Git 检查点（R1.2）

日期：2026-12-01　仓库：<repo>

---

## 1 本轮新增证据

| 文件 | 内容 | 生成方式 |
|---|---|---|
| evidence/led-scan-r11.json | **用户目视结果**：17 个地址逐条判定 + 测试前配置快照 | tools/led_scan_gui.py（用户操作） |
| evidence/r11-strip-led.json | **用户目视结果**：竖条专项 2 条作答 | 同上 |
| evidence/r12-restore-check.json | 恢复核对（本轮受键盘休眠影响，见备注） | tools/r12_state_check.py |
| evidence/r11-gui-screenshot.png | 检测器界面截图 | 系统截图 |
| evidence/r12-dongle-tests.json | 2.4G 完整套件（**待键盘唤醒后生成**） | tools/r12_dongle_suite.py |
| evidence/r12-tray-panel.png | R2 托盘 + 本地网页面板截图 | 系统截图 |

原有 R1 / R1.1 证据全部保留，未改写。

## 2 目视数据的可信度处理

- 用户作答原样保存在 json 里，不做任何"修正"。
- 竖条第 2 题因题干与选项不匹配（"整条还是其中一段"却给了是/否），**该条判定无效**，已在 03 报告中说明并修复工具。
- 地址 6 的两次记录互相矛盾，本轮**不取任何一方**，改为待 A/B 复测。

## 3 工具变更（本轮）

| 文件 | 变更 |
|---|---|
| tools/led_scan_gui.py | 竖条问题改为语义化选项；第 2 题改三选一；新增「A/B 闪烁复测」 |
| tools/f75proto.py | 传输层显式方法（read_led/read_colors/read_palette/read_battery），修复有线/无线签名不一致导致的越界错误 |
| tools/f75_tool.py | 同步改用显式方法 |
| tools/r12_state_check.py | 新增：恢复核对 |
| tools/r12_dongle_suite.py | 新增：2.4G 全套件（在线轮询 → 只读块 → 实时帧 → 复核 → 重连） |
| tools/make_led_csv_r12.py | 新增：用实测结果生成映射表 |

## 4 R2 源码

    src/F75.Core/        核心库（net8.0）
    src/F75.Cli/         命令行工具
    src/F75.Tray/        托盘 + 本地网页（net8.0-windows）
    src/*/bin,obj/       构建产物（已 gitignore）

构建：

    $dotnet = "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    & $dotnet build src\F75.Cli\F75.Cli.csproj -c Release

运行：

    & $dotnet run --project src\F75.Cli -c Release -- list
    & $dotnet run --project src\F75.Cli -c Release -- diag

## 5 Git 检查点

R1 三个提交 + R1.1 一个提交保持不变；R1.2 在其上追加（见同目录 git-checkpoints.txt）。

## 6 复现清单

    # 只读：设备与状态
    python tools\f75_tool.py --diag
    & $dotnet run --project src\F75.Cli -- diag

    # 只读：调色板稳定性（40 秒）
    python tools\palette_stability.py

    # 2.4G 全套（需键盘唤醒）
    python tools\r12_dongle_suite.py 120

    # 可视化检测
    启动检测器.cmd