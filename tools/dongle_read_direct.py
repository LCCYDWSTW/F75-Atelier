# -*- coding: utf-8 -*-
"""dongle_read_direct.py — 跳过 0x07 门禁，直接尝试读取（检验"0x07=0 但可读"的可能）。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main(rounds=6):
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    link = f75proto.DongleLink(dev)
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rounds': []}
    try:
        for i in range(rounds):
            rec = {'i': i}
            try:
                link.queue = []
                dev.write(link._packet(0x07, 1, 0, 0, 0), timeout_ms=600)
                r = link._take(0x07, 0.8)
                rec['online'] = (r[5] if r else None)
            except Exception as e:
                rec['online_err'] = str(e)
            # 不问在线，直接读
            for name, cmd in (('led', 0x44), ('colors', 0x42), ('battery', 0x4a)):
                try:
                    t1 = time.time()
                    link.queue = []
                    dev.write(link._packet(cmd, 1, 0, 0, 0), timeout_ms=600)
                    got = []
                    end = time.time() + 2.5
                    while time.time() < end and len(got) < 12:
                        r = link._take(cmd, 0.4)
                        if r:
                            got.append(r.hex())
                    rec[name] = {'replies': len(got), 'ms': round((time.time()-t1)*1000),
                                 'first': got[:3]}
                except Exception as e:
                    rec[name] = {'error': str(e)}
            print('轮次 %d: online=%s led回包=%s' % (i, rec.get('online'),
                  rec.get('led', {}).get('replies') if isinstance(rec.get('led'), dict) else '?'))
            out['rounds'].append(rec)
            time.sleep(1.0)
    finally:
        link.close()
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-dongle-direct-read.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-dongle-direct-read.json')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
