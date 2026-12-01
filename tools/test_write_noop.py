# -*- coding: utf-8 -*-
"""test_write_noop.py — 写入等值灯光块并回读比对（不改变任何可见设置）。"""
import sys, os, time, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75_tool, f75proto

s = f75_tool.Session()
s.connect('wired')
led = s.read_led()
print('原块校验: 魔数 %s' % (f75proto.decode_led_block(led)['magic_ok']))
t0 = time.time()
s.write_led(led)
t1 = time.time()
back = s.read_led()
print('写入耗时 %.0f ms，读回长度 %d' % ((t1 - t0) * 1000, len(back)))
print('回读一致: %s' % (back == led))
if back != led:
    diff = [(i, led[i], back[i]) for i in range(128) if led[i] != back[i]]
    print('差异字节:', diff[:10])
# 调色板等值写入
pal = s.read_palette()
s.write_palette(pal)
back2 = s.read_palette()
print('调色板回读一致: %s' % (back2 == pal))
# 单键配色块等值写入
col = s.link.read_colors()
print('配色块长度:', len(col), '灯位数:', f75proto.led_count(col))
s.link.write_colors(col)
back3 = s.link.read_colors()
print('配色块回读一致: %s' % (back3 == col))
ev = {'time': datetime.datetime.now().isoformat(timespec='seconds'),
      'write_ms': round((t1 - t0) * 1000), 'led_equal': back == led,
      'palette_equal': back2 == pal, 'colors_equal': back3 == col,
      'colors_len': len(col), 'led_hex': led.hex()}
path = os.path.join(f75_tool.EVID_DIR, 'write-noop-test.json')
os.makedirs(f75_tool.EVID_DIR, exist_ok=True)
with open(path, 'w', encoding='utf-8') as f:
    json.dump(ev, f, ensure_ascii=False, indent=1)
print('saved', path)
s.close()
