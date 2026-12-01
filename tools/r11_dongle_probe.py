# -*- coding: utf-8 -*-
"""r11_dongle_probe.py — 2.4G 通道只读探测：在线查询、配置块、配色块、调色板、电量。"""
import sys, os, time, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def main():
    info = pick()
    if not info:
        print('未找到 2.4G 命令接口'); return
    dev = f75hid.OverlappedHid(info['path'])
    link = f75proto.DongleLink(dev)
    res = {'time': datetime.datetime.now().isoformat(timespec='seconds'),
           'interface': {'path': info['path'], 'vid': info['vid'], 'pid': info['pid'],
                         'usage_page': info['usage_page'], 'usage': info['usage'],
                         'caps': info['caps']}}
    try:
        t0 = time.time()
        try:
            online = link.online()
        except Exception as e:
            online = None
            res['online_error'] = str(e)
        res['online'] = online
        print('0x07 在线查询: %s（耗时 %.0f ms）' % (online, (time.time() - t0) * 1000))
        if not online:
            print('键盘未唤醒或不在 2.4G 通道：请按一下键盘任意键后重试')
            res['note'] = 'asleep-or-not-in-24g'
        else:
            t0 = time.time()
            led = link.read_block(0x44, 128)
            print('0x44 灯光块: %d 字节，魔数 %s（%.0f ms）' % (len(led), led[126:128].hex(), (time.time()-t0)*1000))
            dec = f75proto.decode_led_block(led)
            print('  模式 %d %s，自定义标志 %d，休眠 %s' % (dec['mode_raw'], dec['mode_name'], dec['custom_flag'], dec['sleep_seconds']))
            res['led'] = {'len': len(led), 'hex': led.hex(), 'magic': led[126:128].hex(),
                          'mode': led[10], 'custom': led[9], 'sleep': led[24]}

            c = link.read_block(0x42)
            print('0x42 单键配色: %d 字节，非零 %d' % (len(c), sum(1 for x in c if x)))
            res['colors'] = {'len': len(c), 'nonzero': sum(1 for x in c if x), 'hex': c.hex()}

            p = link.read_block(0x49)
            print('0x49 调色板: %d 字节，前 21 字节 %s' % (len(p), p[:21].hex()))
            res['palette'] = {'len': len(p), 'head': p[:21].hex()}

            try:
                b = link.read_block(0x4a)
                print('0x4a 电量: %s' % (b[:4].hex() if b else None))
                res['battery'] = b[:4].hex() if b else None
            except Exception as e:
                print('0x4a 电量读取失败:', e)
                res['battery_error'] = str(e)
    finally:
        link.close()
        dev.close()
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'r11-dongle-probe.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()