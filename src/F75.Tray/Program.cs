// F75.Tray — 原生托盘 + 本地网页（阶段 2 骨架）
// 只绑 127.0.0.1；启动生成一次性 token；预览走直推，不写配置。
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
        static F75Device _device;
        static DirectEngine _engine;
        static readonly object _sync = new object();
        static string _lastError = "";

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _token = Guid.NewGuid().ToString("N").Substring(0, 16);
            int port = StartWeb();
            try
            {
                File.WriteAllText(Path.Combine(Path.GetTempPath(), "f75-tray-url.txt"),
                    "http://127.0.0.1:" + port + "/?t=" + _token);
            }
            catch (Exception) { }
            var menu = new ContextMenuStrip();
            menu.Items.Add("打开控制面板", null, (s, e) => OpenBrowser(port));
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("连接键盘", null, (s, e) => Connect());
            menu.Items.Add("关闭灯光预览", null, (s, e) => PreviewOff());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出", null, (s, e) => Quit());

            _icon = new NotifyIcon
            {
                Icon = SystemIcons.Application,
                Text = "F75 Atelier（本地）",
                Visible = true,
                ContextMenuStrip = menu
            };
            _icon.DoubleClick += (s, e) => OpenBrowser(port);

            Connect();
            Application.ApplicationExit += (s, e) => Cleanup();
            Application.Run();
        }

        static void Connect()
        {
            try
            {
                lock (_sync)
                {
                    if (_engine != null) { _engine.Stop(); _engine = null; }
                    if (_device != null) { _device.Dispose(); _device = null; }
                    _device = F75Device.Connect();
                    _lastError = "";
                    if (_device.Kind == LinkKind.Wired)
                    {
                        _engine = _device.NewDirect();
                        _engine.Start();
                    }
                    _icon.Text = "F75 Atelier · " + _device.Transport.Kind;
                }
            }
            catch (Exception ex)
            {
                _lastError = ex.Message;
                _icon.Text = "F75 Atelier · 未连接";
            }
        }

        static void PreviewOff()
        {
            lock (_sync)
            {
                if (_engine != null) _engine.SetOnly(-1, 0, 0, 0);
                else if (_device != null)
                {
                    try { _device.Realtime(2, new byte[] { 0, 0, 0 }); } catch (Exception) { }
                }
            }
        }

        static int StartWeb()
        {
            int port = 18000 + new Random().Next(1000);
            _listener = new HttpListener();
            _listener.Prefixes.Add("http://127.0.0.1:" + port + "/");
            try { _listener.Start(); }
            catch (Exception) { port = 0; }
            if (port == 0) return 0;
            _web = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "wwwroot");
            var t = new Thread(Loop) { IsBackground = true };
            t.Start();
            return port;
        }

        static void Loop()
        {
            while (_listener != null && _listener.IsListening)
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
            string path = req.Url.AbsolutePath;
            string token = req.QueryString["t"];

            if (path == "/" || path == "/index.html")
            {
                string file = Path.Combine(_web, "index.html");
                if (!File.Exists(file)) { Write(res, "缺少 wwwroot/index.html", "text/plain"); return; }
                Write(res, File.ReadAllText(file).Replace("__TOKEN__", _token), "text/html; charset=utf-8");
                return;
            }
            if (token != _token) { res.StatusCode = 403; Write(res, "bad token", "text/plain"); return; }

            if (path == "/api/state") { Write(res, StateJson(), "application/json; charset=utf-8"); return; }
            if (path == "/api/preview")
            {
                var color = req.QueryString["c"] ?? "ffffff";
                int led = int.TryParse(req.QueryString["led"] ?? "-1", out int l) ? l : -1;
                Preview(color, led);
                Write(res, "{\"ok\":true}", "application/json");
                return;
            }
            if (path == "/api/off") { PreviewOff(); Write(res, "{\"ok\":true}", "application/json"); return; }
            res.StatusCode = 404;
            Write(res, "not found", "text/plain");
        }

        static void Write(HttpListenerResponse res, string body, string type)
        {
            var bytes = Encoding.UTF8.GetBytes(body);
            res.ContentType = type;
            res.ContentLength64 = bytes.Length;
            res.OutputStream.Write(bytes, 0, bytes.Length);
            res.OutputStream.Close();
        }

        static string StateJson()
        {
            lock (_sync)
            {
                if (_device == null) return "{\"connected\":false,\"error\":\"" + Escape(_lastError) + "\"}";
                var sb = new StringBuilder();
                sb.Append("{\"connected\":true,\"link\":\"" + _device.Transport.Kind + "\"");
                try
                {
                    var led = _device.ReadLed();
                    sb.Append(",\"mode\":" + led.Mode);
                    sb.Append(",\"modeName\":\"" + Escape(led.ModeName) + "\"");
                    sb.Append(",\"brightness\":" + led.Brightness(led.Mode));
                    sb.Append(",\"speed\":" + led.SpeedValue(led.Mode));
                    sb.Append(",\"knob\":" + led.Knob);
                    sb.Append(",\"sleep\":\"" + Escape(led.SleepText) + "\"");
                }
                catch (Exception ex) { sb.Append(",\"readError\":\"" + Escape(ex.Message) + "\""); }
                sb.Append("}");
                return sb.ToString();
            }
        }

        static void Preview(string hex, int led)
        {
            if (hex.Length != 6) return;
            byte r = Convert.ToByte(hex.Substring(0, 2), 16);
            byte g = Convert.ToByte(hex.Substring(2, 2), 16);
            byte b = Convert.ToByte(hex.Substring(4, 2), 16);
            lock (_sync)
            {
                if (_device == null) return;
                if (_engine != null) { if (led >= 0) _engine.SetOnly(led, r, g, b); else _engine.SetAll(r, g, b); }
                else _device.Realtime(2, new byte[] { r, g, b });
            }
        }

        static string Escape(string s)
        {
            if (s == null) return "";
            return s.Replace("\\", "\\\\").Replace("\"", "\\\"");
        }

        static void OpenBrowser(int port)
        {
            if (port == 0) return;
            Process.Start(new ProcessStartInfo("http://127.0.0.1:" + port + "/?t=" + _token) { UseShellExecute = true });
        }

        static void Cleanup()
        {
            try { lock (_sync) { if (_engine != null) _engine.Stop(); if (_device != null) _device.Dispose(); } } catch (Exception) { }
            try { if (_listener != null) _listener.Stop(); } catch (Exception) { }
            if (_icon != null) _icon.Visible = false;
        }

        static void Quit() { Cleanup(); Application.Exit(); }
    }
}