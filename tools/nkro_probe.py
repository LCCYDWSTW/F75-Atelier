# -*- coding: utf-8 -*-
"""nkro_probe.py — 通过接收器的 NKRO 集合(usage 1/6, in=21)观察真实按键，同时轮询 0x07。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def cands():
    out = []
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0x0001 and (d['usage'] or 0) == 0x0006:
            out.append(d)
    return out

def vendor():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main(duration=60):
    ks = cands()
    print('NKRO 候选:', [(k['path'].split('#')[-2], k['caps']['in']) for k in ks])
    k = None
    for c in ks:
        try:
            k = f75hid.OverlappedHid(c['path'], write=False)
            print('已打开', c['path'].split('#')[-2], 'in=%d' % c['caps']['in'])
            break
        except OSError as e:
            print('打开失败', c['path'].split('#')[-2], e)
    if not k:
        print('无法打开任何键盘集合'); return
    v = vendor()
    dev = f75hid.OverlappedHid(v['path'])
    key_events, online_rows = [], []
    t0 = time.time()
    length = 21
    try:
        while time.time() - t0 < duration:
            try:
                d = k.read(length, timeout_ms=120)
                if len(d) > 2 and any(d[2:]):
                    key_events.append((round(time.time()-t0, 2), d.hex()))
            except TimeoutError:
                pass
            except OSError:
                break
            if int((time.time() - t0) * 5) % 5 == 0:
                try:
                    dev.write(bytes([0x13, 0x07, 0x01, 0x00, 0x00] + [0]*14 + [0x1B]), timeout_ms=400)
                    end = time.time() + 0.3
                    while time.time() < end:
                        try:
                            r = dev.read(20, timeout_ms=120)
                            if len(r) >= 20 and r[1] == 0x07:
                                online_rows.append((round(time.time()-t0, 2), r[5]))
                                break
                        except TimeoutError:
                            continue
                except Exception:
                    pass
    finally:
        k.close(); dev.close()
    ones = [r for r in online_rows if r[1] == 1]
    print('按键事件 %d 次 | online 采样 %d 次，其中 1 的 %d 次' % (len(key_events), len(online_rows), len(ones)))
    for e in key_events[:8]:
        print('   key', e)
    # 按键后 2 秒内的 online
    pairs = []
    for kt, _ in key_events[:20]:
        near = [o for t, o in online_rows if 0 <= t - kt <= 2.0]
        pairs.append((kt, near))
    for kt, near in pairs[:8]:
        print('   按键 t=%.2fs 后 2 秒 online: %s' % (kt, near))
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-nkro-probe.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'key_events': key_events,
                   'online_samples': online_rows,
                   'key_then_online': [{'t': k, 'online': v} for k, v in pairs]}, f, ensure_ascii=False, indent=1)
    print('saved')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
