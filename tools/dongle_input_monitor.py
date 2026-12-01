# -*- coding: utf-8 -*-
"""dongle_input_monitor.py — 同时监控接收器键盘接口与实际按键，并轮询 0x07。
用于判断"在线=0"到底是键盘休眠，还是 0x07 语义/解析有误。"""
import sys, os, time, threading, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def pick_vendor():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def pick_kbd():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0x0001 and (d['usage'] or 0) == 0x0006 and d['caps']['in'] >= 8:
            return d
    return None

def packet(cmd):
    p = bytearray(20); p[0] = 0x13; p[1] = cmd; p[2] = 1; p[3] = 0; p[4] = 0
    p[19] = sum(p[:19]) & 0xFF
    return bytes(p)

def main(duration=120):
    v = pick_vendor(); k = pick_kbd()
    if not v:
        print('no vendor iface'); return
    print('vendor:', v['path'].split('#')[-2], '| kbd:', (k['path'].split('#')[-2] if k else 'none'))
    dev = f75hid.OverlappedHid(v['path'])
    kbd = f75hid.OverlappedHid(k['path'], write=False) if k else None
    online_samples, key_events, other = [], [], []
    stop = [False]

    def key_loop():
        while not stop[0]:
            try:
                d = kbd.read(9, timeout_ms=200)
                if any(d[2:]):
                    key_events.append((round(time.time() - t0, 1), d.hex()))
            except TimeoutError:
                pass
            except OSError:
                return

    def vendor_loop():
        while not stop[0]:
            try:
                dev.write(packet(0x07), timeout_ms=500)
            except Exception:
                pass
            time.sleep(0.5)

    t0 = time.time()
    if kbd:
        threading.Thread(target=key_loop, daemon=True).start()
    threading.Thread(target=vendor_loop, daemon=True).start()
    # 只读 0x07 的应答
    while time.time() - t0 < duration:
        try:
            d = dev.read(20, timeout_ms=250)
            if d[1] == 0x07:
                online_samples.append((round(time.time() - t0, 1), d[5]))
            elif d[1] != 0x07:
                other.append((round(time.time() - t0, 1), d.hex()))
        except TimeoutError:
            pass
        except OSError:
            break
    stop[0] = True
    on = [s for s in online_samples if s[1] == 1]
    print('0x07 采样 %d 次，其中在线 %d 次' % (len(online_samples), len(on)))
    print('按键事件 %d 次' % len(key_events))
    for e in key_events[:8]:
        print('   key', e)
    if other:
        print('非 0x07 包 %d 个（前 3）:' % len(other), other[:3])
    def overlap():
        if not key_events or not online_samples:
            return '样本不足'
        first_key = key_events[0][0]
        near = [s for s in online_samples if abs(s[0] - first_key) <= 1.5]
        return '按键前 1.5 秒内的在线采样: ' + str(near)
    print(overlap())
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-dongle-input-monitor.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'online_samples': online_samples,
                   'key_events': key_events, 'other': other[:20]}, f, ensure_ascii=False, indent=1)
    print('saved')
    if kbd: kbd.close()
    dev.close()

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 120)