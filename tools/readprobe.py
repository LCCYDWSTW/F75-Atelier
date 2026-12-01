# -*- coding: utf-8 -*-
"""readprobe.py — F75 有线接口的只读调查。
只发送 GET 家族命令（0x80|cmd），不发送任何写入命令。
用法：
  python tools\readprobe.py descriptor
  python tools\readprobe.py read 84 128
  python tools\readprobe.py sweep
"""
import sys, os, json, ctypes
from ctypes import wintypes as w
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid

ERR_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'evidence')

IOCTL_HID_GET_REPORT_DESCRIPTOR = 0x000B0000

def find_cmd_iface():
    """有线 F75：258a:010c，usage_page 0xff00，feature 报告 520 字节。"""
    for d in f75hid.enumerate_hid():
        if d['vid'] == '258a' and d['pid'] == '010c' and d['caps']['feature'] >= 519:
            return d
    return None

def get_descriptor(dev_info):
    """从注册表读取 HID 报告描述符（IOCTL_HID_GET_REPORT_DESCRIPTOR 在此驱动上被拒绝）。"""
    import winreg
    # 由设备接口路径反推 Enum\HID 子键名，例如 VID_258A&PID_010C&MI_01&COL06
    low = dev_info['path'].lower()
    import re
    m = re.search(r'hid#(vid_[0-9a-f]{4}&pid_[0-9a-f]{4}(?:&mi_[0-9a-f]{2})?(?:&col[0-9a-f]{2})?)#',
                  low)
    if not m:
        raise OSError('无法从路径解析设备键')
    key_want = m.group(1).upper()
    sep = chr(92)
    root = sep.join(['SYSTEM', 'CurrentControlSet', 'Enum', 'HID'])
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as rootk:
        names = [winreg.EnumKey(rootk, j) for j in range(winreg.QueryInfoKey(rootk)[0])]
    match = [n for n in names if n.upper() == key_want]
    if not match:
        raise OSError('注册表中找不到设备键 %s' % key_want)
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root + sep + match[0]) as k:
        for j in range(winreg.QueryInfoKey(k)[0]):
            inst = winreg.EnumKey(k, j)
            for sub in ('Device Parameters', 'Device Parameters' + sep + 'WdmUsb'):
                try:
                    with winreg.OpenKey(k, inst + sep + sub) as dk:
                        val, _ = winreg.QueryValueEx(dk, 'ReportDescriptor')
                        return bytes(val)
                except OSError:
                    continue
    raise OSError('未找到 ReportDescriptor')

def parse_descriptor(raw):
    """极简 HID 描述符解析：输出每个 report ID 的 feature/input/output 字节数。"""
    i = 0
    report_id = 0
    size = count = 0
    usage_page = 0
    out = {}
    collections = []
    depth = 0
    while i < len(raw):
        b = raw[i]
        if b == 0xFE:                      # long item
            i += 3 + raw[i + 1]
            continue
        tag = (b >> 4) & 0x0F
        typ = (b >> 2) & 0x03
        n = b & 0x03
        nbytes = [0, 1, 2, 4][n]
        data = int.from_bytes(raw[i + 1:i + 1 + nbytes], 'little') if nbytes else 0
        i += 1 + nbytes
        if typ == 1 and tag == 8:          # Input
            key = (report_id, 'in')
            out[key] = out.get(key, 0) + (size * count + 7) // 8
        elif typ == 1 and tag == 9:        # Output
            key = (report_id, 'out')
            out[key] = out.get(key, 0) + (size * count + 7) // 8
        elif typ == 1 and tag == 11:       # Feature
            key = (report_id, 'feature')
            out[key] = out.get(key, 0) + (size * count + 7) // 8
        elif typ == 0 and tag == 7:        # Report Size
            size = data
        elif typ == 0 and tag == 9:        # Report Count
            count = data
        elif typ == 0 and tag == 8:        # Report ID
            report_id = data
        elif typ == 0 and tag == 0:        # Usage Page
            usage_page = data
        elif typ == 0 and tag == 10:       # Push
            collections.append((report_id, usage_page, size, count))
        elif typ == 0 and tag == 11:       # Pop
            if collections:
                report_id, usage_page, size, count = collections.pop()
    return out

def feature_read(dev, cmd, size, buf_len=520, retries=4, gap=0.15):
    """构造 520 字节 feature 请求：byte0=报表ID 6, byte1=cmd, byte3=1, byte6..7=size。
    键盘准备应答需要时间，Windows 在未就绪时返回 ERROR_INVALID_PARAMETER(87)，因此轮询重试。"""
    import time
    req = bytearray(buf_len)
    req[0] = 6                    # report ID
    req[1] = cmd
    req[4] = 1
    req[6] = size & 0xFF
    req[7] = (size >> 8) & 0xFF
    last = None
    for attempt in range(retries):
        dev.set_feature(req)
        time.sleep(gap)
        try:
            resp = dev.get_feature(buf_len, report_id=6)
        except OSError as e:
            last = e
            time.sleep(0.15)
            continue
        if resp and resp[0] == 6 and resp[1] == cmd:
            return resp
        last = resp
        time.sleep(0.15)
    if isinstance(last, OSError):
        raise last
    raise OSError('应答与命令不匹配 cmd=%02x' % cmd)

def decode(resp, cmd):
    r = bytearray(resp)
    rid_stripped = False
    if r and r[0] == 6:
        r = r[1:]; rid_stripped = True
    info = {'cmd_echo': r[0] if r else None, 'rid_stripped': rid_stripped,
            'len': len(r), 'head': list(r[:16])}
    if r and r[0] == cmd and len(r) >= 7:
        n = r[5] | (r[6] << 8)
        info['declared_len'] = n
        info['data'] = list(r[7:7 + n])
    else:
        info['data'] = None
    return info

def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return
    dev_info = find_cmd_iface()
    if not dev_info:
        print('未找到有线命令接口 258a:010c（feature>=519）'); return
    print('接口:', dev_info['path'])
    dev = f75hid.HidDevice(dev_info['path'])
    try:
        if a[0] == 'descriptor':
            raw = get_descriptor(dev_info)
            print('描述符长度', len(raw))
            print(' '.join('%02x' % x for x in raw))
            rep = parse_descriptor(raw)
            for (rid, typ), n in sorted(rep.items()):
                print('report_id=%d %-7s bytes=%d' % (rid, typ, n))
            os.makedirs(ERR_PATH, exist_ok=True)
            with open(os.path.join(ERR_PATH, 'hid-report-descriptor.json'), 'w') as f:
                json.dump({'device': dev_info, 'hex': raw.hex(),
                           'reports': [{'report_id': k[0], 'type': k[1], 'bytes': v}
                                       for k, v in sorted(rep.items())]}, f, indent=1)
        elif a[0] == 'read':
            cmd = int(a[1], 16); size = int(a[2])
            resp = feature_read(dev, cmd, size)
            info = decode(resp, cmd)
            print(json.dumps({k: v for k, v in info.items() if k != 'data'}, indent=1))
            if info['data']:
                d = info['data']
                print('数据长度', len(d))
                print('前 32 字节:', ' '.join('%02x' % x for x in d[:32]))
                print('后 16 字节:', ' '.join('%02x' % x for x in d[-16:]))
        elif a[0] == 'sweep':
            results = {}
            for cmd in range(0x81, 0x8e):
                try:
                    resp = feature_read(dev, cmd, 512)
                    info = decode(resp, cmd)
                    results['%02x' % cmd] = {k: v for k, v in info.items() if k != 'data'} | \
                        {'first': (info['data'] or [])[:12]}
                except Exception as e:
                    results['%02x' % cmd] = {'error': str(e)}
                print('%02x -> %s' % (cmd, json.dumps({k: v for k, v in results['%02x' % cmd].items()})))
            os.makedirs(ERR_PATH, exist_ok=True)
            with open(os.path.join(ERR_PATH, 'wired-get-sweep.json'), 'w') as f:
                json.dump(results, f, indent=1)
    finally:
        dev.close()

if __name__ == '__main__':
    main()
