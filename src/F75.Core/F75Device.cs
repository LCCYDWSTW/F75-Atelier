// F75.Core — 设备门面：发现、握手、状态读取、直推保活
using System;
using System.Collections.Generic;
using System.Threading;
using F75.Core.Protocol;

namespace F75.Core
{
    public enum LinkKind { None, Wired, Dongle }

    public sealed class DirectEngine
    {
        readonly F75Device _dev;
        readonly object _sync;
        Thread _thread;
        volatile bool _running;
        readonly List<byte[]> _frame = new List<byte[]>();
        public int FramesSent;

        public DirectEngine(F75Device dev, object sync)
        {
            _dev = dev; _sync = sync;
            for (int i = 0; i < 126; i++) _frame.Add(new byte[] { 0, 0, 0 });
            _thread = new Thread(Loop) { IsBackground = true };
        }

        void Loop()
        {
            while (_running)
            {
                try
                {
                    lock (_sync) { _dev.Transport.Direct(_frame); }
                    FramesSent++;
                }
                catch (Exception) { Thread.Sleep(30); }
                Thread.Sleep(15);
            }
        }

        public bool Running { get { return _running; } }

        /// 幂等启动：只有首帧需要真正开线程
        public void Start()
        {
            if (_running) return;
            _running = true;
            if (_thread.ThreadState == ThreadState.Unstarted) { _thread.Start(); return; }
            // 线程已结束过一次：重启一个新实例
            var t = new Thread(Loop) { IsBackground = true };
            t.Start();
        }

        public void SetOnly(int led, byte r, byte g, byte b)
        {
            var f = new List<byte[]>(126);
            for (int i = 0; i < 126; i++) f.Add(new byte[] { 0, 0, 0 });
            if (led >= 0 && led < 126) f[led] = new byte[] { r, g, b };
            Replace(f);
        }

        public void SetAll(byte r, byte g, byte b)
        {
            var f = new List<byte[]>(126);
            for (int i = 0; i < 126; i++) f.Add(new byte[] { r, g, b });
            Replace(f);
        }

        public void SetFrame(IList<byte[]> frame) { Replace(frame); }

        void Replace(IList<byte[]> frame)
        {
            lock (_sync)
            {
                _frame.Clear();
                for (int i = 0; i < 126; i++)
                    _frame.Add(i < frame.Count ? frame[i] : new byte[] { 0, 0, 0 });
            }
        }

        public void Stop() { _running = false; }
    }

    public sealed class F75Device : IDisposable
    {
        public ITransport Transport { get; private set; }
        public LinkKind Kind { get; private set; }
        public string Product { get; private set; }
        public int? ModelCode { get; private set; }
        public int? Battery { get; private set; }

        readonly object _sync = new object();
        public object Sync { get { return _sync; } }

        public static List<string> Discover()
        {
            var list = new List<string>();
            foreach (var d in HidEnumerator.List())
            {
                if (d.VendorId == F75Proto.WiredVid && d.ProductId == F75Proto.WiredPid && d.FeatureLength >= 519)
                    list.Add("wired|" + d.Path);
                if (d.VendorId == F75Proto.DongleVid && d.ProductId == F75Proto.DonglePid && d.UsagePage == 0xFF02)
                    list.Add("dongle|" + d.Path);
            }
            return list;
        }

        public static F75Device Connect(LinkKind prefer = LinkKind.None)
        {
            var found = Discover();
            var order = new List<LinkKind>();
            if (prefer != LinkKind.None) order.Add(prefer);
            if (prefer != LinkKind.Wired) order.Add(LinkKind.Wired);
            if (prefer != LinkKind.Dongle) order.Add(LinkKind.Dongle);

            Exception last = null;
            foreach (var kind in order)
            {
                string prefix = kind == LinkKind.Wired ? "wired|" : "dongle|";
                foreach (var item in found)
                {
                    if (!item.StartsWith(prefix)) continue;
                    string path = item.Substring(prefix.Length);
                    HidDevice hid = null;
                    try
                    {
                        hid = new HidDevice(path);
                        var device = new F75Device();
                        device.Product = path;
                        if (kind == LinkKind.Wired)
                        {
                            device.Transport = new WiredTransport(hid);
                            device.Kind = LinkKind.Wired;
                            try { device.ModelCode = device.ReadModelCode(); } catch (Exception) { }
                        }
                        else
                        {
                            device.Transport = new DongleTransport(hid);
                            device.Kind = LinkKind.Dongle;
                        }
                        device.Battery = device.Transport.Battery();
                        return device;
                    }
                    catch (Exception ex)
                    {
                        last = ex;
                        if (hid != null) hid.Dispose();
                    }
                }
            }
            throw new InvalidOperationException("未找到可用的 F75 设备" + (last == null ? "" : "：" + last.Message));
        }

        /// 有线型号码查询：06 82 01 00 01 00 06 → 应答第 13 字节（AULA F75 = 0xCD）
        public int? ReadModelCode()
        {
            var req = new byte[520];
            req[0] = 0x06;
            req[1] = 0x82;
            req[2] = 0x01;
            req[4] = 0x01;
            req[6] = 0x06;
            var hid = GetHid();
            if (hid == null) return null;
            hid.SetFeature(req);
            Thread.Sleep(150);
            for (int i = 0; i < 5; i++)
            {
                try
                {
                    var resp = hid.GetFeature(520, 0x06);
                    if (resp[1] == 0x82) return resp[13];
                }
                catch (Exception) { }
                Thread.Sleep(100);
            }
            return null;
        }

        HidDevice GetHid()
        {
            var t = Transport as WiredTransport;
            if (t == null) return null;
            var field = typeof(WiredTransport).GetField("_dev",
                System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            return field == null ? null : (HidDevice)field.GetValue(t);
        }

        public LedBlock ReadLed() { lock (_sync) return new LedBlock(Transport.ReadLed()); }

        /// 生成状态快照（供 UI/HTTP 缓存）。离线或超时不抛异常，只记录到 Error。
        public StateSnapshot Snapshot(int timeoutMs = 2500)
        {
            var s = new StateSnapshot { TakenAt = DateTime.UtcNow, Connected = true, Link = Transport.Kind };
            try
            {
                if (Kind == LinkKind.Dongle && Online() == false)
                {
                    s.Error = "键盘在 2.4G 上休眠（按任意键唤醒）";
                    return s;
                }
                var led = ReadLed();
                s.Mode = led.Mode;
                s.ModeName = led.ModeName;
                s.Brightness = led.Brightness(led.Mode);
                s.Speed = led.SpeedValue(led.Mode);
                s.Knob = led.Knob;
                s.Sleep = led.SleepText;
            }
            catch (Exception ex)
            {
                s.Error = ex.Message;
            }
            return s;
        }
        public byte[] ReadColors() { lock (_sync) return Transport.ReadColors(); }
        public byte[] ReadPalette() { lock (_sync) return Transport.ReadPalette(); }
        public bool? Online() { lock (_sync) return Transport.Online(); }

        public DirectEngine NewDirect() { return new DirectEngine(this, _sync); }

        public void Realtime(int sub, byte[] data) { lock (_sync) Transport.Realtime(sub, data); }

        public void Dispose()
        {
            if (Transport != null) Transport.Dispose();
        }
    }
}