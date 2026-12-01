# -*- coding: utf-8 -*-
"""shot_r51.py — 用 CDP 驱动 headless Chrome 截图（快速/编辑/诊断）。"""
import json, subprocess, sys, time, urllib.request, base64, os
import websocket

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
OUT = r'<repo>\evidence'
url = sys.argv[1]
port = 9333

def start_chrome():
    prof = os.path.join(os.environ.get('TEMP', '.'), 'f75-cdp-' + str(int(time.time()*1000)))
    args = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
            '--remote-debugging-port=%d' % port, '--user-data-dir=' + prof,
            '--window-size=1400,1200', url]
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        time.sleep(0.5)
        try:
            data = json.loads(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=2).read())
            pages = [d for d in data if d.get('type') == 'page' and '127.0.0.1' in (d.get('url') or '')]
            if pages:
                return p, pages[0]['webSocketDebuggerUrl']
        except Exception:
            pass
    raise RuntimeError('chrome cdp not ready')

mid = [0]
def send(ws, method, params=None):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get('id') == mid[0]:
            return msg

def eval_js(ws, expr):
    return send(ws, 'Runtime.evaluate', {'expression': expr, 'awaitPromise': True, 'returnByValue': True})

def shot(ws, path):
    r = send(ws, 'Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True})
    data = base64.b64decode(r['result']['data'])
    open(path, 'wb').write(data)
    print('saved', path, len(data))

def main():
    p, wsurl = start_chrome()
    try:
        ws = websocket.create_connection(wsurl, timeout=20, max_size=50 * 1024 * 1024)
        send(ws, 'Page.enable')
        send(ws, 'Runtime.enable')
        time.sleep(2.5)
        # 快速设置
        shot(ws, os.path.join(OUT, 'r51-web-quick.png'))
        # 切到自定义配色
        eval_js(ws, "document.querySelector('[data-tab=\"edit\"]').click()")
        time.sleep(1.2)
        shot(ws, os.path.join(OUT, 'r51-web-edit.png'))
        # 诊断页
        eval_js(ws, "location.href='/diagnostics?t='+new URLSearchParams(location.search).get('t')")
        time.sleep(3.0)
        shot(ws, os.path.join(OUT, 'r51-web-diagnostics.png'))
        ws.close()
    finally:
        p.terminate()

if __name__ == '__main__':
    main()