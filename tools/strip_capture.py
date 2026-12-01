# -*- coding: utf-8 -*-
"""strip_capture.py — 后台被动采集：等待用户按 Fn+左Shift，记录主机侧变化。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID, diff_blocks

def main(seconds=120):
    p = Probe()
    mode = p.connect()
    print('mode =', mode, flush=True)
    base = p.snapshot()
    print('baseline: led=%s colors=%s palette=%s battery=%s' % (
        base['led'].get('sha'), base['colors'].get('sha'),
        base['palette'].get('sha'), base.get('battery')), flush=True)
    time.sleep(3)
    drift = p.snapshot()
    d0 = diff_blocks(base, drift)
    print('3 秒自然漂移 diff:', json.dumps(d0, ensure_ascii=False), flush=True)

    prev = drift
    rounds = []
    end = time.time() + seconds
    last_read = 0
    while time.time() < end:
        time.sleep(1.0)
        if time.time() - last_read < 1.4:
            continue
        last_read = time.time()
        try:
            cur = p.snapshot(full=True)
        except Exception as e:
            print('read err', e, flush=True); continue
        d = diff_blocks(prev, cur)
        uns = p.unsolicited() if mode == 'dongle' else []
        if d or uns:
            rounds.append({'t': time.time(), 'diff': d, 'unsolicited': [h for _, h in uns],
                           'battery': cur.get('battery')})
            print('CHANGE @%.1fs diff=%s unsolicited=%d' % (time.time() - (end - seconds),
                  json.dumps({k: v.get('count', 'len') for k, v in d.items()}), len(uns)), flush=True)
            if uns:
                print('   inbound:', [h for _, h in uns[:5]], flush=True)
            prev = cur
    final = p.snapshot()
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
           'baseline': {k: (v.get('sha') if isinstance(v, dict) else v) for k, v in base.items()},
           'drift': d0, 'changes': rounds,
           'final_diff': diff_blocks(base, final), 'battery_end': final.get('battery')}
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'strip-capture-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', path, 'changes=', len(rounds), flush=True)
    p.close()

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 120)
