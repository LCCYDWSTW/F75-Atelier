// F75.Tray — R5.1 主程序：网页与托盘共用 UiAdapter，唯一 HID 核心
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
using F75.Atelier.Presentation;
using F75.Core;

namespace F75.Tray
{
    static class FlyoutCapture
    {
        public static void Save(Control form, string path)
        {
            var bmp = new Bitmap(form.Width, form.Height);
            using (var g = Graphics.FromImage(bmp))
            {
                g.Clear(form.BackColor);
                Render(form, g);
            }
            bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png);
            bmp.Dispose();
        }

        static Point Absolute(Control c)
        {
            int x = c.Left, y = c.Top;
            var p = c.Parent;
            while (p != null && !(p is Form)) { x += p.Left; y += p.Top; p = p.Parent; }
            return new Point(x, y);
        }

        public static void Dump(Control parent, string path)
        {
            var sb = new System.Text.StringBuilder();
            Walk(parent, 0, sb);
            File.WriteAllText(path, sb.ToString());
        }
        static void Walk(Control c, int depth, System.Text.StringBuilder sb)
        {
            sb.Append(new string(' ', depth * 2)).Append(c.GetType().Name)
              .Append(" vis=").Append(c.Visible)
              .Append(" bounds=").Append(c.Bounds)
              .Append(" text=").Append(c.Text).Append('\n');
            foreach (Control ch in c.Controls) Walk(ch, depth + 1, sb);
        }

        static void Render(Control parent, Graphics g)
        {
            foreach (Control c in parent.Controls)
            {
                if (!c.Visible || c.Width <= 0 || c.Height <= 0) continue;
                var pos = Absolute(c);
                using (var cb = new Bitmap(c.Width, c.Height))
                {
                    bool drawn = false;
                    string tn = c.GetType().Name;
                    if (tn == "SwitchButton" || tn == "SwatchButton" || tn == "SoftSlider")
                    {
                        try
                        {
                            using (var cg = Graphics.FromImage(cb))
                            {
                                cg.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                                var pe = new PaintEventArgs(cg, new Rectangle(0, 0, c.Width, c.Height));
                                var mi = c.GetType().GetMethod("OnPaint", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
                                mi.Invoke(c, new object[] { pe });
                                drawn = true;
                            }
                        }
                        catch (Exception) { }
                    }
                    if (!drawn)
                    {
                        try { c.DrawToBitmap(cb, new Rectangle(0, 0, c.Width, c.Height)); } catch (Exception) { }
                    }
                    g.DrawImageUnscaled(cb, pos);
                }
                if (c.HasChildren) Render(c, g);
            }
        }
    }

    static class Win32Print
    {
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);
    }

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
        static F75QuickFlyout _flyout;
        static UiAdapter _adapter;
        static readonly object _sync = new object();
        static readonly object _cacheLock = new object();
        static string _cachedLink = "none";
        static bool _cachedOnline;
        static string _cachedError = "";
        static DateTime _cachedAt = DateTime.MinValue;
        static string _presetPath;
        static bool _running = true;
        static long _lastRateTick;
        static int _rateCount;

        [STAThread]
        static void Main()
        {
            bool created;
            var single = new Mutex(true, @"Global\F75Atelier.App", out created);
            if (!created) return;

            Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _token = Token(32);
            _port = StartWeb();
            string appData = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "F75Atelier");
            _presetPath = Path.Combine(appData, "presets.json");
            _web = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "wwwroot");
            _adapter = new UiAdapter(_presetPath);
            _adapter.OpenWebRequested += () => OpenPanel("");
            _adapter.OpenStripWebRequested += () => OpenPanel("#strip");

            BuildIcon();
            Connect();

            // 离屏截图（交付文档用）
            var argv = Environment.GetCommandLineArgs();
            int shotIdx = Array.IndexOf(argv, "--shot-flyout");
            if (shotIdx > 0 && shotIdx + 1 < argv.Length && _flyout != null)
            {
                string outPath = argv[shotIdx + 1];
                _flyout.StartPosition = FormStartPosition.Manual;
                var wa0 = Screen.PrimaryScreen.WorkingArea;
                _flyout.Location = new Point(wa0.Left + (wa0.Width - _flyout.Width) / 2, wa0.Top + 80);
                var timer = new System.Windows.Forms.Timer { Interval = 900 };
                timer.Tick += (s, e) =>
                {
                    timer.Stop();
                    try
                    {
                        _flyout.FitToContent();
                        FlyoutCapture.Save(_flyout, outPath);
                        try { FlyoutCapture.Dump(_flyout, outPath + ".tree.txt"); } catch (Exception) { }
                    }
                    catch (Exception ex) { File.AppendAllText(outPath + ".err", ex.ToString()); }
                    Application.Exit();
                };
                _flyout.Show();
                _flyout.FitToContent();
                timer.Start();
                Application.Run();
                return;
            }

            // 便于验收：--capture-flyout <path> 弹出浮窗后从屏幕截取并退出
            int capIdx = Array.IndexOf(argv, "--capture-flyout");
            if (capIdx > 0 && capIdx + 1 < argv.Length && _flyout != null)
            {
                string capPath = argv[capIdx + 1];
                var tcap = new Thread(() =>
                {
                    Thread.Sleep(1200);
                    try
                    {
                        _flyout.Invoke(new Action(() =>
                        {
                            var wa = Screen.PrimaryScreen.WorkingArea;
                            _flyout.Location = new Point(wa.Left + (wa.Width - _flyout.Width) / 2, wa.Top + 100);
                            _flyout.TopMost = true;
                            _flyout.Show();
                            _flyout.Activate();
                            _flyout.Refresh();
                        }));
                        Thread.Sleep(900);
                        _flyout.Invoke(new Action(() =>
                        {
                            var b = _flyout.Bounds;
                            using (var bmp = new Bitmap(b.Width, b.Height))
                            {
                                using (var g = Graphics.FromImage(bmp))
                                    g.CopyFromScreen(b.Location, Point.Empty, b.Size);
                                bmp.Save(capPath, System.Drawing.Imaging.ImageFormat.Png);
                            }
                            Application.Exit();
                        }));
                    }
                    catch (Exception ex) { File.AppendAllText(capPath + ".err", ex.ToString()); Application.Exit(); }
                });
                tcap.IsBackground = true;
                tcap.Start();
                Application.Run();
                return;
            }

            // 便于验收：--show-flyout 直接弹出浮窗供截图/体验
            if (Array.IndexOf(argv, "--show-flyout") >= 0 && _flyout != null)
            {
                var tshow = new Thread(() =>
                {
                    Thread.Sleep(1500);
                    try
                    {
                        _flyout.Invoke(new Action(() =>
                        {
                            var wa = Screen.PrimaryScreen.WorkingArea;
                            _flyout.Location = new Point(wa.Left + (wa.Width - _flyout.Width) / 2, wa.Top + 120);
                            _flyout.Show();
                            _flyout.Activate();
                        }));
                    }
                    catch (Exception) { }
                });
                tshow.IsBackground = true;
                tshow.Start();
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
            menu.Items.Add("打开完整控制面板", null, (s, e) => OpenPanel());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("重新连接键盘", null, (s, e) => Connect());
            menu.Items.Add("恢复键盘自身灯效", null, (s, e) => { _adapter.Release(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("设置…", null, (s, e) => ShowSettings());
            var auto = new ToolStripMenuItem("开机自动启动") { CheckOnClick = true, Checked = AutoStartEnabled() };
            auto.CheckedChanged += (s, e) => SetAutoStart(auto.Checked);
            menu.Items.Add(auto);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出", null, (s, e) => Quit());

            _icon = new NotifyIcon
            {
                Icon = LoadAppIcon(),
                Text = "F75 Atelier",
                Visible = true,
                ContextMenuStrip = menu
            };
            _icon.MouseClick += (s, e) =>
            {
                if (e.Button != MouseButtons.Left || _flyout == null) return;
                _flyout.ShowAt(Cursor.Position);
            };

            _flyout = new F75QuickFlyout(_adapter);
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
                        _cachedError = "另一个进程正在控制键盘";
                        _adapter.Detach();
                        return;
                    }
                    _device = F75Device.Connect();
                    if (_device.Kind == F75.Core.LinkKind.Wired) _engine = _device.NewDirect();
                    _adapter.Attach(_device, _engine, _sync);
                    _cachedError = "";
                }
                catch (Exception ex)
                {
                    _cachedError = ex.Message;
                    _adapter.Detach();
                }
                lock (_cacheLock)
                {
                    _cachedLink = _device == null ? "none" : (_device.Kind == F75.Core.LinkKind.Wired ? "wired" : "dongle");
                    _cachedOnline = _device != null && _device.Kind == F75.Core.LinkKind.Wired;
                    _cachedAt = DateTime.UtcNow;
                }
                _icon.Text = "F75 Atelier · " + (_cachedOnline ? "USB 有线" : "未连接");
            }
        }

        static void PollLoop()
        {
            int fail = 0;
            while (_running)
            {
                try
                {
                    bool present;
                    lock (_sync) present = _device != null;
                    if (present)
                    {
                        bool online;
                        string err = "";
                        lock (_sync) online = _device.Kind == F75.Core.LinkKind.Wired;
                        if (!online)
                        {
                            // 2.4G：只查询，不发送任何控制
                            try { err = _device.Snapshot().Error; } catch (Exception ex) { err = ex.Message; }
                        }
                        lock (_cacheLock)
                        {
                            _cachedOnline = online;
                            _cachedError = online ? "" : (string.IsNullOrEmpty(err) ? "2.4G 通道未通过验证，控制已禁用" : err);
                            _cachedAt = DateTime.UtcNow;
                        }
                        fail = 0;
                        Thread.Sleep(3000);
                    }
                    else
                    {
                        fail++;
                        Thread.Sleep(Math.Min(30, 5 * fail) * 1000);
                        Connect();
                    }
                }
                catch (Exception) { Thread.Sleep(3000); }
            }
        }

        static Icon LoadAppIcon()
        {
            try
            {
                var ic = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
                if (ic != null) return ic;
            }
            catch (Exception) { }
            return SystemIcons.Application;
        }

        static void ShowSettings()
        {
            MessageBox.Show(
                "F75 Atelier\n\n" +
                "· 开机自启：" + (AutoStartEnabled() ? "已开启" : "已关闭（默认关闭）") + "\n" +
                "· 本地服务：仅 127.0.0.1，随机端口 + 256 bit 令牌\n" +
                "· 网页与托盘共用同一个控制核心\n" +
                "· 不写板载配置；恢复键盘自身灯效用右键菜单",
                "设置", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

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
            }
            catch (Exception) { }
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
            res.Headers["Referrer-Policy"] = "no-referrer";
            res.Headers["X-Content-Type-Options"] = "nosniff";

            string path = req.Url.AbsolutePath;
            if (path == "/" || path == "/index.html") { ServeFile(res, "index.html", "text/html; charset=utf-8", true); return; }
            if (path == "/app.js") { ServeFile(res, "app.js", "application/javascript; charset=utf-8", false); return; }
            if (path == "/layout.js") { ServeFile(res, "layout.js", "application/javascript; charset=utf-8", false); return; }
            if (path == "/r74" || path == "/r74.html") { ServeFile(res, "r74.html", "text/html; charset=utf-8", true); return; }
            if (path == "/diagnostics" || path == "/diagnostics.html")
            {
                if (req.QueryString["t"] != _token) { Fail(res, 403, "bad token"); return; }
                ServeFile(res, "diagnostics.html", "text/html; charset=utf-8", true);
                return;
            }
            if (path == "/api/health") { Write(res, "{\"ok\":true}", "application/json"); return; }
            if (req.QueryString["t"] != _token) { Fail(res, 403, "bad token"); return; }

            if (path == "/api/ui/v1/state") { Write(res, OkState(), "application/json; charset=utf-8"); return; }
            if (path == "/api/r74/start" && req.HttpMethod == "POST")
            {
                var body = ReadBody(req, 16384);
                try
                {
                    var root = JsonNode.Parse(body) as JsonObject;
                    var ids = new List<int>();
                    var arr = root?["ids"] as JsonArray;
                    if (arr != null) foreach (var it in arr) ids.Add(it.GetValue<int>());
                    string color = root?["color"]?.GetValue<string>() ?? "#ff00ff";
                    var r = _adapter.StartProbe(ids, color);
                    if (!r.Ok) { FailJson(res, r.Error); return; }
                    Write(res, "{\"ok\":true}", "application/json");
                }
                catch (Exception ex) { FailJson(res, "bad json: " + ex.Message); }
                return;
            }
            if (path == "/api/r74/stop" && req.HttpMethod == "POST")
            {
                _adapter.StopProbe();
                Write(res, "{\"ok\":true}", "application/json");
                return;
            }
            if (path == "/api/r74/result" && req.HttpMethod == "POST")
            {
                var body = ReadBody(req, 32768);
                try
                {
                    var root = JsonNode.Parse(body) as JsonObject;
                    if (root == null) { FailJson(res, "bad json"); return; }
                    lock (_r74Lock)
                    {
                        var list = new JsonArray();
                        var existing = ReadR74();
                        if (existing != null) foreach (var it in existing) list.Add(it.DeepClone());
                        root["at"] = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
                        list.Add(root);
                        File.WriteAllText(R74Path, list.ToJsonString());
                    }
                    Write(res, "{\"ok\":true}", "application/json");
                }
                catch (Exception ex) { FailJson(res, "save failed: " + ex.Message); }
                return;
            }
            if (path == "/api/r74/results")
            {
                Write(res, "{\"ok\":true,\"results\":" + (ReadR74()?.ToJsonString() ?? "[]") + "}", "application/json; charset=utf-8");
                return;
            }
            if (path == "/api/ui/v1/frame") { Write(res, "{\"ok\":true,\"frame\":\"" + _adapter.FrameHex() + "\"}", "application/json; charset=utf-8"); return; }
            if (path == "/api/ui/v1/command")
            {
                if (req.HttpMethod != "POST") { Fail(res, 405, "POST only"); return; }
                if (!RateOk(80)) { Fail(res, 429, "too many"); return; }
                HandleCommand(req, res);
                return;
            }
            // 兼容旧诊断页端点（只读为主）
            if (path == "/api/state") { Write(res, LegacyState(), "application/json; charset=utf-8"); return; }
            if (path == "/api/diag") { Write(res, LegacyDiag(), "application/json; charset=utf-8"); return; }
            if (path == "/api/light" && req.HttpMethod == "POST") { HandleLegacyLight(req, res); return; }
            Fail(res, 404, "not found");
        }

        static void HandleCommand(HttpListenerRequest req, HttpListenerResponse res)
        {
            if (req.ContentType == null || !req.ContentType.StartsWith("application/json")) { FailJson(res, "Content-Type 必须是 application/json"); return; }
            string body = ReadBody(req, 64 * 1024);
            if (body == null) { FailJson(res, "请求过大"); return; }
            try
            {
                var root = JsonNode.Parse(body) as JsonObject;
                if (root == null) { FailJson(res, "命令必须是 JSON 对象"); return; }
                foreach (var kv in root)
                    if (kv.Key != "kind" && kv.Key != "patch" && kv.Key != "id" && kv.Key != "name" && kv.Key != "settings" && kv.Key != "strip")
                    { FailJson(res, "未知字段：" + kv.Key); return; }
                string kind = root["kind"]?.GetValue<string>();
                if (string.IsNullOrEmpty(kind)) { FailJson(res, "缺少 kind"); return; }

                UiAdapter.Result r;
                switch (kind)
                {
                    case "patch":
                    {
                        var patch = root["patch"] as JsonObject;
                        if (patch == null) { FailJson(res, "patch 必须是对象"); return; }
                        foreach (var kv in patch)
                            if (Array.IndexOf(new[] { "on", "brightness", "speed", "effect", "color", "perKey", "clearPerKey" }, kv.Key) < 0)
                            { FailJson(res, "未知 patch 字段：" + kv.Key); return; }
                        r = _adapter.Patch(patch);
                        break;
                    }
                    case "strip":
                    {
                        var strip = root["strip"] as JsonObject;
                        if (strip == null) { FailJson(res, "strip 必须是对象"); return; }
                        foreach (var kv in strip)
                            if (Array.IndexOf(new[] { "enabled", "color", "brightness", "speed", "effect", "perLed", "clearPerLed", "restoreFirmware" }, kv.Key) < 0)
                            { FailJson(res, "未知 strip 字段：" + kv.Key); return; }
                        r = _adapter.PatchStrip(strip);
                        break;
                    }
                    case "release": r = _adapter.Release(); break;
                    case "save":
                    {
                        string id = root["id"]?.GetValue<string>();
                        string name = root["name"]?.GetValue<string>();
                        var settings = root["settings"] as JsonObject;
                        r = _adapter.SavePreset(id, name, settings ?? new JsonObject());
                        break;
                    }
                    case "delete": r = _adapter.DeletePreset(root["id"]?.GetValue<string>()); break;
                    default: FailJson(res, "未知 kind：" + kind); return;
                }
                if (!r.Ok) { FailJson(res, r.Error); return; }
                Write(res, OkState(), "application/json; charset=utf-8");
            }
            catch (Exception ex) { FailJson(res, "命令解析失败：" + ex.Message); }
        }

        static readonly object _r74Lock = new object();
        static string R74Path = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "F75Atelier", "r74-results.json");

        static JsonArray ReadR74()
        {
            try
            {
                if (!File.Exists(R74Path)) return new JsonArray();
                return JsonNode.Parse(File.ReadAllText(R74Path)) as JsonArray ?? new JsonArray();
            }
            catch (Exception) { return new JsonArray(); }
        }

        static string OkState()
        {
            return "{\"ok\":true,\"state\":" + _adapter.StateJson() + "}";
        }

        static string LegacyState()
        {
            bool online = _adapter.IsOnline;
            string link = _adapter.LinkName;
            string err = _adapter.LastError;
            var sb = new StringBuilder();
            sb.Append("{\"connected\":").Append(online ? "true" : "false");
            sb.Append(",\"link\":\"").Append(link == "wired" ? "USB 有线" : (link == "dongle" ? "2.4G 接收器" : "")).Append("\"");
            sb.Append(",\"receiverPresent\":").Append(link == "dongle" ? "true" : "false");
            sb.Append(",\"keyboardOnline\":").Append(online ? "true" : "false");
            sb.Append(",\"batteryVerified\":false,\"stripVerified\":false");
            sb.Append(",\"framesPushed\":").Append(_adapter.FramesPushed);
            sb.Append(",\"rfOnline\":").Append(_adapter.RfOnline ? "true" : "false");
            sb.Append(",\"pushError\":\"").Append(err).Append("\"}");
            return sb.ToString();
        }

        static string LegacyDiag()
        {
            var sb = new StringBuilder();
            sb.Append("{\"gate\":").Append(_gate == null ? "false" : "true");
            sb.Append(",\"device\":\"").Append(_adapter.LinkName).Append("\"");
            sb.Append(",\"online\":").Append(_adapter.IsOnline ? "true" : "false");
            sb.Append(",\"rfOnline\":").Append(_adapter.RfOnline ? "true" : "false");
            sb.Append(",\"error\":\"").Append(_adapter.LastError).Append("\"");
            sb.Append(",\"framesPushed\":").Append(_adapter.FramesPushed);
            sb.Append(",\"engineRunning\":").Append(_adapter.EngineRunning ? "true" : "false");
            sb.Append(",\"engineFrames\":").Append(_adapter.EngineFrames);
            sb.Append(",\"state\":").Append(_adapter.StateJson());
            sb.Append('}');
            return sb.ToString();
        }

        static void HandleLegacyLight(HttpListenerRequest req, HttpListenerResponse res)
        {
            string body = ReadBody(req, 256 * 1024);
            if (body == null) { Fail(res, 413, "too large"); return; }
            try
            {
                var root = JsonNode.Parse(body) as JsonObject;
                if (root == null) { Fail(res, 400, "bad json"); return; }
                string kind = root["kind"]?.GetValue<string>();
                var patch = new JsonObject();
                if (kind == "solid")
                {
                    patch["on"] = true; patch["effect"] = "solid";
                    patch["color"] = root["color"]?.GetValue<string>();
                    patch["clearPerKey"] = true;
                }
                else if (kind == "off") { patch["on"] = false; patch["clearPerKey"] = true; }
                else if (kind == "led")
                {
                    int led = root["led"]?.GetValue<int>() ?? -1;
                    string lc = root["color"]?.GetValue<string>() ?? "#ffffff";
                    var rr = _adapter.RawFrame(new[] { led }, lc, true);
                    if (!rr.Ok) { FailJson(res, rr.Error); return; }
                    Write(res, "{\"ok\":true,\"frames\":" + _adapter.FramesPushed + "}", "application/json");
                    return;
                }
                else if (kind == "raw")
                {
                    var ids = new List<int>();
                    var arr = root["leds"] as JsonArray;
                    if (arr != null) foreach (var it in arr) ids.Add(it.GetValue<int>());
                    var rr = _adapter.RawFrame(ids, root["color"]?.GetValue<string>() ?? "#ffffff", true);
                    if (!rr.Ok) { FailJson(res, rr.Error); return; }
                    Write(res, "{\"ok\":true,\"frames\":" + _adapter.FramesPushed + "}", "application/json");
                    return;
                }
                else if (kind == "mode")
                {
                    patch["on"] = true; patch["effect"] = root["mode"]?.GetValue<string>();
                    if (root["color"] != null) patch["color"] = root["color"].GetValue<string>();
                }
                else if (kind == "params")
                {
                    if (root["brightness"] != null) patch["brightness"] = root["brightness"].GetValue<int>();
                    if (root["speed"] != null) patch["speed"] = root["speed"].GetValue<int>();
                }
                var r = _adapter.Patch(patch);
                if (!r.Ok) { FailJson(res, r.Error); return; }
                Write(res, "{\"ok\":true,\"frames\":" + _adapter.FramesPushed + "}", "application/json");
            }
            catch (Exception ex) { FailJson(res, "bad json: " + ex.Message); }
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

        static void ServeFile(HttpListenerResponse res, string name, string type, bool injectToken)
        {
            try
            {
                string file = Path.Combine(_web, name);
                if (!File.Exists(file)) { Fail(res, 404, "missing " + name); return; }
                string body = File.ReadAllText(file);
                if (injectToken) body = body.Replace("__TOKEN__", _token);
                res.Headers["Cache-Control"] = "no-store";
                Write(res, body, type);
            }
            catch (Exception ex) { Fail(res, 500, ex.Message); }
        }

        static void Fail(HttpListenerResponse res, int code, string msg)
        {
            res.StatusCode = code;
            Write(res, msg, "text/plain; charset=utf-8");
        }

        static void FailJson(HttpListenerResponse res, string msg)
        {
            res.StatusCode = 400;
            Write(res, "{\"ok\":false,\"error\":\"" + (msg ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"}", "application/json; charset=utf-8");
        }

        static void Write(HttpListenerResponse res, string body, string type)
        {
            var bytes = Encoding.UTF8.GetBytes(body);
            res.ContentType = type;
            res.ContentLength64 = bytes.Length;
            res.OutputStream.Write(bytes, 0, bytes.Length);
            res.OutputStream.Close();
        }

        static void OpenPanel(string fragment = "")
        {
            if (_port == 0) return;
            Process.Start(new ProcessStartInfo("http://127.0.0.1:" + _port + "/?t=" + _token + fragment) { UseShellExecute = true });
        }

        static void Quit()
        {
            _running = false;
            Cleanup();
            Application.Exit();
        }

        static void Cleanup()
        {
            try { _adapter.Release(); } catch (Exception) { }
            try { _adapter.Shutdown(); } catch (Exception) { }
            try { lock (_sync) { if (_engine != null) _engine.Stop(); if (_device != null) _device.Dispose(); } } catch (Exception) { }
            try { if (_gate != null) _gate.Dispose(); } catch (Exception) { }
            try { if (_listener != null) _listener.Stop(); } catch (Exception) { }
            try { if (_flyout != null) _flyout.Dispose(); } catch (Exception) { }
            if (_icon != null) _icon.Visible = false;
        }
    }
}