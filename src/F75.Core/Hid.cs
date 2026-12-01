// F75.Core — HID 枚举与设备访问
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading;
using F75.Core.Native;

namespace F75.Core
{
    public sealed class HidInterfaceInfo
    {
        public string Path;
        public string Product;
        public ushort VendorId, ProductId, Version;
        public ushort UsagePage, Usage;
        public int InLength, OutLength, FeatureLength;

        public override string ToString()
        {
            return string.Format("{0:x4}:{1:x4} up={2:x4}/{3:x4} in={4} out={5} feat={6} {7}",
                VendorId, ProductId, UsagePage, Usage, InLength, OutLength, FeatureLength, Product);
        }
    }

    public static class HidEnumerator
    {
        static readonly Win32.GUID HidGuid = new Win32.GUID
        {
            Data1 = 0x4D1E55B2,
            Data2 = 0xF16F,
            Data3 = 0x11CF,
            Data4 = new byte[] { 0x88, 0xCB, 0x00, 0x11, 0x11, 0x00, 0x00, 0x30 }
        };

        public static List<HidInterfaceInfo> List()
        {
            var result = new List<HidInterfaceInfo>();
            var guid = HidGuid;
            var set = Win32.SetupDiGetClassDevs(ref guid, IntPtr.Zero, IntPtr.Zero,
                Win32.DIGCF_PRESENT | Win32.DIGCF_DEVICEINTERFACE);
            if (set == IntPtr.Zero || set == new IntPtr(-1)) return result;

            try
            {
                uint index = 0;
                var did = new Win32.SP_DEVICE_INTERFACE_DATA();
                did.cbSize = Marshal.SizeOf(typeof(Win32.SP_DEVICE_INTERFACE_DATA));

                while (Win32.SetupDiEnumDeviceInterfaces(set, IntPtr.Zero, ref guid, index, ref did))
                {
                    index++;
                    int required = 0;
                    Win32.SetupDiGetDeviceInterfaceDetail(set, ref did, IntPtr.Zero, 0, ref required, IntPtr.Zero);
                    if (required <= 0) continue;

                    IntPtr detail = Marshal.AllocHGlobal(required);
                    try
                    {
                        // cbSize 在 x64 上固定为 8（DWORD + 1 个 WCHAR 的 ANYSIZE 数组）
                        Marshal.WriteInt32(detail, 8);
                        if (!Win32.SetupDiGetDeviceInterfaceDetail(set, ref did, detail, required, ref required, IntPtr.Zero))
                            continue;
                        string path = Marshal.PtrToStringUni(new IntPtr(detail.ToInt64() + 4));
                        var info = Inspect(path);
                        if (info != null) result.Add(info);
                    }
                    finally { Marshal.FreeHGlobal(detail); }
                }
            }
            finally { Win32.SetupDiDestroyDeviceInfoList(set); }
            return result;
        }

        static HidInterfaceInfo Inspect(string path)
        {
            IntPtr h = Win32.CreateFileW(path, 0, Win32.FILE_SHARE_READ | Win32.FILE_SHARE_WRITE,
                IntPtr.Zero, Win32.OPEN_EXISTING, 0, IntPtr.Zero);
            if (h == IntPtr.Zero || h == new IntPtr(-1)) return null;
            try
            {
                var info = new HidInterfaceInfo { Path = path };
                var attr = new Win32.HIDD_ATTRIBUTES();
                attr.Size = Marshal.SizeOf(typeof(Win32.HIDD_ATTRIBUTES));
                if (Win32.HidD_GetAttributes(h, ref attr))
                {
                    info.VendorId = attr.VendorID;
                    info.ProductId = attr.ProductID;
                    info.Version = attr.VersionNumber;
                }
                var buf = new char[256];
                if (Win32.HidD_GetProductString(h, buf, buf.Length * 2))
                    info.Product = new string(buf).TrimEnd('\0');

                IntPtr pp = IntPtr.Zero;
                if (Win32.HidD_GetPreparsedData(h, ref pp))
                {
                    var caps = new Win32.HIDP_CAPS();
                    if (Win32.HidP_GetCaps(pp, ref caps) >= 0)
                    {
                        info.Usage = caps.Usage;
                        info.UsagePage = caps.UsagePage;
                        info.InLength = caps.InputReportByteLength;
                        info.OutLength = caps.OutputReportByteLength;
                        info.FeatureLength = caps.FeatureReportByteLength;
                    }
                    Win32.HidD_FreePreparsedData(pp);
                }
                return info;
            }
            finally { Win32.CloseHandle(h); }
        }
    }

    /// 同步 read/write + 特征报表访问；dongle 的 vendor 接口必须走重叠 I/O，否则 WriteFile 会卡死。
    public sealed class HidDevice : IDisposable
    {
        IntPtr _handle;

        public string Path { get; private set; }
        public int InLength { get; private set; }
        public int OutLength { get; private set; }
        public int FeatureLength { get; private set; }

        public HidDevice(string path)
        {
            Path = path;
            _handle = Win32.CreateFileW(path, Win32.GENERIC_READ | Win32.GENERIC_WRITE,
                Win32.FILE_SHARE_READ | Win32.FILE_SHARE_WRITE, IntPtr.Zero,
                Win32.OPEN_EXISTING, Win32.FILE_FLAG_OVERLAPPED, IntPtr.Zero);
            if (_handle == IntPtr.Zero || _handle == new IntPtr(-1))
                throw new InvalidOperationException("无法打开 HID 设备（错误 " + Marshal.GetLastWin32Error() + "）");
            ReadCaps();
        }

        void ReadCaps()
        {
            IntPtr pp = IntPtr.Zero;
            if (!Win32.HidD_GetPreparsedData(_handle, ref pp)) return;
            try
            {
                var caps = new Win32.HIDP_CAPS();
                if (Win32.HidP_GetCaps(pp, ref caps) >= 0)
                {
                    InLength = caps.InputReportByteLength;
                    OutLength = caps.OutputReportByteLength;
                    FeatureLength = caps.FeatureReportByteLength;
                }
            }
            finally { Win32.HidD_FreePreparsedData(pp); }
        }

        public byte[] GetFeature(int length, byte reportId = 0)
        {
            var buf = new byte[length];
            buf[0] = reportId;   // 缓冲区第 0 字节必须是报表 ID，否则错误 87
            if (!Win32.HidD_GetFeature(_handle, buf, length))
                throw new InvalidOperationException("HidD_GetFeature 失败（" + Marshal.GetLastWin32Error() + "）");
            return buf;
        }

        public void SetFeature(byte[] data)
        {
            if (!Win32.HidD_SetFeature(_handle, data, data.Length))
                throw new InvalidOperationException("HidD_SetFeature 失败（" + Marshal.GetLastWin32Error() + "）");
        }

        IntPtr _readEvent, _writeEvent;
        readonly object _ioGate = new object();

        IntPtr EventFor(bool write)
        {
            lock (_ioGate)
            {
                if (write)
                {
                    if (_writeEvent == IntPtr.Zero) _writeEvent = Win32.CreateEvent(IntPtr.Zero, true, false, null);
                    else Win32.ResetEvent(_writeEvent);
                    return _writeEvent;
                }
                if (_readEvent == IntPtr.Zero) _readEvent = Win32.CreateEvent(IntPtr.Zero, true, false, null);
                else Win32.ResetEvent(_readEvent);
                return _readEvent;
            }
        }

        public int Write(byte[] data, int timeoutMs = 800)
        {
            var ov = new Win32.OVERLAPPED();
            ov.hEvent = EventFor(true);
            try
            {
                if (Win32.WriteFile(_handle, data, data.Length, out int written, ref ov)) return written;
                int err = Marshal.GetLastWin32Error();
                if (err != Win32.ERROR_IO_PENDING) throw new InvalidOperationException("WriteFile 失败（" + err + "）");
                if (Win32.WaitForSingleObject(ov.hEvent, (uint)timeoutMs) == Win32.WAIT_TIMEOUT)
                {
                    Win32.CancelIoEx(_handle, ref ov);
                    Win32.WaitForSingleObject(ov.hEvent, 200);
                    throw new TimeoutException("写超时");
                }
                if (!Win32.GetOverlappedResult(_handle, ref ov, out written, false))
                    throw new InvalidOperationException("WriteFile 结题失败（" + Marshal.GetLastWin32Error() + "）");
                return written;
            }
            finally { }
        }

        public byte[] Read(int length, int timeoutMs = 800)
        {
            var buf = new byte[length];
            var ov = new Win32.OVERLAPPED();
            ov.hEvent = EventFor(false);
            try
            {
                if (!Win32.ReadFile(_handle, buf, length, out int read, ref ov))
                {
                    int err = Marshal.GetLastWin32Error();
                    if (err != Win32.ERROR_IO_PENDING) throw new InvalidOperationException("ReadFile 失败（" + err + "）");
                    if (Win32.WaitForSingleObject(ov.hEvent, (uint)timeoutMs) == Win32.WAIT_TIMEOUT)
                    {
                        Win32.CancelIoEx(_handle, ref ov);
                        Win32.WaitForSingleObject(ov.hEvent, 200);
                        throw new TimeoutException("读超时");
                    }
                    if (!Win32.GetOverlappedResult(_handle, ref ov, out read, false))
                        throw new InvalidOperationException("ReadFile 结题失败（" + Marshal.GetLastWin32Error() + "）");
                }
                if (read == buf.Length) return buf;
                var slice = new byte[read];
                Array.Copy(buf, slice, read);
                return slice;
            }
            finally { }
        }

        public void Dispose()
        {
            if (_handle != IntPtr.Zero) { Win32.CloseHandle(_handle); _handle = IntPtr.Zero; }
            lock (_ioGate)
            {
                if (_readEvent != IntPtr.Zero) { Win32.CloseHandle(_readEvent); _readEvent = IntPtr.Zero; }
                if (_writeEvent != IntPtr.Zero) { Win32.CloseHandle(_writeEvent); _writeEvent = IntPtr.Zero; }
            }
        }
    }
}