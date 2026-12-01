# -*- coding: utf-8 -*-
"""r11_direct_tests.py — 直推通道 0x08 的客观验证（不依赖目视）。
覆盖：是否改写持久配置、帧多样性、持续刷新稳定性、停止后的状态。
"""
import sys, os, time, json, threading, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto, f75_tool

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')
N = 126

def hsv(h):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    q, t = int(255 * (1 - f)), int(255 * f)
    return [(255, t, 0), (q, 255, 0), (0, 255, t), (0, q, 255), (t, 0, 255), (255, 0, q)][i]

def main():
    s = f75_tool.Session()
    s.connect('wired')
    lock = threading.Lock()
    out = {'time': datetime.datetime.now().isoformat(timespec='seconds'), 'channel': '0x08 direct'}
    try:
        with lock:
            led0 = s.read_led()
            col0 = s.link.read_colors()
            pal0 = s.read_palette()
        out['before'] = {'led_mode': led0[10], 'led_hex': led0.hex()[:64],
                         'colors_nonzero': sum(1 for x in col0 if x),
                         'palette_head': pal0[:21].hex()}

        eng = f75proto.DirectEngine(s.link, count=N, hz=30, lock=lock)
        eng.start()
        time.sleep(0.5)

        # 1) 帧多样性：确认 5 种画面都能发出且不报错
        cases = {
            'single_red': [(255, 0, 0)] + [(0, 0, 0)] * (N - 1),
            'single_green': [(0, 255, 0)] + [(0, 0, 0)] * (N - 1),
            'single_blue': [(0, 0, 255)] + [(0, 0, 0)] * (N - 1),
            'all_white': [(255, 255, 255)] * N,
            'all_off': [(0, 0, 0)] * N,
        }
        for name, frame in cases.items():
            eng.set_frame(frame)
            time.sleep(1.0)
            out.setdefault('frames', {})[name] = {'ok': True, 'nonblack': sum(1 for c in frame if any(c))}
            print('帧 %-13s 已发送（非黑灯位 %d）' % (name, out['frames'][name]['nonblack']))

        multi = [(0, 0, 0)] * N
        multi[0], multi[12], multi[18] = (255, 0, 0), (0, 255, 0), (0, 0, 255)
        eng.set_frame(multi)
        time.sleep(1.0)
        print('帧 multi_esc_f1_f2 已发送')

        grad = [hsv((i // 6) / 14.0) for i in range(N)]
        eng.set_frame(grad)
        time.sleep(1.0)
        print('帧 gradient 已发送')

        # 2) 持续刷新稳定性：10 秒
        f0 = eng.frames_sent
        t0 = time.time()
        time.sleep(10.0)
        frames = eng.frames_sent - f0
        dur = time.time() - t0
        out['soak'] = {'frames': frames, 'seconds': round(dur, 1), 'hz': round(frames / dur, 1)}
        print('持续刷新 %d 帧 / %.1f 秒 = %.1f Hz（目标 30 Hz）' % (frames, dur, frames / dur))

        # 3) 停止直推
        eng.all_off()
        time.sleep(0.8)
        eng.stop()
        time.sleep(1.2)

        # 4) 停止后持久配置是否被改动
        with lock:
            led1 = s.read_led()
            col1 = s.link.read_colors()
            pal1 = s.read_palette()
        out['after'] = {'led_mode': led1[10], 'led_hex': led1.hex()[:64],
                        'colors_nonzero': sum(1 for x in col1 if x),
                        'palette_head': pal1[:21].hex()}
        out['led_unchanged'] = (led0 == led1)
        out['colors_unchanged'] = (col0 == col1)
        out['palette_unchanged'] = (pal0 == pal1)
        print('停止后：灯光块未变 %s | 配色块未变 %s | 调色板未变 %s'
              % (out['led_unchanged'], out['colors_unchanged'], out['palette_unchanged']))
    finally:
        s.close()
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'r11-direct-tests.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()
