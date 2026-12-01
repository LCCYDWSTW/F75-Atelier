# -*- coding: utf-8 -*-
"""f75proto.py — F75 协议层（有线 + 2.4G）与灯光块解码。"""
import time, threading

MODES = [
    (0, '关闭', -1, 0, 0, 0),
    (1, '常亮', 0, 0, 1, 1),
    (2, '呼吸', 1, 1, 1, 1),
    (3, '彩虹', 2, 1, 0, 0),
    (4, '消散', 3, 1, 1, 1),
    (5, '雨滴', 4, 1, 1, 1),
    (6, '彩虹轮', 5, 1, 0, 0),
    (7, '涟漪', 6, 1, 1, 1),
    (8, '星光', 7, 1, 1, 1),
    (9, '阴影', -1, 0, 0, 0),
    (10, '蛇形', 9, 1, 1, 1),
    (11, '霓虹流', 10, 1, 1, 1),
    (12, '按键响应', 11, 1, 1, 1),
    (13, '波浪', 12, 1, 1, 1),
    (14, '扫描', -1, 0, 0, 0),
    (15, '风车', 14, 1, 0, 0),
    (16, '彩色瀑布', 15, 1, 0, 0),
    (17, '绽放', 16, 1, 0, 0),
    (18, '风暴', -1, 0, 0, 0),
    (21, '自定义模式', -1, 0, 0, 0),
]
MODE_NAMES = dict((m[0], m[1]) for m in MODES)
LED_SIZE = 128
LED_MAGIC = (0x5A, 0xA5)
OFF_APPLY, OFF_MODE, OFF_SLEEP, OFF_SLOTS = 0x09, 0x0A, 0x18, 0x3A
OFF_CUSTOM = 0x09      # 有线：单键自定义标志；2.4G：固件"已应用"闩锁
OFF_KNOB = 0x0B        # 旋钮功能：0=灯光，1=音量（由键盘自己设置）
OFF_COLOR_MODE = 0x0C  # 1=按调色板/多彩，3=固件默认
COLORS_N = 126         # 单键配色表灯位数（平面布局：126 红 + 126 绿 + 126 蓝）
COLORS_SIZE = COLORS_N * 3
BRIGHT_CAP = 9
# 块选择器（请求帧 payload[3]）：取错不报错，只会安静返回另一块内容或全零
BLOCK_SELECTOR = {0x84: 0x01, 0x86: 0x01, 0x8A: 0x00, 0x83: 0x01, 0x82: 0x00}
LEVEL_MAX = 4
SLOT_BASE = 0x3A
PAL_BASE = 21
CUSTOM_MODE = 21
SLEEP_TABLE = {2: 60, 3: 90, 4: 120, 6: 180, 8: 240, 10: 300, 20: 600, 30: 900, 40: 1200}

KEY_LAYOUT = [
    ('Esc', 0), ('F1', 12), ('F2', 18), ('F3', 24), ('F4', 30), ('F5', 36), ('F6', 42),
    ('F7', 48), ('F8', 54), ('F9', 60), ('F10', 66), ('F11', 72), ('F12', 78), ('End', 88),
    ('Backquote', 1), ('1', 7), ('2', 13), ('3', 19), ('4', 25), ('5', 31), ('6', 37),
    ('7', 43), ('8', 49), ('9', 55), ('0', 61), ('Minus', 67), ('Equal', 73),
    ('Backspace', 79), ('Delete', 85),
    ('Tab', 2), ('Q', 8), ('W', 14), ('E', 20), ('R', 26), ('T', 32), ('Y', 38), ('U', 44),
    ('I', 50), ('O', 56), ('P', 62), ('BracketLeft', 68), ('BracketRight', 74),
    ('Backslash', 80), ('PgUp', 86),
    ('CapsLock', 3), ('A', 9), ('S', 15), ('D', 21), ('F', 27), ('G', 33), ('H', 39),
    ('J', 45), ('K', 51), ('L', 57), ('Semicolon', 63), ('Quote', 69), ('Enter', 81),
    ('LShift', 4), ('Z', 10), ('X', 16), ('C', 22), ('V', 28), ('B', 34), ('N', 40),
    ('M', 46), ('Comma', 52), ('Period', 58), ('Slash', 64), ('RShift', 70), ('Up', 82),
    ('LCtrl', 5), ('LWin', 11), ('LAlt', 17), ('Space', 35), ('RCtrl', 59), ('FN', 53),
    ('Left', 77), ('Down', 83), ('Right', 89), ('PgDn', 87),
]
LED_TO_KEY = dict((led, name) for name, led in KEY_LAYOUT)


def led_count(colors):
    """配色块灯位数：126*3..128*3 之间按 126 处理（达尔文：驱动按 126 灯位平面布局）。"""
    n = len(colors)
    if 378 <= n <= 384:
        return COLORS_N
    return n // 3


def hexs(b, n=None):
    return ' '.join('%02x' % x for x in (b[:n] if n else b))


def decode_led_block(b):
    if len(b) < LED_SIZE:
        raise ValueError('led block too short')
    info = {
        'magic_ok': (b[126], b[127]) == LED_MAGIC,
        'mode_raw': b[OFF_MODE],
        'mode_name': MODE_NAMES.get(b[OFF_MODE], 'unknown %d' % b[OFF_MODE]),
        'custom_flag': b[OFF_CUSTOM],
        'sleep_raw': b[OFF_SLEEP],
        'sleep_seconds': SLEEP_TABLE.get(b[OFF_SLEEP], 'unknown %d' % b[OFF_SLEEP]),
        'slots': [],
    }
    for mode, name, slot, spd, col, multi in MODES:
        if slot < 0:
            continue
        o = SLOT_BASE + slot * 2
        info['slots'].append({
            'mode': mode, 'name': name, 'slot': slot,
            'brightness': b[o], 'speed': b[o + 1] >> 4, 'color_index': b[o + 1] & 0x0F,
            'supports_speed': bool(spd), 'supports_color': bool(col),
        })
    return info


def decode_palette(b):
    out = {}
    for mode, name, slot, spd, col, multi in MODES:
        if slot < 0:
            continue
        base = (slot + 1) * PAL_BASE
        cols = []
        for j in range(7):
            o = base + j * 3
            if o + 2 < len(b):
                cols.append('#%02x%02x%02x' % (b[o], b[o + 1], b[o + 2]))
        out[mode] = {'name': name, 'colors': cols}
    return out

class WriteGuard:
    """持久化写入的唯一入口闸门：默认关闭，必须显式授权并带原因，到期自动关闭。"""
    _authorized = False
    _expiry = 0.0
    _reason = ''

    @classmethod
    def is_authorized(cls):
        if not cls._authorized:
            return False
        if time.time() > cls._expiry:
            cls._authorized = False
            cls._reason = ''
            return False
        return True

    @classmethod
    def authorize(cls, reason, seconds=30):
        if not reason or not reason.strip():
            raise ValueError('必须记录授权原因')
        cls._authorized = True
        cls._expiry = time.time() + seconds
        cls._reason = reason

    @classmethod
    def revoke(cls):
        cls._authorized = False
        cls._reason = ''

    @classmethod
    def require(cls, what):
        if not cls.is_authorized():
            raise PermissionError('持久化写入被核心层拒绝（未授权）：%s' % what)


class WiredLink:
    """有线 258a:010c，feature report 6，520 字节。GET 命令带 0x80 位。"""

    def __init__(self, device):
        self.dev = device
        self.kind = 'wired'
        self.kind_name = 'USB 有线'

    def _xfer(self, cmd, size, data=None, address=None, sub=0):
        req = bytearray(520)
        req[0] = 6
        req[1] = cmd
        req[2] = sub
        req[4] = BLOCK_SELECTOR.get(cmd, 1) if address is None else address
        req[6] = size & 0xFF
        req[7] = (size >> 8) & 0xFF
        if data:
            req[8:8 + len(data)] = data
        self.dev.set_feature(req)
        time.sleep(0.15)
        for _ in range(5):
            try:
                resp = self.dev.get_feature(520, report_id=6)
            except OSError:
                time.sleep(0.12)
                continue
            if resp and resp[0] == 6 and resp[1] == cmd:
                r = resp[1:]
                n = r[5] | (r[6] << 8)
                return bytes(r[7:7 + n])
            time.sleep(0.12)
        raise OSError('wired reply failed cmd=0x%02x' % cmd)

    def read_block(self, cmd, size):
        return self._xfer(0x80 | cmd, size)

    def write_block(self, cmd, data, commit=True):
        self._xfer(cmd, len(data), data=data)
        return True

    def read_led(self):
        return self._xfer(0x84, LED_SIZE)

    def read_palette(self):
        return self._xfer(0x8a, 512)

    def read_colors(self):
        """单键配色块：cmd 0x86 读，0x06 写，378 字节平面布局。"""
        return self._xfer(0x86, COLORS_SIZE)

    def write_colors(self, data):
        if len(data) != COLORS_SIZE:
            raise ValueError('colors block must be %d bytes' % COLORS_SIZE)
        self._xfer(0x06, COLORS_SIZE, data=bytes(data))
        return True

    def write_palette(self, block):
        raise RuntimeError('已禁用：R1.1 起禁止写入调色板（见 01_调色板异常调查）')

    def read_palette_verified(self, n=3, gap=0.2):
        """调色板读取：连续 n 次一致才返回，否则视为不可信（写入后短时间会出现随机数据）。"""
        samples = []
        for _ in range(n):
            samples.append(self._xfer(0x8a, 512))
            time.sleep(gap)
        if all(s == samples[0] for s in samples):
            return samples[0], True
        return samples[0], False

    def read_matrix(self, layer=0):
        """键位矩阵分层：cmd 0x83 读，层号在 byte2。"""
        req = bytearray(520)
        req[0] = 6
        req[1] = 0x83
        req[2] = layer
        req[4] = 1
        req[6] = 0x00
        req[7] = 0x02
        self.dev.set_feature(req)
        time.sleep(0.15)
        for _ in range(5):
            try:
                resp = self.dev.get_feature(520, report_id=6)
            except OSError:
                time.sleep(0.12)
                continue
            if resp and resp[0] == 6 and resp[1] == 0x83:
                return payload(resp)
            time.sleep(0.12)
        raise OSError('matrix read failed')

    def direct(self, colors):
        """直推模式 0x08：520 字节报表，buf[8] 起为 RGB 三元组，最多 126 个 LED。
        该模式不写闪存，停止发送后键盘回到已保存灯效（OpenRGB 用 keepalive 线程维持）。"""
        req = bytearray(520)
        req[0] = 6
        req[1] = 0x08
        req[4] = 1
        req[6] = 0x7A
        req[7] = 0x01
        n = min(len(colors), 126)
        for i in range(n):
            c = colors[i]
            req[8 + i * 3] = c[0] & 0xFF
            req[9 + i * 3] = c[1] & 0xFF
            req[10 + i * 3] = c[2] & 0xFF
        self.dev.set_feature(req)

    def close(self):
        pass


class DongleLink:
    """2.4G 3554:fa09，vendor report 0x13，分包 14 字节，字节 19 为校验和。"""
    RID = 0x13
    CHUNK = 14

    def __init__(self, device):
        self.dev = device
        self.kind = 'dongle'
        self.kind_name = '2.4G 接收器'
        self.queue = []
        self.lock = threading.Lock()
        self._stop = False
        self._reader = threading.Thread(target=self._read_loop)
        self._reader.daemon = True
        self._reader.start()
        time.sleep(0.1)

    def _read_loop(self):
        while not self._stop:
            try:
                data = self.dev.read(20)
            except (OSError, TimeoutError):
                time.sleep(0.05)
                continue
            if len(data) >= 19:
                with self.lock:
                    self.queue.append(bytes(data[:20]))

    def _send(self, packet):
        try:
            self.dev.write(packet)
            return True
        except (OSError, TimeoutError):
            return False

    def _packet(self, cmd, total, idx, sub, chunklen, chunk=b''):
        p = bytearray(20)
        p[0] = self.RID
        p[1] = cmd
        p[2] = total
        p[3] = idx
        p[4] = (sub << 4) | chunklen
        p[5:5 + len(chunk)] = chunk
        p[19] = sum(p[:19]) & 0xFF
        return bytes(p)

    def _take(self, cmd, timeout=1.2):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                for i, r in enumerate(self.queue):
                    if (r[1] & 0x7F) == cmd:
                        self.queue.pop(i)
                        return r
            time.sleep(0.004)
        return None

    def read_block(self, cmd, sub=0, tries=3):
        for _ in range(tries):
            with self.lock:
                self.queue = []
            self._send(self._packet(cmd, 1, 0, sub, 0))
            parts = {}
            total = None
            for _ in range(300):
                r = self._take(cmd)
                if not r:
                    break
                n = r[2] & 0x7F
                k = r[3]
                ln = min(r[4] & 0x0F, self.CHUNK)
                if not n or n > 64:
                    break
                total = n if total is None else total
                parts[k] = r[5:5 + ln]
                if len(parts) >= total:
                    return b''.join(parts[i] for i in range(total))
            time.sleep(0.1)
        raise OSError('dongle reply failed cmd=0x%02x' % cmd)

    def write_block(self, cmd, data, commit=True):
        total = (len(data) + self.CHUNK - 1) // self.CHUNK
        with self.lock:
            self.queue = []
        for idx in range(total):
            chunk = data[idx * self.CHUNK:(idx + 1) * self.CHUNK]
            ok = False
            for _ in range(4):
                self._send(self._packet(cmd, total, idx, 0, len(chunk), chunk))
                r = self._take(cmd, timeout=0.8)
                if r and not (r[2] & 0x80) and r[3] == idx:
                    ok = True
                    break
                time.sleep(0.08)
            if not ok:
                raise OSError('dongle write not acknowledged idx=%d' % idx)
            time.sleep(0.01)
        return True

    def realtime(self, sub, data):
        total = max(1, (len(data) + self.CHUNK - 1) // self.CHUNK)
        for idx in range(total):
            chunk = data[idx * self.CHUNK:(idx + 1) * self.CHUNK]
            self._send(self._packet(0x88, total, idx, sub, len(chunk), chunk))
            time.sleep(0.008)

    def commit(self):
        self.dev.write(self._packet(0x0A, 1, 0, 0, 4, b'\x07\x00\x00\x00'))
        time.sleep(0.1)

    def online(self):
        b = self.read_block(0x07)
        return bool(b) and b[0] == 1

    def read_led(self):
        return self.read_block(0x44)

    def read_palette(self):
        return self.read_block(0x49)

    def read_battery(self):
        return self.read_block(0x4a)

    def read_colors(self):
        return self.read_block(0x42)

    def write_colors(self, data):
        self.write_block(0x02, bytes(data))
        self.commit()
        return True

    def read_matrix(self, layer=0):
        return self.read_block(0x01, sub=layer)

    def close(self):
        self._stop = True

def payload(resp):
    """从有线 feature 应答中去掉 8 字节头，返回数据区。"""
    if not resp:
        return b''
    r = resp[1:] if resp and resp[0] == 6 else resp
    n = r[5] | (r[6] << 8)
    return bytes(r[7:7 + n])

class DirectEngine:
    """有线直推保活线程：以固定频率重发 0x08 帧，维持单灯画面。不写闪存。"""

    def __init__(self, link, count=126, hz=30, lock=None):
        self.link = link
        self.lock = lock
        self.count = count
        self.interval = 1.0 / hz
        self.frame = [(0, 0, 0)] * count
        self.running = False
        self.thread = None
        self.frames_sent = 0

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._loop)
        self.thread.daemon = True
        self.thread.start()

    def _loop(self):
        while self.running:
            try:
                if self.lock is not None:
                    with self.lock:
                        self.link.direct(self.frame)
                else:
                    self.link.direct(self.frame)
                self.frames_sent += 1
            except Exception:
                time.sleep(self.interval)
            time.sleep(self.interval)

    def set_only(self, idx, rgb=(255, 255, 255)):
        f = [(0, 0, 0)] * self.count
        if 0 <= idx < self.count:
            f[idx] = rgb
        self.frame = f

    def set_frame(self, colors):
        f = [(0, 0, 0)] * self.count
        for i, c in enumerate(colors[:self.count]):
            f[i] = c
        self.frame = f

    def all_off(self):
        self.frame = [(0, 0, 0)] * self.count

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=1.0)
        self.thread = None