# -*- coding: utf-8 -*-
"""probe.py — 只读设备调查：枚举 HID 接口并输出完整报告（JSON + 可读文本）。
不发送任何写入或未知命令。"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

def main():
    devs = f75hid.enumerate_hid()
    interesting = [d for d in devs if d['vid'] in ('258a', '3554', '248a', '1a2c', '320f')]
    print('== 全部 HID 接口 %d 个；候选厂商 %d 个 ==' % (len(devs), len(interesting)))
    for d in interesting:
        print('-' * 90)
        print('path      : %s' % d['path'])
        print('vid:pid   : %s:%s  ver=%s' % (d['vid'], d['pid'], d['version']))
        print('product   : %r' % d['product'])
        print('mfr       : %r' % d['manufacturer'])
        print('serial    : %r' % d['serial'])
        print('usage     : page=0x%04x usage=0x%04x' % (d['usage_page'] or 0, d['usage'] or 0))
        print('reports   : in=%d out=%d feature=%d' % (d['caps']['in'], d['caps']['out'], d['caps']['feature']))
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       'evidence', 'hid-enumeration.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'all_count': len(devs), 'candidates': interesting, 'all': devs}, f,
                  ensure_ascii=False, indent=1)
    print('\n已写入', out)

if __name__ == '__main__':
    main()
