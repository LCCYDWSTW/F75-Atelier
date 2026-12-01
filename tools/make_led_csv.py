# -*- coding: utf-8 -*-
"""make_led_csv.py — 生成 03_LED地址与物理位置映射.csv"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75proto

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'docs', '03_LED地址与物理位置映射.csv')

GUESS = {
    84: '右上角列14行0 空位（旋钮/连接指示候选，未验证）',
}
GUESS[6] = 'Esc 与 F1 之间的竖条指示灯（列1行0，键位表唯一空位；官方定位为电量/状态指示灯）'
for i in range(90, 126):
    GUESS[i] = '超出 6x15 键位矩阵，可能是侧灯/指示灯/保留位（未验证）'

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows = []
    for led in range(f75proto.COLORS_N):
        key = f75proto.LED_TO_KEY.get(led)
        row = led % 6
        col = led // 6
        if key:
            src_guess = '行%d 列%d → %s' % (row, col, key)
            status = '两个独立开源项目（OpenRGB / TrueIG）一致；本轮未目视确认'
            where = '按键「%s」下方灯位（推测）' % key
        else:
            src_guess = '行%d 列%d（键位表空位）' % (row, col)
            status = '源码中无键位映射；本轮未目视确认'
            where = GUESS.get(led, '未映射，物理位置未知')
        rows.append([led, key or '', row, col, where, src_guess, '', status])
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['led_index', '键位', '矩阵行', '矩阵列', '物理位置（推测）',
                    '地址来源推导', '2026-12-01 目视结果', '状态'])
        w.writerows(rows)
    print('wrote', OUT, len(rows), 'rows')

if __name__ == '__main__':
    main()