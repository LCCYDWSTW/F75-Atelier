# -*- coding: utf-8 -*-
"""r12_state_check.py — 检查扫描后原灯效是否恢复，并核对与快照的一致性。"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75_tool, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def main():
    scan = json.load(open(os.path.join(EVID, 'led-scan-r11.json'), encoding='utf-8'))
    before = scan['before']
    s = f75_tool.Session(); s.connect('wired')
    try:
        led = s.read_led()
        col = s.link.read_colors()
        pal = s.read_palette()
        dec = f75proto.decode_led_block(led)
        print('当前模式 %d %s，自定义标志 %d，休眠 %s 秒' % (dec['mode_raw'], dec['mode_name'], dec['custom_flag'], dec['sleep_seconds']))
        same_led = led.hex() == before['led']
        same_col = col.hex() == before['colors']
        same_pal = pal.hex() == before['palette']
        print('与扫描前快照对比：灯光块 %s | 配色块 %s | 调色板 %s' % (same_led, same_col, same_pal))
        if not same_led:
            diff = [(i, before['led'][i*2:i*2+2], led[i*2:i*2+2]) for i in range(128) if before['led'][i*2:i*2+2] != led[i*2:i*2+2]]
            print('灯光块差异:', diff[:12])
        # 与最近一次备份对比
        bks = sorted(glob.glob(os.path.join(os.path.dirname(EVID), 'backup', '*.json')))
        if bks:
            b0 = json.load(open(bks[0], encoding='utf-8'))
            print('与最早备份(%s)对比：灯光块 %s' % (os.path.basename(bks[0]),
                  b0.get('led_hex') == led.hex()))
        out = {'time': __import__('datetime').datetime.now().isoformat(timespec='seconds'),
               'mode': dec['mode_raw'], 'mode_name': dec['mode_name'],
               'custom': dec['custom_flag'], 'sleep': dec['sleep_seconds'],
               'led_restored': same_led, 'colors_restored': same_col, 'palette_restored': same_pal}
        with open(os.path.join(EVID, 'r12-restore-check.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print('saved evidence/r12-restore-check.json')
    finally:
        s.close()

if __name__ == '__main__':
    main()
