# -*- coding: utf-8 -*-
"""r2_auto_capture.py — 被动守候：一旦设备上线，立刻跑完整验证并落盘。
用法：python tools\r2_auto_capture.py dongle|wired [秒]"""
import sys, os, time, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')
DOTNET = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'dotnet', 'dotnet.exe')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def pick_dongle():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            return d
    return None

def pick_wired():
    for d in f75hid.enumerate_hid():
        if d['vid'] == '258a' and d['pid'] == '010c' and d['caps']['feature'] >= 519:
            return d
    return None

def online(dev, link):
    try:
        link.queue = []
        dev.write(link._packet(0x07, 1, 0, 0, 0), timeout_ms=400)
        r = link._take(0x07, 0.5)
        return (r[5] == 1) if r else False
    except Exception:
        return False

def run_dongle():
    info = pick_dongle()
    dev = f75hid.OverlappedHid(info['path'])
    link = f75proto.DongleLink(dev)
    try:
        if not online(dev, link):
            return False
        print('[dongle] 在线，开始采集')
        out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'trigger': '0x07 online==1'}
        for name, fn in (('led', link.read_led), ('colors', link.read_colors),
                         ('palette', link.read_palette), ('battery', link.read_battery)):
            try:
                d = fn()
                out[name] = {'ok': True, 'len': len(d), 'hex': d.hex()}
                print('  %s: %d 字节' % (name, len(d)))
            except Exception as e:
                out[name] = {'ok': False, 'error': str(e)}
                print('  %s 失败 %s' % (name, e))
        frames = []
        for name, sub, data in (('all_white', 2, bytes([255,255,255])),
                                ('all_red', 2, bytes([255,0,0])),
                                ('single0_blue', 1, bytes([0,0,255,1,0])),
                                ('single6_red', 1, bytes([255,0,0,1,6]))):
            try:
                link.realtime(sub, data)
                frames.append({'frame': name, 'ok': True})
                print('  帧 %s 已发' % name)
            except Exception as e:
                frames.append({'frame': name, 'ok': False, 'error': str(e)})
            time.sleep(1.2)
        time.sleep(0.3)
        try:
            link.realtime(2, bytes([0,0,0]))
        except Exception:
            pass
        out['frames'] = frames
        try:
            led2 = link.read_led()
            out['after_led_unchanged'] = (led2.hex() == out.get('led', {}).get('hex'))
            print('  帧后灯光块未变:', out['after_led_unchanged'])
        except Exception as e:
            out['after_error'] = str(e)
        link.close(); time.sleep(0.5)
        dev2 = f75hid.OverlappedHid(info['path']); link2 = f75proto.DongleLink(dev2)
        out['reconnect_online'] = online(dev2, link2)
        print('  重连后在线:', out['reconnect_online'])
        link2.close()
        with open(os.path.join(EVID, 'r2-dongle-capture.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print('saved evidence/r2-dongle-capture.json')
        return True
    finally:
        try: link.close()
        except Exception: pass

def run_wired():
    info = pick_wired()
    if not info:
        return False
    print('[wired] 检测到有线接口，开始 C# 与 Python 对照')
    out = {'time': time.strftime('%Y-%m-%dT%H:%M:%S')}
    proj = os.path.join(ROOT, 'src', 'F75.Cli')
    for label, argv in (('model', ['model']), ('diag', ['diag']),
                        ('bench10', ['bench', '10', '8']),
                        ('bench20', ['bench', '20', '8']),
                        ('bench30', ['bench', '30', '8'])):
        cmd = '& "' + DOTNET + '" run --project "' + proj + '" -c Release --no-build -- ' + ' '.join(argv)
        try:
            p = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                               capture_output=True, text=True, timeout=180, encoding='utf-8', errors='replace')
            out['csharp_' + label] = (p.stdout or '') + (p.stderr or '')
            print('[' + label + '] ' + (p.stdout or '').strip()[:600])
        except Exception as e:
            out['csharp_' + label + '_error'] = str(e)
    # Python 对照
    try:
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'f75_tool.py'), '--diag'],
                           capture_output=True, text=True, timeout=90, encoding='utf-8', errors='replace')
        out['python_diag'] = (p.stdout or '') + (p.stderr or '')
        print('[python] ' + out['python_diag'].strip()[:600])
    except Exception as e:
        out['python_error'] = str(e)
    with open(os.path.join(EVID, 'r2-wired-capture.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('saved evidence/r2-wired-capture.json')
    return True

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'dongle'
    dur = int(sys.argv[2]) if len(sys.argv) > 2 else 1800
    t0 = time.time()
    while time.time() - t0 < dur:
        try:
            done = run_dongle() if mode == 'dongle' else run_wired()
            if done:
                print('采集完成，退出守候')
                return
        except Exception as e:
            print('守候中异常:', e)
        time.sleep(2)
    print('守候超时（%d 秒）' % dur)

if __name__ == '__main__':
    main()