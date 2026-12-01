# -*- coding: utf-8 -*-
"""f75_tool.py — F75 灯光检测工具（R1）。

用法：
  python tools\f75_tool.py            启动图形界面
  python tools\f75_tool.py --diag     只读自检（打印设备与状态，不写入）
  python tools\f75_tool.py --backup   备份当前灯光到 backup\
"""
import sys, os, json, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import f75hid, f75proto

BACKUP_DIR = os.path.join(ROOT, 'backup')
EVID_DIR = os.path.join(ROOT, 'evidence')


def find_devices():
    """返回 {'wired': device|None, 'dongle': device|None}。"""
    found = {'wired': None, 'dongle': None}
    for d in f75hid.enumerate_hid():
        if d['vid'] == '258a' and d['pid'] == '010c' and d['caps']['feature'] >= 519:
            found['wired'] = d
        if d['vid'] == '3554' and d['pid'] == 'fa09' and (d['usage_page'] or 0) == 0xff02:
            found['dongle'] = d
    return found


class Session:
    def __init__(self, log=print):
        self.log = log
        self.link = None
        self.dev = None
        self.backup = None
        self.colors_len = None

    def connect(self, prefer=None):
        found = find_devices()
        order = [prefer] if prefer else []
        order += [k for k in ('wired', 'dongle') if k != prefer]
        for kind in order:
            info = found.get(kind)
            if not info:
                continue
            try:
                dev = f75hid.OverlappedHid(info['path']) if kind == 'dongle' else f75hid.HidDevice(info['path'])
            except OSError as e:
                self.log('打开 %s 失败: %s' % (kind, e))
                continue
            if kind == 'wired':
                self.link = f75proto.WiredLink(dev)
            else:
                self.link = f75proto.DongleLink(dev)
            self.dev = dev
            self.log('已连接: %s (%s:%s)' % (self.link.kind_name, info['vid'], info['pid']))
            try:
                self.save_backup('session-start')
            except Exception as e:
                self.log('自动备份失败: %s' % e)
            return self.link
        raise OSError('未找到 F75 设备（有线 258a:010c 或 2.4G 3554:fa09）')

    def close(self):
        if self.link:
            try:
                self.link.close()
            except Exception:
                pass
        if self.dev:
            self.dev.close()
        self.link = None
        self.dev = None

    # ---------------- 读
    def read_led(self):
        return self.link.read_led()

    def read_palette(self):
        """调色板：连续 3 次一致才认为可信；否则抛出，调用方必须降级。"""
        if self.link.kind == 'wired':
            data, ok = self.link.read_palette_verified()
            if not ok:
                raise OSError('调色板读取不稳定（已知：写入后短时间会出现随机数据），本次视为不可用')
            return data
        return self.link.read_palette()

    def read_colors(self):
        """单键配色块：有线 0x86/378B，2.4G 0x42/384B。"""
        if self.link.kind == 'dongle' and not self.link.online():
            raise OSError('键盘休眠或未连接，请按键唤醒')
        data = self.link.read_colors()
        self.colors_len = len(data)
        return data

    # ---------------- 写
    def write_led(self, block):
        f75proto.WriteGuard.require('写入灯光配置块')
        if len(block) != 128:
            raise ValueError('灯光块必须 128 字节')
        self.link.write_block(0x04, bytes(block))
        if self.link.kind == 'dongle':
            self.link.commit()

    def write_palette(self, block):
        raise RuntimeError('R1.1 起禁止写入调色板：未经用户明确同意不做持久化写入')

    def write_colors(self, data):
        f75proto.WriteGuard.require('写入单键配色块')
        if self.link.kind != 'dongle':
            raise OSError('单键配色块仅在 2.4G 通道验证，有线未验证，已拒绝写入')
        self.link.write_block(0x02, bytes(data))
        self.link.commit()

    def snapshot(self):
        snap = {'time': datetime.datetime.now().isoformat(timespec='seconds'),
                'connection': self.link.kind_name if self.link else None,
                'led_hex': None, 'palette_hex': None, 'colors_hex': None}
        if self.link:
            snap['led_hex'] = self.read_led().hex()
            snap['palette_hex'] = self.read_palette().hex()
            try:
                c = self.read_colors()
                if c:
                    snap['colors_hex'] = c.hex()
            except Exception as e:
                snap['colors_error'] = str(e)
        return snap

    def save_backup(self, tag='auto'):
        snap = self.snapshot()
        if not os.path.isdir(BACKUP_DIR):
            os.makedirs(BACKUP_DIR)
        name = 'F75-backup-%s-%s.json' % (tag, datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
        path = os.path.join(BACKUP_DIR, name)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(snap, f, ensure_ascii=False, indent=1)
        if self.backup is None:
            self.backup = snap
        self.log('已备份到 %s' % path)
        return path

    def restore(self, snap):
        if snap.get('led_hex'):
            self.write_led(bytes.fromhex(snap['led_hex']))
            self.log('已恢复灯光块')
        if snap.get('palette_hex'):
            self.write_palette(bytes.fromhex(snap['palette_hex']))
            self.log('已恢复调色板')
        if snap.get('colors_hex') and self.link and self.link.kind == 'dongle':
            self.write_colors(bytes.fromhex(snap['colors_hex']))
            self.log('已恢复单键配色')


def diag():
    s = Session()
    try:
        s.connect()
    except OSError as e:
        print('连接失败:', e)
        return
    try:
        led = s.read_led()
        dec = f75proto.decode_led_block(led)
        print('连接方式 :', s.link.kind_name)
        print('灯光块长度:', len(led), '魔数:', dec['magic_ok'])
        print('当前模式 :', dec['mode_raw'], dec['mode_name'])
        print('自定义标志:', dec['custom_flag'], ' 休眠:', dec['sleep_seconds'], '秒')
        pal = s.read_palette()
        pal2 = s.read_palette()
        stable = pal == pal2
        print('调色板长度:', len(pal), ' 两次读取一致:', stable)
        if stable:
            pd = f75proto.decode_palette(pal)
            for mode in (1, 2):
                if mode in pd:
                    print('  模式%d %s 调色板: %s' % (mode, pd[mode]['name'], ' '.join(pd[mode]['colors'])))
        else:
            print('  ⚠ 调色板读取不稳定（已知问题：有线通道 0x8a 返回随机数据），本项不可用')
        if s.link.kind == 'dongle':
            print('在线状态:', s.link.online())
            c = s.read_colors()
            print('单键配色块长度:', len(c), '=> 推测灯位数 N =', len(c) / 3.0)
    finally:
        s.close()


def main():
    args = sys.argv[1:]
    if '--diag' in args:
        diag()
        return
    if '--backup' in args:
        s = Session()
        s.connect()
        try:
            s.save_backup('manual')
        finally:
            s.close()
        return
    if '--scan' in args:
        i = args.index('--scan')
        seq = args[i + 1] if i + 1 < len(args) else '0-89'
        dwell = float(args[i + 2]) if i + 2 < len(args) else 1.5
        scan(seq, dwell)
        return
    import gui
    gui.run()


def parse_range(seq):
    out = []
    for part in seq.split(','):
        part = part.strip()
        if '-' in part:
            a, b = part.split('-')
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def scan(seq, dwell):
    """依次点亮地址，每步停留 dwell 秒。有线用直推通道（不写闪存）。"""
    addrs = parse_range(seq)
    s = Session()
    s.connect('wired')
    led_before = s.read_led()
    eng = f75proto.DirectEngine(s.link)
    eng.start()
    print('将依次点亮 %d 个地址，每个 %.1f 秒。观察键盘并记录。' % (len(addrs), dwell))
    try:
        for a in addrs:
            eng.set_only(a, (255, 255, 255))
            print('  LED %-3d %-12s' % (a, f75proto.LED_TO_KEY.get(a, 'unmapped')))
            time.sleep(dwell)
        eng.set_only(-1, (0, 0, 0))
        time.sleep(0.4)
    finally:
        eng.stop()
        s.write_led(led_before)
        print('已恢复原灯光块。')
        s.close()


if __name__ == '__main__':
    main()