# -*- coding: utf-8 -*-
"""strip_track.py — 长时间被动跟踪：记录 LED 配置块每次变化（含 0x12 字节）。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID

def norm(b, size):
    if len(b) >= size: return b[:size]
    return b + b'\x00' * (size - len(b))

def diff(a, b, limit=12):
    d = [(i, a[i], b[i]) for i in range(min(len(a), len(b))) if a[i] != b[i]]
    return d[:limit], len(d)

def main(seconds=300):
    p = Probe(); mode = p.connect()
    print('mode', mode, flush=True)
    led = norm(p.read_led(), 128)
    colors = norm(p.read_colors(), 378)
    palette = norm(p.read_palette(), 512)
    bat0 = p.read_battery()
    print('start: 0x0C..0x20=%s battery=%s' % (led[0x0C:0x21].hex(), bat0), flush=True)
    events = []
    prev_led, prev_col, prev_pal = led, colors, palette
    end = time.time() + seconds
    last_slow = 0
    while time.time() < end:
        time.sleep(0.6)
        try:
            cur = norm(p.read_led(), 128)
        except Exception as e:
            continue
        d, n = diff(prev_led, cur)
        if n:
            ev = {'t': round(time.time(), 2), 'kind': 'led', 'count': n,
                  'diffs': [[i, a, b] for i, a, b in d],
                  'byte0x12': cur[0x12], 'mode': cur[0x0A], 'block': cur.hex()}
            events.append(ev)
            print('LED 变化 n=%d %s | 0x12=%d mode=%d' % (
                n, ', '.join('0x%02X:%d->%d' % (i, a, b) for i, a, b in d),
                cur[0x12], cur[0x0A]), flush=True)
            prev_led = cur
        if time.time() - last_slow > 6:
            last_slow = time.time()
            try:
                c2 = norm(p.read_colors(), 378)
                p2 = norm(p.read_palette(), 512)
            except Exception:
                continue
            dc, nc = diff(prev_col, c2)
            dp, np_ = diff(prev_pal, p2)
            if nc:
                events.append({'t': round(time.time(), 2), 'kind': 'colors', 'count': nc, 'diffs': dc})
                print('配色变化 n=%d %s' % (nc, ', '.join('0x%02X:%02X->%02X' % tuple(x) for x in dc[:6])), flush=True)
                prev_col = c2
            if np_:
                events.append({'t': round(time.time(), 2), 'kind': 'palette', 'count': np_, 'diffs': dp})
                print('调色板变化 n=%d' % np_, flush=True)
                prev_pal = p2
    final = norm(p.read_led(), 128)
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode, 'seconds': seconds,
           'battery_start': bat0, 'battery_end': p.read_battery(),
           'led_start_0x12': led[0x12], 'led_end_0x12': final[0x12],
           'events': events}
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'strip-track-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', path, 'events', len(events), flush=True)
    p.close()

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
