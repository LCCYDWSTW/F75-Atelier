# -*- coding: utf-8 -*-
"""strip_byte12.py — 跟踪 LED 块 0x12 字节随 Fn+左Shift 的变化。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID

def main(seconds=150):
    p = Probe(); mode = p.connect()
    print('mode', mode, flush=True)
    led = p.read_led()
    print('LED 0x0C..0x20:', led[0x0C:0x21].hex(), flush=True)
    prev = led[0x12]
    seq = [(0, prev, time.time())]
    end = time.time() + seconds
    while time.time() < end:
        time.sleep(0.7)
        try:
            b = p.read_led()
        except Exception as e:
            print('err', e, flush=True); continue
        v = b[0x12]
        if v != prev:
            seq.append((len(seq), v, time.time()))
            print('byte0x12: %d -> %d  | 0x0C..0x20 = %s' % (prev, v, b[0x0C:0x21].hex()), flush=True)
            prev = v
    final = p.snapshot()
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
           'seq': [{'n': n, 'v': v, 't': t} for n, v, t in seq],
           'final_led_0x12': final['led'].get('hex', '')[36:38] if final.get('led') else None}
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'strip-byte12-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', path, 'changes', len(seq) - 1, flush=True)
    p.close()

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 150)
