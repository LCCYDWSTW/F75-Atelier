// F75.Tray — R3/R4 主程序：托盘浮窗 + 本地 API + 主机端临时灯效
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
using F75.Core;
using F75.Core.Protocol;

namespace F75.Tray
{
    static class Program
    {
        static NotifyIcon _icon;
        static HttpListener _listener;
        static string _token;
        static string _web;
        static int _port;
        static F75Device _device;
        static DirectEngine _engine;
        static DeviceGate _gate;
        static FlyoutForm _flyout;
        static PreviewSession _preview;
        static readonly object _sync = new object();
        static readonly StateSnapshot _cache = new StateSnapshot();
        static readonly object _cacheLock = new object();
        static volatile bool _receiverPresent;
        static volatile bool _keyboardOnline;
        static string _presetPath;
        static bool _running = true;
        static long _lastRateTick;
        static int _rateCount;
        static bool _autoStart;

        [STAThread]
        static void Main()
        {
            bool created;
            var single = new Mutex(true, @"Global\F75Atelier.App", out created);
            if (!created) return;

            Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _token = Token(32);          // 128 bit
            _port = StartWeb();
            _presetPath = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "F75Atelier", "presets.json");

            _preview = new PreviewSession();
            BuildIcon();
            Connect();
            // 离屏截图：--shot-flyout <path>，把浮窗画到位图，不需要可见桌面
            var argv = Environment.GetCommandLineArgs();
            int shotIdx = Array.IndexOf(argv, "--shot-flyout");
            if (shotIdx > 0 && shotIdx + 1 < argv.Length)
            {
                string outPath = argv[shotIdx + 1];
                _flyout.StartPosition = FormStartPosition.Manual;
                _flyout.Location = new Point(-4000, -4000);
                _flyout.UpdateState(true, "USB 有线", 6, 2, true, "");
                var timer = new System.Windows.Forms.Timer { Interval = 700 };
                timer.Tick += (s, e) =>
                {
                    timer.Stop();
                    try
                    {
                        using (var bmp = new Bitmap(_flyout.Width, _flyout.Height))
                        {
                            _flyout.DrawToBitmap(bmp, new Rectangle(0, 0, _flyout.Width, _flyout.Height));
                            bmp.Save(outPath, System.Drawing.Imaging.ImageFormat.Png);
                        }
                    }
                    catch (Exception ex) { File.AppendAllText(outPath + ".err", ex.ToString()); }
                    Application.Exit();
                };
                _flyout.Show();
                timer.Start();
                Application.Run();
                return;
            }
            bool demo = Array.IndexOf(Environment.GetCommandLineArgs(), "--flyout-demo") >= 0;
            if (demo)
            {
                var t0 = new Thread(() =>
                {
                    Thread.Sleep(2500);
                    try
                    {
                        _flyout.Invoke(new Action(() =>
                        {
                            _flyout.StartPosition = FormStartPosition.Manual;
                            var wa = Screen.PrimaryScreen.WorkingArea;
                            _flyout.Location = new Point(wa.Left + (wa.Width - _flyout.Width) / 2,
                                                        wa.Top + (wa.Height - _flyout.Height) / 2);
                            _flyout.Show();
                            _flyout.BringToFront();
                        }));
                    }
                    catch (Exception) { }
                });
                t0.IsBackground = true;
                t0.Start();
            }
            var poll = new Thread(PollLoop) { IsBackground = true };
            poll.Start();
            Application.ApplicationExit += (s, e) => Cleanup();
            Application.Run();
        }

        static string Token(int bytes)
        {
            var buf = new byte[bytes];
            using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(buf);
            var sb = new StringBuilder(bytes * 2);
            foreach (var b in buf) sb.Append(b.ToString("x2"));
            return sb.ToString();
        }

        static void BuildIcon()
        {
            var menu = new ContextMenuStrip();
            var open = menu.Items.Add("打开完整控制面板", null, (s, e) => OpenPanel());
            menu.Items.Add(new ToolStripSeparator());
            var reconnect = menu.Items.Add("重新连接键盘", null, (s, e) => Connect());
            var off = menu.Items.Add("关闭灯光预览", null, (s, e) => { PreviewOff(); });
            menu.Items.Add(new ToolStripSeparator());
            var settings = menu.Items.Add("设置…", null, (s, e) => ShowSettings());
            var auto = new ToolStripMenuItem("开机自动启动") { CheckOnClick = true, Checked = AutoStartEnabled() };
            auto.CheckedChanged += (s, e) => SetAutoStart(auto.Checked);
            menu.Items.Add(auto);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出", null, (s, e) => Quit());

            _icon = new NotifyIcon
            {
                Icon = SystemIcons.Application,
                Text = "F75 Atelier",
                Visible = true,
                ContextMenuStrip = menu
            };
            _icon.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) ToggleFlyout(); };

            _flyout = new FlyoutForm();
            _flyout.PowerToggled += on => { lock (_sync) if (_preview != null) { _preview.Master = on; _preview.Apply(); } };
            _flyout.ColorPicked += hex => { lock (_sync) if (_preview != null) _preview.SetSolid(hex); };
            _flyout.BrightnessChanged += v => { lock (_sync) if (_preview != null) { _preview.Brightness = v; _preview.Apply(); } };
            _flyout.SpeedChanged += v => { lock (_sync) if (_preview != null) { _preview.Speed = v; _preview.Apply(); } };
            _flyout.ModeChanged += mode => { lock (_sync) if (_preview != null) { _preview.Mode = mode; _preview.Master = true; _preview.Apply(); } };
            _flyout.PresetApplied += () => { lock (_sync) if (_preview != null) _preview.Apply(); };
            _flyout.OpenPanelRequested += () => { _flyout.Hide(); OpenPanel(); };
        }

        static string MapPreset(string name)
        {
            switch (name)
            {
                case "常亮": return "solid";
                case "呼吸": return "breathe";
                case "彩虹": return "rainbow";
                case "星光": return "stars";
                case "波浪": return "wave";
                case "关闭": return "off";
                default: return "solid";
            }
        }

        static void ToggleFlyout()
        {
            if (_flyout.Visible) { _flyout.Hide(); return; }
            string link = ""; int br = -1, sp = -1; bool master = true; string note = "";
            lock (_sync)
            {
                if (_preview != null) { br = _preview.Brightness; sp = _preview.Speed; master = _preview.Master; }
            }
            lock (_cacheLock)
            {
                link = _cache.Link;
                if (!_cache.Connected) note = "未连接";
                else if (_cache.Error != "") note = _cache.Error;
            }
            _flyout.UpdateState(_cache.Connected, link, br, sp, master, note);
            _flyout.ShowNearCursor();
        }

        static void Connect()
        {
            lock (_sync)
            {
                try
                {
                    if (_engine != null) { _engine.Stop(); _engine = null; }
                    if (_device != null) { _device.Dispose(); _device = null; }
                    if (_gate != null) { _gate.Dispose(); _gate = null; }

                    _gate = new DeviceGate();
                    if (!_gate.Acquire(800))
                    {
                        SetCache(new StateSnapshot { Connected = false, Error = "另一个进程正在控制键盘" });
                        return;
                    }
                    _device = F75Device.Connect();
                    _receiverPresent = _device.Kind == LinkKind.Dongle;
                    _keyboardOnline = _device.Kind == LinkKind.Wired;
                    if (_device.Kind == LinkKind.Wired)
                    {
                        _engine = _device.NewDirect();
                        _engine.Start();
                    }
                    if (_preview != null) _preview.Attach(_device, _engine, _sync);
                    _icon.Text = "F75 Atelier · " + _device.Transport.Kind;
                }
                catch (Exception ex)
                {
                    SetCache(new StateSnapshot { Connected = false, Error = ex.Message });
                    _icon.Text = "F75 Atelier · 未连接";
                }
            }
        }

        static void PollLoop()
        {
            int failStreak = 0;
            while (_running)
            {
                try
                {
                    StateSnapshot snap;
                    lock (_sync)
                    {
                        if (_device == null) snap = new StateSnapshot { Connected = false, Error = _cache.Error };
                        else snap = _device.Snapshot();
                    }
                    if (snap.Connected && snap.Error == "")
                    {
                        _keyboardOnline = true;
                        failStreak = 0;
                    }
                    else if (snap.Connected)
                    {
                        _keyboardOnline = false;
                        failStreak++;
                    }
                    SetCache(snap);
                    // 无线休眠时降低重连频率：连续失败后指数退避（最多 30 秒）
                    if (!snap.Connected || (snap.Connected && !string.IsNullOrEmpty(snap.Error)))
                    {
                        int wait = Math.Min(30, 3 * Math.Max(1, failStreak));
                        if (failStreak == 0) wait = 5;
                        Thread.Sleep(wait * 1000);
                        if (!snap.Connected) Connect();
                        continue;
                    }
                }
                catch (Exception) { }
                Thread.Sleep(3000);
            }
        }

        static void SetCache(StateSnapshot s)
        {
            lock (_cacheLock)
            {
                _cache.Connected = s.Connected;
                _cache.Link = s.Link;
                _cache.Mode = s.Mode;
                _cache.ModeName = s.ModeName;
                _cache.Brightness = s.Brightness;
                _cache.Speed = s.Speed;
                _cache.Knob = s.Knob;
                _cache.Sleep = s.Sleep;
                _cache.Error = s.Error;
                _cache.TakenAt = s.TakenAt == DateTime.MinValue ? DateTime.UtcNow : s.TakenAt;
            }
        }

        static void PreviewOff()
        {
            lock (_sync)
            {
                if (_preview != null) { _preview.Master = false; _preview.Push(); }
            }
        }

        // ------------------------------------------------------------ 设置
        static bool AutoStartEnabled()
        {
            try
            {
                using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run"))
                    return k != null && k.GetValue("F75Atelier") != null;
            }
            catch (Exception) { return false; }
        }

        static void SetAutoStart(bool on)
        {
            try
            {
                using (var k = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run"))
                {
                    if (on) k.SetValue("F75Atelier", Application.ExecutablePath);
                    else k.DeleteValue("F75Atelier", false);
                }
                _autoStart = on;
            }
            catch (Exception) { }
        }

        static void ShowSettings()
        {
            MessageBox.Show(
                "F75 Atelier 设置\n\n" +
                "· 开机自启：" + (AutoStartEnabled() ? "已开启" : "已关闭（默认关闭）") + "\n" +
                "· 本地服务：仅监听 127.0.0.1，随机端口 + 一次性令牌\n" +
                "· 持久化写入：本版本不开放（预览为临时画面）\n" +
                "· 无线通道：未通过验证，界面已标注能力边界",
                "设置", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        // ------------------------------------------------------------ HTTP
        static int StartWeb()
        {
            for (int attempt = 0; attempt < 30; attempt++)
            {
                int port = 18000 + new Random().Next(2000);
                var l = new HttpListener();
                l.Prefixes.Add("http://127.0.0.1:" + port + "/");
                try
                {
                    l.Start();
                    _listener = l;
                    _web = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "wwwroot");
                    var t = new Thread(Loop) { IsBackground = true };
                    t.Start();
                    try
                    {
                        File.WriteAllText(Path.Combine(Path.GetTempPath(), "f75-tray-url.txt"),
                            "http://127.0.0.1:" + port + "/?t=" + _token);
                    }
                    catch (Exception) { }
                    return port;
                }
                catch (Exception) { continue; }
            }
            return 0;
        }

        static void Loop()
        {
            while (_running && _listener != null && _listener.IsListening)
            {
                HttpListenerContext ctx;
                try { ctx = _listener.GetContext(); }
                catch (Exception) { return; }
                var c = ctx;
                ThreadPool.QueueUserWorkItem(_ =>
                {
                    try { Handle(c); }
                    catch (Exception) { try { c.Response.StatusCode = 500; c.Response.Close(); } catch (Exception) { } }
                });
            }
        }

        static bool RateOk(int perSecond)
        {
            long now = DateTime.UtcNow.Ticks / TimeSpan.TicksPerSecond;
            if (now != _lastRateTick) { _lastRateTick = now; _rateCount = 0; }
            _rateCount++;
            return _rateCount <= perSecond;
        }

        static void Handle(HttpListenerContext ctx)
        {
            var req = ctx.Request;
            var res = ctx.Response;
            string host = req.Headers["Host"] ?? "";
            if (host != "127.0.0.1:" + _port && host != "localhost:" + _port) { Fail(res, 403, "bad host"); return; }
            string origin = req.Headers["Origin"];
            if (!string.IsNullOrEmpty(origin) && origin != "http://127.0.0.1:" + _port) { Fail(res, 403, "bad origin"); return; }

            string path = req.Url.AbsolutePath;
            if (path == "/" || path == "/index.html")
            {
                string file = Path.Combine(_web, "index.html");
                if (!File.Exists(file)) { Fail(res, 500, "missing ui"); return; }
                Write(res, File.ReadAllText(file).Replace("__TOKEN__", _token), "text/html; charset=utf-8");
                return;
            }
            if (path == "/api/health") { Write(res, "{\"ok\":true}", "application/json"); return; }
            if (req.QueryString["t"] != _token) { Fail(res, 403, "bad token"); return; }

            if (path == "/api/state") { Write(res, StateJson(), "application/json; charset=utf-8"); return; }
            if (path == "/api/diag") { Write(res, DiagJson(), "application/json; charset=utf-8"); return; }
            if (path == "/api/presets")
            {
                if (req.HttpMethod == "GET") { Write(res, ReadPresets(), "application/json; charset=utf-8"); return; }
                if (req.HttpMethod == "POST")
                {
                    if (req.ContentType == null || !req.ContentType.StartsWith("application/json")) { Fail(res, 415, "json only"); return; }
                    if (!RateOk(10)) { Fail(res, 429, "too many"); return; }
                    string body = ReadBody(req, 64 * 1024);
                    if (body == null) { Fail(res, 413, "too large"); return; }
                    try { System.Text.Json.JsonDocument.Parse(body); } catch (Exception) { Fail(res, 400, "bad json"); return; }
                    WritePresets(body);
                    Write(res, "{\"ok\":true}", "application/json");
                    return;
                }
            }
            if (path == "/api/light" && req.HttpMethod == "POST") { HandleLight(req, res); return; }
            if (path == "/api/off" && req.HttpMethod == "POST") { PreviewOff(); Write(res, "{\"ok\":true}", "application/json"); return; }
            Fail(res, 404, "not found");
        }

        static void HandleLight(HttpListenerRequest req, HttpListenerResponse res)
        {
            if (!RateOk(60)) { Fail(res, 429, "too many"); return; }
            if (req.ContentType == null || !req.ContentType.StartsWith("application/json")) { Fail(res, 415, "json only"); return; }
            string body = ReadBody(req, 256 * 1024);
            if (body == null) { Fail(res, 413, "too large"); return; }
            try
            {
                using (var doc = System.Text.Json.JsonDocument.Parse(body))
                {
                    var root = doc.RootElement;
                    string kind = root.TryGetProperty("kind", out var k) ? k.GetString() : "solid";
                    string color = root.TryGetProperty("color", out var c) ? c.GetString() : "#ffffff";
                    int index = root.TryGetProperty("led", out var l) && l.TryGetInt32(out int li) ? li : -1;
                    string hex = root.TryGetProperty("hex", out var h) ? h.GetString() : null;
                    lock (_sync)
                    {
                        if (_preview == null) { Fail(res, 500, "no preview"); return; }
                        switch (kind)
                        {
                            case "off": _preview.Master = false; _preview.Mode = "off"; _preview.Apply(); break;
                            case "solid": _preview.SetSolid(color); break;
                            case "led": _preview.SetSingle(index, color); break;
                            case "frame": _preview.SetFrameHex(hex); break;
                            case "mode":
                                _preview.Mode = root.TryGetProperty("mode", out var m) ? m.GetString() : "solid";
                                _preview.Master = !string.Equals(_preview.Mode, "off", StringComparison.OrdinalIgnoreCase);
                                if (root.TryGetProperty("color", out var mc)) _preview.Color = mc.GetString();
                                _preview.Apply();
                                break;
                            case "params":
                                if (root.TryGetProperty("brightness", out var b) && b.TryGetInt32(out int bv)) _preview.Brightness = Math.Max(0, Math.Min(9, bv));
                                if (root.TryGetProperty("speed", out var s) && s.TryGetInt32(out int sv)) _preview.Speed = Math.Max(0, Math.Min(4, sv));
                                _preview.Apply();
                                break;
                            default: _preview.Push(); break;
                        }
                    }
                }
                string pushErr;
                lock (_sync) pushErr = _preview == null ? "no preview" : _preview.LastError;
                Write(res, "{\"ok\":" + (string.IsNullOrEmpty(pushErr) ? "true" : "false") +
                    ",\"frames\":" + (_preview == null ? 0 : _preview.FramesPushed) +
                    ",\"link\":\"" + Esc(_device == null ? "" : _device.Transport.Kind) + "\"" +
                    (string.IsNullOrEmpty(pushErr) ? "" : ",\"error\":\"" + Esc(pushErr) + "\"") + "}",
                    "application/json; charset=utf-8");
            }
            catch (Exception ex) { Fail(res, 400, "bad json: " + ex.Message); }
        }

        static string ReadBody(HttpListenerRequest req, int max)
        {
            try
            {
                using (var reader = new StreamReader(req.InputStream, Encoding.UTF8))
                {
                    var body = reader.ReadToEnd();
                    return body.Length > max ? null : body;
                }
            }
            catch (Exception) { return null; }
        }

        static string StateJson()
        {
            string link; string err; string modeName; int mode = -1, br = -1, sp = -1;
            DateTime taken;
            lock (_cacheLock)
            {
                link = _cache.Link; err = _cache.Error; modeName = _cache.ModeName;
                mode = _cache.Mode; br = _cache.Brightness; sp = _cache.Speed; taken = _cache.TakenAt;
            }
            string previewMode = "off"; bool master = false; int pbr = 6, psp = 2;
            lock (_sync)
            {
                if (_preview != null) { previewMode = _preview.Mode; master = _preview.Master; pbr = _preview.Brightness; psp = _preview.Speed; }
            }
            var sb = new StringBuilder();
            sb.Append("{\"connected\":").Append(_cache.Connected ? "true" : "false");
            sb.Append(",\"link\":\"").Append(Esc(link)).Append("\"");
            sb.Append(",\"receiverPresent\":").Append(_receiverPresent ? "true" : "false");
            sb.Append(",\"keyboardOnline\":").Append(_keyboardOnline ? "true" : "false");
            sb.Append(",\"batteryVerified\":false");
            sb.Append(",\"stripVerified\":false");
            sb.Append(",\"stale\":").Append((DateTime.UtcNow - taken).TotalSeconds > 6 ? "true" : "false");
            if (mode >= 0) sb.Append(",\"mode\":").Append(mode);
            if (!string.IsNullOrEmpty(modeName)) sb.Append(",\"modeName\":\"").Append(Esc(modeName)).Append("\"");
            if (br >= 0) sb.Append(",\"brightness\":").Append(br);
            if (sp >= 0) sb.Append(",\"speed\":").Append(sp);
            sb.Append(",\"preview\":{\"mode\":\"").Append(Esc(previewMode)).Append("\",\"master\":").Append(master ? "true" : "false");
            sb.Append(",\"brightness\":").Append(pbr).Append(",\"speed\":").Append(psp).Append("}");
            lock (_sync)
            {
                if (_preview != null)
                {
                    sb.Append(",\"attached\":").Append(_preview.Attached ? "true" : "false");
                    sb.Append(",\"framesPushed\":").Append(_preview.FramesPushed);
                    sb.Append(",\"framesFailed\":").Append(_preview.FramesFailed);
                    if (!string.IsNullOrEmpty(_preview.LastError)) sb.Append(",\"pushError\":\"").Append(Esc(_preview.LastError)).Append("\"");
                }
            }
            if (!string.IsNullOrEmpty(err)) sb.Append(",\"error\":\"").Append(Esc(err)).Append("\"");
            sb.Append("}");
            return sb.ToString();
        }

        static string DiagJson()
        {
            var sb = new StringBuilder();
            sb.Append("{\"gate\":").Append(_gate == null ? "false" : "true");
            lock (_sync)
            {
                sb.Append(",\"device\":\"").Append(Esc(_device == null ? "" : _device.Transport.Kind)).Append("\"");
                sb.Append(",\"engine\":").Append(_engine == null ? "null" : _engine.FramesSent.ToString());
                sb.Append(",\"previewAttached\":").Append(_preview != null && _preview.Attached ? "true" : "false");
                sb.Append(",\"framesPushed\":").Append(_preview == null ? 0 : _preview.FramesPushed);
                sb.Append(",\"framesFailed\":").Append(_preview == null ? 0 : _preview.FramesFailed);
                sb.Append(",\"lastSendKind\":\"").Append(Esc(_preview == null ? "" : _preview.LastSendKind)).Append("\"");
                sb.Append(",\"lastError\":\"").Append(Esc(_preview == null ? "" : _preview.LastError)).Append("\"");
                sb.Append(",\"mode\":\"").Append(Esc(_preview == null ? "" : _preview.Mode)).Append("\"");
                sb.Append(",\"color\":\"").Append(Esc(_preview == null ? "" : _preview.Color)).Append("\"");
                sb.Append(",\"brightness\":").Append(_preview == null ? -1 : _preview.Brightness);
                sb.Append(",\"speed\":").Append(_preview == null ? -1 : _preview.Speed);
            }
            lock (_cacheLock)
            {
                sb.Append(",\"cacheConnected\":").Append(_cache.Connected ? "true" : "false");
                sb.Append(",\"cacheLink\":\"").Append(Esc(_cache.Link)).Append("\"");
                sb.Append(",\"cacheError\":\"").Append(Esc(_cache.Error)).Append("\"");
            }
            sb.Append(",\"pendingWrite\":false}");
            return sb.ToString();
        }

        static string Esc(string s)
        {
            return (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"");
        }

        static string ReadPresets()
        {
            try { if (File.Exists(_presetPath)) return File.ReadAllText(_presetPath); } catch (Exception) { }
            return "[]";
        }

        static void WritePresets(string body)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_presetPath));
            File.WriteAllText(_presetPath, body);
        }

        static void Fail(HttpListenerResponse res, int code, string msg)
        {
            res.StatusCode = code;
            Write(res, msg, "text/plain; charset=utf-8");
        }

        static void Write(HttpListenerResponse res, string body, string type)
        {
            var bytes = Encoding.UTF8.GetBytes(body);
            res.ContentType = type;
            res.ContentLength64 = bytes.Length;
            res.Headers["X-Content-Type-Options"] = "nosniff";
            res.OutputStream.Write(bytes, 0, bytes.Length);
            res.OutputStream.Close();
        }

        static void OpenPanel()
        {
            if (_port == 0) return;
            Process.Start(new ProcessStartInfo("http://127.0.0.1:" + _port + "/?t=" + _token) { UseShellExecute = true });
        }

        static void Quit()
        {
            _running = false;
            Cleanup();
            Application.Exit();
        }

        static void Cleanup()
        {
            try { if (_preview != null) _preview.Stop(); } catch (Exception) { }
            try { lock (_sync) { if (_engine != null) _engine.Stop(); if (_device != null) _device.Dispose(); } } catch (Exception) { }
            try { if (_gate != null) _gate.Dispose(); } catch (Exception) { }
            try { if (_listener != null) _listener.Stop(); } catch (Exception) { }
            try { if (_flyout != null) _flyout.Dispose(); } catch (Exception) { }
            if (_icon != null) _icon.Visible = false;
        }
    }
}