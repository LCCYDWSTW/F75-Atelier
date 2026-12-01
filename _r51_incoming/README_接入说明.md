# F75 Atelier R5.1 — 界面实现包（ChatGPT 编写）

这是可接入的实际界面源码，不是新一轮设计任务，不是已接入 HID 的发布版。基线为用户报告的 d5c06fd。禁止重做 UI 或另起后台。当前会话没有 d5c06fd 的完整源码，故无法安全地直接替换原 Program.cs 或确认 PreviewSession 的签名。DSH 只需负责薄适配层、编译与真机验证。

## 文件
- `web/index.html`、`web/layout.js`、`web/app.js`：网页，直接使用。键位 ID 取 R1.2 CSV（80 个有名字的地址，非顺序 0..79；15 个已抽样实测），竖条、旋钮仅外观示意。颜色为雪杉绿风格近似，不是精确产品扫描。
- `native/F75QuickFlyout.cs`：WinForms 快捷浮窗及 IQuickController 接口。使用现有 .NET 8 Windows 工程，不引入 NuGet 或 WebView2。尚未在 Windows 编译和实机 DPI 验证。
- `Web_quick_preview.png`、`Web_edit_preview.png`：实际 Chromium 渲染截图（离线演示），不是硬件实测。
- `演示_网页.html`：单文件交互演示，仅模拟。不可作为正式产品网页部署。

## 接入步骤（不要改视觉）
1. 从 d5c06fd 建分支，保留原先的网页和 FlyoutForm 作为回退，保存当前工作。禁用 build_web.py 对新页面的自动覆盖；正式静态页面由 web 下三文件构成，嵌入/复制方式沿用现有工程。将旧诊断页迁到 /diagnostics 并保持安全鉴权，包含竖条 A/B、实际单键位置、状态和全键验证。
2. 建立一个共享的 UI 适配器（下文接口），通过现有 PreviewSession / HID / DeviceGate。网页和托盘都走这个适配器，不能分别持有硬件。保证修改合并、并发串行、全局单一状态。适配器使用现有已验证 0x08 直推；2.4G 未通过则保持控制禁用。
3. 将 native 文件加入现有 WinForms 工程，创建 IQuickController 实现，Snapshot、StateChanged、ApplyAsync、OpenWeb 映射到同一共享适配器。NotifyIcon 左键调用 `flyout.ShowAt(Cursor.Position)`，右键原菜单不变；复用同一个浮窗对象；退出时 Dispose。保留既有单实例及开机自启默认关闭。不得引入第二个托盘/后台。检查 100/125/150/200% DPI、多显示器位置、下拉展开、色盘弹出、错误行、键盘操作、鼠标离开行为。若布局有裁切，只修布局，不改设计。
4. 编译 + 执行协议测试，测网页/托盘的物理灯光及同步。再检查浏览器控制台、网络请求和 HID 成功/失败计数。若 API 未接通，网页明确失败，不能用 mock 伪装成生产成功。

## 薄适配器 API 契约（新增版本化接口，不假定当前 /api/light 结构）
保留现有 127.0.0.1、256 bit CSPRNG 会话令牌、Host/Origin、限流；所有控制采用 POST application/json。GET 仅查询；严格校验 token，token 不得写入日志、截图或外链。Referrer-Policy: no-referrer；Cache-Control: no-store；拒绝未知字段、超长请求及未验证的写入。静态资源可沿用安全路由，无需暴露外部地址。

- GET `/api/ui/v1/state?t=<token>`
- POST `/api/ui/v1/command?t=<token>`
- 两者成功统一返回 `{"ok":true,"state":{...}}`，错误返回非 2xx 或 `{"ok":false,"error":"可读错误"}`。错误不能假装成功。State.revision 是整个会话单调递增整数。HTTP 状态直接读缓存，不能阻塞 HID。

状态样例：
```json
{"revision":1,"online":true,"link":"wired","owner":"firmware","on":true,"brightness":6,"speed":2,"effect":"solid","color":"#8ad0e0","perKey":{},"presets":[]}
```
- online = 真实已验证可控制的键盘，不是接收器存在。link: wired/dongle/none。owner: firmware/host，firmware 时颜色/亮度是软件草稿或上次预设，不可声称真实读取到当前动态灯光。
- effect: solid/breathing/rainbow/wave/starlight；0..9 亮度，0..4 速度，颜色规范成小写 #rrggbb。perKey 为地址→颜色的稀疏表，只接受 layout.js 的80个地址。主机内部渲染到126槽，空槽清零。未验证逐键映射仍需实测。
- presets: [{id,name,settings:{on,brightness,speed,effect,color,perKey}}]，本机 JSON 保存，不触发 HID。两个界面可共享收藏。

命令示例：
```json
{"kind":"patch","patch":{"on":true,"effect":"solid","color":"#8ad0e0","clearPerKey":true}}
{"kind":"patch","patch":{"brightness":7}}
{"kind":"patch","patch":{"on":true,"effect":"solid","perKey":{"0":"#ff0000","12":"#00ff00"}}}
{"kind":"patch","patch":{"on":false}}
{"kind":"release"}
{"kind":"save","id":"唯一ID","name":"我的配色","settings":{"on":true,"brightness":6,"speed":2,"effect":"solid","color":"#8ad0e0","perKey":{}}}
{"kind":"delete","id":"唯一ID"}
```
- patch 仅修改明确提供的字段，clearPerKey=true 先清空再合并 perKey；其他字段保留。不允许隐式覆盖并发另一端的改动。网页已排队、合并拖动中的更新；后端仍需串行化共享状态。托盘 QuickPatch 同一语义。
- **on=false 必须维持全黑直推，而不是停止引擎。** 若有可靠的固件级临时关灯方式，需先验证才能采用。release 才停止主机接管并验证恢复固件灯效。退出软件同 release，启动时不发黑帧。关网页不停止软件灯效。无硬件、异常或断连均不应继续盲目写；重连不能自动发送未授权设置。严格区分接受命令和成功发送；页面的灯效预览是示意，并非实时光学反馈。
- 亮度、静态保活周期由已验证核心决定。建议测试降低静态/黑帧频率，不能直接修改为未知周期。动态效果保留现有算法；实际帧率须测量。
- 禁止任何板载持久化写入、改键、宏、刷固件；竖条控制隐藏于日常界面，不伪造可控性。

## 验收
网页按钮即时生效，没有应用/预览按钮；常亮隐藏速度；快速设置与编辑分开；诊断单独。托盘只有开关、亮度、色板、灯效、动态速度和高级设置。保留完整控制能力但不堆在主界面。验证 80 键布局/拖涂/选键/渐变/收藏/关闭灯光/恢复原灯效/网页与托盘状态同步。补齐真实30分钟资源与输入测试。原始报告的性能数字不能当本轮实测。

## 本包测试边界
Chromium 通过 set_content 注入离线演示脚本测试（容器浏览器限制 file:// 与 localhost 导航）。80 键、颜色、开关、模式切换及速度显隐、单键/选键、渐变、收藏、恢复、诊断页面、无 JS pageerror 已验证。未测试真实 HTTP 适配器、HID、Windows C# 编译和托盘视觉；由 DSH 本地完成。禁止把演示标为真机已通过。默认不启用未验证硬件功能。
