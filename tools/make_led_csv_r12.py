# -*- coding: utf-8 -*-
"""make_led_csv_r12.py — 用实测结果生成 R1.2 映射表。"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r11_layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'reports', 'R1.2', '02_LED物理地址映射_R1.2.csv')
SCAN = os.path.join(ROOT, 'evidence', 'led-scan-r11.json')

VERDICT_CN = {'ok': '已实测：正常发光', 'wrong': '已实测：位置错误',
              'none': '已实测：无发光', 'other': '已实测：其他区域也亮'}

def main():
    res = {}
    if os.path.exists(SCAN):
        res = json.load(open(SCAN, encoding='utf-8')).get('results', {})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows = []
    for led in range(126):
        name = L.NAME_BY_LED.get(led, '')
        row, col = led % 6, led // 6
        r = res.get(str(led))
        if name:
            where = '按键 %s 下方灯位' % name
            src = '地址公式 6*列+行，两开源项目一致'
        else:
            where = '无对应按键'
            src = '键位表空位'
        if r:
            observed = VERDICT_CN.get(r['verdict'], r['verdict'])
            level = '已实测'
            note = r.get('expect', '')
        else:
            observed = '未测'
            level = '源码支持' if name else '未验证'
            note = '竖条位置（官方定位为状态指示灯）' if led == 6 else ('旋钮附近空位' if led == 84 else '')
        rows.append([led, name, row, col, where, src, observed, level, note])
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['led_index', '键位', '矩阵行', '矩阵列', '物理位置', '地址来源',
                    'R1.1 目视判定', '证据等级', '备注'])
        w.writerows(rows)
    ok = sum(1 for a in res.values() if a['verdict'] == 'ok')
    print('wrote %s (%d 行, 已实测 %d 条, 其中正常 %d)' % (OUT, len(rows), len(res), ok))

if __name__ == '__main__':
    main()
