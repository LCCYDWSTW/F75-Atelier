# -*- coding: utf-8 -*-
"""strip_probe.py — Esc–F1 竖条灯专项逆向调查（主机侧被动观测）
只读：不写配置、不发未知命令、不记录按键内容。
"""
import sys, os, time, json, threading, hashlib, ctypes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto

EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')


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


class Probe:
    """统一的有线/无线只读探针。"""
    def __init__(self):
        self.mode = None          # 'wired' | 'dongle'
        self.dev = None
        self.link = None
        self.lock = threading.Lock()
        self.inbound = []         # (t, hex) 收到的所有 20 字节包
        self.stop = False
        self.battery = None
        self.notes = []
        self._thread = None

    # ---------- 连接
    def connect(self):
        w = pick_wired()
        if w:
            self.mode = 'wired'
            self.dev = f75hid.HidDevice(w['path'])
            return self.mode
        g = pick_dongle()
        if g:
            self.mode = 'dongle'
            self.dev = f75hid.OverlappedHid(g['path'])
            self._start_reader()
            return self.mode
        raise RuntimeError('没有找到 F75 的有线或 2.4G 命令接口')

    def _start_reader(self):
        def loop():
            while not self.stop:
                try:
                    d = self.dev.read(20, timeout_ms=200)
                    if d:
                        with self.lock:
                            self.inbound.append((time.time(), bytes(d).hex()))
                            if len(self.inbound) > 5000:
                                del self.inbound[:1000]
                except TimeoutError:
                    continue
                except OSError:
                    time.sleep(0.1)
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def close(self):
        self.stop = True
        try:
            if self.link: self.link.close()
            elif self.dev: self.dev.close()
        except Exception:
            pass

    # ---------- 2.4G 请求
    def _dongle_request(self, cmd, timeout=1.2):
        t0 = time.time()
        with self.lock:
            self.inbound.clear()
        pkt = f75proto.DongleLink._packet(None, cmd, 1, 0, 0, 0) if False else None
        # 手工组包（与 f75proto 一致）
        p = bytearray(20)
        p[0] = 0x13; p[1] = cmd; p[2] = 1; p[3] = 0; p[4] = 0
        p[19] = sum(p[:19]) & 0xFF
        self.dev.write(bytes(p), timeout_ms=600)
        parts = {}
        total = None
        end = t0 + timeout
        while time.time() < end and (total is None or len(parts) < total):
            found = None
            with self.lock:
                for i, (t, hx) in enumerate(self.inbound):
                    r = bytes.fromhex(hx)
                    if (r[1] & 0x7F) == cmd:
                        found = r
                        del self.inbound[i]
                        break
            if not found:
                time.sleep(0.01)
                continue
            n = found[2] & 0x7F
            k = found[3]
            ln = min(found[4] & 0x0F, 14)
            if n == 0 or n > 64:
                continue
            total = n if total is None else total
            parts[k] = found[5:5 + ln]
        if not parts:
            raise TimeoutError('2.4G 无应答 cmd=0x%02x' % cmd)
        return b''.join(parts[i] for i in sorted(parts))

    # ---------- 读块
    def read_led(self):
        if self.mode == 'wired':
            return self.link_read(0x84, 128)
        return self._dongle_request(0x44)

    def read_colors(self):
        if self.mode == 'wired':
            return self.link_read(0x86, 378)
        return self._dongle_request(0x42)

    def read_palette(self):
        if self.mode == 'wired':
            return self.link_read(0x8A, 512)
        return self._dongle_request(0x49)

    def read_battery(self):
        if self.mode != 'dongle':
            return None
        try:
            b = self._dongle_request(0x4A, timeout=1.0)
            return b[0] if b else None
        except Exception:
            return None

    def link_read(self, cmd, size):
        """有线：与 f75proto.WiredLink 相同的帧格式（读命令带 0x80 位由调用方处理）。"""
        sel = f75proto.BLOCK_SELECTOR.get(cmd, 0)
        req = bytearray(520)
        req[0] = 6; req[1] = cmd; req[4] = sel; req[6] = size & 0xFF; req[7] = (size >> 8) & 0xFF
        for _ in range(5):
            self.dev.set_feature(req)
            time.sleep(0.15)
            try:
                resp = self.dev.get_feature(520, report_id=6)
            except OSError:
                time.sleep(0.12)
                continue
            if resp and resp[0] == 6 and resp[1] == cmd:
                return bytes(resp[8:8 + size])
            time.sleep(0.12)
        raise TimeoutError('有线无应答 cmd=0x%02x' % cmd)

    # ---------- 快照
    def snapshot(self, full=True):
        snap = {'t': time.time(), 'mode': self.mode}
        for name, fn in (('led', self.read_led), ('colors', self.read_colors),
                         ('palette', self.read_palette)):
            try:
                b = fn()
                snap[name] = {'len': len(b), 'sha': hashlib.sha256(b).hexdigest()[:16], 'hex': b.hex()}
            except Exception as e:
                snap[name] = {'error': str(e)}
        snap['battery'] = self.read_battery()
        return snap

    def stable_led(self, tries=6):
        """连续两次读到相同内容才返回，过滤动画/写入中的瞬时状态。"""
        prev = None
        for _ in range(tries):
            try:
                b = self.read_led()
            except Exception:
                time.sleep(0.12); continue
            if prev is not None and b == prev:
                return b
            prev = b
            time.sleep(0.12)
        return None

    def unsolicited(self):
        """取出积累的非请求应答包（可能包含键盘主动上报）。"""
        with self.lock:
            out = list(self.inbound)
            self.inbound.clear()
        return out


def diff_blocks(a, b, limit=40):
    """比较两个快照，返回各块的差异字节偏移。"""
    out = {}
    for key in ('led', 'colors', 'palette'):
        if key not in a or key not in b: continue
        if 'hex' not in a[key] or 'hex' not in b[key]: continue
        x = bytes.fromhex(a[key]['hex']); y = bytes.fromhex(b[key]['hex'])
        if len(x) != len(y):
            out[key] = {'len_changed': True}
            continue
        diffs = [(i, x[i], y[i]) for i in range(len(x)) if x[i] != y[i]]
        if diffs:
            out[key] = {'count': len(diffs), 'first': diffs[:limit]}
    return out