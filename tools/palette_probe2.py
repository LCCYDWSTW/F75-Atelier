# -*- coding: utf-8 -*-
"""palette_probe2.py — 严格校验命令回显的 0x8A 调查。
每一块响应都必须 echo 等于请求命令，否则继续 GET（最多 8 次），并记录需要几次才拿到。
"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto, readprobe

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def build(cmd, size, sub, addr):
    req = bytearray(520)
    req[0] = 6
    req[1] = cmd
    req[2] = sub
    req[3], req[4], req[5] = addr
    req[6] = size & 0xFF
    req[7] = (size >> 8) & 0xFF
    return req

def request(dev, cmd, size, sub=0, addr=(0, 0, 1), tries=8, gap=0.05):
    dev.set_feature(build(cmd, size, sub, addr))
    time.sleep(gap)
    for k in range(tries):
        try:
            resp = dev.get_feature(520, report_id=6)
        except OSError:
            time.sleep(gap)
            continue
        if resp and resp[0] == 6 and resp[1] == cmd:
            return f75proto.payload(resp), k + 1, None
        time.sleep(gap)
    return None, tries, resp[1] if resp else None

def main():
    info = readprobe.find_cmd_iface()
    if not info:
        print('no device'); return
    dev = f75hid.HidDevice(info['path'])
    out = []
    try:
        for cmd, size in ((0x84, 128), (0x86, 378), (0x8a, 512)):
            for addr in ((0, 0, 1), (0, 1, 0), (0, 0, 0)):
                samples, attempts = [], []
                for i in range(3):
                    d, k, bad = request(dev, cmd, size, 0, addr)
                    attempts.append('%s/%d' % ('ok' if d else 'fail(%s)' % bad, k))
                    if d is not None:
                        samples.append(d)
                    time.sleep(0.2)
                if samples:
                    stable = all(s == samples[0] for s in samples)
                    head = samples[0][:16].hex()
                    tail = samples[0][-4:].hex()
                    magic = samples[0][126:128].hex() if len(samples[0]) >= 128 else '-'
                else:
                    stable, head, tail, magic = False, '-', '-', '-'
                print('cmd=0x%02x addr=%s stable=%-5s len=%d head=%s tail=%s [126:128]=%s attempts=%s'
                      % (cmd, addr, stable, len(samples[0]) if samples else 0, head, tail, magic, ','.join(attempts)))
                out.append({'cmd': '0x%02x' % cmd, 'addr': addr, 'stable': stable,
                            'head': head, 'tail': tail, 'attempts': attempts,
                            'len': len(samples[0]) if samples else 0})
        # 额外：0x84 读取在 addr=(0,1,0) 下连续 5 次
        print('== 0x84 addr=(0,1,0) 连续 5 次 ==')
        vals = []
        for i in range(5):
            d, k, bad = request(dev, 0x84, 128, 0, (0, 1, 0))
            if d: vals.append(d)
            time.sleep(0.15)
        if vals:
            print('  稳定:', all(v == vals[0] for v in vals), '首字节:', vals[0][:8].hex(), '魔数:', vals[0][126:128].hex())
    finally:
        dev.close()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'r11-palette-probe2.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()
