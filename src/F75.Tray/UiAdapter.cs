// F75.Tray — R5.1 共享 UI 适配器：网页与托盘共用唯一控制核心
// 契约见 README_接入说明.md；仅使用已验证的 0x08 直推，不做任何板载持久化写入。
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using F75.Atelier.Presentation;
using F75.Core;
using F75.Core.Protocol;

namespace F75.Tray
{
    public sealed class UiAdapter : IQuickController
    {
        public const int Slots = 126;

        // layout.js 的 80 个地址 / 竖条候选（统一来自 F75.Core.LedLayout）
        public static readonly int[] KeyIds = LedLayout.KeyIds;
        public static readonly int[] StripIds = LedLayout.StripIds;
        static readonly HashSet<int> KeyIdSet = new HashSet<int>(KeyIds);
        static readonly HashSet<int> StripIdSet = new HashSet<int>(StripIds);

        /// 126 槽中不属于 80 个按键的地址（竖条候选区），来自 Core
        public static readonly int[] CandidateNonKeySlots = LedLayout.CandidateNonKeySlots;

        readonly object _lock = new object();
        readonly List<byte[]> _frame = new List<byte[]>(Slots);
        readonly Random _rnd = new Random(20261201);
        readonly double[] _twinkle = new double[Slots];
        readonly Dictionary<int, string> _perKey = new Dictionary<int, string>();
        readonly Dictionary<int, string> _raw = new Dictionary<int, string>();
        readonly List<PresetEntry> _presets = new List<PresetEntry>();

        F75Device _device;
        DirectEngine _engine;
        object _ioLock;
        Thread _ticker;
        volatile bool _stop;

        int _revision;
        bool _online;
        string _link = "none";
        string _owner = "firmware";
        bool _on = true;
        int _brightness = 6;
        int _speed = 2;
        string _effect = "solid";
        string _color = "#8ad0e0";
        double _phase;
        string _presetPath;
        volatile bool _rfOnline;
        Thread _rfPoll;
        long _lastWirelessTick;
        public int FirmwareEffect = -1;      // 0x12 读数：0=关 1=快闪 3=常亮 -1=未知
        public string IndicatorReport = "";

        // R7.4 灯位探针：只点亮指定地址，其余全黑，用于交互式目视定位
        public bool ProbeActive;
        public int[] ProbeIds = new int[0];
        public string ProbeColor = "#ff00ff";

        public int WirelessFps = 10;
        public long WirelessPackets;      // 实际发出的 20 字节包数
        public long LastWirelessMs;       // 上一帧无线发送耗时
        public long DebugRawSlot = -1;    // 诊断用：当前是否在驱动非按键地址
        public string LastError = "";
        public int FramesPushed;
        public int Commands;

        sealed class PresetEntry
        {
            public string Id = "";
            public string Name = "";
            public string SettingsJson = "{}";
        }

        public event Action StateChanged;

        public bool IsOnline { get { return _online; } }
        public string LinkName { get { return _link; } }
        public bool RfOnline { get { return _rfOnline; } }

        public bool EngineRunning { get { var e = _engine; return e != null && e.Running; } }
        public int EngineFrames { get { var e = _engine; return e == null ? 0 : e.FramesSent; } }

        public UiAdapter(string presetPath)
        {
            _presetPath = presetPath;
            for (int i = 0; i < Slots; i++) _frame.Add(new byte[] { 0, 0, 0 });
            LoadPresets();
        }

        // ------------------------------------------------------------ 绑定设备
        public void Attach(F75Device device, DirectEngine engine, object ioLock)
        {
            _device = device;
            _engine = engine;
            _ioLock = ioLock;
            lock (_lock)
            {
                // 2.4G 尚未通过验证：只有有线才允许控制
                _link = device == null ? "none" : (device.Kind == LinkKind.Wired ? "wired" : "dongle");
                _online = device != null && device.Kind == LinkKind.Wired;
                _rfOnline = false;
                // 启动不发送任何帧；owner 保持 firmware
            }
            if (_ticker == null)
            {
                _ticker = new Thread(Tick) { IsBackground = true };
                _ticker.Start();
            }
            if (device != null && device.Kind == LinkKind.Dongle && _rfPoll == null)
            {
                _rfPoll = new Thread(RfPoll) { IsBackground = true };
                _rfPoll.Start();
            }
            Raise();
        }

        public void Detach()
        {
            lock (_lock)
            {
                try { if (_engine != null && _engine.Running) _engine.Stop(); } catch (Exception) { }
                _device = null; _engine = null; _ioLock = null;
                _online = false; _link = "none"; _owner = "firmware";
            }
            Raise();
        }

        // ------------------------------------------------------------ IQuickController
        public QuickState Snapshot
        {
            get
            {
                lock (_lock)
                    return new QuickState(_online, _link, _owner, _on, _brightness, _speed, _effect, _color);
            }
        }

        public async System.Threading.Tasks.Task ApplyAsync(QuickPatch patch)
        {
            await System.Threading.Tasks.Task.Run(() =>
            {
                var node = new JsonObject();
                if (patch.On.HasValue) node["on"] = patch.On.Value;
                if (patch.Brightness.HasValue) node["brightness"] = patch.Brightness.Value;
                if (patch.Speed.HasValue) node["speed"] = patch.Speed.Value;
                if (patch.Effect != null) node["effect"] = patch.Effect;
                if (patch.Color != null) node["color"] = patch.Color;
                if (patch.ClearPerKey) node["clearPerKey"] = true;
                var r = Patch(node);
                if (!r.Ok) throw new InvalidOperationException(r.Error);
            });
        }

        public void OpenWeb() { OpenWebRequested?.Invoke(); }
        public event Action OpenWebRequested;

        // ------------------------------------------------------------ 命令
        public sealed class Result
        {
            public bool Ok;
            public string Error = "";
            public static Result Fail(string e) { return new Result { Ok = false, Error = e }; }
            public static Result Good() { return new Result { Ok = true }; }
        }

        public Result Patch(JsonNode patchNode)
        {
            if (patchNode is not JsonObject p) return Result.Fail("patch 必须是对象");
            lock (_lock)
            {
                if (!_online) return Result.Fail("键盘未连接，命令未发送");
                if (ProbeActive) { ProbeActive = false; ProbeIds = new int[0]; }   // 普通控制接管时自动退出探针
                try
                {
                    if (p.TryGetPropertyValue("on", out var onV) && onV != null) _on = onV.GetValue<bool>();
                    if (p.TryGetPropertyValue("brightness", out var bV) && bV != null)
                    {
                        int b = bV.GetValue<int>();
                        if (b < 0 || b > 9) return Result.Fail("brightness 超出 0..9");
                        _brightness = b;
                    }
                    if (p.TryGetPropertyValue("speed", out var sV) && sV != null)
                    {
                        int s = sV.GetValue<int>();
                        if (s < 0 || s > 4) return Result.Fail("speed 超出 0..4");
                        _speed = s;
                    }
                    if (p.TryGetPropertyValue("effect", out var eV) && eV != null)
                    {
                        string e = eV.GetValue<string>();
                        if (Array.IndexOf(new[] { "solid", "breathing", "rainbow", "wave", "starlight" }, e) < 0)
                            return Result.Fail("未知灯效：" + e);
                        _effect = e;
                    }
                    if (p.TryGetPropertyValue("color", out var cV) && cV != null)
                    {
                        string c = NormalizeColor(cV.GetValue<string>());
                        if (c == null) return Result.Fail("颜色必须是 #rrggbb");
                        _color = c;
                    }
                    bool clear = false;
                    if (p.TryGetPropertyValue("clearPerKey", out var cpV) && cpV != null) clear = cpV.GetValue<bool>();
                    if (clear) { _perKey.Clear(); _raw.Clear(); }
                    if (p.TryGetPropertyValue("perKey", out var pkV) && pkV is JsonObject pk)
                    {
                        foreach (var kv in pk)
                        {
                            if (!int.TryParse(kv.Key, out int id) || !KeyIdSet.Contains(id))
                                return Result.Fail("perKey 含未知键位：" + kv.Key);
                            string c = NormalizeColor(kv.Value?.GetValue<string>());
                            if (c == null) return Result.Fail("perKey 颜色非法：" + kv.Key);
                            _perKey[id] = c;
                        }
                    }
                    _owner = "host";
                    _revision++;
                    RenderStatic();
                    Push();
                    LastError = "";
                }
                catch (Exception ex) { return Result.Fail("命令格式错误：" + ex.Message); }
            }
            Raise();
            return Result.Good();
        }

        /// 诊断专用：直接点亮任意物理地址（0..125），用于竖条灯 A/B 与逐键定位。
        /// 不经过 80 键白名单，但同样只发临时帧，不写板载。
        public Result RawFrame(IList<int> ids, string color, bool clear)
        {
            string c = NormalizeColor(color);
            if (c == null) return Result.Fail("颜色必须是 #rrggbb");
            lock (_lock)
            {
                if (!_online) return Result.Fail("键盘未连接，命令未发送");
                if (clear) _raw.Clear();
                foreach (int id in ids)
                {
                    if (id < 0 || id >= Slots) return Result.Fail("地址超出 0..125：" + id);
                    _raw[id] = c;
                }
                _on = true;
                _owner = "host";
                _revision++;
                RenderStatic();
                Push();
            }
            Raise();
            return Result.Good();
        }

        static bool SameBytes(byte[] x, byte[] y)
        {
            if (x == null || y == null || x.Length != y.Length) return false;
            for (int i = 0; i < x.Length; i++) if (x[i] != y[i]) return false;
            return true;
        }

        /// 单次读取指示灯效（0x12）
        public int ReadIndicator()
        {
            var dev = _device;
            if (dev == null || _ioLock == null) return -1;
            try
            {
                byte[] b;
                lock (_ioLock) b = dev.Transport.ReadLed();
                if (b != null && b.Length > 0x12) { FirmwareEffect = b[0x12]; return b[0x12]; }
            }
            catch (Exception) { }
            return -1;
        }

        /// 单次受控写入指示灯效 0x12；写前读三次一致、只改一个字节、写后回读、不发保存帧。
        public Result SetIndicator(int value, bool confirm)
        {
            if (value != 0 && value != 1 && value != 3)
                return Result.Fail("指示灯效只支持 0=关闭 / 1=快闪 / 3=常亮");
            if (!confirm)
                return Result.Fail("写入指示灯效需要 confirm:true 明确确认（单次操作，不会保存到板载）");
            lock (_lock)
            {
                if (!_online) return Result.Fail("键盘未连接，命令未发送");
                if (_owner == "host")
                    return Result.Fail("主键区直推中，写指示灯效可能不可见；请先恢复键盘自身灯效（release）");
            }
            var dev = _device;
            if (dev == null || _ioLock == null) return Result.Fail("无设备");
            try
            {
                byte[] r1, r2, r3;
                lock (_ioLock)
                {
                    r1 = dev.Transport.ReadLed();
                    Thread.Sleep(120);
                    r2 = dev.Transport.ReadLed();
                    Thread.Sleep(120);
                    r3 = dev.Transport.ReadLed();
                }
                if (!SameBytes(r1, r2) || !SameBytes(r1, r3))
                    return Result.Fail("连续读取配置块不一致，已放弃写入（不重试）");
                if (r1.Length <= 0x12) return Result.Fail("配置块长度异常");
                byte before = r1[0x12];
                if (before == value)
                {
                    FirmwareEffect = value;
                    IndicatorReport = "已经是该状态（0x12=" + value + "），未写入";
                    return Result.Good();
                }
                var mod = (byte[])r1.Clone();
                mod[0x12] = (byte)value;
                int diff = 0;
                for (int i = 0; i < r1.Length; i++) if (r1[i] != mod[i]) diff++;
                if (diff != 1) return Result.Fail("内部校验失败：差异不是仅 0x12，已放弃写入");

                lock (_ioLock) dev.Transport.WriteLed(mod);   // 不发送 0x0A 保存帧
                Thread.Sleep(180);

                byte[] b1, b2;
                lock (_ioLock) { b1 = dev.Transport.ReadLed(); Thread.Sleep(120); b2 = dev.Transport.ReadLed(); }
                if (!SameBytes(b1, b2)) return Result.Fail("写入后读取不稳定，无法确认结果");
                if (b1[0x12] != value) return Result.Fail("写入后回读值不一致：期望 " + value + "，实际 " + b1[0x12]);
                int other = 0;
                for (int i = 0; i < mod.Length && i < b1.Length; i++)
                    if (i != 0x12 && mod[i] != b1[i]) other++;
                FirmwareEffect = value;
                IndicatorReport = "0x12 " + before + " -> " + value + "，已回读确认" + (other > 0 ? "（其余字节由键盘自身变化 " + other + " 个）" : "，其余字节未变");
                lock (_lock) _revision++;
                Raise();
                return Result.Good();
            }
            catch (Exception ex)
            {
                return Result.Fail("写入失败：" + ex.Message);
            }
        }

        public Result StartProbe(IList<int> ids, string color)
        {
            string c = NormalizeColor(color) ?? "#ff00ff";
            lock (_lock)
            {
                if (!_online) return Result.Fail("键盘未连接，无法开始测试");
                var clean = new List<int>();
                foreach (int id in ids)
                {
                    if (id < 0 || id >= Slots) return Result.Fail("地址超出 0..125");
                    clean.Add(id);
                }
                ProbeIds = clean.ToArray();
                ProbeColor = c;
                ProbeActive = true;
                _owner = "host";
                _revision++;
                RenderStatic();
                Push();
            }
            Raise();
            return Result.Good();
        }

        public Result StopProbe()
        {
            lock (_lock)
            {
                ProbeActive = false;
                ProbeIds = new int[0];
                lock (_frame)
                    for (int i = 0; i < Slots; i++) _frame[i] = new byte[] { 0, 0, 0 };
            }
            return Release();
        }

        public Result Release()
        {
            lock (_lock)
            {
                if (_engine != null && _engine.Running)
                {
                    try { _engine.Stop(); } catch (Exception ex) { LastError = ex.Message; }
                }
                _owner = "firmware";
                _revision++;
            }
            Raise();
            return Result.Good();
        }

        public Result SavePreset(string id, string name, JsonNode settings)
        {
            if (string.IsNullOrWhiteSpace(id) || id.Length > 64) return Result.Fail("预设 id 非法");
            if (string.IsNullOrWhiteSpace(name)) name = "未命名";
            if (name.Length > 40) name = name.Substring(0, 40);
            lock (_lock)
            {
                _presets.RemoveAll(x => x.Id == id);
                _presets.Add(new PresetEntry { Id = id, Name = name, SettingsJson = (settings ?? new JsonObject()).ToJsonString() });
                if (_presets.Count > 40) _presets.RemoveAt(0);
                PersistPresets();
                _revision++;
            }
            Raise();
            return Result.Good();
        }

        public Result DeletePreset(string id)
        {
            lock (_lock)
            {
                _presets.RemoveAll(x => x.Id == id);
                PersistPresets();
                _revision++;
            }
            Raise();
            return Result.Good();
        }

        // ------------------------------------------------------------ 状态
        /// 诊断/测试用：当前 126 槽帧缓冲（每槽 RGB 十六进制拼接）
        public string FrameHex()
        {
            lock (_frame)
            {
                var sb = new System.Text.StringBuilder(Slots * 6);
                for (int i = 0; i < Slots; i++)
                {
                    var c = _frame[i];
                    sb.Append(c[0].ToString("x2")).Append(c[1].ToString("x2")).Append(c[2].ToString("x2"));
                }
                return sb.ToString();
            }
        }

        public string StateJson()
        {
            lock (_lock)
            {
                var sb = new StringBuilder();
                sb.Append("{\"revision\":").Append(_revision);
                sb.Append(",\"online\":").Append(_online ? "true" : "false");
                sb.Append(",\"link\":\"").Append(_link).Append("\"");
                sb.Append(",\"owner\":\"").Append(_owner).Append("\"");
                sb.Append(",\"on\":").Append(_on ? "true" : "false");
                sb.Append(",\"brightness\":").Append(_brightness);
                sb.Append(",\"speed\":").Append(_speed);
                sb.Append(",\"effect\":\"").Append(_effect).Append("\"");
                sb.Append(",\"color\":\"").Append(_color).Append("\"");
                sb.Append(",\"perKey\":{");
                bool first = true;
                foreach (var kv in _perKey)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    sb.Append('"').Append(kv.Key).Append("\":\"").Append(kv.Value).Append('"');
                }
                sb.Append("},\"presets\":[");
                for (int i = 0; i < _presets.Count; i++)
                {
                    var p = _presets[i];
                    if (i > 0) sb.Append(',');
                    sb.Append("{\"id\":\"").Append(Esc(p.Id)).Append("\",\"name\":\"").Append(Esc(p.Name))
                      .Append("\",\"settings\":").Append(p.SettingsJson).Append('}');
                }
                sb.Append("],\"framesPushed\":").Append(FramesPushed);
                sb.Append(",\"wirelessPackets\":").Append(WirelessPackets);
                sb.Append(",\"lastWirelessMs\":").Append(LastWirelessMs);
                sb.Append(",\"rfOnline\":").Append(_rfOnline ? "true" : "false");
                sb.Append(",\"indicator\":{\"value\":").Append(FirmwareEffect);
                sb.Append(",\"label\":\"").Append(FirmwareEffect == 0 ? "关闭" : FirmwareEffect == 1 ? "快闪" : FirmwareEffect == 3 ? "常亮" : "未知").Append("\"");
                if (!string.IsNullOrEmpty(IndicatorReport)) sb.Append(",\"lastWrite\":\"").Append(Esc(IndicatorReport)).Append("\"");
                sb.Append("}");
                sb.Append(",\"lastError\":\"").Append(Esc(LastError)).Append("\"");
                sb.Append('}');
                return sb.ToString();
            }
        }

        // ------------------------------------------------------------ 渲染
        void RenderStatic()
        {
            if (ProbeActive)
            {
                var pc = ParseRgb(ProbeColor);
                lock (_frame)
                {
                    for (int i = 0; i < Slots; i++) _frame[i] = new byte[] { 0, 0, 0 };
                    foreach (int id in ProbeIds) _frame[id] = new byte[] { pc[0], pc[1], pc[2] };
                }
                return;
            }
            var c = ParseRgb(_color);
            double k = _on ? _brightness / 9.0 : 0;
            var baseC = Scale(c, k);
            lock (_frame)
            {
                for (int i = 0; i < Slots; i++) _frame[i] = new byte[] { 0, 0, 0 };
                foreach (int id in KeyIds)
                {
                    if (id >= Slots) continue;
                    if (_perKey.TryGetValue(id, out var hex)) _frame[id] = Scale(ParseRgb(hex), k);
                    else _frame[id] = new byte[] { baseC[0], baseC[1], baseC[2] };
                }
                foreach (var kv in _raw)
                    if (kv.Key >= 0 && kv.Key < Slots) _frame[kv.Key] = Scale(ParseRgb(kv.Value), k);
            }
        }

        void RenderDynamic()
        {
            if (ProbeActive) { RenderStatic(); return; }
            // 动态效果只作用于 80 个按键地址，诊断地址保持手动值

            double k = _on ? _brightness / 9.0 : 0;
            var baseC = ParseRgb(_color);
            lock (_frame)
            {
                for (int i = 0; i < Slots; i++) _frame[i] = new byte[] { 0, 0, 0 };
                for (int idx = 0; idx < KeyIds.Length; idx++)
                {
                    int id = KeyIds[idx];
                    if (id >= Slots) continue;
                    byte[] c;
                    switch (_effect)
                    {
                        case "breathing":
                        {
                            double b = 0.3 + 0.7 * (0.5 + 0.5 * Math.Sin(_phase * 2.0));
                            c = Scale(baseC, b);
                            break;
                        }
                        case "rainbow":
                        {
                            double h = (idx / (double)KeyIds.Length + _phase * 0.08) % 1.0;
                            c = Scale(Hsv(h), k);
                            break;
                        }
                        case "wave":
                        {
                            double w = 0.15 + 0.85 * Math.Max(0, Math.Sin(_phase * 1.6 - idx * 0.22));
                            c = Scale(baseC, w);
                            break;
                        }
                        case "starlight":
                        {
                            if (_rnd.NextDouble() < 0.02) _twinkle[id] = 1.0;
                            _twinkle[id] = Math.Max(0, _twinkle[id] - 0.05 - _speed * 0.01);
                            c = Scale(baseC, 0.06 + 0.94 * _twinkle[id]);
                            break;
                        }
                        default:
                            c = Scale(baseC, 1);
                            break;
                    }
                    _frame[id] = c;
                }
                foreach (var kv in _raw)
                    if (kv.Key >= 0 && kv.Key < Slots) _frame[kv.Key] = Scale(ParseRgb(kv.Value), k);
            }
        }

        void RfPoll()
        {
            while (!_stop)
            {
                bool on = false;
                string err = "";
                try
                {
                    var d = _device;
                    if (d != null && d.Kind == LinkKind.Dongle)
                    {
                        var r = d.Online();
                        on = r == true;
                        if (!on) err = "2.4G 未连接（键盘可能休眠或不在 2.4G 模式）";
                    }
                }
                catch (Exception ex) { err = ex.Message; }
                bool changed = _rfOnline != on;
                _rfOnline = on;
                _online = on || (_device != null && _device.Kind == LinkKind.Wired);
                if (err != "") LastError = err; else if (on) LastError = "";
                if (changed) Raise();
                Thread.Sleep(on ? 3000 : 2000);
            }
        }

        static bool IsDynamic(string e)
        {
            return e == "breathing" || e == "rainbow" || e == "wave" || e == "starlight";
        }

        long _lastFwRead;

        static readonly bool NoFwPoll = Environment.GetEnvironmentVariable("F75_NO_FW_POLL") == "1";

        void RefreshFirmwareEffect()
        {
            if (NoFwPoll) return;   // 诊断开关：排除 0x12 轮询对句柄/稳定性的影响
            if (DateTime.UtcNow.Ticks - _lastFwRead < TimeSpan.TicksPerSecond * 5) return;
            _lastFwRead = DateTime.UtcNow.Ticks;
            var dev = _device;
            if (dev == null || _ioLock == null) return;
            try
            {
                byte[] b;
                lock (_ioLock) b = dev.Transport.ReadLed();
                if (b != null && b.Length > 0x12)
                {
                    int v = b[0x12];
                    if (v != FirmwareEffect) { FirmwareEffect = v; Raise(); }
                }
            }
            catch (Exception) { }
        }

        void Tick()
        {
            while (!_stop)
            {
                Thread.Sleep(33);
                try { RefreshFirmwareEffect(); } catch (Exception) { }
                try
                {
                    bool needDyn, needKeep;
                    lock (_lock)
                    {
                        if (ProbeActive)
                        {
                            needDyn = false;
                            needKeep = _owner == "host" && _online;
                        }
                        else
                        {
                            bool keysDyn = _on && IsDynamic(_effect);
                            needDyn = _owner == "host" && _online && keysDyn;
                            needKeep = _owner == "host" && _online && _device != null && _device.Kind == LinkKind.Dongle;
                        }
                    }
                    if (needDyn)
                    {
                        lock (_lock) _phase += 0.1 * (0.4 + _speed * 0.3);
                        RenderDynamic();
                        Push();
                    }
                    else if (needKeep)
                    {
                        Push();   // 静态画面在无线下也必须持续重发
                    }
                }
                catch (Exception ex) { LastError = ex.Message; Thread.Sleep(200); }
            }
        }

        void Push()
        {
            if (_ioLock == null) return;
            List<byte[]> frame;
            lock (_frame) frame = new List<byte[]>(_frame);
            try
            {
                lock (_ioLock)
                {
                    if (_device == null) { LastError = "无设备"; return; }
                    if (_device.Kind == LinkKind.Wired)
                    {
                        if (_engine == null) { LastError = "直推引擎不可用"; return; }
                        if (!_engine.Running) _engine.Start();
                        _engine.SetFrame(frame);
                        FramesPushed++;
                        return;
                    }
                    if (_device.Kind == LinkKind.Dongle)
                    {
                        if (!_rfOnline) { LastError = "2.4G 未连接"; return; }
                        long now = DateTime.UtcNow.Ticks;
                        long minGap = TimeSpan.TicksPerSecond / Math.Max(1, WirelessFps);
                        if (now - _lastWirelessTick < minGap) return;
                        var enc = EncodeWireless(frame);
                        var sw = System.Diagnostics.Stopwatch.StartNew();
                        _device.Realtime(enc.Sub, enc.Data);
                        sw.Stop();
                        LastWirelessMs = sw.ElapsedMilliseconds;
                        WirelessPackets += (enc.Data.Length + 13) / 14;
                        // 自适应：如果一帧发了很久，就按实际耗时排下一帧，避免堆积
                        long next = Math.Max(minGap, sw.Elapsed.Ticks + TimeSpan.TicksPerMillisecond * 15);
                        _lastWirelessTick = now + (next - minGap);
                        FramesPushed++;
                        LastError = "";
                        return;
                    }
                    LastError = "未知链路";
                }
            }
            catch (Exception ex) { LastError = ex.GetType().Name + ": " + ex.Message; }
        }

        struct WireFrame { public int Sub; public byte[] Data; }

        /// 全键同色用 sub=2（3 字节）；否则按颜色分组 sub=1（RGB + 数量 + 灯号）
        static WireFrame EncodeWireless(List<byte[]> frame)
        {
            bool uniform = true;
            byte[] first = null;
            foreach (var c in frame)
            {
                if (first == null) { first = c; continue; }
                if (c[0] != first[0] || c[1] != first[1] || c[2] != first[2]) { uniform = false; break; }
            }
            if (uniform)
            {
                var f0 = first ?? new byte[] { 0, 0, 0 };
                return new WireFrame { Sub = 2, Data = new byte[] { f0[0], f0[1], f0[2] } };
            }
            var groups = new Dictionary<int, List<byte>>();
            for (int i = 0; i < frame.Count && i < 126; i++)
            {
                var c = frame[i];
                int key = (c[0] << 16) | (c[1] << 8) | c[2];
                if (!groups.ContainsKey(key)) groups[key] = new List<byte>();
                groups[key].Add((byte)i);
            }
            // 覆盖全部 126 槽：不同颜色的灯全部列出来，避免旧颜色残留
            var outb = new List<byte>();
            foreach (var kv in groups)
            {
                var leds = kv.Value;
                outb.Add((byte)((kv.Key >> 16) & 0xFF));
                outb.Add((byte)((kv.Key >> 8) & 0xFF));
                outb.Add((byte)(kv.Key & 0xFF));
                outb.Add((byte)leds.Count);
                outb.AddRange(leds);
            }
            if (outb.Count == 0) return new WireFrame { Sub = 2, Data = new byte[] { 0, 0, 0 } };
            return new WireFrame { Sub = 1, Data = outb.ToArray() };
        }

        void Raise()
        {
            var h = StateChanged;
            if (h != null) { try { h(); } catch (Exception) { } }
        }

        // ------------------------------------------------------------ 预设持久化（本机文件，不碰硬件）
        void LoadPresets()
        {
            try
            {
                if (!File.Exists(_presetPath)) return;
                using (var doc = JsonDocument.Parse(File.ReadAllText(_presetPath)))
                {
                    if (doc.RootElement.ValueKind != JsonValueKind.Array) return;
                    foreach (var el in doc.RootElement.EnumerateArray())
                    {
                        if (el.ValueKind != JsonValueKind.Object) continue;
                        string id = el.TryGetProperty("id", out var i) ? i.GetString() : null;
                        string name = el.TryGetProperty("name", out var n) ? n.GetString() : null;
                        string settings = "{}";
                        if (el.TryGetProperty("settings", out var s) && s.ValueKind == JsonValueKind.Object) settings = s.GetRawText();
                        else if (el.TryGetProperty("color", out var c)) settings = "{\"color\":\"" + c.GetString() + "\"}";
                        if (!string.IsNullOrEmpty(id)) _presets.Add(new PresetEntry { Id = id, Name = name ?? "未命名", SettingsJson = settings });
                    }
                }
            }
            catch (Exception) { }
        }

        void PersistPresets()
        {
            try
            {
                var sb = new StringBuilder("[");
                for (int i = 0; i < _presets.Count; i++)
                {
                    var p = _presets[i];
                    if (i > 0) sb.Append(',');
                    sb.Append("{\"id\":\"").Append(Esc(p.Id)).Append("\",\"name\":\"").Append(Esc(p.Name))
                      .Append("\",\"settings\":").Append(p.SettingsJson).Append('}');
                }
                sb.Append(']');
                Directory.CreateDirectory(Path.GetDirectoryName(_presetPath));
                File.WriteAllText(_presetPath, sb.ToString());
            }
            catch (Exception) { }
        }

        // ------------------------------------------------------------ 工具
        public static string NormalizeColor(string hex)
        {
            if (string.IsNullOrWhiteSpace(hex)) return null;
            hex = hex.Trim();
            if (hex.StartsWith("#")) hex = hex.Substring(1);
            if (hex.Length != 6) return null;
            foreach (char ch in hex)
                if (!Uri.IsHexDigit(ch)) return null;
            return "#" + hex.ToLowerInvariant();
        }

        static byte[] ParseRgb(string hex)
        {
            hex = (hex ?? "#ffffff").TrimStart('#');
            if (hex.Length != 6) return new byte[] { 255, 255, 255 };
            return new byte[]
            {
                byte.Parse(hex.Substring(0, 2), NumberStyles.HexNumber),
                byte.Parse(hex.Substring(2, 2), NumberStyles.HexNumber),
                byte.Parse(hex.Substring(4, 2), NumberStyles.HexNumber)
            };
        }

        static byte[] Scale(byte[] c, double k)
        {
            k = Math.Max(0, Math.Min(1, k));
            return new byte[]
            {
                (byte)Math.Round(c[0] * k), (byte)Math.Round(c[1] * k), (byte)Math.Round(c[2] * k)
            };
        }

        static byte[] Hsv(double h)
        {
            h = ((h % 1) + 1) % 1;
            int i = (int)(h * 6);
            double f = h * 6 - i;
            double q = 1 - f, t = f;
            switch (i % 6)
            {
                case 0: return new byte[] { 255, (byte)(255 * t), 0 };
                case 1: return new byte[] { (byte)(255 * q), 255, 0 };
                case 2: return new byte[] { 0, 255, (byte)(255 * t) };
                case 3: return new byte[] { 0, (byte)(255 * q), 255 };
                case 4: return new byte[] { (byte)(255 * t), 0, 255 };
                default: return new byte[] { 255, 0, (byte)(255 * q) };
            }
        }

        static string Esc(string s)
        {
            if (s == null) return "";
            return s.Replace("\\", "\\\\").Replace("\"", "\\\"");
        }

        public void Shutdown() { _stop = true; }
    }
}