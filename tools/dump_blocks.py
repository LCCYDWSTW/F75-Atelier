# -*- coding: utf-8 -*-
"""dump_blocks.py — 只读导出有线接口的已知数据块（证据留存）。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f75hid, f75proto
import readprobe

BLOCKS = [('led', 0x84, 128), ('rgb_table', 0x8a, 512), ('info81', 0x81, 512),
          ('block82', 0x82, 512), ('block83', 0x83, 512), ('block8b', 0x8b, 512)]

def main():
    info = readprobe.find_cmd_iface()
    if not info:
        print('no wired interface'); return
    dev = f75hid.HidDevice(info['path'])
    out = {'device': dict((k, info[k]) for k in ('path', 'vid', 'pid', 'product', 'caps', 'usage_page', 'usage')),
           'blocks': {}}
    try:
        for name, cmd, size in BLOCKS:
            try:
                data = f75proto.payload(readprobe.feature_read(dev, cmd, size))
                out['blocks'][name] = {'cmd': '0x%02x' % cmd, 'size': size,
                                       'hex': data.hex(), 'len': len(data)}
                print('%-10s cmd=0x%02x len=%d  head=%s' % (name, cmd, len(data), f75proto.hexs(data, 16)))
            except Exception as e:
                out['blocks'][name] = {'cmd': '0x%02x' % cmd, 'error': str(e)}
                print('%-10s failed: %s' % (name, e))
        led = bytes.fromhex(out['blocks']['led']['hex'])
        dec = f75proto.decode_led_block(led)
        out['led_decoded'] = dec
        print('')
        print('== led block ==')
        print('magic', dec['magic_ok'], '| mode', dec['mode_raw'], dec['mode_name'],
              '| custom', dec['custom_flag'], '| sleep', dec['sleep_seconds'])
        for s in dec['slots']:
            print('  mode %2d %-8s bright=%d speed=%d color=%d' % (s['mode'], s['name'], s['brightness'], s['speed'], s['color_index']))
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence', 'wired-blocks.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print('saved', path)
    finally:
        dev.close()

if __name__ == '__main__':
    main()
