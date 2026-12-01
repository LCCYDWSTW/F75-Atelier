# -*- coding: utf-8 -*-
"""shot_r73.py — 截取 R7.3 网页（快速设置 + 展开竖条卡片）。"""
import json, subprocess, sys, time, urllib.request, base64, os
import websocket

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
OUT = r'<repo>\evidence'
url = sys.argv[1]
port = 9338
prof = os.path.join(os.environ.get('TEMP', '.'), 'f75-r73-' + str(int(time.time())))
p = subprocess.Popen([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                      '--remote-debugging-port=%d' % port, '--user-data-dir=' + prof,
                      '--window-size=1400,1500', url],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
wsurl = None
for _ in range(40):
    time.sleep(0.5)
    try:
        data = json.loads(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=2).read())
        pages = [d for d in data if d.get('type') == 'page' and '127.0.0.1' in (d.get('url') or '')]
        if pages:
            wsurl = pages[0]['webSocketDebuggerUrl']; break
    except Exception:
        pass
ws = websocket.create_connection(wsurl, timeout=20, max_size=50*1024*1024)
mid=[0]
def send(method, params=None):
    mid[0]+=1
    ws.send(json.dumps({'id':mid[0],'method':method,'params':params or {}}))
    while True:
        m=json.loads(ws.recv())
        if m.get('id')==mid[0]: return m
def js(expr):
    return send('Runtime.evaluate', {'expression':expr,'awaitPromise':True,'returnByValue':True})
def shot(path):
    r=send('Page.captureScreenshot', {'format':'png','captureBeyondViewport':True})
    open(path,'wb').write(base64.b64decode(r['result']['data']))
    print('saved', path)

send('Page.enable'); send('Runtime.enable')
time.sleep(3)
print('has strip card:', js("!!document.getElementById('stripCard')")['result']['result'].get('value'))
js("document.getElementById('stripOpen') && document.getElementById('stripOpen').click()")
time.sleep(1.0)
shot(os.path.join(OUT, 'r73-web-strip.png'))
js("document.getElementById('stripPower') && document.getElementById('stripPower').click()")
time.sleep(1.5)
shot(os.path.join(OUT, 'r73-web-strip-on.png'))
ws.close(); p.terminate()
