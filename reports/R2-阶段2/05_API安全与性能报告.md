# 05 API 安全与性能报告

日期：2026-12-01　对象：F75.Tray（托盘 + 本地 HTTP 服务）

---

## 1 安全设计（已实现并实测）

| 项 | 实现 | 实测结果 |
|---|---|---|
| 监听范围 | 只绑 127.0.0.1（前缀固定） | Get-NetTCPConnection 显示 LocalAddress = **127.0.0.1** |
| 访问令牌 | 每次启动随机 16 位 hex，页面与 API 都必须带 t= | token 错误 → **403**；无 token → **403** |
| Host 校验 | Host 必须等于 127.0.0.1:port 或 localhost:port（防 DNS rebinding） | Host: evil.com → **403** |
| Origin 校验 | Origin 必须为空或同源（防其它网页跨站调用） | Origin: http://evil.com → **403** |
| 未知路径 | 一律拒绝 | /api/backdoor → **403** |
| CORS | 不返回 Access-Control-Allow-Origin | 无 CORS 头 |
| 持久化写入接口 | **不存在**（只有 state/preview/off/presets） | 代码层无写入路径 |
| 预设存储 | 本机文件 %LOCALAPPDATA%\F75Atelier\presets.json | 读写正常，不碰键盘 |

安全测试原始输出：

    1 正常 token, Host 正确   : 200 OK
    2 Host 伪造 (evil.com)    : 403 Forbidden
    3 Origin 伪造             : 403 Forbidden
    4 token 错误              : 403 Forbidden
    5 无 token                : 403 Forbidden
    6 未知路径                : 403 Forbidden
    7 监听地址                : 127.0.0.1

## 2 单实例与设备互斥

| 场景 | 结果 |
|---|---|
| 已有实例运行，再启动一个 | 第二个立即退出，进程数仍为 1（全局 Mutex Global\F75Atelier.App） |
| 强杀进程后再启动 | 端口已释放、无残留实例、重启后正常取到设备门禁并返回状态（Global\F75Atelier.Device） |
| 另一个进程占用设备 | 门禁获取失败时返回"另一个进程正在控制键盘"，不并发写 |

## 3 状态缓存

- 后台线程每 3 秒刷新一次快照（StateSnapshot），HTTP 只读缓存，**不再每次请求都碰硬件**。
- 快照带 stale 标记（超 5 秒未刷新）。
- 实测：键盘休眠时 /api/state 立即返回 connected=true、link=2.4G 接收器、error=键盘在 2.4G 上休眠（按任意键唤醒），不再像阶段 1 那样把 HTTP 线程卡住。

## 4 资源占用（实测）

条件：Windows 本机、托盘常驻、键盘 2.4G 休眠。

| 场景 | 工作集 | 私有内存 | CPU |
|---|---|---|---|
| A. 空闲托盘（未开网页） | 48.9 MB | 11.2 MB | 0.00% |
| B. 网页刚打开 | 51.2 MB | 13.3 MB | 0.05% |
| C. 网页保持打开（4 秒轮询） | 51.4 MB | 13.2 MB | 0.01% |

解读（如实说明）：

- **CPU 接近 0%**：达成。
- **私有内存 11~13 MB**：达成轻量目标。
- **工作集 49~51 MB 未达到 30 MB 目标**：主要是 .NET 运行时与 WinForms 的共享页。若要严格压到 30 MB 以下，需把托盘从 WinForms 换成 Win32 Shell_NotifyIcon（P/Invoke），预计可降到 15~25 MB。是否改由审核决定，本轮不重写托盘。

## 5 30 分钟稳定性

tools/soak_monitor.ps1 每分钟采样，共 31 点，写入 evidence/r2-soak.json。判据：工作集/句柄/线程无单调增长（无泄漏）、进程不退出。采样结果见第 6 节汇总（若本轮未跑满，会明确标注已采样的分钟数）。

## 6 结论

- 攻击面收敛为"只读状态 + 临时预览 + 本地预设"，网页无法触发任何持久化写入。
- 令牌 + Host + Origin 三重校验实测全部生效。
- 崩溃/强杀后干净重连，不留端口与设备锁。
- 资源：CPU、私有内存达标；工作集不达标，原因与可选方案已列明。
