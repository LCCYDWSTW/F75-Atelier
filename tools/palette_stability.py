# -*- coding: utf-8 -*-
"""palette_stability.py — 用正确地址 (0,1,0) 做长时间只读稳定性测试。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto, readprobe

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def build(cmd, size, lenbyte=1):
    req = bytearray(520)
    req[0] = 6
    req[1] = cmd
    req[4] = lenbyte      # 正确地址字节
    req[6] = size & 0xFF
    req[7] = (size >> 8) & 0xFF
    return req

def read(dev, cmd, size):
    dev.set_feature(build(cmd, size))
    time.sleep(0.12)
    for _ in range(6):
        try:
            resp = dev.get_feature(520, report_id=6)
        except OSError:
            time.sleep(0.06); continue
        if resp and resp[0] == 6 and resp[1] == cmd:
            return f75proto.payload(resp)
        time.sleep(0.06)
    return None

def main():
    info = readprobe.find_cmd_iface()
    dev = f75hid.HidDevice(info['path'])
    out = {}
    try:
        pal, led, col = [], [], []
        t0 = time.time()
        for i in range(20):
            p = read(dev, 0x8a, 512)
            if p: pal.append(p)
            time.sleep(2.0)
        p_stable = sum(1 for j in range(512) if all(x[j] == pal[0][j] for x in pal))
        print('调色板 20 次（间隔 2s，共 %.0fs）: 稳定字节 %d/512, 尾 4 字节 %s' % (time.time()-t0, p_stable, pal[0][-4:].hex()))
        print('  前 42 字节:', pal[0][:42].hex())
        out['palette'] = {'samples': len(pal), 'stable_bytes': p_stable,
                          'head': pal[0][:42].hex(), 'tail': pal[0][-4:].hex()}

        for i in range(3):
            l = read(dev, 0x84, 128)
            if l: led.append(l)
            time.sleep(0.5)
        l_stable = all(x == led[0] for x in led)
        print('灯光块 3 次: 稳定 %s, 魔数 %s, 模式 %d' % (l_stable, led[0][126:128].hex(), led[0][10]))
        out['led'] = {'stable': l_stable, 'magic': led[0][126:128].hex(), 'mode': led[0][10]}

        for i in range(3):
            c = read(dev, 0x86, 378)
            if c: col.append(c)
            time.sleep(0.5)
        c_stable = all(x == col[0] for x in col)
        print('单键配色 3 次: 稳定 %s, 非零字节 %d' % (c_stable, sum(1 for x in col[0] if x)))
        out['colors'] = {'stable': c_stable, 'nonzero': sum(1 for x in col[0] if x)}
    finally:
        dev.close()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'r11-palette-stability.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()
