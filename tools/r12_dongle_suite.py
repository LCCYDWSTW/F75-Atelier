# -*- coding: utf-8 -*-
"""r12_dongle_suite.py — 2.4G 通道完整验证：识别 → 只读块 → 临时灯光 → 重连。
在线查询不通时轮询等待（最多 wait_s 秒），不向离线设备写任何东西。"""
import sys, os, time, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')
WAIT_S = int(sys.argv[1]) if len(sys.argv) > 1 else 240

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
    out = {'time': datetime.datetime.now().isoformat(timespec='seconds'),
           'interface': {'vid': info['vid'], 'pid': info['pid'],
                         'usage_page': info['usage_page'], 'usage': info['usage'],
                         'caps': info['caps']}}
    t_start = time.time()
    try:
        # 1) 等待在线
        online, waited = False, 0
        while time.time() - t_start < WAIT_S:
            try:
                if link.online():
                    online = True
                    break
            except Exception:
                pass
            waited = time.time() - t_start
            if int(waited) % 15 == 0:
                print('  等待键盘上线… %.0f 秒（在线=否）' % waited)
            time.sleep(1.0)
        out['online'] = online
        out['waited_s'] = round(waited, 1)
        print('在线状态: %s（等待 %.0f 秒）' % (online, waited))
        if not online:
            out['result'] = 'offline-timeout'
            print('键盘始终未上线，未做任何写入。请按键唤醒后重跑。')
        else:
            # 2) 只读块
            led = link.read_led()
            col = link.read_colors()
            pal = link.read_palette()
            dec = f75proto.decode_led_block(led)
            print('灯光块 %d 字节 魔数 %s 模式 %d 自定义 %d 休眠 %s' % (len(led), led[126:128].hex(),
                  dec['mode_raw'], dec['custom_flag'], dec['sleep_seconds']))
            print('配色块 %d 字节 非零 %d' % (len(col), sum(1 for x in col if x)))
            print('调色板 %d 字节 头 %s' % (len(pal), pal[:12].hex()))
            bat = None
            try:
                b = link.read_battery()
                bat = b[0] if b and b[0] <= 100 else None
                print('电量: %s%%' % bat)
            except Exception as e:
                print('电量读取失败:', e)
            out['blocks'] = {'led_len': len(led), 'led_hex': led.hex(), 'mode': dec['mode_raw'],
                             'custom': dec['custom_flag'], 'sleep': dec['sleep_seconds'],
                             'colors_len': len(col), 'colors_nonzero': sum(1 for x in col if x),
                             'palette_len': len(pal), 'palette_head': pal[:12].hex(),
                             'battery': bat}

            # 3) 临时灯光（0x88 实时流）
            frames = []
            try:
                t0 = time.time()
                link.realtime(2, bytes([255, 255, 255]))
                frames.append({'frame': 'all_white', 'ms': round((time.time()-t0)*1000)})
                time.sleep(1.0)
                t0 = time.time()
                link.realtime(2, bytes([255, 0, 0]))
                frames.append({'frame': 'all_red', 'ms': round((time.time()-t0)*1000)})
                time.sleep(1.0)
                t0 = time.time()
                link.realtime(1, bytes([0, 0, 255, 1, 0]))
                frames.append({'frame': 'single_led0_blue', 'ms': round((time.time()-t0)*1000)})
                time.sleep(1.0)
                t0 = time.time()
                link.realtime(1, bytes([255, 0, 0, 1, 6]))
                frames.append({'frame': 'single_led6_red', 'ms': round((time.time()-t0)*1000)})
                time.sleep(1.5)
                link.realtime(2, bytes([0, 0, 0]))
                frames.append({'frame': 'all_off'})
                print('实时帧已发送 %d 条' % len(frames))
            except Exception as e:
                frames.append({'error': str(e)})
                print('实时帧发送异常:', e)
            out['realtime'] = frames
            time.sleep(1.2)

            # 4) 临时灯效是否改动持久配置
            led2 = link.read_led()
            col2 = link.read_colors()
            out['after'] = {'led_unchanged': led2 == led, 'colors_unchanged': col2 == col}
            print('实时帧后：灯光块未变 %s | 配色块未变 %s'
                  % (out['after']['led_unchanged'], out['after']['colors_unchanged']))

            # 5) 重连测试（关闭句柄后重开）
            link.close(); time.sleep(0.5)
            dev2 = f75hid.OverlappedHid(info['path'])
            link2 = f75proto.DongleLink(dev2)
            ok2 = False
            try:
                ok2 = link2.online()
            except Exception as e:
                print('重连查询异常:', e)
            print('重连后在线查询: %s' % ok2)
            out['reconnect'] = {'online_after_reopen': ok2}
            link2.close()
    finally:
        try:
            link.close()
        except Exception:
            pass
        try:
            dev.close()
        except Exception:
            pass
    os.makedirs(EVID, exist_ok=True)
    path = os.path.join(EVID, 'r12-dongle-tests.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved', path)

if __name__ == '__main__':
    main()