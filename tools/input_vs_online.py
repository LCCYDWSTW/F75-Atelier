# -*- coding: utf-8 -*-
"""input_vs_online.py — 用系统级"最后输入时间"判断用户是否在打字，同时轮询 0x07。
GetLastInputInfo 不需要打开键盘接口（系统拒绝只读打开 \kbd 集合）。
"""
import sys, os, time, json, ctypes
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', w.UINT), ('dwTime', w.DWORD)]

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
kernel32.GetTickCount.restype = w.DWORD

def idle_ms():
    li = LASTINPUTINFO(); li.cbSize = ctypes.sizeof(LASTINPUTINFO)
    user32.GetLastInputInfo(ctypes.byref(li))
    return (kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def packet(cmd):
    p = bytearray(20); p[0] = 0x13; p[1] = cmd; p[2] = 1; p[3] = 0; p[4] = 0
    p[19] = sum(p[:19]) & 0xFF
    return bytes(p)

def main(duration=120):
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    rows = []
    t0 = time.time()
    try:
        while time.time() - t0 < duration:
            before = idle_ms()
            try:
                dev.write(packet(0x07), timeout_ms=500)
            except Exception as e:
                rows.append({'t': round(time.time()-t0, 1), 'err': str(e)})
                time.sleep(0.4); continue
            online = None
            end = time.time() + 0.6
            while time.time() < end:
                try:
                    d = dev.read(20, timeout_ms=200)
                    if d[1] == 0x07:
                        online = d[5]
                        break
                except TimeoutError:
                    continue
            after = idle_ms()
            rows.append({'t': round(time.time()-t0, 1), 'online': online,
                         'idle_ms': after, 'key_within': after < before + 50 and after < 1000})
            time.sleep(0.3)
    finally:
        dev.close()
    online_rows = [r for r in rows if 'online' in r]
    online1 = [r for r in online_rows if r['online'] == 1]
    typed = [r for r in online_rows if r['idle_ms'] < 1500]
    print('采样 %d 次 | 在线=1 的 %d 次 | 最近 1.5 秒内有系统输入的 %d 次'
          % (len(online_rows), len(online1), len(typed)))
    if typed:
        print('有输入活动的样本（前 10）:')
        for r in typed[:10]:
            print('   t=%.1fs online=%s idle=%dms' % (r['t'], r['online'], r['idle_ms']))
    conflict = [r for r in typed if r['online'] == 0]
    print('冲突样本（有输入但在线=0）: %d' % len(conflict))
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-input-vs-online.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'samples': rows, 'conflicts': conflict[:50]}, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-input-vs-online.json')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 120)
