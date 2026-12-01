# F75 Atelier — R1 硬件协议与灯光控制调查

狼蛛 AULA F75（普通机械版，雪杉绿）轻量化中文灯光控制软件的 R1 调查工作区。

## 目录

    docs/       交付报告 00~09（以 00 总报告为入口）
    tools/      灯光检测工具（GUI + CLI）与调查脚本
    evidence/   实测原始证据（json）
    backup/     键盘灯光配置快照
    research/   开源项目调查（含两个上游仓库的只读快照，已 gitignore 大文件）
    legacy/     原有成果副本（V0.1a / V0.3），原件未改动

## 一句话现状

有线通道（258A:010C，feature report 6）的识别、读配置、写配置、单键配色、直推帧全部实测通过；
2.4G（3554:FA09）未实测（接收器未插入）；实体发光位置待用户目视确认。

## 快速开始

    python tools\f75_tool.py --diag        # 只读自检
    python tools\f75_tool.py               # 图形界面
    python tools\f75_tool.py --scan 0-89 1.5   # 依次点亮 0..89

## 安全边界

不刷固件、不改键位/宏、不写未知命令、不装常驻服务；所有持久写入均有快照与回读校验。
详见证 tools/ 与 docs/07_安全与恢复测试报告.md。
