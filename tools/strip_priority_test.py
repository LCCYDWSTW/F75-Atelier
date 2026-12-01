# -*- coding: utf-8 -*-
"""strip_priority_test.py — 0x12=1（固件快闪）与主机直推的优先级测试。"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID
from strip_write_test import write_led, read_led_stable


def build_packet(cmd, total, idx, sub, chunk):
    p = bytearray(20)
    p[0] = 0x13; p[1] = cmd; p[2] = total; p[3] = idx
    p[4] = (sub << 4) | len(chunk)
    p[5:5 + len(chunk)] = chunk
    p[19] = sum(p[:19]) & 0xFF
    return bytes(p)


def main(seconds=10):
    p = Probe(); mode = p.connect()
    print('mode', mode, flush=True)
    reads = [p.read_led() for _ in range(3)]
    if not (reads[0] == reads[1] == reads[2]):
        print('三次读取不一致，中止'); return 1
    orig = reads[0]
    print('原始 0x12 =', orig[0x12], flush=True)
    os.makedirs(EVID, exist_ok=True)
    bp = os.path.join(EVID, 'strip-priority-backup-%s.json' % time.strftime('%H%M%S'))
    json.dump({'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
               'original_hex': orig.hex(), 'original_0x12': orig[0x12]},
              open(bp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('备份:', bp, flush=True)

    mod = bytearray(orig); mod[0x12] = 1
    if len([i for i in range(len(orig)) if orig[i] != mod[i]]) != 1:
        print('内部校验失败'); return 1
    write_led(p, mode, mod); time.sleep(0.4)
    rb = read_led_stable(p)
    print('写入 0x12=1，回读 =', rb[0x12] if rb else None, flush=True)

    print('阶段A（8 秒）：0x12=1 固件快闪，主机不发任何帧', flush=True)
    time.sleep(8)
    print('阶段B（8 秒）：0x12=1 固件快闪 + 主机直推白色 1-11', flush=True)
    end = time.time() + 8
    if mode == 'wired':
        req = bytearray(520); req[0] = 6; req[1] = 0x08; req[4] = 1; req[6] = 0x7A; req[7] = 0x01
        for led in range(1, 12):
            req[8 + led * 3:8 + led * 3 + 3] = b'\xff\xff\xff'
        while time.time() < end:
            p.dev.set_feature(req); time.sleep(0.03)
    else:
        data = bytes([255, 255, 255, 11] + list(range(1, 12)))
        pkt = build_packet(0x88, 1, 0, 1, data)
        while time.time() < end:
            p.dev.write(pkt, timeout_ms=600); time.sleep(0.08)
    print('阶段1 结束', flush=True)
    time.sleep(0.3)
    write_led(p, mode, orig); time.sleep(0.4)
    back = read_led_stable(p)
    ok = back == orig
    print('恢复校验: 0x12=%s 与备份一致=%s' % (back[0x12] if back else None, ok), flush=True)
    json.dump({'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
               'original_0x12': orig[0x12], 'during': 1, 'restored': bool(ok)},
              open(os.path.join(EVID, 'strip-priority-test-%s.json' % time.strftime('%H%M%S')), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    p.close()
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())