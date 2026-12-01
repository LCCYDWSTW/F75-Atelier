# -*- coding: utf-8 -*-
"""rawinput_online.py — Raw Input 旁路监听物理按键（无需打开键盘设备），同时轮询 0x07。
用于回答：有按键时 online 是否仍为 0。"""
import sys, os, time, json, ctypes
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')
u = ctypes.WinDLL('user32', use_last_error=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)

WM_INPUT = 0x00FF
RIDEV_INPUTSINK = 0x00000100
RID_INPUT = 0x10000003
RIM_TYPEKEYBOARD = 1

class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [('usUsagePage', w.USHORT), ('usUsage', w.USHORT),
                ('dwFlags', w.DWORD), ('hwndTarget', w.HWND)]

class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [('dwType', w.DWORD), ('dwSize', w.DWORD),
                ('hDevice', w.HANDLE), ('wParam', w.WPARAM)]

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, ctypes.c_void_p, ctypes.c_void_p)
u.DefWindowProcW.restype = ctypes.c_ssize_t
u.DefWindowProcW.argtypes = [w.HWND, w.UINT, ctypes.c_void_p, ctypes.c_void_p]
u.GetRawInputData.restype = w.UINT
u.GetRawInputData.argtypes = [w.HANDLE, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
_events = []

_types = {}

@WNDPROC
def _wndproc(hwnd, msg, wp, lp):
    if msg == WM_INPUT:
        size = w.UINT(0)
        u.GetRawInputData(w.HANDLE(lp), RID_INPUT, None, ctypes.byref(size), ctypes.sizeof(RAWINPUTHEADER))
        buf = ctypes.create_string_buffer(size.value)
        got = u.GetRawInputData(w.HANDLE(lp), RID_INPUT, buf, ctypes.byref(size), ctypes.sizeof(RAWINPUTHEADER))
        if got == size.value:
            hdr = ctypes.cast(buf, ctypes.POINTER(RAWINPUTHEADER)).contents
            _types[hdr.dwType] = _types.get(hdr.dwType, 0) + 1
            if hdr.dwType == RIM_TYPEKEYBOARD:
                _events.append(round(time.time() - _t0, 2))
    return u.DefWindowProcW(hwnd, msg, wp, lp)

_old = [0]

def make_window():
    hinst = k32.GetModuleHandleW(None)
    cls = 'F75RawInputProbe'
    wc = ctypes.create_string_buffer(0)  # placeholder
    # WNDCLASSW
    class WNDCLASSW(ctypes.Structure):
        _fields_ = [('style', w.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int),
                    ('cbWndExtra', ctypes.c_int), ('hInstance', w.HINSTANCE), ('hIcon', w.HICON),
                    ('hCursor', w.HANDLE), ('hbrBackground', w.HANDLE), ('lpszMenuName', w.LPCWSTR),
                    ('lpszClassName', w.LPCWSTR)]
    wnd = WNDCLASSW()
    wnd.lpfnWndProc = _wndproc
    wnd.hInstance = hinst
    wnd.lpszClassName = cls
    if not u.RegisterClassW(ctypes.byref(wnd)):
        err = ctypes.get_last_error()
        if err != 1410:
            print('RegisterClass 失败', err); return None
    hwnd = u.CreateWindowExW(0, cls, 'probe', 0, 0, 0, 0, 0, None, None, hinst, None)
    return hwnd

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main(duration=60):
    global _t0
    _t0 = time.time()
    hwnd = make_window()
    if not hwnd:
        return
    rid = RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, hwnd)
    if not u.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(RAWINPUTDEVICE)):
        print('RegisterRawInputDevices 失败', ctypes.get_last_error()); return
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    online_rows = []
    msg = w.MSG()
    last_poll = 0
    try:
        while time.time() - _t0 < duration:
            while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u.TranslateMessage(ctypes.byref(msg)); u.DispatchMessageW(ctypes.byref(msg))
            now = time.time()
            if now - last_poll > 0.4:
                last_poll = now
                try:
                    dev.write(bytes([0x13, 0x07, 0x01, 0x00, 0x00] + [0]*14 + [0x1B]), timeout_ms=300)
                    end = now + 0.25
                    while time.time() < end:
                        try:
                            r = dev.read(20, timeout_ms=100)
                            if len(r) >= 20 and r[1] == 0x07:
                                online_rows.append((round(time.time()-_t0, 2), r[5]))
                                break
                        except TimeoutError:
                            continue
                except Exception:
                    pass
            time.sleep(0.01)
    finally:
        dev.close()
        u.DestroyWindow(hwnd)
    ones = [o for o in online_rows if o[1] == 1]
    print('WM_INPUT 类型分布:', _types)
    print('按键事件 %d | online 采样 %d（=1 的 %d）' % (len(_events), len(online_rows), len(ones)))
    pairs = []
    for kt in _events[:20]:
        near = [o for t, o in online_rows if 0 <= t - kt <= 2.0]
        pairs.append((kt, near))
    for kt, near in pairs[:10]:
        print('   按键 t=%.2fs 后 2 秒 online: %s' % (kt, near))
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-rawinput-online.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'key_events': _events, 'online_samples': online_rows,
                   'key_then_online': [{'t': k, 'online': v} for k, v in pairs]}, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-rawinput-online.json')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)