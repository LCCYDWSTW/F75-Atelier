// F75.Core — 传输层：有线（feature 报表）与 2.4G（20 字节分包）
using System;
using System.Collections.Generic;
using System.Threading;
using F75.Core.Protocol;

namespace F75.Core
{
    public interface ITransport : IDisposable
    {
        string Kind { get; }
        byte[] ReadLed();
        byte[] ReadColors();
        byte[] ReadPalette();
        byte[] ReadMatrix(int layer);
        void Direct(IList<byte[]> rgbPerLed);
        void Realtime(int sub, byte[] data);
        /// 写 128 字节灯光配置块（不含 0x0A 保存帧）；调用方负责授权与校验
        void WriteLed(byte[] block);
        bool? Online();
        int? Battery();
    }

    /// 有线：258A:010C，feature report 6，520 字节。地址字节 payload[3]=0x01。
    public sealed class WiredTransport : ITransport
    {
        readonly HidDevice _dev;
        public string Kind { get { return "USB 有线"; } }

        public WiredTransport(HidDevice dev) { _dev = dev; }

        byte[] Transfer(byte cmd, int size, byte[] data = null, int address = -1, byte sub = 0)
        {
            byte sel = address >= 0 ? (byte)address : BlockSelector.ForCommand(cmd);
            var req = WireFormat.BuildRequest(cmd, size, data, sel, sub);
            _dev.SetFeature(req);
            Thread.Sleep(150);       // 设备准备应答约需 100~150 ms
            for (int attempt = 0; attempt < 5; attempt++)
            {
                byte[] resp;
                try { resp = _dev.GetFeature(520, F75Proto.ReportId); }
                catch (InvalidOperationException) { Thread.Sleep(100); continue; }
                var reply = WireFormat.Parse(resp, cmd);
                if (reply.Ok) return reply.Data;
                Thread.Sleep(100);
            }
            throw new TimeoutException("有线应答超时 cmd=0x" + cmd.ToString("x2"));
        }

        public byte[] ReadLed() { return Transfer(F75Proto.WReadLed, 128); }
        public byte[] ReadColors() { return Transfer(F75Proto.WReadColors, 378); }
        public byte[] ReadMatrix(int layer) { return Transfer(F75Proto.WReadMatrix, 512, null, -1, (byte)layer); }

        /// 调色板：连续三次一致才算可信（写入后短时间会返回随机数据）。
        public byte[] ReadPalette()
        {
            byte[] first = Transfer(F75Proto.WReadPalette, 512);
            for (int i = 0; i < 2; i++)
            {
                Thread.Sleep(120);
                var again = Transfer(F75Proto.WReadPalette, 512);
                if (!Same(first, again)) throw new InvalidOperationException("调色板读取不稳定，本次视为不可用");
            }
            return first;
        }

        public void Direct(IList<byte[]> rgbPerLed)
        {
            var req = new byte[520];
            req[0] = F75Proto.ReportId;
            req[1] = F75Proto.WDirect;
            req[4] = 0x01;
            req[6] = 0x7A;
            req[7] = 0x01;
            int n = Math.Min(rgbPerLed.Count, 126);
            for (int i = 0; i < n; i++)
            {
                req[8 + i * 3] = rgbPerLed[i][0];
                req[9 + i * 3] = rgbPerLed[i][1];
                req[10 + i * 3] = rgbPerLed[i][2];
            }
            _dev.SetFeature(req);
        }

        public void WriteLed(byte[] block)
        {
            if (block == null || block.Length != 128) throw new ArgumentException("灯光块必须 128 字节");
            Transfer(F75Proto.WWriteLed, block.Length, block, 0x01);
        }

        public void Realtime(int sub, byte[] data) { throw new NotSupportedException("有线通道没有实时流通道"); }
        public bool? Online() { return true; }
        public int? Battery() { return null; }

        static bool Same(byte[] a, byte[] b)
        {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
            return true;
        }

        public void Dispose() { _dev.Dispose(); }
    }

    /// 2.4G：3554:FA09，report 0x13，20 字节帧，14 字节分片，末字节校验和。
    public sealed class DongleTransport : ITransport
    {
        readonly HidDevice _dev;
        readonly List<byte[]> _queue = new List<byte[]>();
        readonly object _lock = new object();
        readonly Thread _reader;
        volatile bool _running = true;

        public string Kind { get { return "2.4G 接收器"; } }

        public DongleTransport(HidDevice dev)
        {
            _dev = dev;
            _reader = new Thread(ReadLoop) { IsBackground = true };
            _reader.Start();
            Thread.Sleep(100);
        }

        void ReadLoop()
        {
            while (_running)
            {
                try
                {
                    var data = _dev.Read(20, 500);
                    if (data != null && data.Length >= 19)
                    {
                        lock (_lock) { _queue.Add(data); if (_queue.Count > 256) _queue.RemoveAt(0); }
                    }
                }
                catch (Exception) { Thread.Sleep(50); }
            }
        }

        byte[] Take(byte cmd, int timeoutMs)
        {
            int waited = 0;
            while (waited < timeoutMs)
            {
                lock (_lock)
                {
                    for (int i = 0; i < _queue.Count; i++)
                    {
                        if ((_queue[i][1] & 0x7F) == cmd) { var r = _queue[i]; _queue.RemoveAt(i); return r; }
                    }
                }
                Thread.Sleep(4); waited += 4;
            }
            return null;
        }

        bool Send(byte[] packet)
        {
            try { _dev.Write(packet, 800); return true; }
            catch (Exception) { return false; }
        }

        byte[] Read(byte cmd, int sub = 0, int tries = 3, int totalTimeoutMs = 3000)
        {
            var deadline = Environment.TickCount + totalTimeoutMs;
            for (int t = 0; t < tries; t++)
            {
                if (Environment.TickCount > deadline) break;
                lock (_lock) _queue.Clear();
                Send(Packet.Build(cmd, 1, 0, sub, null));
                var parts = new SortedDictionary<int, byte[]>();
                int total = -1;
                for (int i = 0; i < 200; i++)
                {
                    if (Environment.TickCount > deadline) break;
                    var r = Take(cmd, 400);
                    if (r == null) break;
                    int n = r[2] & 0x7F;
                    int idx = r[3];
                    int len = Math.Min(r[4] & 0x0F, F75Proto.DongleChunk);
                    if (n <= 0 || n > 64) break;
                    if (total < 0) total = n;
                    var chunk = new byte[len];
                    Array.Copy(r, 5, chunk, 0, len);
                    parts[idx] = chunk;
                    if (parts.Count >= total)
                    {
                        var all = new List<byte>();
                        for (int k = 0; k < total; k++) if (parts.ContainsKey(k)) all.AddRange(parts[k]);
                        return all.ToArray();
                    }
                }
                Thread.Sleep(100);
            }
            throw new TimeoutException("2.4G 读取超时 cmd=0x" + cmd.ToString("x2"));
        }

        public byte[] ReadLed() { return Read(F75Proto.DReadLed); }
        public byte[] ReadColors() { return Read(F75Proto.DReadColors); }
        public byte[] ReadPalette() { return Read(F75Proto.DReadPalette); }
        public byte[] ReadMatrix(int layer) { return Read(F75Proto.DReadMatrix, layer); }

        public bool? Online()
        {
            try { var b = Read(F75Proto.DOnline, 0, 2); return b.Length > 0 && b[0] == 1; }
            catch (TimeoutException) { return false; }
        }

        public int? Battery()
        {
            try { var b = Read(F75Proto.DBattery, 0, 2); return (b.Length > 0 && b[0] <= 100) ? b[0] : (int?)null; }
            catch (TimeoutException) { return null; }
        }

        public void Realtime(int sub, byte[] data)
        {
            int total = Math.Max(1, (data.Length + 13) / 14);
            for (int i = 0; i < total; i++)
            {
                int len = Math.Min(14, data.Length - i * 14);
                var chunk = new byte[Math.Max(0, len)];
                if (len > 0) Array.Copy(data, i * 14, chunk, 0, len);
                Send(Packet.Build(F75Proto.DRealtime, (byte)total, (byte)i, sub, chunk));
                Thread.Sleep(8);
            }
        }

        public void WriteLed(byte[] block)
        {
            if (block == null || block.Length != 128) throw new ArgumentException("灯光块必须 128 字节");
            int total = (block.Length + F75Proto.DongleChunk - 1) / F75Proto.DongleChunk;
            for (int i = 0; i < total; i++)
            {
                int len = Math.Min(F75Proto.DongleChunk, block.Length - i * F75Proto.DongleChunk);
                var chunk = new byte[len];
                Array.Copy(block, i * F75Proto.DongleChunk, chunk, 0, len);
                bool ack = false;
                for (int t = 0; t < 4 && !ack; t++)
                {
                    Send(Packet.Build(F75Proto.DWriteLed, (byte)total, (byte)i, 0, chunk));
                    var r = Take(F75Proto.DWriteLed, 800);
                    if (r != null && !((r[2] & 0x80) != 0) && r[3] == i) ack = true;
                }
                if (!ack) throw new TimeoutException("2.4G 写块未被确认 idx=" + i);
                Thread.Sleep(10);
            }
            // 不发送 0x0A 保存帧
        }

        public void Direct(IList<byte[]> rgbPerLed) { throw new NotSupportedException("2.4G 请用实时流 0x88"); }

        public void Dispose()
        {
            _running = false;
            _dev.Dispose();
        }
    }
}