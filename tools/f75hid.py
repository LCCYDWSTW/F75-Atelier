# -*- coding: utf-8 -*-
"""f75hid.py — 小型 HID 访问层（Windows, ctypes + hid.dll / setupapi.dll）。
仅依赖标准库。用于 F75 Atelier R1 只读调查与已验证协议的最小写入。"""
import ctypes
from ctypes import wintypes as w

hid = ctypes.WinDLL('hid.dll', use_last_error=True)
setupapi = ctypes.WinDLL('setupapi.dll')
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

GUID_DEVINTERFACE_HID = '{4D1E55B2-F16F-11CF-88CB-001111000030}'

class GUID(ctypes.Structure):
    _fields_ = [('Data1', w.DWORD), ('Data2', w.WORD), ('Data3', w.WORD),
                ('Data4', ctypes.c_ubyte * 8)]

class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [('cbSize', w.DWORD), ('InterfaceClassGuid', GUID),
                ('Flags', w.DWORD), ('Reserved', ctypes.c_void_p)]

class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    _fields_ = [('cbSize', w.DWORD), ('DevicePath', w.WCHAR * 1024)]

class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('Size', w.ULONG), ('VendorID', w.WORD), ('ProductID', w.WORD),
                ('VersionNumber', w.WORD)]

class HIDP_CAPS(ctypes.Structure):
    _fields_ = [('Usage', w.USHORT), ('UsagePage', w.USHORT),
                ('InputReportByteLength', w.USHORT),
                ('OutputReportByteLength', w.USHORT),
                ('FeatureReportByteLength', w.USHORT),
                ('Reserved', w.USHORT * 17),
                ('NumberLinkCollectionNodes', w.ULONG),
                ('NumberInputButtonCaps', w.ULONG), ('NumberInputValueCaps', w.ULONG),
                ('NumberInputDataIndices', w.ULONG),
                ('NumberOutputButtonCaps', w.ULONG), ('NumberOutputValueCaps', w.ULONG),
                ('NumberOutputDataIndices', w.ULONG),
                ('NumberFeatureButtonCaps', w.ULONG), ('NumberFeatureValueCaps', w.ULONG),
                ('NumberFeatureDataIndices', w.ULONG)]

setupapi.SetupDiGetClassDevsW.restype = w.HANDLE
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), w.LPCWSTR, w.HWND, w.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [w.HANDLE, ctypes.c_void_p,
    ctypes.POINTER(GUID), w.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [w.HANDLE,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W),
    w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [w.HANDLE]
hid.HidD_GetAttributes.argtypes = [w.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetPreparsedData.argtypes = [w.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidD_GetFeature.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetFeature.restype = w.BOOL
hid.HidD_SetFeature.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_SetFeature.restype = w.BOOL
hid.HidD_GetProductString.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetManufacturerString.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetSerialNumberString.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
kernel32.CreateFileW.restype = w.HANDLE
kernel32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p,
                                 w.DWORD, w.DWORD, w.HANDLE]
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.ReadFile.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD,
                              ctypes.POINTER(w.DWORD), ctypes.c_void_p]
kernel32.WriteFile.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD,
                               ctypes.POINTER(w.DWORD), ctypes.c_void_p]

GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
FILE_SHARE_READ, FILE_SHARE_WRITE = 1, 2
OPEN_EXISTING = 3
DIGCF_PRESENT, DIGCF_DEVICEINTERFACE = 0x02, 0x10

def _string(handle, fn, length=256):
    buf = ctypes.create_unicode_buffer(length)
    ok = fn(handle, ctypes.cast(buf, ctypes.c_void_p), ctypes.sizeof(buf))
    return buf.value if ok else ''

def enumerate_hid():
    """返回全部 HID 接口的字典列表（不打开设备）。"""
    guid = GUID()
    ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(GUID_DEVINTERFACE_HID), ctypes.byref(guid))
    info = setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None,
                                         DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if info == w.HANDLE(-1).value or not info:
        raise OSError('SetupDiGetClassDevs failed')
    out = []
    i = 0
    iface = SP_DEVICE_INTERFACE_DATA()
    iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
    while setupapi.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(guid), i,
                                               ctypes.byref(iface)):
        need = w.DWORD()
        setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(iface), None, 0,
                                                  ctypes.byref(need), None)
        detail = SP_DEVICE_INTERFACE_DETAIL_DATA_W()
        # Windows 要求 cbSize 为结构体真实大小（含 1 个 WCHAR 的 ANYSIZE 数组）
        detail.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
        ok = setupapi.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(iface),
                                                       ctypes.byref(detail), need.value,
                                                       ctypes.byref(need), None)
        if ok:
            path = detail.DevicePath
            h = kernel32.CreateFileW(path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                     None, OPEN_EXISTING, 0, None)
            if h and h != w.HANDLE(-1).value:
                att = HIDD_ATTRIBUTES(); att.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                hid.HidD_GetAttributes(h, ctypes.byref(att))
                caps = HIDP_CAPS(); pp = ctypes.c_void_p()
                usage = usage_page = None
                if hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
                    hid.HidP_GetCaps(pp, ctypes.byref(caps))
                    usage, usage_page = caps.Usage, caps.UsagePage
                    hid.HidD_FreePreparsedData(pp)
                out.append({
                    'path': path,
                    'vid': '%04x' % att.VendorID, 'pid': '%04x' % att.ProductID,
                    'version': '%04x' % att.VersionNumber,
                    'product': _string(h, hid.HidD_GetProductString),
                    'manufacturer': _string(h, hid.HidD_GetManufacturerString),
                    'serial': _string(h, hid.HidD_GetSerialNumberString),
                    'usage_page': usage_page, 'usage': usage,
                    'caps': {'in': caps.InputReportByteLength,
                             'out': caps.OutputReportByteLength,
                             'feature': caps.FeatureReportByteLength},
                })
                kernel32.CloseHandle(h)
        i += 1
    setupapi.SetupDiDestroyDeviceInfoList(info)
    return out


class HidDevice:
    def __init__(self, path, write=True):
        self.path = path
        access = (GENERIC_READ | GENERIC_WRITE) if write else GENERIC_READ
        self.handle = kernel32.CreateFileW(path, access,
                                           FILE_SHARE_READ | FILE_SHARE_WRITE,
                                           None, OPEN_EXISTING, 0, None)
        if not self.handle or self.handle == w.HANDLE(-1).value:
            raise OSError('CreateFile failed: %d' % ctypes.get_last_error())
        self.caps = self._caps()

    def _caps(self):
        pp = ctypes.c_void_p()
        if not hid.HidD_GetPreparsedData(self.handle, ctypes.byref(pp)):
            return {}
        c = HIDP_CAPS()
        hid.HidP_GetCaps(pp, ctypes.byref(c))
        hid.HidD_FreePreparsedData(pp)
        return {'in': c.InputReportByteLength, 'out': c.OutputReportByteLength,
                'feature': c.FeatureReportByteLength,
                'usage': c.Usage, 'usage_page': c.UsagePage}

    def get_feature(self, length, report_id=0):
        # 缓冲区第 0 字节必须是报表 ID，否则 HidD_GetFeature 返回 ERROR_INVALID_PARAMETER(87)
        buf = ctypes.create_string_buffer(length)
        buf[0] = report_id
        if not hid.HidD_GetFeature(self.handle, buf, length):
            raise OSError('HidD_GetFeature failed: %d' % ctypes.get_last_error())
        return bytes(buf.raw)

    def set_feature(self, data):
        buf = ctypes.create_string_buffer(bytes(data), len(data))
        if not hid.HidD_SetFeature(self.handle, buf, len(data)):
            raise OSError('HidD_SetFeature failed: %d' % ctypes.get_last_error())

    def write(self, data):
        n = w.DWORD()
        buf = ctypes.create_string_buffer(bytes(data), len(data))
        if not kernel32.WriteFile(self.handle, buf, len(data), ctypes.byref(n), None):
            raise OSError('WriteFile failed: %d' % ctypes.get_last_error())
        return n.value

    def read(self, length):
        n = w.DWORD()
        buf = ctypes.create_string_buffer(length)
        if not kernel32.ReadFile(self.handle, buf, length, ctypes.byref(n), None):
            raise OSError('ReadFile failed: %d' % ctypes.get_last_error())
        return bytes(buf.raw[:n.value])

    def close(self):
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

# ---------------------------------------------------------------- 重叠 I/O
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258

class OVERLAPPED(ctypes.Structure):
    _fields_ = [('Internal', ctypes.c_void_p), ('InternalHigh', ctypes.c_void_p),
                ('Offset', w.DWORD), ('OffsetHigh', w.DWORD), ('hEvent', w.HANDLE)]

kernel32.CreateEventW.restype = w.HANDLE
kernel32.CreateEventW.argtypes = [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR]
kernel32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
kernel32.WaitForSingleObject.restype = w.DWORD
kernel32.GetOverlappedResult.argtypes = [w.HANDLE, ctypes.POINTER(OVERLAPPED),
                                         ctypes.POINTER(w.DWORD), w.BOOL]
kernel32.GetOverlappedResult.restype = w.BOOL
kernel32.CancelIoEx.argtypes = [w.HANDLE, ctypes.POINTER(OVERLAPPED)]
kernel32.CancelIoEx.restype = w.BOOL
kernel32.ResetEvent.argtypes = [w.HANDLE]


class OverlappedHid:
    """重叠 I/O 版本：解决 2.4G vendor 接口上 WriteFile/ReadFile 永久阻塞的问题。
    设备必须用 FILE_FLAG_OVERLAPPED 打开。write=False 时只读打开（键盘接口不允许写）。"""

    def __init__(self, path, write=True):
        self.path = path
        access = (GENERIC_READ | GENERIC_WRITE) if write else GENERIC_READ
        self.handle = kernel32.CreateFileW(path, access,
                                           FILE_SHARE_READ | FILE_SHARE_WRITE,
                                           None, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
        if not self.handle or self.handle == w.HANDLE(-1).value:
            raise OSError('CreateFile(overlapped) failed: %d' % ctypes.get_last_error())
        self.caps = self._caps()

    def _caps(self):
        pp = ctypes.c_void_p()
        if not hid.HidD_GetPreparsedData(self.handle, ctypes.byref(pp)):
            return {}
        c = HIDP_CAPS()
        hid.HidP_GetCaps(pp, ctypes.byref(c))
        hid.HidD_FreePreparsedData(pp)
        return {'in': c.InputReportByteLength, 'out': c.OutputReportByteLength,
                'feature': c.FeatureReportByteLength,
                'usage': c.Usage, 'usage_page': c.UsagePage}

    def write(self, data, timeout_ms=800):
        ev = kernel32.CreateEventW(None, True, False, None)
        ov = OVERLAPPED()
        ov.hEvent = ev
        buf = ctypes.create_string_buffer(bytes(data), len(data))
        n = w.DWORD(0)
        ok = kernel32.WriteFile(self.handle, buf, len(data), ctypes.byref(n), ctypes.byref(ov))
        if not ok:
            err = ctypes.get_last_error()
            if err != ERROR_IO_PENDING:
                kernel32.CloseHandle(ev)
                raise OSError('WriteFile failed: %d' % err)
            rc = kernel32.WaitForSingleObject(ev, timeout_ms)
            if rc == WAIT_TIMEOUT:
                kernel32.CancelIoEx(self.handle, ctypes.byref(ov))
                kernel32.WaitForSingleObject(ev, 200)
                kernel32.CloseHandle(ev)
                raise TimeoutError('写超时（%d ms）' % timeout_ms)
            if not kernel32.GetOverlappedResult(self.handle, ctypes.byref(ov), ctypes.byref(n), False):
                kernel32.CloseHandle(ev)
                raise OSError('GetOverlappedResult(write) failed: %d' % ctypes.get_last_error())
        kernel32.CloseHandle(ev)
        return n.value

    def read(self, length, timeout_ms=800):
        ev = kernel32.CreateEventW(None, True, False, None)
        ov = OVERLAPPED()
        ov.hEvent = ev
        buf = ctypes.create_string_buffer(length)
        n = w.DWORD(0)
        ok = kernel32.ReadFile(self.handle, buf, length, ctypes.byref(n), ctypes.byref(ov))
        if not ok:
            err = ctypes.get_last_error()
            if err != ERROR_IO_PENDING:
                kernel32.CloseHandle(ev)
                raise OSError('ReadFile failed: %d' % err)
            rc = kernel32.WaitForSingleObject(ev, timeout_ms)
            if rc == WAIT_TIMEOUT:
                kernel32.CancelIoEx(self.handle, ctypes.byref(ov))
                kernel32.WaitForSingleObject(ev, 200)
                kernel32.CloseHandle(ev)
                raise TimeoutError('读超时（%d ms）' % timeout_ms)
            if not kernel32.GetOverlappedResult(self.handle, ctypes.byref(ov), ctypes.byref(n), False):
                kernel32.CloseHandle(ev)
                raise OSError('GetOverlappedResult(read) failed: %d' % ctypes.get_last_error())
        data = bytes(buf.raw[:n.value])
        kernel32.CloseHandle(ev)
        return data

    def close(self):
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None