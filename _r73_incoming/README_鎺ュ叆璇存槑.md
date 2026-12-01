# F75 Atelier R7.3 · 竖条灯增量 UI

基线：DSH R7.2 `efc5f8c`；网页基于 ChatGPT 原 R5.1 ZIP（报告 R5.2/R7.2 网页未修改）。不是已集成发布版。现有 Windows 宿主完整源码未上传，所以 native 是**新增控件源码 + 最小宿主接线**，不要覆盖现有 F75QuickFlyout.cs，保留 R5.2 的 FitToContent 与深色菜单修复。

## 文件与接线
1. 建独立分支，保留 V1.0 RC 和 efc5f8c。比较当前 wwwroot 三文件与原 R5.1；如有差异，合并而非覆盖新修复。将 `web/index.html`、`web/app.js` 放入正式 wwwroot；`layout.js` 未改，仅供核对。诊断页、安全路由、令牌不动。不要部署演示 HTML。
2. `native/StripQuickRow.cs` 加入现有 WinForms 工程。让当前 UiAdapter 同时实现 `IStripQuickController`：`StripSnapshot` 映射真实共享 state.strip；`SetStripBrightnessAsync(n)` 走与 HTTP 完全相同的 `{kind:"strip",strip:{enabled:true,brightness:n}}` 串行命令入口，失败抛可读异常；`OpenStripWeb()` 复用现有打开网页方法，在带 token 的 URL 末尾加 `#strip`，不输出 token。不得新建 HTTP 客户端、HID 实例或发送线程。
3. 在当前 F75QuickFlyout 的现有 root 中插入 StripQuickRow（位于速度行之后、footer 之前）；保持原速度行和 footer 的可见性、正确 RowStyles 索引，新增行 52 逻辑像素并按 DPI 缩放。字段可声明 `StripQuickRow? stripRow;`，构造时从同一 controller 转型 `IStripQuickController`，创建控件；在原 RefreshState/StateChanged UI 线程回调中调用 `stripRow?.RefreshSnapshot()`，ShowAt 前同样刷新。父窗已有 Dispose 会释放子控件；无需额外订阅或计时器。打开网页后按现有逻辑隐藏浮窗。适配 FitToContent，不能回退到旧固定高度；不改变其它控件。编译检查项目命名空间与实际签名。

## 关键语义（需要后端真机核验）
- 本包的自定义开关用 `enabled:true,brightness:0` 发送黑色，而不是用 `enabled:false` 冒充物理熄灭。再次开启恢复上次非零亮度（UI 会话内记忆，默认6）。`restoreFirmware:true` 单独表示交还竖条，`release` 明确是恢复全部键盘自身灯效。不要改写 0x12。
- 原契约的 `enabled:false` 和 `restoreFirmware` 均被描述为不再发帧，但 126 槽全帧在主键区活动时仍可能覆盖竖条；**必须实测**主键区活动时交还竖条是否真正恢复固件行为。如果协议无法独立交还，后端明确拒绝并给出可读错误，或说明需恢复全部键盘自身灯效，不能默默成功或停止主键区。还需实测仅操作竖条时主键区是否被抢占、全局 release 是否清除 strip.enabled、关灯时 brightness=0 是否保持黑帧。未验证前不宣称两个区域可各自独立交还固件。
- 主键区与竖条各自的状态、亮度、颜色、开关不应隐式覆盖。网页竖条命令和普通 patch 进入已有同一个队列，托盘经同一个适配器。禁用任何自动 0x12 写入、板载保存及未知字段写入。用户从键盘快捷键切换时只读同步。firmwareOverride 仅是可能冲突提示，不是光学反馈。
- 现有 gradient 是单色渐隐，已准确命名；双色渐变由 UI 生成 11 个 perLed 色值（perKey + clearPerLed），不是向后端传未定义字段。1..11 只是协议编号，不宣称实体上下方向。逐区与双色渐变收进进阶。动态预览仅静态色样，不伪装实时光学反馈。
- 主键区收藏仍只保存主键区，不包含竖条，保留原有预设契约。自定义竖条可能遮盖充电/电量指示，UI 明示。

## 发布门槛
真机分别测 USB/2.4G：主键蓝+竖条绿、各自调亮度、各自关闭、黑帧维持、各效果、双色渐变、11区、固件交还、全局 release、断线重连、网页托盘同步、Fn+左Shift 外部变化、错误返回。不得只用 frame 断言代替物理验收。保持 R6.1 的长期稳定性测试，尤其无线多色发送、句柄、输入与电量影响。DPI/多屏与真实托盘截图由 Windows 本地验证。

本包仅是前端和原生新增控件，不包含修改后的后端或可执行程序。Linux 容器不能编译/运行 Windows WinForms；DSH 编译后交真实截图与原始证据。不得为通过测试修改已冻结的界面布局。

## 本包验证记录
- `node --check web/app.js` 通过。
- `tests/test_web.py` 在 Chromium 中用 set_content 加载演示内容（容器禁止直接 file:// 与 localhost 导航），两组测试通过：离线 UI 交互，以及 mock fetch 下的实际 JSON 命令序列、固件提示。未测试真实 HTTP 服务、真实深链接导航、Windows 原生编译、HID 或实体灯光。测试仅替换测试页面内的 demo/token 等变量，正式文件不包含 mock。
- `Web_quick_preview.png`、`Web_strip_preview.png` 是 Chromium 实际渲染的离线演示截图。
