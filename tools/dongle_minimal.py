# -*- coding: utf-8 -*-
"""dongle_minimal.py — 用重叠 I/O 探测 2.4G：发 0x07，看回包。"""
import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main():
    info = pick()
    print('接口:', info['path'].split('#')[-2], 'in=%d out=%d' % (info['caps']['in'], info['caps']['out']))
    dev = f75hid.OverlappedHid(info['path'])
    print('已用 FILE_FLAG_OVERLAPPED 打开')

    def packet(cmd, total, idx, sub, chunk=b''):
        p = bytearray(20)
        p[0] = 0x13; p[1] = cmd; p[2] = total; p[3] = idx
        p[4] = (sub << 4) | len(chunk)
        p[5:5+len(chunk)] = chunk
        p[19] = sum(p[:19]) & 0xFF
        return bytes(p)

    try:
        n = dev.write(packet(0x07, 1, 0, 0), timeout_ms=1500)
        print('写入 0x07 成功，%d 字节' % n)
        got = []
        for i in range(10):
            try:
                d = dev.read(20, timeout_ms=400)
                got.append(d)
                print('  收到:', d.hex())
            except TimeoutError:
                pass
        print('共收到 %d 个包' % len(got))
    except Exception as e:
        print('失败:', type(e).__name__, e)
    finally:
        dev.close()

if __name__ == '__main__':
    main()
