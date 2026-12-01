# -*- coding: utf-8 -*-
"""demo_direct.py — 直推模式演示：只点亮指定 LED 地址，逐个切换。不写闪存。"""
import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto, f75_tool

N = 126
class Direct:
    def __init__(self, link):
        self.link = link
        self.frame = [(0, 0, 0)] * N
        self.on = True
        self.t = threading.Thread(target=self.loop); self.t.daemon = True; self.t.start()
    def loop(self):
        while self.on:
            try:
                self.link.direct(self.frame)
            except Exception as e:
                print('direct error', e); return
            time.sleep(0.03)
    def set_only(self, idx, rgb=(255, 255, 255)):
        f = [(0, 0, 0)] * N
        if 0 <= idx < N:
            f[idx] = rgb
        self.frame = f
    def stop(self):
        self.on = False
        time.sleep(0.1)

def main(seq):
    s = f75_tool.Session()
    s.connect('wired')
    led_before = s.read_led()
    d = Direct(s.link)
    try:
        for idx, hold in seq:
            d.set_only(idx)
            print('LED %-3d %-12s %.1fs' % (idx, f75proto.LED_TO_KEY.get(idx, 'unmapped'), hold))
            time.sleep(hold)
        d.set_only(-1)
        time.sleep(0.4)
    finally:
        d.stop()
        time.sleep(0.3)
        # 恢复：重写原灯光块，确保键盘回到原灯效
        s.write_led(led_before)
        print('已重写原灯光块，键盘回到原灯效')
        s.close()

if __name__ == '__main__':
    seq = [(0, 2.0), (12, 2.0), (18, 2.0)]
    main(seq)
