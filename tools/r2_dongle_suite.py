# -*- coding: utf-8 -*-
"""r2_dongle_suite.py — 2.4G 真机验证（只读 + 临时灯光）。
不写任何持久化配置；在线=0 时不做任何读块/发帧。"""
import sys, os, time, json, threading, ctypes
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', w.UINT), ('dwTime', w.DWORD)]
_user32 = ctypes.WinDLL('user32', use_last_error=True)
_k32 = ctypes.WinDLL('kernel32', use_last_error=True)
_k32.GetTickCount.restype = w.DWORD

def idle_ms():
    li = LASTINPUTINFO(); li.cbSize = ctypes.sizeof(LASTINPUTINFO)
    _user32.GetLastInputInfo(ctypes.byref(li))
    return (_k32.GetTickCount() - li.dwTime) & 0xFFFFFFFF

def pick():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def hsv(h):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    q, t = int(255 * (1 - f)), int(255 * f)
    return [(255, t, 0), (q, 255, 0), (0, 255, t), (0, q, 255), (t, 0, 255), (255, 0, q)][i]

def main(duration=120):
    info = pick()
    if not info:
        print('未找到 2.4G 命令接口'); return
    dev = f75hid.OverlappedHid(info['path'])
    link = f75proto.DongleLink(dev)
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'interface': {
        'vid': info['vid'], 'pid': info['pid'], 'usage_page': info['usage_page'],
        'usage': info['usage'], 'caps': info['caps']}}
    t0 = time.time()
    try:
        # 1) 等待在线
        online = False
        while time.time() - t0 < duration:
            try:
                link.queue = []
                dev.write(link._packet(0x07, 1, 0, 0, 0), timeout_ms=600)
                r = link._take(0x07, 0.8)
                if r and r[5] == 1:
                    online = True
                    break
            except Exception:
                pass
            time.sleep(0.3)
        out['online'] = online
        print('在线: %s（等待 %.0f 秒）' % (online, time.time() - t0))
        if not online:
            out['result'] = 'offline'
            print('键盘未在线，未做任何读写。')
        else:
            # 2) 四个块
            blocks = {}
            for name, cmd in (('led', 0x44), ('colors', 0x42), ('palette', 0x49), ('battery', 0x4a)):
                try:
                    t1 = time.time()
                    if name == 'led':
                        data = link.read_led()
                    elif name == 'colors':
                        data = link.read_colors()
                    elif name == 'palette':
                        data = link.read_palette()
                    else:
                        data = link.read_battery()
                    blocks[name] = {'ok': True, 'len': len(data), 'ms': round((time.time()-t1)*1000),
                                    'hex': data.hex()}
                    print('%-8s OK  %d 字节 %.0f ms  头 %s' % (name, len(data), (time.time()-t1)*1000, data[:12].hex()))
                except Exception as e:
                    blocks[name] = {'ok': False, 'error': str(e)}
                    print('%-8s 失败: %s' % (name, e))
            out['blocks'] = blocks

            # 3) 临时灯光
            frames = []
            def send(name, fn):
                t1 = time.time()
                try:
                    fn()
                    frames.append({'frame': name, 'ok': True, 'ms': round((time.time()-t1)*1000)})
                    print('帧 %-16s 已发送 %.0f ms' % (name, (time.time()-t1)*1000))
                except Exception as e:
                    frames.append({'frame': name, 'ok': False, 'error': str(e)})
                    print('帧 %-16s 失败: %s' % (name, e))

            send('all_white', lambda: link.realtime(2, bytes([255, 255, 255])))
            time.sleep(1.2)
            send('all_red', lambda: link.realtime(2, bytes([255, 0, 0])))
            time.sleep(1.2)
            send('single_led0_blue', lambda: link.realtime(1, bytes([0, 0, 255, 1, 0])))
            time.sleep(1.2)
            send('single_led6_red', lambda: link.realtime(1, bytes([255, 0, 0, 1, 6])))
            time.sleep(1.5)

            # 4) 直推期间输入兼容性（用系统空闲时间作为客观代理）
            idle_samples = []
            for i in range(20):
                link.realtime(1, bytes([255, 255, 255, 1, 12]))
                time.sleep(0.2)
                idle_samples.append(idle_ms())
            out['input_during_direct'] = {'samples': idle_samples,
                                          'min_idle_ms': min(idle_samples),
                                          'typed_during': min(idle_samples) < 800}
            print('直推期间系统空闲时间最小 %d ms（<800 说明期间有输入）' % min(idle_samples))

            send('all_off', lambda: link.realtime(2, bytes([0, 0, 0])))
            out['frames'] = frames

            # 5) 实时帧是否改动持久配置
            time.sleep(1.0)
            try:
                led2 = link.read_led()
                out['after'] = {'led_unchanged': led2.hex() == blocks.get('led', {}).get('hex')}
                print('实时帧后灯光块未变:', out['after']['led_unchanged'])
            except Exception as e:
                out['after'] = {'error': str(e)}

            # 6) 句柄级重连
            link.close(); time.sleep(0.5)
            dev2 = f75hid.OverlappedHid(info['path'])
            link2 = f75proto.DongleLink(dev2)
            ok2 = False
            try:
                link2.queue = []
                dev2.write(link2._packet(0x07, 1, 0, 0, 0), timeout_ms=600)
                r = link2._take(0x07, 1.0)
                ok2 = bool(r and r[5] == 1)
            except Exception as e:
                print('重连查询异常:', e)
            out['reconnect'] = {'online_after_reopen': ok2}
            print('重连后在线:', ok2)
            link2.close()
    finally:
        try:
            link.close()
        except Exception:
            pass
    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, 'r2-dongle-suite.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-dongle-suite.json')

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 120)
