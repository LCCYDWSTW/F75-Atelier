# 05 证据、源码与 Git 检查点（R3/R4）

日期：2026-12-01

---

## 1 Git

| 项 | 值 |
|---|---|
| 仓库 | <repo> |
| 本轮功能提交 | **004f789**（R3+R4 界面、浮窗、API、性能实测） |
| 本轮文档提交 | **772e3fe**（证据与检查点文档） |
| 完整 SHA | 004f7892720680d9e6c62f0b8bdf48c9f15af2f3 / 见 git-checkpoints.txt |
| 上一提交 | a1c070b（R2 报告补数据，仅文档） |
| 再上一提交 | f382fbb（R2 阶段 2 功能） |

### a1c070b 与 f382fbb 的差异（审核问题 A1）

    git diff --stat f382fbb a1c070b
     evidence/r2-soak.json                       | 47 +++++
     01_R2阶段2_总报告.md                          |  8 +--
     05_API安全与性能报告.md                        | 28 +++--
     06_证据与Git检查点.md                         | 70 +++++++
     tools/soak_monitor.ps1                      |  3 +-
     5 files changed, 144 insertions(+), 12 deletions(-)

即：**a1c070b 只改文档与采样数据，没有代码改动**。f382fbb 是功能提交（块选择器、单测、门禁、API 缓存），a1c070b 是在它上面补"稳态资源数据 + 竖条口径"的文字修订。

## 2 本轮证据

| 文件 | 内容 |
|---|---|
| evidence/r3-web-panel.png | R3 网页控制端整页截图（headless 渲染，1500×1500） |
| evidence/r4-flyout.png | R4 托盘浮窗截图（离屏 DrawToBitmap，360×452） |
| evidence/r3-perf.json | 5 种场景的工作集/私有内存/CPU/句柄 |
| evidence/r2-dongle-direct-read.json | 绕过在线门禁直读 0x44/0x42/0x4a 的 5 轮结果 |
| evidence/r2-input-vs-online.json | 输入活动 vs 在线位对照（497 采样） |
| evidence/r2-soak.json | R2 托盘 11.3 分钟资源采样 |
| evidence/led-scan-r11.json、r11-strip-led.json | 用户目视原始数据（未改写） |

## 3 源码结构

    src/
      F75.Core/     协议、传输、设备门面、写入门禁、设备互斥、状态快照
      F75.Cli/      list / model / diag / bench / backup
      F75.Tests/    55 条协议断言（无外部依赖）
      F75.Tray/     Program.cs（托盘+API+浮窗联动）、FlyoutForm.cs、PreviewSession.cs、wwwroot/index.html

    tools/
      build_web.py        从 V0.3 抽取 CSS 生成正式网页
      perf_r3.ps1         性能场景脚本
      r2_auto_capture.py  有线/无线自动捕获
      其余为调查脚本（已标注"调查用，不要与托盘同时运行"）

## 4 构建与运行

    $dotnet = "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    & $dotnet build src\F75.Tray\F75.Tray.csproj -c Release
    src\F75.Tray\bin\Release\net8.0-windows\F75.Tray.exe

    # 单测
    & $dotnet run --project src\F75.Tests -c Release     # 55/55 通过

## 5 交付校验

| 检查 | 结果 |
|---|---|
| 单测 | 55 通过 / 0 失败 |
| 网页渲染 | 已截图，80 键 + 2 空位标记 |
| 浮窗渲染 | 已截图，控件齐全 |
| 令牌 | 64 hex = 256 bit |
| 控制接口 | GET 404；无 token/坏 Host/坏 Origin 均 403 |
| 限流 | 200 并发 → 60 通过 + 140 个 429 |
| 状态语义 | receiverPresent=true / keyboardOnline=false 分开返回 |
| 真机灯光 | **未验证**（设备不在可测状态） |