# -*- coding: utf-8 -*-
"""restore_palette.py — 把出厂调色板写回（0x0a），用于修正等值测试中可能写入的无效数据。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75_tool, f75proto

ev = os.path.join(f75_tool.EVID_DIR, 'wired-blocks.json')
d = json.load(open(ev, encoding='utf-8'))
raw = bytes.fromhex(d['blocks']['rgb_table']['hex'])
print('出厂调色板块 %d 字节，尾部魔数: %s' % (len(raw), raw[506:508].hex()))
print('前 21 字节:', f75proto.hexs(raw, 21))

s = f75_tool.Session(); s.connect('wired')
s.write_palette(raw)
print('已写回 512 字节出厂调色板')
s.close()
