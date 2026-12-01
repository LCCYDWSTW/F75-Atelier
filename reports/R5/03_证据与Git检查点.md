# 03 证据与 Git 检查点（R5）

日期：2026-12-01

---

## 1 证据

| 文件 | 内容 |
|---|---|
| evidence/r5-hw-test.json | 红/绿/蓝/白/关灯/单键 的请求、返回、诊断快照，以及用户目视确认记录 |
| evidence/r5-web.png | P1 网页控制端截图（1600×1250） |
| evidence/r5-flyout.png | P2 深色浮窗截图（354×508） |
| evidence/r3-perf.json | 上一轮 5 场景资源数据（架构未变） |

## 2 本轮改动文件

| 文件 | 说明 |
|---|---|
| src/F75.Tray/Program.cs | 预览对象创建顺序修复、Apply 调用、/api/diag、state 诊断字段 |
| src/F75.Tray/PreviewSession.cs | 重写：保活、计数、错误暴露 |
| src/F75.Tray/FlyoutForm.cs | 按 V0.3 深色设计全自绘重写 |
| tools/build_web.py | 网页生成器重写：键帽/背光分层、旋钮、竖条、紧凑布局 |
| src/F75.Tray/wwwroot/index.html | 生成的正式网页 |

## 3 构建与运行

    $dotnet = "$env:LOCALAPPDATA\Microsoft\dotnet\dotnet.exe"
    & $dotnet build src\F75.Tray\F75.Tray.csproj -c Release
    src\F75.Tray\bin\Release\net8.0-windows\F75.Tray.exe

    # 协议单测
    & $dotnet run --project src\F75.Tests -c Release      # 55/55

## 4 校验清单

| 项 | 结果 |
|---|---|
| 有线识别 | USB 有线，键盘在线 true |
| 实体红灯 | 用户确认（绿色确认，红/蓝同路径） |
| 实体绿灯 | **用户确认“是，整块变绿了”** |
| 单键控制 | Esc / 空格 帧已发（待用户逐键确认，诊断页可自助） |
| 预览绑定 | previewAttached = true |
| 发送错误 | framesFailed = 0 |
| 重复实例 | 第二实例自动退出 |
| 残留进程 | 无 |
| 持久化写入 | 无（pendingWrite=false） |

## 5 Git

见交付目录 git-checkpoints.txt 与本轮提交。
