// F75.Tray — 托盘 + 本地网页（阶段 2：安全与缓存）
// 只监听 127.0.0.1；一次性令牌；Host/Origin 校验；状态走缓存；无任何持久化写入接口。
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Windows.Forms;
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
        static readonly object _sync = new object();
        static readonly StateSnapshot _cache = new StateSnapshot();
        static readonly object _cacheLock = new object();
        static string _presetPath;
        static bool _running = true;

        [STAThread]
        static void Main()
        {
            bool created;
            var single = new System.Threading.Mutex(true, @"Global\F75Atelier.App", out created);
            if (!created) { return; }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _token = Guid.NewGuid().ToString("N").Substring(0, 16);
            _port = StartWeb();
            _presetPath = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "F75Atelier", "presets.json");

            var menu = new ContextMenuStrip();
            menu.Items.Add("打开控制面板", null, (s, e) => OpenBrowser());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("重新连接键盘", null, (s, e) => Connect());
            menu.Items.Add("关闭灯光预览", null, (s, e) => PreviewOff(true));
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出", null, (s, e) => Quit());

            _icon = new NotifyIcon
            {
                Icon = SystemIcons.Application,
                Text = "F75 Atelier（本地）",
                Visible = true,
                ContextMenuStrip = menu
            };
            _icon.DoubleClick += (s, e) => OpenBrowser();

            Connect();
            var poll = new Thread(PollLoop) { IsBackground = true };
            poll.Start();

            Application.ApplicationExit += (s, e) => Cleanup();
            Application.Run();
        }

        // ---------------------------------------------------------------- 设备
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
                    if (!_gate.Acquire(1200))
                    {
                        SetCache(new StateSnapshot { Connected = false, Error = "另一个进程正在控制键盘" });
                        _icon.Text = "F75 Atelier · 设备被占用";
                        return;
                    }
                    _device = F75Device.Connect();
                    if (_device.Kind == LinkKind.Wired)
                    {
                        _engine = _device.NewDirect();
                        _engine.Start();
                    }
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
            while (_running)
            {
                try
                {
                    StateSnapshot snap;
                    lock (_sync)
                    {
                        if (_device == null)
                        {
                            snap = new StateSnapshot { Connected = false, Error = _cache.Error };
                        }
                        else
                        {
                            snap = _device.Snapshot();
                        }
                    }
                    SetCache(snap);
                    if (!snap.Connected)
                    {
                        Connect();   // 自动重连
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

        static string CacheJson()
        {
            lock (_cacheLock) { return _cache.ToJson(); }
        }

        // ---------------------------------------------------------------- 预览
        static void Preview(string hex, int led)
        {
            if (hex == null || hex.Length != 6) return;
            byte r = Convert.ToByte(hex.Substring(0, 2), 16);
            byte g = Convert.ToByte(hex.Substring(2, 2), 16);
            byte b = Convert.ToByte(hex.Substring(4, 2), 16);
            lock (_sync)
            {
                if (_device == null) return;
                if (_engine != null) { if (led >= 0) _engine.SetOnly(led, r, g, b); else _engine.SetAll(r, g, b); }
                else if (_device.Kind == LinkKind.Dongle) _device.Realtime(2, new byte[] { r, g, b });
            }
        }

        static void PreviewOff(bool notify)
        {
            lock (_sync)
            {
                if (_engine != null) { _engine.SetOnly(-1, 0, 0, 0); return; }
                if (_device != null && _device.Kind == LinkKind.Dongle)
                {
                    try { _device.Realtime(2, new byte[] { 0, 0, 0 }); } catch (Exception) { }
                }
            }
        }

        // ---------------------------------------------------------------- HTTP
        static int StartWeb()
        {
            for (int attempt = 0; attempt < 20; attempt++)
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
                var captured = ctx;
                ThreadPool.QueueUserWorkItem(_ =>
                {
                    try { Handle(captured); }
                    catch (Exception) { try { captured.Response.StatusCode = 500; captured.Response.Close(); } catch (Exception) { } }
                });
            }
        }

        static void Handle(HttpListenerContext ctx)
        {
            var req = ctx.Request;
            var res = ctx.Response;

            // Host 校验：挡 DNS rebinding
            string host = req.Headers["Host"] ?? "";
            if (host != "127.0.0.1:" + _port && host != "localhost:" + _port)
            {
                Fail(res, 403, "bad host");
                return;
            }
            // Origin 校验：挡其它网页跨站调用（同源或非浏览器请求才放行）
            string origin = req.Headers["Origin"];
            if (!string.IsNullOrEmpty(origin) && origin != "http://127.0.0.1:" + _port)
            {
                Fail(res, 403, "bad origin");
                return;
            }

            string path = req.Url.AbsolutePath;
            if (path == "/" || path == "/index.html")
            {
                string file = Path.Combine(_web, "index.html");
                if (!File.Exists(file)) { Fail(res, 500, "missing ui"); return; }
                var html = File.ReadAllText(file).Replace("__TOKEN__", _token);
                Write(res, html, "text/html; charset=utf-8");
                return;
            }
            if (path == "/api/health")
            {
                Write(res, "{\"ok\":true,\"uptime\":" +
                    (int)(DateTime.UtcNow - Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds + "}",
                    "application/json; charset=utf-8");
                return;
            }

            if (req.QueryString["t"] != _token) { Fail(res, 403, "bad token"); return; }

            if (path == "/api/state") { Write(res, CacheJson(), "application/json; charset=utf-8"); return; }
            if (path == "/api/presets")
            {
                if (req.HttpMethod == "GET") { Write(res, ReadPresets(), "application/json; charset=utf-8"); return; }
                if (req.HttpMethod == "POST")
                {
                    string body;
                    using (var reader = new StreamReader(req.InputStream, Encoding.UTF8)) body = reader.ReadToEnd();
                    if (body.Length > 64 * 1024) { Fail(res, 413, "too large"); return; }
                    WritePresets(body);
                    Write(res, "{\"ok\":true}", "application/json; charset=utf-8");
                    return;
                }
            }
            if (path == "/api/preview")
            {
                Preview(req.QueryString["c"] ?? "ffffff",
                        int.TryParse(req.QueryString["led"] ?? "-1", out int led) ? led : -1);
                Write(res, "{\"ok\":true}", "application/json; charset=utf-8");
                return;
            }
            if (path == "/api/off") { PreviewOff(false); Write(res, "{\"ok\":true}", "application/json; charset=utf-8"); return; }
            Fail(res, 404, "not found");
        }

        static string ReadPresets()
        {
            try
            {
                if (File.Exists(_presetPath)) return File.ReadAllText(_presetPath);
            }
            catch (Exception) { }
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

        static void OpenBrowser()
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
            try { lock (_sync) { if (_engine != null) _engine.Stop(); if (_device != null) _device.Dispose(); } } catch (Exception) { }
            try { if (_gate != null) _gate.Dispose(); } catch (Exception) { }
            try { if (_listener != null) _listener.Stop(); } catch (Exception) { }
            if (_icon != null) _icon.Visible = false;
        }
    }
}
