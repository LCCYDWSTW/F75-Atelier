// F75.Tray — 主机端临时灯效（直推），不写任何持久化配置
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Threading;
using F75.Core;
using F75.Core.Protocol;

namespace F75.Tray
{
    public sealed class PreviewSession
    {
        public const int LedCount = 126;
        readonly List<byte[]> _frame = new List<byte[]>();
        readonly object _frameLock = new object();
        readonly Random _rnd = new Random(20261201);
        Thread _ticker;
        volatile bool _stop;
        F75Device _device;
        DirectEngine _engine;
        object _ioLock;

        // 诊断计数（供 /api/state 与 /api/diag 使用，不吞异常）
        public volatile int FramesPushed;
        public volatile int FramesFailed;
        public long LastPushTicks;
        public string LastError = "";
        public string LastSendKind = "";

        public bool Master = true;
        public string Mode = "solid";
        public string Color = "#62d3d9";
        public int Brightness = 6;
        public int Speed = 2;
        public int Fps = 30;

        double _phase;
        readonly double[] _twinkle = new double[LedCount];

        public PreviewSession()
        {
            for (int i = 0; i < LedCount; i++) _frame.Add(new byte[] { 0, 0, 0 });
        }

        public bool Attached { get { return _ioLock != null; } }
        public string AttachedLink { get { return _device == null ? "" : _device.Transport.Kind; } }

        public void Attach(F75Device device, DirectEngine engine, object ioLock)
        {
            _device = device;
            _engine = engine;
            _ioLock = ioLock;
            _stop = false;
            if (_ticker == null)
            {
                _ticker = new Thread(Tick) { IsBackground = true };
                _ticker.Start();
            }
        }

        public void Stop()
        {
            _stop = true;
            try { Fill(new byte[] { 0, 0, 0 }); Push(); } catch (Exception) { }
        }

        // ---------------------------------------------------------- 输入
        public void SetSolid(string hex) { Color = hex; Mode = "solid"; Master = true; Apply(); }

        public void SetSingle(int led, string hex)
        {
            var c = Parse(hex);
            lock (_frameLock)
            {
                for (int i = 0; i < LedCount; i++) _frame[i] = new byte[] { 0, 0, 0 };
                if (led >= 0 && led < LedCount) _frame[led] = c;
            }
            Mode = "manual";
            Master = true;
            Push();
        }

        public void SetFrameHex(string hex)
        {
            if (string.IsNullOrEmpty(hex) || hex.Length < LedCount * 6) return;
            lock (_frameLock)
            {
                for (int i = 0; i < LedCount; i++)
                {
                    _frame[i] = new byte[]
                    {
                        Convert.ToByte(hex.Substring(i * 6, 2), 16),
                        Convert.ToByte(hex.Substring(i * 6 + 2, 2), 16),
                        Convert.ToByte(hex.Substring(i * 6 + 4, 2), 16)
                    };
                }
            }
            Mode = "manual";
            Master = true;
            Push();
        }

        /// 颜色/亮度/速度/模式变化后重新生成静态帧并立即推送
        public void Apply()
        {
            if (Master && !IsDynamic(Mode))
            {
                if (Mode == "off") Fill(new byte[] { 0, 0, 0 });
                else Fill(Scale(Parse(Color), Brightness / 9.0));
            }
            Push();
        }

        void Fill(byte[] c)
        {
            lock (_frameLock)
            {
                for (int i = 0; i < LedCount; i++) _frame[i] = new byte[] { c[0], c[1], c[2] };
            }
        }

        public void Push()
        {
            Send(Build());
        }

        List<byte[]> Build()
        {
            lock (_frameLock) return new List<byte[]>(_frame);
        }

        // ---------------------------------------------------------- 渲染
        void Tick()
        {
            while (!_stop)
            {
                int interval = Math.Max(10, 1000 / Math.Max(1, Fps));
                Thread.Sleep(interval);
                try
                {
                    if (!Master)
                    {
                        // 关灯：停止直推，让键盘回到自身已保存灯效
                        if (_device != null && _device.Kind == LinkKind.Wired && _engine != null && _engine.Running)
                        {
                            lock (_ioLock) { _engine.Stop(); }
                        }
                        else if (_device != null && _device.Kind == LinkKind.Dongle)
                        {
                            Send(AllBlack());
                        }
                        continue;
                    }
                    if (IsDynamic(Mode))
                    {
                        double dt = interval / 1000.0;
                        _phase += dt * (0.35 + Speed * 0.25);
                        Send(Render());
                    }
                    else if (_device != null && _device.Kind == LinkKind.Dongle)
                    {
                        Send(Build());   // 无线需要持续保活；有线由 DirectEngine 自己循环
                    }
                }
                catch (Exception ex)
                {
                    FramesFailed++;
                    LastError = ex.GetType().Name + ": " + ex.Message;
                    Thread.Sleep(200);
                }
            }
        }

        static bool IsDynamic(string mode)
        {
            return mode == "breathe" || mode == "rainbow" || mode == "stars" || mode == "wave";
        }

        static List<byte[]> AllBlack()
        {
            var l = new List<byte[]>(LedCount);
            for (int i = 0; i < LedCount; i++) l.Add(new byte[] { 0, 0, 0 });
            return l;
        }

        List<byte[]> Render()
        {
            var c = Parse(Color);
            double k = Brightness / 9.0;
            var list = new List<byte[]>(LedCount);
            switch (Mode)
            {
                case "breathe":
                {
                    double b = 0.35 + 0.65 * (0.5 + 0.5 * Math.Sin(_phase * 2.2));
                    for (int i = 0; i < LedCount; i++) list.Add(Scale(c, k * b));
                    break;
                }
                case "rainbow":
                {
                    for (int i = 0; i < LedCount; i++)
                    {
                        int col = i / 6;
                        double h = (col / 15.0 + _phase * 0.12) % 1.0;
                        list.Add(Scale(Hsv(h, 1, 1), k));
                    }
                    break;
                }
                case "wave":
                {
                    for (int i = 0; i < LedCount; i++)
                    {
                        int col = i / 6;
                        double v = 0.15 + 0.85 * Math.Max(0, Math.Sin(_phase * 1.6 - col * 0.5));
                        list.Add(Scale(c, k * v));
                    }
                    break;
                }
                case "stars":
                {
                    for (int i = 0; i < LedCount; i++)
                    {
                        if (_rnd.NextDouble() < 0.04) _twinkle[i] = 1.0;
                        _twinkle[i] = Math.Max(0, _twinkle[i] - 0.06 - Speed * 0.01);
                        list.Add(Scale(c, k * (0.08 + 0.92 * _twinkle[i])));
                    }
                    break;
                }
                default:
                {
                    for (int i = 0; i < LedCount; i++) list.Add(Scale(c, k));
                    break;
                }
            }
            return list;
        }

        // ---------------------------------------------------------- 发送
        void Send(List<byte[]> frame)
        {
            if (_ioLock == null) { LastError = "not attached"; return; }
            try
            {
                lock (_ioLock)
                {
                    if (_device == null) { LastError = "no device"; return; }
                    if (_device.Kind == LinkKind.Wired && _engine != null)
                    {
                        if (!_engine.Running) _engine.Start();   // 首帧才启动，避免启动即压黑键盘
                        _engine.SetFrame(frame);
                        LastSendKind = "direct-0x08";
                    }
                    else if (_device.Kind == LinkKind.Dongle)
                    {
                        _device.Realtime(1, EncodeGroups(frame));
                        LastSendKind = "realtime-0x88";
                    }
                    else
                    {
                        LastError = "unsupported link";
                        return;
                    }
                    FramesPushed++;
                    LastPushTicks = DateTime.UtcNow.Ticks;
                    LastError = "";
                }
            }
            catch (Exception ex)
            {
                FramesFailed++;
                LastError = ex.GetType().Name + ": " + ex.Message;
            }
        }

        static byte[] EncodeGroups(List<byte[]> frame)
        {
            var groups = new Dictionary<int, List<byte>>();
            for (int i = 0; i < frame.Count; i++)
            {
                var c = frame[i];
                int key = (c[0] << 16) | (c[1] << 8) | c[2];
                if (key == 0) continue;
                if (!groups.ContainsKey(key)) groups[key] = new List<byte>();
                groups[key].Add((byte)i);
            }
            var outb = new List<byte>();
            foreach (var kv in groups)
            {
                var leds = kv.Value;
                if (outb.Count + 4 + leds.Count > 200) break;
                outb.Add((byte)((kv.Key >> 16) & 0xFF));
                outb.Add((byte)((kv.Key >> 8) & 0xFF));
                outb.Add((byte)(kv.Key & 0xFF));
                outb.Add((byte)leds.Count);
                outb.AddRange(leds);
            }
            if (outb.Count == 0) return new byte[] { 0, 0, 0 };
            return outb.ToArray();
        }

        // ---------------------------------------------------------- 工具
        public static byte[] Parse(string hex)
        {
            try
            {
                if (string.IsNullOrEmpty(hex)) return new byte[] { 255, 255, 255 };
                hex = hex.TrimStart('#');
                if (hex.Length != 6) return new byte[] { 255, 255, 255 };
                return new byte[]
                {
                    byte.Parse(hex.Substring(0, 2), NumberStyles.HexNumber),
                    byte.Parse(hex.Substring(2, 2), NumberStyles.HexNumber),
                    byte.Parse(hex.Substring(4, 2), NumberStyles.HexNumber)
                };
            }
            catch (Exception) { return new byte[] { 255, 255, 255 }; }
        }

        static byte[] Scale(byte[] c, double k)
        {
            k = Math.Max(0, Math.Min(1, k));
            return new byte[]
            {
                (byte)Math.Round(c[0] * k), (byte)Math.Round(c[1] * k), (byte)Math.Round(c[2] * k)
            };
        }

        static byte[] Hsv(double h, double s, double v)
        {
            h = ((h % 1) + 1) % 1;
            int i = (int)(h * 6);
            double f = h * 6 - i;
            double p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
            double r, g, b;
            switch (i % 6)
            {
                case 0: r = v; g = t; b = p; break;
                case 1: r = q; g = v; b = p; break;
                case 2: r = p; g = v; b = t; break;
                case 3: r = p; g = q; b = v; break;
                case 4: r = t; g = p; b = v; break;
                default: r = v; g = p; b = q; break;
            }
            return new byte[] { (byte)(r * 255), (byte)(g * 255), (byte)(b * 255) };
        }
    }
}