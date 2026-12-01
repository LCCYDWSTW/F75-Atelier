# -*- coding: utf-8 -*-
"""dongle_wake_probe.py — 轮询在线状态，一旦在线立即抓 0x44 回包。"""
import sys, os, time, threading, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def packet(cmd, total, idx, sub, chunk=b''):
    p = bytearray(20)
    p[0] = 0x13; p[1] = cmd; p[2] = total; p[3] = idx
    p[4] = (sub << 4) | len(chunk)
    p[5:5+len(chunk)] = chunk
    p[19] = sum(p[:19]) & 0xFF
    return bytes(p)

class Reader:
    def __init__(self, dev):
        self.dev = dev; self.got = []; self.stop = False
        t = threading.Thread(target=self.loop); t.daemon = True; t.start()
    def loop(self):
        while not self.stop:
            try:
                self.got.append(bytes(self.dev.read(20, timeout_ms=250)))
            except TimeoutError:
                pass
            except OSError:
                return
    def take_all(self):
        g = self.got[:]; self.got = []; return g

def main(duration=150):
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    rd = Reader(dev)
    log = []
    t0 = time.time()
    try:
        while time.time() - t0 < duration:
            rd.take_all()
            dev.write(packet(0x07, 1, 0, 0), timeout_ms=600)
            time.sleep(0.25)
            replies = rd.take_all()
            online = None
            for g in replies:
                if g[1] == 0x07:
                    online = g[5]
            if online == 1:
                print('在线！立即读 0x44 …')
                dev.write(packet(0x44, 1, 0, 0), timeout_ms=600)
                time.sleep(1.2)
                got = rd.take_all()
                print('  0x44 回包 %d 个' % len(got))
                for g in got[:14]:
                    print('   ', g.hex())
                log.append({'t': round(time.time()-t0, 1), 'online': True,
                            'replies': [g.hex() for g in got]})
                if got:
                    break
            else:
                time.sleep(0.2)
    finally:
        rd.stop = True
        dev.close()
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-dongle-wake-probe.json'), 'w', encoding='utf-8') as f:
        json.dump({'duration': duration, 'events': log}, f, ensure_ascii=False, indent=1)
    if not log:
        print('整段 %d 秒内未捕捉到在线状态' % duration)

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 150)
