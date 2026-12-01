# -*- coding: utf-8 -*-
"""make_led_csv_r11.py — 生成 R1.1 版 LED 物理地址映射表。"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75proto, r11_layout as L

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'reports', 'R1.1', '02_LED物理地址映射_R1.1.csv')

NOTE = {
    6: '官方定位为电量/状态指示灯；地址是否为可寻址 RGB 待目视确认（不得从空位推断）',
    84: '键位表空位，右上角旋钮附近；身份未知',
}
for _i in range(90, 126):
    NOTE[_i] = '超出 6x15 键位矩阵；身份未知（可能是灯位表冗余/未知区域）'

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows = []
    for led in range(126):
        name = L.NAME_BY_LED.get(led, '')
        row, col = led % 6, led // 6
        if name:
            where = '按键 %s 下方灯位' % name
            src = 'OpenRGB 与 TrueIG 两项目一致（行%d 列%d）' % (row, col)
            stage = '源码支持'
        else:
            where = '无对应按键'
            src = '行%d 列%d 空位' % (row, col)
            stage = '推测/未验证'
        rows.append([led, name, row, col, where, src, '', stage, NOTE.get(led, '')])
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['led_index', '键位', '矩阵行', '矩阵列', '物理位置（假设）',
                    '地址来源', 'R1.1 目视判定', '等级', '备注'])
        w.writerows(rows)
    print('wrote', OUT, len(rows), 'rows')

if __name__ == '__main__':
    main()
