# -*- coding: utf-8 -*-
"""kb_hook_online.py — 低级键盘钩子 + 0x07 轮询，判定"有按键但在线=0"是否真实。"""
import sys, os, time, json, ctypes, threading
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')
user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104

HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)
_events = []

@HOOKPROC
def _proc(nCode, wParam, lParam):
    if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
        _events.append(round(time.time() - _t0, 2))
    return user32.CallNextHookEx(None, nCode, wParam, lParam)

def hook_thread():
    h = user32.SetWindowsHookExW(WH_KEYBOARD_LL, _proc, kernel32.GetModuleHandleW(None), 0)
    if not h:
        print('钩子安装失败', ctypes.get_last_error()); return
    msg = w.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main(duration=90):
    global _t0
    _t0 = time.time()
    t = threading.Thread(target=hook_thread); t.daemon = True; t.start()
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    rows = []
    try:
        while time.time() - _t0 < duration:
            before = len(_events)
            try:
                dev.write(bytes([0x13, 0x07, 0x01, 0x00, 0x00] + [0]*14 + [0x1B]), timeout_ms=500)
            except Exception:
                pass
            online = None
            end = time.time() + 0.5
            while time.time() < end:
                try:
                    d = dev.read(20, timeout_ms=150)
                    if len(d) >= 20 and d[1] == 0x07:
                        online = d[5]
                        break
                except TimeoutError:
                    continue
            rows.append({'t': round(time.time()-_t0, 1), 'online': online, 'keys_before': before})
            time.sleep(0.2)
    finally:
        dev.close()
    valid = [r for r in rows if r['online'] is not None]
    ones = [r for r in valid if r['online'] == 1]
    print('采样 %d | 在线=1 %d | 物理按键事件 %d 次' % (len(valid), len(ones), len(_events)))
    if _events:
        print('按键时间点（前 12）:', _events[:12])
    # 按键后 2 秒内的在线样本
    hit = []
    for kt in _events[:30]:
        near = [r for r in valid if 0 <= r['t'] - kt <= 2.0]
        hit.append((kt, [r['online'] for r in near]))
    for kt, vals in hit[:10]:
        print('   按键 t=%.1fs 之后 2 秒内 online 采样: %s' % (kt, vals))
    conflict = sum(1 for kt, vals in hit if vals and all(v == 0 for v in vals))
    print('按键后 2 秒内全部 online=0 的次数: %d / %d' % (conflict, len(hit)))
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-kb-hook-online.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'samples': rows, 'key_events': _events,
                   'key_then_online': [{'key_t': k, 'online': v} for k, v in hit]}, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-kb-hook-online.json')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 90)
