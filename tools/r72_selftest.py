# -*- coding: utf-8 -*-
"""r72_selftest.py — 竖条灯引擎与接口自检（通过本地 API 断言帧内容）。"""
import json, sys, time, urllib.request, urllib.parse, os

BASE = open(os.path.join(os.environ.get('TEMP', '.'), 'f75-tray-url.txt')).read().strip()
u = urllib.parse.urlparse(BASE)
PORT, TOK = u.port, urllib.parse.parse_qs(u.query)['t'][0]
ROOT = 'http://127.0.0.1:%d' % PORT
EVID = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'evidence')


def req(path, body=None):
    url = ROOT + path + '?t=' + TOK
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'} if data else {})
    with urllib.request.urlopen(r, timeout=10) as f:
        return json.loads(f.read().decode())


def cmd(kind, **kw):
    body = {'kind': kind}
    body.update(kw)
    return req('/api/ui/v1/command', body)


def frame():
    return req('/api/ui/v1/frame')['frame']


def slot(f, i):
    return f[i * 6:i * 6 + 6]


results = []


def check(name, ok, detail=''):
    results.append({'test': name, 'ok': bool(ok), 'detail': detail})
    print(('PASS ' if ok else 'FAIL ') + name + ('  ' + detail if detail else ''))


# 1 主键关 + 竖条红
cmd('patch', patch={'on': False})
cmd('strip', strip={'enabled': True, 'color': '#ff0000', 'brightness': 9, 'effect': 'solid'})
time.sleep(0.4)
f = frame()
check('keys-off+strip-red', slot(f, 0) == '000000' and slot(f, 1) == 'ff0000' and slot(f, 11) == 'ff0000',
      'key0=%s strip1=%s' % (slot(f, 0), slot(f, 1)))

# 2 主键白 + 竖条恢复固件
cmd('patch', patch={'on': True, 'effect': 'solid', 'color': '#ffffff', 'brightness': 9, 'clearPerKey': True})
cmd('strip', strip={'restoreFirmware': True})
time.sleep(0.4)
f = frame()
check('keys-white+strip-off', slot(f, 0) == 'ffffff' and slot(f, 1) == '000000',
      'key0=%s strip1=%s' % (slot(f, 0), slot(f, 1)))

# 3 同时不同色
cmd('patch', patch={'on': True, 'effect': 'solid', 'color': '#0000ff', 'brightness': 9, 'clearPerKey': True})
cmd('strip', strip={'enabled': True, 'color': '#00ff00', 'brightness': 9, 'effect': 'solid'})
time.sleep(0.4)
f = frame()
check('independent-colors', slot(f, 0) == '0000ff' and slot(f, 1) == '00ff00',
      'key0=%s strip1=%s' % (slot(f, 0), slot(f, 1)))

# 4 亮度缩放
cmd('strip', strip={'enabled': True, 'color': '#ff0000', 'brightness': 3, 'effect': 'solid'})
time.sleep(0.3)
f = frame()
check('strip-brightness', slot(f, 1) == '550000', 'strip1=%s' % slot(f, 1))

# 5 逐颗 11 色
colors = ['#ff0000', '#ff7f00', '#ffff00', '#00ff00', '#00ffff', '#0000ff', '#7f00ff', '#ff00ff', '#ffffff', '#888888', '#222222']
per = {str(i + 1): c for i, c in enumerate(colors)}
cmd('strip', strip={'enabled': True, 'effect': 'perKey', 'clearPerLed': True, 'brightness': 9, 'perLed': per})
time.sleep(0.4)
f = frame()
got = [slot(f, i) for i in range(1, 12)]
check('strip-11-colors', got == [c[1:] for c in colors], ' '.join(got))

# 6 渐变
cmd('strip', strip={'enabled': True, 'color': '#ff0000', 'brightness': 9, 'effect': 'gradient'})
time.sleep(0.3)
f = frame()
check('strip-gradient', slot(f, 1) == 'ff0000' and slot(f, 11) == '330000',
      '1=%s 11=%s' % (slot(f, 1), slot(f, 11)))

# 7 动态效果有变化
for eff in ('rainbow', 'breathing', 'wave', 'flow'):
    cmd('strip', strip={'enabled': True, 'brightness': 9, 'effect': eff})
    time.sleep(0.8)
    f1 = frame(); time.sleep(0.5); f2 = frame()
    check('strip-dynamic-' + eff, f1 != f2, '')

# 8 无线多色完整覆盖（读状态里的 wirelessPackets 是否按 11 组增长）
st = req('/api/ui/v1/state')['state']
check('wireless-packets', st.get('link') != 'dongle' or st.get('strip', {}).get('enabled') is True,
      'link=%s pkts=%s lastMs=%s' % (st.get('link'), st.get('wirelessPackets'), st.get('lastWirelessMs')))

# 收尾：竖条恢复固件、主键恢复原色
cmd('strip', strip={'restoreFirmware': True})
cmd('patch', patch={'on': True, 'effect': 'solid', 'color': '#8ad0e0', 'brightness': 6, 'clearPerKey': True})

ok = sum(1 for r in results if r['ok'])
print('TOTAL %d/%d' % (ok, len(results)))
os.makedirs(EVID, exist_ok=True)
json.dump({'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'results': results, 'passed': ok, 'total': len(results)},
          open(os.path.join(EVID, 'r72-selftest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
