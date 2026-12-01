# -*- coding: utf-8 -*-
"""build_web.py — 用 V0.3 的 CSS 生成正式网页控制端（R3），并注入真实键位与 API 逻辑。"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r11_layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V3 = os.path.join(ROOT, 'legacy', 'v0.3', 'F75_Design_v03', 'F75_Web.html')
OUT = os.path.join(ROOT, 'src', 'F75.Tray', 'wwwroot', 'index.html')

def v3_css():
    txt = open(V3, encoding='utf-8').read()
    a = txt.index('<style>') + 7
    b = txt.index('</style>')
    return txt[a:b]

KEYS = [[n, led, x, y, w, h] for (n, led, x, y, w, h) in L.KEYS]
GAPS = [[led, x, y, w, h] for led, (x, y, w, h) in {
    6: (58, 30, 44, 27), 84: (614, 30, 22, 27),
}.items()]

EXTRA_CSS = """
.key{position:absolute;border-radius:4px;display:flex;align-items:center;justify-content:center;
  font-size:9px;color:#c9d6cf;background:#2a3440;border:1px solid #3a4652;cursor:pointer;
  transition:background .08s,box-shadow .08s;user-select:none;overflow:hidden}
.key.sel{outline:2px solid #62d3d9;outline-offset:-2px}
.key.gap{background:#1d2530;border-style:dashed;color:#6b7c88;font-size:8px}
.key.gap.on{outline:2px solid #e8b66c}
.ctrl{margin:10px 0}
.ctrl label{display:block;font-size:12px;color:#5a6a60;margin-bottom:4px}
.row2{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
input[type=text],input[type=number]{padding:7px 9px;border:1px solid #dfe5e2;border-radius:8px;font:13px 'Segoe UI'}
input[type=range]{width:100%}
.sw{width:26px;height:26px;border-radius:7px;border:1px solid #00000018;cursor:pointer}
.sw.act{outline:2px solid #426b57;outline-offset:2px}
button.ghost{background:#fff;border:1px solid #dfe5e2;border-radius:9px;padding:8px 12px;cursor:pointer}
button.ghost:hover{border-color:#8fb39c}
button.on{background:#e6f2f1;border-color:#7eb6b7;color:#24797b}
.tabs{display:flex;gap:6px;margin:6px 0 12px}
.badge{font-size:11px;padding:3px 8px;border-radius:10px;background:#eef2ee;color:#5a6a60}
.badge.warn{background:#fdf3e3;color:#8a5a00}
.badge.bad{background:#fdecec;color:#a33}
.log{font:11px/1.5 Consolas,monospace;background:#fafbf8;border:1px solid #e6ece5;border-radius:8px;padding:8px;max-height:150px;overflow:auto;white-space:pre-wrap}
"""

BODY = """
<div class="shell">
  <aside class="side">
    <div class="brand"><span class="logo">⌨</span><div>F75 Atelier<br><small style="font-weight:400;letter-spacing:0">灯光工作室</small></div></div>
    <nav class="nav">
      <small>工作台</small>
      <a class="active" href="#editor">◉　灯光编辑器</a>
      <a href="#diag">◎　诊断与验证</a>
      <a href="#about">▤　关于与边界</a>
    </nav>
    <div class="sidebottom">
      <b style="color:#34454b">AULA F75 / 雪杉绿</b><br>
      <span id="sideLink">未连接</span><br><br>
      主机端临时灯效<br>不写板载配置
    </div>
  </aside>
  <main class="main">
    <header class="row between top">
      <div><small>LIGHTING STUDIO / 02</small><h1>灯光编辑器</h1>
      <p class="muted">每一颗按键，每一个发光区域。预览为临时画面，停止即恢复。</p></div>
      <div class="row"><span class="tag" id="connTag">● 正在连接</span></div>
    </header>

    <div class="workspace" id="editor">
      <div>
        <section class="card">
          <div class="row between">
            <div><h2>AULA F75 <small> / 80 键</small></h2><small id="boardHint">点「全键」后按任意键上色；「涂色」可拖动刷色</small></div>
            <span class="tag" id="selCount">全键编辑</span>
          </div>
          <div class="stage"><div class="board" id="board"></div></div>
          <div class="row between" style="flex-wrap:wrap">
            <div class="row" style="gap:6px">
              <button class="ghost on" data-tool="all" id="toolAll">全键</button>
              <button class="ghost" data-tool="select" id="toolSel">选键</button>
              <button class="ghost" data-tool="paint" id="toolPaint">涂色</button>
              <button class="ghost" data-tool="gradient" id="toolGrad">渐变</button>
            </div>
            <button class="ghost" id="clearSel" style="font-size:12px">清除选区</button>
          </div>
          <div class="muted" style="margin-top:10px;font-size:12px">
            <span style="color:#62d3d9">■</span> 按键背光（已验证 15/80）
            <span style="color:#e8b66c;margin-left:12px">▨</span> 竖条灯位置（软件控制未验证，已禁用）
          </div>
        </section>

        <section class="card" style="margin-top:14px">
          <div class="row between"><h2>颜色</h2><span class="badge" id="colorBadge">#62d3d9</span></div>
          <div class="row2" style="margin-top:8px">
            <input type="color" id="picker" value="#62d3d9" style="width:52px;height:38px;border:1px solid #dfe5e2;border-radius:9px;background:#fff">
            <input type="text" id="hex" value="#62d3d9" style="width:110px" placeholder="#RRGGBB">
            <span class="muted" style="font-size:12px">R</span><input type="number" id="r" min="0" max="255" value="98" style="width:66px">
            <span class="muted" style="font-size:12px">G</span><input type="number" id="g" min="0" max="255" value="211" style="width:66px">
            <span class="muted" style="font-size:12px">B</span><input type="number" id="b" min="0" max="255" value="217" style="width:66px">
          </div>
          <div class="row2" style="margin-top:10px" id="swatches"></div>
          <div class="ctrl" style="margin-top:12px">
            <label>第二颜色（渐变终点） <b id="endBadge">#b28dff</b></label>
            <div class="row2">
              <input type="color" id="picker2" value="#b28dff" style="width:52px;height:34px;border:1px solid #dfe5e2;border-radius:9px;background:#fff">
              <input type="text" id="hex2" value="#b28dff" style="width:110px">
              <button class="ghost" id="applyGrad">对选区做渐变</button>
            </div>
          </div>
        </section>
      </div>

      <div>
        <section class="card">
          <div class="row between"><h2>亮度与速度</h2><span class="badge" id="paramBadge">亮度 6 / 速度 2</span></div>
          <div class="ctrl"><label>亮度（0–9，主机端缩放）</label>
            <input type="range" id="bright" min="0" max="9" value="6"></div>
          <div class="ctrl"><label>速度（0–4，动态灯效）</label>
            <input type="range" id="speed" min="0" max="4" value="2"></div>
        </section>

        <section class="card" style="margin-top:14px">
          <div class="row between"><h2>灯效</h2><span class="badge">主机端临时</span></div>
          <div class="row2" id="modes" style="margin-top:8px"></div>
        </section>

        <section class="card" style="margin-top:14px">
          <div class="row between"><h2>预览</h2><span class="badge" id="previewBadge">未开始</span></div>
          <div class="row2" style="margin-top:8px">
            <button class="ghost on" id="btnPreview">开始预览</button>
            <button class="ghost" id="btnStop">停止预览</button>
          </div>
          <p class="muted" style="font-size:12px;margin-top:8px">停止后键盘回到已保存灯效。预览不写板载配置。</p>
        </section>

        <section class="card" style="margin-top:14px">
          <div class="row between"><h2>本地预设</h2><span class="badge">只存本机</span></div>
          <div class="row2" style="margin-top:8px">
            <input type="text" id="presetName" placeholder="预设名" style="flex:1">
            <button class="ghost" id="savePreset">保存</button>
          </div>
          <div id="presetList" class="muted" style="font-size:12px;margin-top:8px">（尚未加载）</div>
        </section>

        <section class="card" style="margin-top:14px" id="stripCard">
          <div class="row between"><h2>竖条灯</h2><span class="badge warn">未验证</span></div>
          <p class="muted" style="font-size:12px;margin-top:6px">
            Esc 与 F1 之间是电量/状态指示灯（官方说明书 + 评测确认）。
            地址 6 直推无发光，软件控制能力未通过验证，本面板保持禁用。
          </p>
          <div class="row2" style="margin-top:8px">
            <button class="ghost" disabled>独立开关（禁用）</button>
            <button class="ghost" disabled>独立颜色（禁用）</button>
            <button class="ghost" disabled>亮度（禁用）</button>
          </div>
        </section>
      </div>
    </div>

    <section class="card" id="diag" style="margin-top:16px">
      <div class="row between"><h2>诊断与验证</h2><span class="badge">图形化，无需命令行</span></div>
      <div class="row2" style="margin-top:10px">
        <button class="ghost" id="diagWired">有线自检</button>
        <button class="ghost" id="diagStrip">竖条 A/B 复测（24 秒）</button>
        <button class="ghost" id="diagScan">剩余键位扫描</button>
        <button class="ghost" id="diagRefresh">刷新状态</button>
      </div>
      <div class="log" id="diagLog">等待操作…</div>
    </section>

    <section class="card" id="about" style="margin-top:16px">
      <h2>能力边界（必须如实告知）</h2>
      <ul class="muted" style="font-size:13px;line-height:1.9;margin:8px 0 0 18px">
        <li>按键背光：80 键地址表来自两个独立开源项目一致实现，已目视验证 15 个代表键。</li>
        <li>竖条灯：官方定位为状态指示灯；地址 6 直推无发光，软件控制<b>未验证</b>，本版禁用。</li>
        <li>板载持久化写入：<b>本版不开放</b>；所有效果均为主机端临时画面。</li>
        <li>2.4G：设备识别与握手已验证，但块读取与灯光控制<b>未通过</b>，无线写入路径锁定。</li>
        <li>电量：<b>未验证</b>，界面不显示数值。</li>
      </ul>
    </section>
  </main>
</div>
"""

JS = """
var TOKEN = "__TOKEN__";
var KEYS = __KEYS__;
var GAPS = __GAPS__;
var state = { tool:'all', sel:{}, paint:{}, color:'#62d3d9', end:'#b28dff', mode:'solid',
              brightness:6, speed:2, preview:false, leds:{} };
var BOUNDS = {x0:30,y0:30,w:630,h:225};

function api(path, opt){
  opt = opt || {};
  var url = path + (path.indexOf('?')>=0?'&':'?') + 't=' + TOKEN;
  return fetch(url, opt).then(function(r){ return r.json(); });
}
function post(path, body){
  return api(path, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body||{}) });
}
function log(msg){
  var el = document.getElementById('diagLog');
  el.textContent = (new Date().toLocaleTimeString()) + '  ' + msg + '\\n' + el.textContent;
}

function hexToRgb(h){
  h = (h||'#ffffff').replace('#','');
  if (h.length !== 6) h = 'ffffff';
  return [parseInt(h.substr(0,2),16), parseInt(h.substr(2,2),16), parseInt(h.substr(4,2),16)];
}
function rgbToHex(r,g,b){
  function p(v){ v = Math.max(0,Math.min(255,parseInt(v)||0)); return ('0'+v.toString(16)).slice(-2); }
  return '#' + p(r) + p(g) + p(b);
}
function setColor(h){
  state.color = h;
  document.getElementById('picker').value = h;
  document.getElementById('hex').value = h;
  var r = hexToRgb(h);
  document.getElementById('r').value = r[0];
  document.getElementById('g').value = r[1];
  document.getElementById('b').value = r[2];
  document.getElementById('colorBadge').textContent = h;
  render();
}

function buildBoard(){
  var board = document.getElementById('board');
  board.innerHTML = '';
  var s = 100 / BOUNDS.w;
  KEYS.forEach(function(k){
    var name = k[0], led = k[1], x = k[2], y = k[3], w = k[4], h = k[5];
    var d = document.createElement('div');
    d.className = 'key';
    d.dataset.led = led;
    d.style.left = ((x - BOUNDS.x0) * s) + '%';
    d.style.top = ((y - BOUNDS.y0) * s * (BOUNDS.w / BOUNDS.h)) + '%';
    d.style.width = ((w - 2) * s) + '%';
    d.style.height = ((h - 2) * s * (BOUNDS.w / BOUNDS.h)) + '%';
    if (w < 30) d.textContent = name;
    d.addEventListener('mousedown', function(e){ e.preventDefault(); onKey(led, true); });
    d.addEventListener('mouseenter', function(){ if (dragging) onKey(led, false); });
    board.appendChild(d);
  });
  GAPS.forEach(function(g){
    var led = g[0], x = g[1], y = g[2], w = g[3], h = g[4];
    var d = document.createElement('div');
    d.className = 'key gap';
    d.dataset.led = led;
    d.textContent = '?' + led;
    d.style.left = ((x - BOUNDS.x0) * s) + '%';
    d.style.top = ((y - BOUNDS.y0) * s * (BOUNDS.w / BOUNDS.h)) + '%';
    d.style.width = ((w - 2) * s) + '%';
    d.style.height = ((h - 2) * s * (BOUNDS.w / BOUNDS.h)) + '%';
    d.addEventListener('mousedown', function(e){ e.preventDefault(); onKey(led, true); });
    board.appendChild(d);
  });
}

var dragging = false;
document.addEventListener('mouseup', function(){ dragging = false; });

function onKey(led, first){
  dragging = true;
  if (state.tool === 'all') { state.paint = {}; sendFrame(state.color); log('全键上色 ' + state.color); return; }
  if (state.tool === 'select') { state.sel[led] = !state.sel[led]; render(); updateSelBadge(); return; }
  if (state.tool === 'paint') { state.paint[led] = state.color; render(); sendFrame(); return; }
  if (state.tool === 'gradient') { state.sel[led] = !state.sel[led]; render(); updateSelBadge(); return; }
}

function updateSelBadge(){
  var n = Object.keys(state.sel).filter(function(k){ return state.sel[k]; }).length;
  document.getElementById('selCount').textContent = n ? ('已选 ' + n + ' 键') : '全键编辑';
}

function frameHex(){
  var base = hexToRgb(state.color);
  var k = state.brightness / 9;
  var out = [];
  for (var i=0;i<126;i++){
    var c = base;
    if (state.paint[i]) c = hexToRgb(state.paint[i]);
    var on = (state.tool === 'all') || state.paint[i] || state.sel[i];
    if (!on) { out.push('000000'); continue; }
    out.push(rgbToHex(Math.round(c[0]*k), Math.round(c[1]*k), Math.round(c[2]*k)).substr(1));
  }
  return out.join('');
}

function sendFrame(hexOnly){
  if (!state.preview) return;
  var body = { kind:'frame', hex: hexOnly && hexOnly.length === 6 ? solidHex(hexOnly) : frameHex() };
  post('/api/light', body).catch(function(e){ log('预览请求失败 ' + e); });
}

function solidHex(h){
  var c = hexToRgb(h); var k = state.brightness/9;
  var one = rgbToHex(Math.round(c[0]*k), Math.round(c[1]*k), Math.round(c[2]*k)).substr(1);
  return new Array(127).join(one);
}

function applyGradient(){
  var a = hexToRgb(state.color), b = hexToRgb(state.end);
  var targets = Object.keys(state.sel).filter(function(k){ return state.sel[k]; }).map(Number);
  if (!targets.length) targets = KEYS.map(function(k){ return k[1]; });
  var cols = targets.map(function(led){ return Math.floor(led/6); });
  var min = Math.min.apply(null, cols), max = Math.max.apply(null, cols);
  targets.forEach(function(led){
    var t = max === min ? 0 : (Math.floor(led/6) - min) / (max - min);
    state.paint[led] = rgbToHex(Math.round(a[0]+(b[0]-a[0])*t), Math.round(a[1]+(b[1]-a[1])*t), Math.round(a[2]+(b[2]-a[2])*t));
  });
  render(); sendFrame(); log('渐变已应用：' + targets.length + ' 个灯位');
}

function render(){
  var nodes = document.querySelectorAll('.key');
  var base = state.color;
  for (var i=0;i<nodes.length;i++){
    var n = nodes[i], led = parseInt(n.dataset.led);
    var c = state.paint[led] || ((state.tool === 'all' || state.sel[led]) ? base : null);
    n.style.background = c || (n.classList.contains('gap') ? '#1d2530' : '#2a3440');
    n.style.boxShadow = c ? ('0 0 10px ' + c + '66') : 'none';
    n.classList.toggle('sel', !!state.sel[led]);
  }
}

function setTool(t){
  state.tool = t;
  ['all','select','paint','gradient'].forEach(function(x){
    var el = document.getElementById('tool' + x.charAt(0).toUpperCase() + x.slice(1));
    if (el) el.classList.toggle('on', x === t);
  });
  render();
}

var MODES = [['solid','常亮'],['breathe','呼吸'],['rainbow','彩虹'],['stars','星光'],['wave','波浪'],['off','关闭']];
function buildModes(){
  var box = document.getElementById('modes');
  box.innerHTML = '';
  MODES.forEach(function(m){
    var b = document.createElement('button');
    b.className = 'ghost' + (m[0] === state.mode ? ' on' : '');
    b.textContent = m[1];
    b.onclick = function(){
      state.mode = m[0];
      Array.prototype.forEach.call(box.children, function(c){ c.classList.remove('on'); });
      b.classList.add('on');
      if (m[0] === 'off') { stopPreview(); return; }
      startPreview(m[0]);
    };
    box.appendChild(b);
  });
}

function startPreview(mode){
  state.preview = true;
  document.getElementById('previewBadge').textContent = '预览中';
  document.getElementById('btnPreview').classList.add('on');
  if (mode) post('/api/light', { kind:'mode', mode: mode }).then(refresh);
  else sendFrame();
}
function stopPreview(){
  state.preview = false;
  document.getElementById('previewBadge').textContent = '未开始';
  document.getElementById('btnPreview').classList.remove('on');
  post('/api/off', {}).then(refresh);
}

function refresh(){
  api('/api/state').then(function(s){
    var tag = document.getElementById('connTag');
    var side = document.getElementById('sideLink');
    if (s.connected){
      tag.textContent = '● ' + (s.link || '已连接') + (s.keyboardOnline ? '' : '（键盘休眠）');
      tag.style.background = s.keyboardOnline ? '#e6f2e9' : '#fdf3e3';
      side.textContent = s.link + (s.keyboardOnline ? '' : ' · 休眠');
    } else {
      tag.textContent = '● 未连接';
      tag.style.background = '#fdecec';
      side.textContent = '未连接';
    }
    if (s.preview){
      state.brightness = s.preview.brightness;
      state.speed = s.preview.speed;
      document.getElementById('paramBadge').textContent = '亮度 ' + state.brightness + ' / 速度 ' + state.speed;
      document.getElementById('previewBadge').textContent = s.preview.master ? '预览中' : '未开始';
    }
    if (s.error) log('设备：' + s.error);
  }).catch(function(e){ log('状态读取失败 ' + e); });
}

function loadPresets(){
  api('/api/presets').then(function(list){
    var box = document.getElementById('presetList');
    if (!Array.isArray(list) || !list.length){ box.textContent = '（还没有预设，先调好颜色再保存）'; return; }
    box.innerHTML = '';
    list.forEach(function(p, i){
      var row = document.createElement('div');
      row.style.cssText = 'display:flex;gap:8px;align-items:center;margin:3px 0';
      var sw = document.createElement('span');
      sw.className='sw'; sw.style.background = p.color || '#888';
      var t = document.createElement('span'); t.textContent = (p.name || '预设') + ' · ' + (p.color||'');
      var use = document.createElement('button'); use.className='ghost'; use.textContent='应用';
      use.onclick = function(){ setColor(p.color); startPreview('solid'); };
      var del = document.createElement('button'); del.className='ghost'; del.textContent='删除';
      del.onclick = function(){ list.splice(i,1); post('/api/presets', list).then(loadPresets); };
      row.appendChild(sw); row.appendChild(t); row.appendChild(use); row.appendChild(del);
      box.appendChild(row);
    });
  }).catch(function(){ document.getElementById('presetList').textContent = '（读取失败）'; });
}

function savePreset(){
  var name = document.getElementById('presetName').value || ('预设 ' + new Date().toLocaleTimeString());
  api('/api/presets').then(function(list){
    list = Array.isArray(list) ? list : [];
    list.push({ name:name, color:state.color, mode:state.mode, at:new Date().toISOString() });
    return post('/api/presets', list);
  }).then(function(){ log('已保存预设：' + name); loadPresets(); });
}

// ---------------- 诊断
function diagWired(){
  log('有线自检：读取状态…');
  api('/api/state').then(function(s){
    log('连接=' + (s.link||'无') + ' | 接收器=' + s.receiverPresent + ' | 键盘在线=' + s.keyboardOnline
        + ' | 模式=' + (s.modeName||'-') + ' | 亮度=' + (s.brightness==null?'-':s.brightness));
    log('有线接口 ' + (s.link === 'USB 有线' ? '存在' : '不存在；请插回 USB 线后再试'));
  });
}
function diagStrip(){
  log('竖条 A/B 复测：24 秒内地址 6 与全灭交替，请盯住 Esc 与 F1 之间。');
  var on = false, n = 0;
  if (!state.preview) startPreview('solid');
  var timer = setInterval(function(){
    on = !on; n++;
    post('/api/light', on ? { kind:'led', led:6, color:'#ffffff' } : { kind:'off' })
      .catch(function(){});
    if (n === 1){ setColor('#ffffff'); }
    if (n >= 20){ clearInterval(timer); log('A/B 结束。竖条跟着闪 = 可控制；没反应 = 该通道不支持。'); }
  }, 1200);
}
var scanTimer = null;
function diagScan(){
  if (scanTimer){ clearInterval(scanTimer); scanTimer = null; log('扫描已停止'); return; }
  var todo = KEYS.map(function(k){ return k[1]; });
  var i = 0;
  log('剩余键位扫描：每 2.5 秒点亮一个，共 ' + todo.length + ' 个。看到哪个键亮就记下来。');
  if (!state.preview) startPreview('solid');
  scanTimer = setInterval(function(){
    if (i >= todo.length){ clearInterval(scanTimer); scanTimer = null; log('扫描结束'); return; }
    var led = todo[i++];
    post('/api/light', { kind:'led', led: led, color:'#ffffff' }).catch(function(){});
    log('  当前 LED ' + led);
  }, 2500);
}

document.addEventListener('DOMContentLoaded', function(){
  buildBoard();
  buildModes();
  var sw = ['#ff5a5a','#ff9f43','#ffd166','#8fe388','#62d3d9','#5b8def','#b28dff','#ffffff'];
  var box = document.getElementById('swatches');
  sw.forEach(function(c){
    var d = document.createElement('div');
    d.className='sw'; d.style.background=c;
    d.onclick = function(){ setColor(c); };
    box.appendChild(d);
  });
  document.querySelectorAll('[data-tool]').forEach(function(b){
    b.onclick = function(){ setTool(b.dataset.tool); };
  });
  document.getElementById('clearSel').onclick = function(){ state.sel = {}; render(); updateSelBadge(); };
  document.getElementById('picker').oninput = function(e){ setColor(e.target.value); };
  document.getElementById('hex').onchange = function(e){ setColor(e.target.value); };
  ['r','g','b'].forEach(function(id){
    document.getElementById(id).onchange = function(){
      setColor(rgbToHex(document.getElementById('r').value, document.getElementById('g').value, document.getElementById('b').value));
    };
  });
  document.getElementById('picker2').oninput = function(e){
    state.end = e.target.value; document.getElementById('hex2').value = state.end;
    document.getElementById('endBadge').textContent = state.end;
  };
  document.getElementById('applyGrad').onclick = applyGradient;
  document.getElementById('bright').oninput = function(e){
    state.brightness = parseInt(e.target.value);
    document.getElementById('paramBadge').textContent = '亮度 ' + state.brightness + ' / 速度 ' + state.speed;
    post('/api/light', { kind:'params', brightness: state.brightness, speed: state.speed });
    sendFrame();
  };
  document.getElementById('speed').oninput = function(e){
    state.speed = parseInt(e.target.value);
    document.getElementById('paramBadge').textContent = '亮度 ' + state.brightness + ' / 速度 ' + state.speed;
    post('/api/light', { kind:'params', brightness: state.brightness, speed: state.speed });
  };
  document.getElementById('btnPreview').onclick = function(){ startPreview(state.mode); };
  document.getElementById('btnStop').onclick = stopPreview;
  document.getElementById('savePreset').onclick = savePreset;
  document.getElementById('diagWired').onclick = diagWired;
  document.getElementById('diagStrip').onclick = diagStrip;
  document.getElementById('diagScan').onclick = diagScan;
  document.getElementById('diagRefresh').onclick = function(){ refresh(); log('已刷新状态'); };
  setColor('#62d3d9');
  loadPresets();
  refresh();
  setInterval(refresh, 3000);
});
"""

def main():
    css = v3_css()
    html = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>F75 Atelier · 灯光工作室</title><style>'
            + css + EXTRA_CSS +
            '</style></head><body>' + BODY +
            '<script>' + JS.replace('__KEYS__', json.dumps(KEYS, ensure_ascii=False))
                          .replace('__GAPS__', json.dumps(GAPS, ensure_ascii=False)) +
            '</script></body></html>')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write(html)
    print('wrote', OUT, len(html), 'chars')

if __name__ == '__main__':
    main()