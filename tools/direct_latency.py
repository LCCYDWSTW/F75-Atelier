# -*- coding: utf-8 -*-
"""direct_latency.py — 测量 0x08 单帧发送耗时与可达帧率。"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75_tool, f75proto

s = f75_tool.Session(); s.connect('wired')
try:
    frame = [(0, 0, 0)] * 126
    frame[0] = (255, 255, 255)
    n = 60
    t0 = time.time()
    for _ in range(n):
        s.link.direct(frame)
    dt = time.time() - t0
    print('单帧平均耗时 %.2f ms → 理论上限 %.1f 帧/秒' % (dt / n * 1000, n / dt))
    out = {'frames': n, 'seconds': round(dt, 3), 'ms_per_frame': round(dt / n * 1000, 2),
           'max_hz': round(n / dt, 1)}
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence', 'r11-direct-latency.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved')
finally:
    s.close()
