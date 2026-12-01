# -*- coding: utf-8 -*-
"""dongle_raw.py — 抓 2.4G 原始回包，确认应答分片格式（不改任何配置）。"""
import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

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

def capture(dev, cmd, sub=0, wait=1.5):
    got = []
    stop = threading.Event()
    def rd():
        while not stop.is_set():
            try:
                d = dev.read(20, timeout_ms=300)
                got.append(bytes(d))
            except TimeoutError:
                continue
            except OSError as e:
                print('  read err', e); return
    t = threading.Thread(target=rd); t.daemon = True; t.start()
    time.sleep(0.05)
    try:
        dev.write(packet(cmd, 1, 0, sub), timeout_ms=800)
    except Exception as e:
        print('  write err', e)
    time.sleep(wait)
    stop.set()
    return got

def main():
    info = pick()
    dev = f75hid.OverlappedHid(info['path'])
    try:
        for cmd, sub in ((0x07, 0), (0x44, 0), (0x42, 0), (0x49, 0), (0x4a, 0)):
            got = capture(dev, cmd, sub)
            print('cmd=0x%02x 收到 %d 包' % (cmd, len(got)))
            for g in got[:14]:
                print('   ', g.hex())
            time.sleep(0.3)
    finally:
        dev.close()

if __name__ == '__main__':
    main()
