# -*- coding: utf-8 -*-
"""strip_write_test.py — 受控写入 LED 块 0x12（仅该字节），并回读校验、恢复原值。
安全约束：
  - 只写 0x04 配置块，绝不发送 0x0A 保存帧；
  - 写入前连续三次读取一致才继续；
  - 除 0x12 外其余 127 字节必须完全一致，否则立即恢复并中止；
  - 只接受命令行显式给出的目标值。
"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strip_probe import Probe, EVID

SAFE_VALUES = {0, 1, 2, 3}   # 只允许已观测/相邻的小集合，拒绝其它值


def read_led_stable(p, tries=6):
    prev = None
    for _ in range(tries):
        b = p.read_led()
        if prev is not None and b == prev:
            return b
        prev = b
        time.sleep(0.15)
    return None


def dongle_write_led(p, block):
    """2.4G：0x04 写块（分片 + 逐片 ACK），不发送保存帧。"""
    data = bytes(block)
    total = (len(data) + 13) // 14
    for idx in range(total):
        chunk = data[idx * 14:(idx + 1) * 14]
        pkt = bytearray(20)
        pkt[0] = 0x13; pkt[1] = 0x04; pkt[2] = total; pkt[3] = idx
        pkt[4] = len(chunk)
        pkt[5:5 + len(chunk)] = chunk
        pkt[19] = sum(pkt[:19]) & 0xFF
        ack = False
        for _ in range(4):
            p.dev.write(bytes(pkt), timeout_ms=700)
            end = time.time() + 0.8
            while time.time() < end:
                with p.lock:
                    for i, (t, hx) in enumerate(p.inbound):
                        r = bytes.fromhex(hx)
                        if (r[1] & 0x7F) == 0x04 and r[3] == idx and not (r[2] & 0x80):
                            del p.inbound[i]
                            ack = True
                            break
                if ack: break
                time.sleep(0.02)
            if ack: break
        if not ack:
            raise RuntimeError('写片 %d 未被确认，已中止' % idx)
        time.sleep(0.01)
    return True


def wired_write_led(p, block):
    """有线：feature report 0x04，选择器 0x01，520 字节帧；不发送保存帧。"""
    req = bytearray(520)
    req[0] = 6
    req[1] = 0x04
    req[4] = 0x01
    req[6] = len(block) & 0xFF
    req[7] = (len(block) >> 8) & 0xFF
    req[8:8 + len(block)] = bytes(block)
    p.dev.set_feature(req)
    time.sleep(0.25)


def write_led(p, mode, block):
    if mode == 'dongle':
        dongle_write_led(p, block)
    else:
        wired_write_led(p, block)


def main():
    target = int(sys.argv[1], 0) if len(sys.argv) > 1 else None
    if target is not None and target not in SAFE_VALUES:
        print('拒绝：目标值 %r 不在允许集合 %s 内' % (target, sorted(SAFE_VALUES)))
        return 2
    p = Probe()
    mode = p.connect()
    print('mode =', mode, flush=True)
    if mode not in ('dongle', 'wired'):
        print('不支持的连接方式'); return 3

    reads = []
    for i in range(3):
        b = p.read_led()
        reads.append(b)
        print('读取 %d: len=%d sha=%s 0x12=%d' % (i + 1, len(b), hashlib.sha256(b).hexdigest()[:16], b[0x12]), flush=True)
        time.sleep(0.3)
    if not (reads[0] == reads[1] == reads[2]):
        print('三次读取不一致，中止（不写入）')
        return 4
    original = reads[0]
    backup = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
              'original_hex': original.hex(), 'original_0x12': original[0x12],
              'sha': hashlib.sha256(original).hexdigest()}
    os.makedirs(EVID, exist_ok=True)
    bpath = os.path.join(EVID, 'strip-block-backup-%s.json' % time.strftime('%Y%m%d-%H%M%S'))
    json.dump(backup, open(bpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('备份已保存:', bpath, flush=True)

    if target is None:
        print('只做备份，不写入。当前 0x12 =', original[0x12])
        p.close(); return 0

    if target == original[0x12]:
        print('目标值与当前值相同（%d），无需写入' % target)
        p.close(); return 0

    modified = bytearray(original)
    modified[0x12] = target
    diff = [(i, original[i], modified[i]) for i in range(len(original)) if original[i] != modified[i]]
    if len(diff) != 1 or diff[0][0] != 0x12:
        print('内部校验失败：差异不是仅 0x12，中止'); return 5
    print('准备写入：仅 0x12 %d -> %d' % (original[0x12], target), flush=True)
    write_led(p, mode, modified)
    time.sleep(0.4)
    after = read_led_stable(p)
    if after is None:
        print('写入后读取不稳定，立即恢复原值', flush=True)
        write_led(p, mode, original)
        return 6
    changed = [(i, original[i], after[i]) for i in range(len(original)) if original[i] != after[i]]
    print('写入后回读：0x12=%d，相比原块变化字节 %s' % (after[0x12], changed[:5]), flush=True)
    ok = (after[0x12] == target) and all(i == 0x12 for i, _, _ in changed)
    ev = {'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': mode,
          'original_0x12': original[0x12], 'target_0x12': target,
          'readback_0x12': after[0x12], 'changed_bytes': [[i, a, b] for i, a, b in changed],
          'ok': bool(ok), 'backup': bpath}
    if not ok:
        print('异常：回读不符合预期，立即恢复原值', flush=True)
        dongle_write_led(p, original)
        time.sleep(0.4)
        back = read_led_stable(p)
        ev['restored'] = bool(back == original)
        ev['restored_0x12'] = back[0x12] if back else None
        json.dump(ev, open(os.path.join(EVID, 'strip-write-test-%s.json' % time.strftime('%H%M%S')), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 7
    ev['note'] = '写入成功，等待用户确认实体竖条灯变化；暂不恢复'
    json.dump(ev, open(os.path.join(EVID, 'strip-write-test-%s.json' % time.strftime('%H%M%S')), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写入完成，等待确认。当前 0x12 =', target, flush=True)
    p.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())