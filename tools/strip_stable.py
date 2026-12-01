# -*- coding: utf-8 -*-
"""strip_stable.py — 只在读块稳定（连续两次一致）时比较，过滤动画中的瞬时状态。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID

def stable_read(p, tries=6):
    prev = None
    for _ in range(tries):
        b = p.read_led()
        if prev is not None and b == prev:
            return b
        prev = b
        time.sleep(0.12)
    return None

def main(seconds=300):
    p = Probe(); mode = p.connect()
    print('mode', mode, flush=True)
    snap = stable_read(p)
    if snap is None: print('读不稳定，退出'); return
    print('baseline stable: mode=%d 0x12=%d sha=%s' % (snap[10], snap[0x12], __import__('hashlib').sha256(snap).hexdigest()[:10]), flush=True)
    events = []
    end = time.time() + seconds
    while time.time() < end:
        time.sleep(0.5)
        try:
            cur = stable_read(p)
        except Exception:
            continue
        if cur is None or cur == snap: continue
        diffs = [(i, snap[i], cur[i]) for i in range(min(len(snap), len(cur))) if snap[i] != cur[i]]
        ev = {'t': round(time.time(), 2), 'count': len(diffs),
              'diffs': [[i, a, b] for i, a, b in diffs[:20]],
              'mode': cur[10], 'b12': cur[0x12], 'block': cur.hex()}
        events.append(ev)
        print('CHANGE n=%d %s | mode=%d 0x12=%d' % (len(diffs),
              ', '.join('0x%02X:%d->%d' % (i, a, b) for i, a, b in diffs[:10]), cur[10], cur[0x12]), flush=True)
        snap = cur
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
           'start': snap.hex(), 'events': events, 'battery': p.read_battery()}
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'strip-stable-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', path, 'events', len(events), flush=True)
    p.close()

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
