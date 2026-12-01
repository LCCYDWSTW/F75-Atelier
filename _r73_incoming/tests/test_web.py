from pathlib import Path
from playwright.sync_api import sync_playwright
import json
root=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1360,'height':1050},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content((root/'演示_网页.html').read_text().replace("demo=location.protocol==='file:'",'demo=true'))
    page.wait_for_selector('#stripCard')
    assert page.locator('[data-led]').count()==80
    assert page.locator('#stripBody').is_hidden()
    page.screenshot(path=str(root/'Web_quick_preview.png'),full_page=True)
    page.locator('#boardStrip').click();assert page.locator('#stripBody').is_visible()
    page.locator('[data-strip-color="#b9a7ed"]').click()
    assert page.locator('#stripSummary').inner_text().startswith('常亮')
    page.locator('[data-strip-effect=gradient]').click();assert page.locator('#stripSpeedRow').is_hidden()
    page.locator('[data-strip-effect=rainbow]').click();assert page.locator('#stripSpeedRow').is_visible()
    page.locator('[data-strip-effect=solid]').click()
    page.locator('#stripPower').click();assert page.locator('#stripBrightness').input_value()=='0'
    page.locator('#stripPower').click();assert page.locator('#stripBrightness').input_value()=='6'
    page.screenshot(path=str(root/'Web_strip_preview.png'),full_page=True)
    page.locator('#stripAdvanced summary').click();page.locator('#stripGradient').click()
    state=page.evaluate('visualState()');assert len(state['strip']['perLed'])==11 and state['strip']['effect']=='perKey'
    page.locator('[data-strip-led="4"]').click();page.locator('#stripLedColor').evaluate("el=>el.value='#ff0000'");page.locator('#stripLedApply').click()
    assert page.evaluate('visualState().strip.perLed[4]')=='#ff0000'
    assert page.evaluate('visualState().color')=='#8ad0e0'
    page.locator('#stripRestore').click();assert page.evaluate('visualState().strip.enabled') is False
    assert not errors, errors
    print('PASS demo: 80 keys, collapsed panel, board entry, color, effects, speed visibility, black/off and reopen, 11-zone gradient, per-zone edit, main independent, restore, no JS error')
    # Mock fetch with real command serialization, no real backend.
    page=browser.new_page(viewport={'width':1360,'height':1050}); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
    state={'revision':0,'online':True,'link':'dongle','owner':'firmware','on':True,'brightness':6,'speed':2,'effect':'solid','color':'#8ad0e0','perKey':{},'presets':[],'strip':{'enabled':False,'color':'#8ad0e0','brightness':6,'effect':'solid','speed':2,'perLed':{},'firmwareEffect':1,'firmwareOverride':True,'error':''}}
    mock="""<script>window.commands=[];let mockState=STATE;window.fetch=async(url,opt)=>{if(url.includes('/command?')){let op=JSON.parse(opt.body);commands.push(op);let data={...op.strip};mockState.revision++;if(data.restoreFirmware)mockState.strip.enabled=false;else{if(data.clearPerLed)mockState.strip.perLed={};Object.assign(mockState.strip,data)}}return new Response(JSON.stringify({ok:true,state:mockState}),{status:200,headers:{'Content-Type':'application/json'}})};</script>""".replace('STATE',json.dumps(state))
    html=(root/'演示_网页.html').read_text().replace("const token=new URLSearchParams(location.search).get('t'), demo=location.protocol==='file:';","const token='mock-token', demo=false;").replace("if(location.hash==='#strip')stripOpen=true;","stripOpen=true;")
    page.set_content(html.replace('<script>',mock+'<script>',1));page.wait_for_selector('#stripBody')
    assert page.locator('#stripWarning').is_visible()
    page.locator('#stripPower').click();page.wait_for_function('!busy');page.locator('#stripPower').click();page.wait_for_function('!busy');page.locator('#stripRestore').click();page.wait_for_function('!busy')
    commands=page.evaluate("window.commands")
    assert commands==[{'kind':'strip','strip':{'enabled':True,'brightness':6}},{'kind':'strip','strip':{'enabled':True,'brightness':0}},{'kind':'strip','strip':{'restoreFirmware':True}}],commands
    assert not errors,errors
    print('PASS mock fetch: expanded entry, firmware warning, exact enable/black/restore commands; no JS error')
    browser.close()
