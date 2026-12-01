# 06 证据与 Git 检查点（R5.2）

日期：2026-12-01

---

## 1 证据

| 文件 | 内容 |
|---|---|
| evidence/r52-wired-acceptance.json | 有线 11 步验收（请求/响应/诊断快照） |
| evidence/r52-wireless-acceptance.json | 无线 7 步验收（正式软件走 UiAdapter） |
| evidence/r52-soak.json | 运行时资源采样（2.4G + 动态灯效，30 秒/点） |
| evidence/r52-flyout-before.png / after.png | 托盘底部留白调整前后对照 |
| evidence/r52-tree.png.tree.txt | 浮窗控件树（用于定位留白来源） |
| evidence/write-noop-test.json | R1 历史：等值写入 0x04 后读回一致的证据 |

## 2 代码变更（均未改界面设计）

| 文件 | 变更 |
|---|---|
| src/F75.Tray/UiAdapter.cs | 无线分支：射频轮询、sub=1/sub=2 编码、10 fps 保活、限速、错误上报 |
| src/F75.Tray/Program.cs | 旧诊断端点改为读适配器；编译期截图模式保留 |
| src/F75.Tray/F75QuickFlyout.cs | FitToContent（底部留白）+ 下拉菜单深色绘制 |
| src/F75.Tests/Program.cs | 新增 dongle-raw / dongle-transport 两个只读探测模式 |

网页文件（index.html / app.js / layout.js）**未修改**。

## 3 复现

    # 有线：插线后
    dotnet run --project src\F75.Cli -- diag

    # 无线：键盘切 2.4G + 接收器插入后
    python tools\r2_dongle_suite.py 60

    # 单元测试
    dotnet run --project src\F75.Tests -c Release      # 55/55

## 4 Git

见交付目录 git-checkpoints.txt（本轮提交在本文件之后生成）。
