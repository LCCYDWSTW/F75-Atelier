# -*- coding: utf-8 -*-
"""palette_probe.py — 0x8A 调色板读取异常调查（只读）。
变量：等待时间、请求长度、sub/层字节、地址字节、连续读取次数。
"""
import sys, os, time, json, ctypes
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto, readprobe

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def build(cmd, size, sub=0, addr=(0, 0, 1)):
    req = bytearray(520)
    req[0] = 6
    req[1] = cmd
    req[2] = sub
    req[3] = addr[0]
    req[4] = addr[1]
    req[5] = addr[2]
    req[6] = size & 0xFF
    req[7] = (size >> 8) & 0xFF
    return req

def read_once(dev, cmd, size, delay, sub=0, addr=(0, 0, 1), buf_len=520):
    dev.set_feature(build(cmd, size, sub, addr))
    time.sleep(delay)
    try:
        resp = dev.get_feature(buf_len, report_id=6)
    except OSError as e:
        return None, str(e)
    if not resp or resp[0] != 6:
        return None, 'no report id'
    data = f75proto.payload(resp)
    ok = resp[1] == cmd
    return data, ('cmd_ok' if ok else 'cmd_mismatch:%02x' % resp[1])

def stability(dev, cmd, size, delay, sub=0, addr=(0,0,1), n=3, gap=0.25):
    vals, notes = [], []
    for i in range(n):
        d, note = read_once(dev, cmd, size, delay, sub, addr)
        vals.append(d)
        notes.append(note)
        time.sleep(gap)
    if any(v is None for v in vals):
        return {'stable': False, 'note': notes[0], 'len': 0}
    same = all(v == vals[0] for v in vals)
    return {'stable': same, 'len': len(vals[0]), 'note': ','.join(set(notes)),
            'head': vals[0][:12].hex()}

def main():
    info = readprobe.find_cmd_iface()
    if not info:
        print('no device'); return
    dev = f75hid.HidDevice(info['path'])
    results = []
    try:
        print('== 1. 等待时间对 0x8a 稳定性的影响（size=512）==')
        for delay in (0.02, 0.05, 0.15, 0.30, 0.60, 1.00):
            r = stability(dev, 0x8a, 512, delay)
            print('  delay=%.2fs stable=%-5s len=%d %s' % (delay, r['stable'], r.get('len', 0), r.get('head', '')))
            results.append({'test': 'delay', 'delay': delay, 'result': r})

        print('== 2. 请求长度对 0x8a 的影响（delay=0.30）==')
        for size in (21, 126, 147, 252, 399, 420, 441, 512):
            r = stability(dev, 0x8a, size, 0.30)
            print('  size=%-4d stable=%-5s len=%-4d %s' % (size, r['stable'], r.get('len', 0), r.get('head', '')))
            results.append({'test': 'size', 'size': size, 'result': r})

        print('== 3. sub/地址字节的影响（size=512, delay=0.30）==')
        for sub in (0, 1, 2):
            for addr in ((0, 0, 1), (0, 0, 0), (0, 1, 0)):
                r = stability(dev, 0x8a, 512, 0.30, sub, addr)
                print('  sub=%d addr=%s stable=%-5s %s' % (sub, addr, r['stable'], r.get('head', '')))
                results.append({'test': 'sub_addr', 'sub': sub, 'addr': addr, 'result': r})

        print('== 4. 对照：0x84 / 0x86 / 0x83 同条件（delay=0.30）==')
        for cmd, size in ((0x84, 128), (0x86, 378), (0x83, 512)):
            r = stability(dev, cmd, size, 0.30)
            print('  cmd=0x%02x size=%-4d stable=%-5s len=%-4d %s' % (cmd, size, r['stable'], r.get('len', 0), r.get('head', '')))
            results.append({'test': 'control', 'cmd': cmd, 'size': size, 'result': r})

        print('== 5. 连读 10 次，统计逐字节稳定性（0x8a, size=512, delay=0.30）==')
        vals = []
        for i in range(10):
            d, note = read_once(dev, 0x8a, 512, 0.30)
            if d: vals.append(d)
            time.sleep(0.2)
        if vals:
            stable_bytes = sum(1 for j in range(len(vals[0])) if all(v[j] == vals[0][j] for v in vals))
            print('  样本 %d 份，长度 %d，完全稳定字节 %d / %d' % (len(vals), len(vals[0]), stable_bytes, len(vals[0])))
            # 是否所有读取都是 0x5aa5 结尾
            tails = set(v[506:508].hex() for v in vals if len(v) >= 508)
            print('  506..507 取值集合:', tails)
            results.append({'test': 'multi_read', 'samples': len(vals), 'len': len(vals[0]),
                            'stable_bytes': stable_bytes, 'tails': list(tails)})
    finally:
        dev.close()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'r11-palette-probe.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()
