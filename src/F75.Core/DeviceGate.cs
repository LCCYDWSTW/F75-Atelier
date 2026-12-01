// F75.Core — 设备互斥与状态快照
using System;
using System.Threading;

namespace F75.Core
{
    /// 跨进程设备互斥：同一时刻只允许一个进程真正控制键盘。
    public sealed class DeviceGate : IDisposable
    {
        const string MutexName = @"Global\F75Atelier.Device";
        Mutex _mutex;
        bool _held;

        public bool Acquire(int timeoutMs = 1500)
        {
            try
            {
                _mutex = new Mutex(false, MutexName);
                _held = _mutex.WaitOne(timeoutMs);
                return _held;
            }
            catch (AbandonedMutexException)
            {
                _held = true;
                return true;
            }
            catch (Exception)
            {
                return false;
            }
        }

        public void Dispose()
        {
            try
            {
                if (_held && _mutex != null) _mutex.ReleaseMutex();
            }
            catch (Exception) { }
            try { if (_mutex != null) _mutex.Dispose(); } catch (Exception) { }
            _held = false;
            _mutex = null;
        }
    }

    /// 状态快照：HTTP 请求只读缓存，不直接碰硬件。
    public sealed class StateSnapshot
    {
        public bool Connected;
        public string Link;
        public int Mode = -1;
        public string ModeName = "";
        public int Brightness = -1;
        public int Speed = -1;
        public int Knob = -1;
        public string Sleep = "";
        public string Error = "";
        public DateTime TakenAt = DateTime.MinValue;

        public string ToJson()
        {
            var sb = new System.Text.StringBuilder();
            sb.Append("{\"connected\":").Append(Connected ? "true" : "false");
            sb.Append(",\"link\":\"").Append(Esc(Link)).Append("\"");
            sb.Append(",\"stale\":").Append((DateTime.UtcNow - TakenAt).TotalSeconds > 5 ? "true" : "false");
            if (Mode >= 0) sb.Append(",\"mode\":").Append(Mode);
            if (ModeName != "") sb.Append(",\"modeName\":\"").Append(Esc(ModeName)).Append("\"");
            if (Brightness >= 0) sb.Append(",\"brightness\":").Append(Brightness);
            if (Speed >= 0) sb.Append(",\"speed\":").Append(Speed);
            if (Knob >= 0) sb.Append(",\"knob\":").Append(Knob);
            if (Sleep != "") sb.Append(",\"sleep\":\"").Append(Esc(Sleep)).Append("\"");
            if (Error != "") sb.Append(",\"error\":\"").Append(Esc(Error)).Append("\"");
            sb.Append("}");
            return sb.ToString();
        }

        static string Esc(string s)
        {
            return (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"");
        }
    }
}
