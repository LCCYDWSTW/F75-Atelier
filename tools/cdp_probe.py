# -*- coding: utf-8 -*-
"""cdp_probe.py — 调试：在 headless chrome 中执行 JS 并打印结果。"""
import json, subprocess, sys, time, urllib.request, base64, os
import websocket

CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
url = sys.argv[1]
port = 9334
prof = os.path.join(os.environ.get('TEMP', '.'), 'f75-cdp-' + str(int(time.time()*1000)))
p = subprocess.Popen([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                      '--remote-debugging-port=%d' % port, '--user-data-dir=' + prof,
                      '--window-size=1400,1200', url],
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
    r=send('Runtime.evaluate',{'expression':expr,'awaitPromise':True,'returnByValue':True})
    return r.get('result',{}).get('result',{}).get('value'), r.get('result',{}).get('exceptionDetails')
send('Page.enable'); send('Runtime.enable')
time.sleep(3)
print('href:', js("location.href"))
print('ready:', js("document.readyState"))
print('title:', js("document.title"))
print('bodylen:', js("document.body?document.body.innerHTML.length:-1"))
print('tabs count:', js("document.querySelectorAll('[data-tab]').length"))
print('tab attrs  :', js("Array.from(document.querySelectorAll('[data-tab]')).map(b=>b.dataset.tab).join(',')"))
print('status text:', js("document.getElementById('status').textContent"))
print('click result:', js("(()=>{const b=document.querySelector('[data-tab=\\\"edit\\\"]'); if(!b) return 'not found'; b.click(); return 'clicked';})()"))
time.sleep(1)
print('aria-selected:', js("Array.from(document.querySelectorAll('[data-tab]')).map(b=>b.dataset.tab+':'+b.getAttribute('aria-selected')).join(',')"))
print('tools hidden:', js("document.getElementById('tools').hidden"))
print('pageerror:', js("window.__err||'none'"))
ws.close(); p.terminate()