# -*- coding: utf-8 -*-
"""r11_dongle_id.py — 2.4G 接收器只读识别（不写任何配置）。"""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def main():
    devs = [d for d in f75hid.enumerate_hid() if d['vid'] == '3554' and d['pid'] == 'fa09']
    print('3554:FA09 接口数:', len(devs))
    for d in devs:
        print('  %-60s page=0x%04x usage=0x%04x in=%d out=%d feat=%d' % (
            d['path'].split('#')[-2], d['usage_page'] or 0, d['usage'] or 0,
            d['caps']['in'], d['caps']['out'], d['caps']['feature']))
    cand = [d for d in devs if (d['usage_page'] or 0) == 0xff02]
    print('候选命令接口（usage page 0xFF02）:', len(cand))
    for d in cand:
        print('   ->', d['path'].split('#')[-2], 'usage=0x%04x' % (d['usage'] or 0),
              'in=%d out=%d' % (d['caps']['in'], d['caps']['out']))
    path = os.path.join(EVID, 'r11-dongle-enum.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'time': datetime.datetime.now().isoformat(timespec='seconds'),
                   'interfaces': devs, 'candidates': cand}, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()
