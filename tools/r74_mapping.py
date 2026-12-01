# -*- coding: utf-8 -*-
"""r74_mapping.py — R7.4 灯位重测：分组点亮非按键候选地址，用户目视确认。
仅临时直推帧，不写配置。"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe

GROUPS = [
    ('G1 地址6', [6], (255, 0, 0), 8),
    ('G2 23/29/41/47/65/71/75/76', [23, 29, 41, 47, 65, 71, 75, 76], (0, 255, 0), 8),
    ('G3 84/90-95', [84, 90, 91, 92, 93, 94, 95], (0, 0, 255), 8),
    ('G4 96-125', list(range(96, 126)), (255, 255, 255), 8),
    ('G5 地址1（对照：应为 ~ 键）', [1], (255, 0, 255), 8),
]


def build_frame(assign):
    frame = {}
    for led, c in assign.items():
        if 0 <= led < 126:
            frame[led] = c
    return frame


def hold(p, assign, secs):
    end = time.time() + secs
    if p.mode == 'wired':
        req = bytearray(520); req[0] = 6; req[1] = 0x08; req[4] = 1; req[6] = 0x7A; req[7] = 0x01
        for led, c in assign.items():
            req[8 + led * 3:8 + led * 3 + 3] = bytes(c)
        while time.time() < end:
            p.dev.set_feature(req); time.sleep(0.03)
    else:
        # 无线：逐色分组 sub=1
        groups = {}
        for led, c in assign.items():
            groups.setdefault(c, []).append(led)
        data = b''
        for c, leds in groups.items():
            data += bytes(c) + bytes([len(leds)]) + bytes(leds)
        total = max(1, (len(data) + 13) // 14)
        for idx in range(total):
            chunk = data[idx * 14:(idx + 1) * 14]
            pkt = bytearray(20)
            pkt[0] = 0x13; pkt[1] = 0x88; pkt[2] = total; pkt[3] = idx
            pkt[4] = (1 << 4) | len(chunk)
            pkt[5:5 + len(chunk)] = chunk
            pkt[19] = sum(pkt[:19]) & 0xFF
            p.dev.write(bytes(pkt), timeout_ms=600)
            time.sleep(0.008)
        time.sleep(0.02)


def main():
    p = Probe(); mode = p.connect()
    # 若当前有线接口只是充电而键盘在 2.4G，强制走无线
    try:
        import strip_probe as sp
        dg = sp.pick_dongle()
        if dg and os.environ.get('F75_FORCE_DONGLE') == '1':
            p.close()
            p = Probe(); p.mode = 'dongle'; p.dev = sp.f75hid.OverlappedHid(dg['path']); p._start_reader()
            mode = 'dongle'
    except Exception as e:
        print('force dongle failed', e)
    print('mode', mode, 'online', p.read_battery() if mode == 'dwang' else '-', flush=True)
    for name, ids, color, secs in GROUPS:
        print('点亮 %s 颜色 %s，%d 秒' % (name, color, secs), flush=True)
        hold(p, {i: color for i in ids}, secs)
        time.sleep(0.6)
    # 全灭
    hold(p, {}, 2)
    p.close()
    print('done', flush=True)


if __name__ == '__main__':
    main()