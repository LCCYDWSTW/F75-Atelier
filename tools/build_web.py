# -*- coding: utf-8 -*-
"""build_web.py — R5 正式网页控制端：沿用 V0.3 设计语言，键帽本体与背光分层渲染。"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r11_layout as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V3 = os.path.join(ROOT, 'legacy', 'v0.3', 'F75_Design_v03', 'F75_Web.html')
OUT = os.path.join(ROOT, 'src', 'F75.Tray', 'wwwroot', 'index.html')

def v3_css():
    txt = open(V3, encoding='utf-8').read()
    return txt[txt.index('<style>') + 7: txt.index('</style>')]

# 板面坐标：x 30..680（含旋钮）, y 30..263
BX0, BY0, BW, BH = 30, 30, 660, 233
KEYS = [[n, led, x, y, w, h] for (n, led, x, y, w, h) in L.KEYS]
KNOB = list(L.KNOB)
STRIP = [58, 30, 44, 27]   # Esc 与 F1 之间的竖条灯位置

EXTRA_CSS = """
.boardwrap{position:relative;margin:6px auto 0;max-width:940px}
.case{position:relative;width:100%;aspect-ratio:""" + str(BW) + """/""" + str(BH + 26) + """;
  background:linear-gradient(160deg,#39424e,#20262e 70%);border-radius:14px;
  box-shadow:0 18px 40px #00000030,inset 0 1px 0 #ffffff14;padding:0}
.deck{position:absolute;inset:10px 12px 12px;background:radial-gradient(ellipse at 50% 0%,#2b333d,#171c22 78%);
  border-radius:10px;box-shadow:inset 0 0 0 1px #00000055}
.key{position:absolute;border-radius:5px;cursor:pointer;transition:transform .06s}
.key .glow{position:absolute;inset:-3px;border-radius:7px;background:transparent;
  filter:blur(6px);opacity:0;transition:opacity .12s}
.key .cap{position:absolute;inset:0;border-radius:5px;
  background:linear-gradient(#333e4a,#232b34);box-shadow:inset 0 1px 0 #ffffff12,0 1px 2px #00000060;
  display:flex;align-items:center;justify-content:center;font-size:10px;color:#c7d3cc;
  border:1px solid #3c4855;text-align:center;line-height:1;padding:1px;overflow:hidden}
.key:hover .cap{border-color:#5f7d84}
.key.sel .cap{box-shadow:inset 0 0 0 2px #62d3d9}
.key.lit .glow{opacity:1}
.key .cap span{pointer-events:none;white-space:nowrap;overflow:hidden;text-overflow:clip}
.knob{position:absolute;border-radius:50%;background:radial-gradient(circle at 35% 30%,#4a5663,#20262d 70%);
  box-shadow:0 3px 8px #00000070,inset 0 1px 0 #ffffff18;display:flex;align-items:center;justify-content:center;
  color:#8fa0a8;font-size:9px;cursor:default;border:1px solid #3c4855}
.knob i{position:absolute;width:3px;height:11px;background:#8fa0a8;border-radius:2px;top:4px}
.strip{position:absolute;border-radius:4px;background:linear-gradient(#e8b66c55,#e8b66c11);
  border:1px dashed #e8b66c88;display:flex;align-items:center;justify-content:center}
.strip b{font-size:7px;color:#e8b66c;writing-mode:vertical-rl;letter-spacing:1px;opacity:.85}
.panelrow{display:grid;grid-template-columns:1fr 320px;gap:14px;align-items:start}
@media (max-width:1180px){.panelrow{grid-template-columns:1fr}}
.card{padding:14px 16px}
.card h2{font-size:15px;margin:0}
.hint{font-size:11px;color:#7f8f86}
.btnrow{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.btn{border:1px solid #dfe5e2;background:#fff;border-radius:9px;padding:7px 11px;font-size:12.5px;cursor:pointer;color:#2f3a35}
.btn:hover{border-color:#8fb39c}
.btn.on{background:#e6f2f1;border-color:#7eb6b7;color:#1f6f71;font-weight:600}
.btn:disabled{opacity:.45;cursor:not-allowed}
.slider{display:flex;align-items:center;gap:10px;margin:8px 0}
.slider label{width:38px;font-size:12px;color:#5a6a60}
.slider output{width:48px;text-align:right;font-size:12px;color:#5a6a60;font-variant-numeric:tabular-nums}
input[type=range]{-webkit-appearance:none;appearance:none;height:4px;border-radius:2px;background:#dfe5e2;outline:none;flex:1}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;border-radius:50%;
  background:#fff;border:2px solid #62d3d9;box-shadow:0 1px 3px #0002;cursor:pointer}
input[type=range]::-moz-range-thumb{width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid #62d3d9}
.field{display:flex;align-items:center;gap:6px}
.field input[type=text],.field input[type=number]{padding:6px 8px;border:1px solid #dfe5e2;border-radius:8px;font-size:12.5px}
.swatch{width:24px;height:24px;border-radius:7px;border:1px solid #00000018;cursor:pointer;transition:transform .08s}
.swatch:hover{transform:translateY(-1px)}
.swatch.act{outline:2px solid #2f6f6b;outline-offset:2px}
.presets{display:flex;flex-direction:column;gap:4px;margin-top:8px;max-height:150px;overflow:auto}
.preset{display:flex;align-items:center;gap:8px;font-size:12px;padding:4px 6px;border-radius:7px;background:#fafbf8}
.toast{position:fixed;right:20px;bottom:20px;padding:10px 14px;border-radius:10px;font-size:13px;
  background:#22312c;color:#eaf4ef;box-shadow:0 8px 24px #0003;opacity:0;transform:translateY(8px);
  transition:.18s;pointer-events:none;z-index:99;max-width:360px}
.toast.show{opacity:1;transform:none}
.toast.err{background:#7a2b2b}
.state{display:inline-flex;align-items:center;gap:6px;font-size:12px;padding:4px 10px;border-radius:12px;background:#eef2ee;color:#4b6157}
.state.ok{background:#e4f3e7;color:#1f6b3a}
.state.warn{background:#fdf1dc;color:#8a5a00}
.state.bad{background:#fdeaea;color:#a33}
.log{font:11px/1.55 Consolas,monospace;background:#f7f9f5;border:1px solid #e6ece5;border-radius:9px;padding:9px;
  max-height:132px;overflow:auto;white-space:pre-wrap;color:#3c4a42}
"""

BODY = """
<div class="shell">
  <aside class="side">
    <div class="brand"><span class="logo">F</span><div>F75 Atelier<br><small style="font-weight:400;letter-spacing:0">灯光工作室</small></div></div>
    <nav class="nav">
      <small>工作台</small>
      <a class="active" href="#editor">◉　灯光编辑器</a>
      <a href="#presets">▤　本地预设</a>
      <a href="#diag">◎　诊断与验证</a>
      <a href="#about">▤　能力边界</a>
    </nav>
    <div class="sidebottom">
      <b style="color:#34454b">AULA F75 / 雪杉绿</b><br>
      <span id="sideLink">未连接</span><br><br>
      主机端临时灯效<br>不写板载配置
    </div>
  </aside>
  <main class="main">
    <header class="row between top" style="margin-bottom:6px">
      <div><small>LIGHTING STUDIO / 01</small><h1 style="font-size:26px;margin:2px 0">灯光编辑器</h1></div>
      <div class="row" style="gap:8px"><span class="state" id="connTag">正在连接</span><span class="hint" id="frameInfo"></span></div>
    </header>

    <div class="panelrow">
      <div>
        <section class="card">
          <div class="row between">
            <div><h2>AULA F75 <small class="hint">/ 雪杉绿 · 80 键 + 旋钮</small></h2>
              <div class="hint" id="boardHint">点「全键」整块上色；「涂色」可按住拖过键位刷色</div></div>
            <span class="state" id="selCount">全键编辑</span>
          </div>
          <div class="boardwrap"><div class="case"><div class="deck" id="deck"></div></div></div>
          <div class="row between" style="margin-top:12px;flex-wrap:wrap;gap:8px">
            <div class="btnrow" style="margin:0">
              <button class="btn on" data-tool="all">全键</button>
              <button class="btn" data-tool="select">选键</button>
              <button class="btn" data-tool="paint">涂色</button>
              <button class="btn" data-tool="gradient">渐变</button>
            </div>
            <div class="btnrow" style="margin:0">
              <button class="btn" id="clearSel">清除选区</button>
              <button class="btn" id="previewBtn">开始预览</button>
              <button class="btn" id="stopBtn">停止预览</button>
            </div>
          </div>
        </section>
      </div>

      <div>
        <section class="card">
          <div class="row between"><h2>亮度与速度</h2><span class="hint" id="paramBadge">亮度 67% · 速度 2/4</span></div>
          <div class="slider"><label>亮度</label><input type="range" id="bright" min="0" max="9" value="6"><output id="brightOut">67%</output></div>
          <div class="slider"><label>速度</label><input type="range" id="speed" min="0" max="4" value="2"><output id="speedOut">2/4</output></div>
        </section>

        <section class="card" style="margin-top:12px">
          <div class="row between"><h2>颜色</h2><span class="hint" id="colorBadge">#62d3d9</span></div>
          <div class="row" style="gap:6px;margin-top:10px;flex-wrap:wrap">
            <input type="color" id="picker" value="#62d3d9" style="width:42px;height:30px;border:1px solid #dfe5e2;border-radius:8px;background:#fff;padding:2px">
            <input type="text" id="hex" value="#62d3d9" style="width:86px">
            <input type="number" id="r" min="0" max="255" value="98" style="width:56px" title="R">
            <input type="number" id="g" min="0" max="255" value="211" style="width:56px" title="G">
            <input type="number" id="b" min="0" max="255" value="217" style="width:56px" title="B">
          </div>
          <div class="row" style="gap:6px;margin-top:10px" id="swatches"></div>
          <div class="row" style="gap:6px;margin-top:10px">
            <input type="color" id="picker2" value="#b28dff" style="width:44px;height:28px;border:1px solid #dfe5e2;border-radius:8px;background:#fff;padding:2px">
            <span class="hint">渐变终点</span>
            <button class="btn" id="applyGrad" style="margin-left:auto">对选区做渐变</button>
          </div>
        </section>

        <section class="card" style="margin-top:12px">
          <div class="row between"><h2>灯效</h2><span class="hint">主机端渲染</span></div>
          <div class="btnrow" id="modes"></div>
        </section>

        <section class="card" style="margin-top:12px">
          <div class="row between"><h2>竖条灯</h2><span class="state warn">未验证</span></div>
          <div class="hint" style="margin-top:6px">Esc 与 F1 之间为电量/状态指示灯，地址 6 直推无发光，软件控制未通过验证。</div>
          <div class="btnrow"><button class="btn" disabled>独立开关</button><button class="btn" disabled>独立颜色</button><button class="btn" disabled>亮度</button></div>
        </section>

        <section class="card" id="presets" style="margin-top:12px">
          <div class="row between"><h2>本地预设</h2><span class="hint">只存本机</span></div>
          <div class="row" style="gap:6px;margin-top:10px">
            <input type="text" id="presetName" placeholder="预设名" style="flex:1;padding:7px 9px;border:1px solid #dfe5e2;border-radius:9px;min-width:0">
            <button class="btn on" id="savePreset">保存</button>
            <button class="btn" id="reloadPresets">刷新</button>
          </div>
          <div class="presets" id="presetList"><span class="hint">（尚未加载）</span></div>
        </section>
      </div>
    </div>

    <section class="card" id="diag" style="margin-top:14px">
      <div class="row between"><h2>诊断与验证</h2><span class="hint">图形化，无需命令行</span></div>
      <div class="btnrow">
        <button class="btn" id="diagWired">有线自检</button>
        <button class="btn" id="diagRGB">红/绿/蓝/关灯 测试</button>
        <button class="btn" id="diagSingle">单键定位测试</button>
        <button class="btn" id="diagStrip">竖条 A/B 复测</button>
      </div>
      <div class="log" id="diagLog" style="margin-top:10px">等待操作…</div>
    </section>

    <section class="card" id="about" style="margin-top:14px">
      <h2>能力边界</h2>
      <ul class="hint" style="line-height:1.9;margin:8px 0 0 18px">
        <li>按键背光：地址表来自两个独立开源项目一致实现，已目视确认 15 个代表键。</li>
        <li>竖条灯：官方定位为状态指示灯；地址 6 直推无发光，软件控制<b>未验证</b>，本版禁用。</li>
        <li>板载持久化写入：<b>本版不开放</b>，所有效果为主机端临时画面，停止即恢复。</li>
        <li>2.4G：设备识别与握手已验证；块读取与灯光<b>未通过</b>，无线写入路径锁定。</li>
        <li>电量：<b>未验证</b>，界面不显示数值。</li>
      </ul>
    </section>
  </main>
</div>
<div class="toast" id="toast"></div>
"""

JS = """
var TOKEN = "__TOKEN__";
var KEYS = __KEYS__;
var KNOB = __KNOB__;
var STRIP = __STRIP__;
var BX0=__BX0__, BY0=__BY0__, BW=__BW__, BH=__BH__;
var state={tool:'all',sel:{},paint:{},color:'#62d3d9',end:'#b28dff',mode:'solid',
  brightness:6,speed:2,power:true,preview:false,busy:false};
var dragging=false;

function api(p,opt){opt=opt||{};var u=p+(p.indexOf('?')>=0?'&':'?')+'t='+TOKEN;
  return fetch(u,opt).then(function(r){return r.json().then(function(j){j.__status=r.status;return j;});});}
function post(p,b){return api(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});}
function log(m){var el=document.getElementById('diagLog');
  el.textContent=new Date().toLocaleTimeString()+'  '+m+'\\n'+el.textContent;
  if(el.textContent.length>4000) el.textContent=el.textContent.slice(0,4000);}
function toast(msg,isErr){var t=document.getElementById('toast');
  t.textContent=msg;t.className='toast show'+(isErr?' err':'');
  clearTimeout(t._h);t._h=setTimeout(function(){t.className='toast';},2600);}

function hexToRgb(h){h=(h||'#ffffff').replace('#','');if(h.length!==6)h='ffffff';
  return [parseInt(h.substr(0,2),16),parseInt(h.substr(2,2),16),parseInt(h.substr(4,2),16)];}
function rgbToHex(r,g,b){function p(v){v=Math.max(0,Math.min(255,Math.round(v)||0));return ('0'+v.toString(16)).slice(-2);}
  return '#'+p(r)+p(g)+p(b);}

function pctPos(v,min,max,w){return ((v-min)/(max-min))*w;}

function buildBoard(){
  var deck=document.getElementById('deck');
  deck.innerHTML='';
  var sx=100/BW, sy=(100/(BH+26));
  function place(el,x,y,w,h){
    el.style.left=((x-BX0)*100/BW)+'%';
    el.style.top=((y-BY0)*100/(BH+26))+'%';
    el.style.width=(w*100/BW)+'%';
    el.style.height=(h*100/(BH+26))+'%';
  }
  KEYS.forEach(function(k){
    var name=k[0],led=k[1],x=k[2],y=k[3],w=k[4],h=k[5];
    var d=document.createElement('div'); d.className='key'; d.dataset.led=led;
    place(d,x,y,w,h);
    var glow=document.createElement('div'); glow.className='glow';
    var cap=document.createElement('div'); cap.className='cap';
    var sp=document.createElement('span');
    sp.textContent = (w<34 && h<30) ? name : '';
    cap.appendChild(sp);
    d.appendChild(glow); d.appendChild(cap);
    d.addEventListener('mousedown',function(e){e.preventDefault();onKey(led);});
    d.addEventListener('mouseenter',function(){if(dragging)onKey(led);});
    deck.appendChild(d);
  });
  // 旋钮
  var kn=document.createElement('div'); kn.className='knob';
  place(kn,KNOB[0],KNOB[1],KNOB[2],KNOB[3]);
  var mark=document.createElement('i'); kn.appendChild(mark);
  kn.title='音量旋钮（键盘固件控制，软件不接管）';
  deck.appendChild(kn);
  // 竖条灯
  var st=document.createElement('div'); st.className='strip';
  place(st,STRIP[0],STRIP[1],STRIP[2],STRIP[3]);
  var b=document.createElement('b'); b.textContent='竖条'; st.appendChild(b);
  st.title='Esc 与 F1 之间的竖条灯：软件控制未验证';
  deck.appendChild(st);
}

function onKey(led){
  dragging=true;
  if(state.tool==='all'){ setAll(); return; }
  if(state.tool==='select'||state.tool==='gradient'){ state.sel[led]=!state.sel[led]; render(); updateSel(); return; }
  state.paint[led]=state.color; render(); pushFrame();
}

function updateSel(){
  var n=Object.keys(state.sel).filter(function(k){return state.sel[k];}).length;
  document.getElementById('selCount').textContent = n? ('已选 '+n+' 键') : '全键编辑';
}

function frameHex(){
  var base=hexToRgb(state.color); var k=state.power?(state.brightness/9):0; var out=[];
  for(var i=0;i<126;i++){
    var c=base;
    if(state.paint[i]) c=hexToRgb(state.paint[i]);
    var on=(state.tool==='all')?true:(state.paint[i]||state.sel[i]);
    if(!on){out.push('000000');continue;}
    out.push(rgbToHex(c[0]*k,c[1]*k,c[2]*k).substr(1));
  }
  return out.join('');
}

function render(){
  var nodes=document.querySelectorAll('.key');
  var base=state.color;
  for(var i=0;i<nodes.length;i++){
    var n=nodes[i],led=parseInt(n.dataset.led);
    var c=state.paint[led]||((state.tool==='all'||state.sel[led])?base:null);
    var glow=n.querySelector('.glow');
    if(c && state.power){ glow.style.background=c; n.classList.add('lit'); }
    else { n.classList.remove('lit'); }
    n.classList.toggle('sel',!!state.sel[led]);
  }
}

function setColor(h){
  state.color=h;
  document.getElementById('picker').value=h;
  document.getElementById('hex').value=h;
  var c=hexToRgb(h);
  document.getElementById('r').value=c[0];
  document.getElementById('g').value=c[1];
  document.getElementById('b').value=c[2];
  document.getElementById('colorBadge').textContent=h;
  render();
  pushFrame();
}

function setAll(){ state.paint={}; state.sel={}; render(); updateSel(); pushFrame(); }

function pushFrame(){
  if(!state.preview) return;
  if(state.busy) return;
  state.busy=true;
  post('/api/light',{kind:'frame',hex:frameHex()}).then(function(r){
    state.busy=false;
    if(r.ok===false) toast('发送失败：'+(r.error||'未知错误'),true);
    updateFrameInfo(r);
  }).catch(function(e){state.busy=false;toast('请求失败：'+e,true);});
}

function updateFrameInfo(r){
  if(!r) return;
  var el=document.getElementById('frameInfo');
  if(r.frames!=null) el.textContent='已发 '+r.frames+' 帧';
}

function startPreview(){
  state.preview=true;
  document.getElementById('previewBtn').classList.add('on');
  post('/api/light',{kind:'mode',mode:state.mode,color:state.color}).then(function(r){
    if(r.ok===false){toast('开启预览失败：'+(r.error||''),true);state.preview=false;return;}
    toast('预览已开启'); pushFrame(); updateFrameInfo(r);
  });
}
function stopPreview(){
  state.preview=false;
  document.getElementById('previewBtn').classList.remove('on');
  post('/api/light',{kind:'off'}).then(function(){toast('预览已停止，键盘回到原灯效');});
}

function setTool(t){
  state.tool=t;
  document.querySelectorAll('[data-tool]').forEach(function(b){
    b.classList.toggle('on',b.dataset.tool===t);
  });
  render();
}

var MODES=[['solid','常亮'],['breathe','呼吸'],['rainbow','彩虹'],['wave','波浪'],['stars','星光']];
function buildModes(){
  var box=document.getElementById('modes'); box.innerHTML='';
  MODES.forEach(function(m){
    var b=document.createElement('button'); b.className='btn'+(m[0]===state.mode?' on':'');
    b.textContent=m[1];
    b.onclick=function(){
      state.mode=m[0];
      Array.prototype.forEach.call(box.children,function(c){c.classList.remove('on');});
      b.classList.add('on');
      if(!state.preview) startPreview();
      post('/api/light',{kind:'mode',mode:m[0],color:state.color}).then(function(r){
        if(r.ok===false){toast('灯效切换失败：'+(r.error||''),true);}
        else { toast('灯效：'+m[1]); updateFrameInfo(r); }
      });
    };
    box.appendChild(b);
  });
}

function refresh(){
  api('/api/state').then(function(s){
    var tag=document.getElementById('connTag'), side=document.getElementById('sideLink');
    if(!s.connected){
      tag.className='state bad'; tag.textContent='未连接';
      side.textContent='未连接';
    } else if(!s.keyboardOnline){
      tag.className='state warn'; tag.textContent=(s.link||'')+' · 键盘休眠';
      side.textContent=(s.link||'')+' · 休眠';
    } else {
      tag.className='state ok'; tag.textContent='● '+(s.link||'已连接');
      side.textContent=s.link||'已连接';
    }
    if(s.attached===false){ log('警告：预览未绑定设备'); }
    if(s.pushError){ log('发送异常：'+s.pushError); }
    if(s.framesPushed!=null) document.getElementById('frameInfo').textContent='已发 '+s.framesPushed+' 帧';
    if(s.preview){
      if(s.preview.brightness!=null){ state.brightness=s.preview.brightness;
        document.getElementById('bright').value=state.brightness;
        document.getElementById('brightOut').textContent=Math.round(state.brightness/9*100)+'%'; }
      if(s.preview.speed!=null){ state.speed=s.preview.speed;
        document.getElementById('speed').value=state.speed;
        document.getElementById('speedOut').textContent=state.speed+'/4'; }
      state.power=s.preview.master;
      state.preview=s.preview.master;
      document.getElementById('previewBtn').classList.toggle('on',state.preview);
      if(s.preview.mode && s.preview.mode!=='manual') state.mode=s.preview.mode;
      document.getElementById('paramBadge').textContent='亮度 '+Math.round(state.brightness/9*100)+'% · 速度 '+state.speed+'/4';
    }
    if(s.error && s.error!=='') log('设备：'+s.error);
  }).catch(function(e){ log('状态读取失败：'+e); });
}

function loadPresets(){
  api('/api/presets').then(function(list){
    var box=document.getElementById('presetList');
    if(!Array.isArray(list)||!list.length){ box.innerHTML='<span class="hint">（还没有预设，调好颜色后点保存）</span>'; return; }
    box.innerHTML='';
    list.forEach(function(p,i){
      var row=document.createElement('div'); row.className='preset';
      var sw=document.createElement('span'); sw.className='swatch'; sw.style.background=p.color||'#888';
      var t=document.createElement('span'); t.textContent=(p.name||'预设')+' · '+(p.color||'');
      var use=document.createElement('button'); use.className='btn'; use.style.marginLeft='auto'; use.textContent='应用';
      use.onclick=function(){ setColor(p.color); if(p.mode){state.mode=p.mode;} startPreview(); };
      var del=document.createElement('button'); del.className='btn'; del.textContent='删除';
      del.onclick=function(){ list.splice(i,1); post('/api/presets',list).then(loadPresets); };
      row.appendChild(sw); row.appendChild(t); row.appendChild(use); row.appendChild(del);
      box.appendChild(row);
    });
  }).catch(function(){ document.getElementById('presetList').innerHTML='<span class="hint">（读取失败）</span>'; });
}

function savePreset(){
  var name=document.getElementById('presetName').value||('预设 '+new Date().toLocaleTimeString());
  api('/api/presets').then(function(list){
    list=Array.isArray(list)?list:[];
    list.push({name:name,color:state.color,mode:state.mode,brightness:state.brightness,at:new Date().toISOString()});
    return post('/api/presets',list);
  }).then(function(){ toast('已保存预设：'+name); loadPresets(); log('保存预设 '+name); });
}

function applyGradient(){
  var a=hexToRgb(state.color), b=hexToRgb(state.end);
  var targets=Object.keys(state.sel).filter(function(k){return state.sel[k];}).map(Number);
  if(!targets.length){ KEYS.forEach(function(k){targets.push(k[1]);}); }
  var cols=targets.map(function(l){return Math.floor(l/6);});
  var mn=Math.min.apply(null,cols), mx=Math.max.apply(null,cols);
  targets.forEach(function(led){
    var t=mx===mn?0:(Math.floor(led/6)-mn)/(mx-mn);
    state.paint[led]=rgbToHex(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t);
  });
  render(); pushFrame(); toast('渐变已应用：'+targets.length+' 个灯位'); log('渐变 '+targets.length+' 灯位');
}

// ---------------- 诊断
function diagWired(){
  log('有线自检…');
  api('/api/state').then(function(s){
    log('连接='+(s.link||'无')+' | 接收器='+s.receiverPresent+' | 键盘在线='+s.keyboardOnline
      +' | 已发帧='+(s.framesPushed==null?'-':s.framesPushed)+' | 绑定='+s.attached);
    if(s.pushError) log('发送异常：'+s.pushError);
    log(s.link==='USB 有线' ? '有线接口正常' : '当前不是有线：'+(s.link||'无设备'));
  });
}

var busySeq=false;
function seq(steps){
  if(busySeq){ toast('测试正在运行'); return; }
  busySeq=true;
  if(!state.preview) startPreview();
  var i=0;
  function next(){
    if(i>=steps.length){ busySeq=false; toast('测试结束，请确认键盘变化'); return; }
    var s=steps[i++];
    post('/api/light',s.body).then(function(r){
      if(r.ok===false){ toast('失败：'+(r.error||''),true); log('失败 '+(s.body.kind)+' '+(r.error||'')); }
      else log(s.note||('已发送 '+s.body.kind));
      updateFrameInfo(r);
      setTimeout(next,s.ms||1600);
    }).catch(function(e){ log('请求异常 '+e); busySeq=false; });
  }
  next();
}

function diagRGB(){
  log('红/绿/蓝/关灯 测试开始，请盯住键盘看颜色是否跟着变…');
  seq([
    {body:{kind:'solid',color:'#ff0000'},note:'发送 红'},
    {body:{kind:'solid',color:'#00ff00'},note:'发送 绿'},
    {body:{kind:'solid',color:'#0000ff'},note:'发送 蓝'},
    {body:{kind:'off'},note:'发送 关灯'}
  ]);
}

function diagSingle(){
  var list=[0,12,18,30,35,53,79,81];
  log('单键定位测试：依次点亮 Esc/F1/F2/F4/空格/Fn/退格/回车…');
  seq(list.map(function(led){return {body:{kind:'led',led:led,color:'#ffffff'},note:'LED '+led};}));
}

function diagStrip(){
  log('竖条 A/B 复测：24 秒内地址 6 与全灭交替，请盯住 Esc 与 F1 之间。');
  var n=0,on=false;
  if(!state.preview) startPreview();
  var t=setInterval(function(){
    on=!on; n++;
    post('/api/light',on?{kind:'led',led:6,color:'#ffffff'}:{kind:'off'}).catch(function(){});
    if(n===1) log('A/B 开始');
    if(n>=20){ clearInterval(t); log('A/B 结束：竖条跟着闪=可控；无反应=该通道不支持'); toast('A/B 复测结束'); }
  },1200);
}

document.addEventListener('mouseup',function(){dragging=false;});

document.addEventListener('DOMContentLoaded',function(){
  buildBoard();
  buildModes();
  var sw=['#ff5a5a','#ff9f43','#ffd166','#8fe388','#62d3d9','#5b8def','#b28dff','#ffffff'];
  var box=document.getElementById('swatches');
  sw.forEach(function(c){
    var d=document.createElement('div'); d.className='swatch'; d.style.background=c;
    d.onclick=function(){ setColor(c); };
    box.appendChild(d);
  });
  document.querySelectorAll('[data-tool]').forEach(function(b){
    b.onclick=function(){ setTool(b.dataset.tool); };
  });
  document.getElementById('clearSel').onclick=function(){ state.sel={}; state.paint={}; render(); updateSel(); };
  document.getElementById('picker').oninput=function(e){ setColor(e.target.value); };
  document.getElementById('hex').onchange=function(e){ setColor(e.target.value); };
  ['r','g','b'].forEach(function(id){
    document.getElementById(id).onchange=function(){
      setColor(rgbToHex(document.getElementById('r').value,document.getElementById('g').value,document.getElementById('b').value));
    };
  });
  document.getElementById('picker2').oninput=function(e){ state.end=e.target.value; };
  document.getElementById('applyGrad').onclick=applyGradient;
  document.getElementById('bright').oninput=function(e){
    state.brightness=parseInt(e.target.value);
    document.getElementById('brightOut').textContent=Math.round(state.brightness/9*100)+'%';
    document.getElementById('paramBadge').textContent='亮度 '+Math.round(state.brightness/9*100)+'% · 速度 '+state.speed+'/4';
    post('/api/light',{kind:'params',brightness:state.brightness,speed:state.speed});
    render(); pushFrame();
  };
  document.getElementById('speed').oninput=function(e){
    state.speed=parseInt(e.target.value);
    document.getElementById('speedOut').textContent=state.speed+'/4';
    document.getElementById('paramBadge').textContent='亮度 '+Math.round(state.brightness/9*100)+'% · 速度 '+state.speed+'/4';
    post('/api/light',{kind:'params',brightness:state.brightness,speed:state.speed});
  };
  document.getElementById('previewBtn').onclick=startPreview;
  document.getElementById('stopBtn').onclick=stopPreview;
  document.getElementById('savePreset').onclick=savePreset;
  document.getElementById('reloadPresets').onclick=loadPresets;
  document.getElementById('diagWired').onclick=diagWired;
  document.getElementById('diagRGB').onclick=diagRGB;
  document.getElementById('diagSingle').onclick=diagSingle;
  document.getElementById('diagStrip').onclick=diagStrip;
  setColor('#62d3d9');
  loadPresets();
  refresh();
  setInterval(refresh,3000);
});
"""

def main():
    html = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>F75 Atelier · 灯光工作室</title><style>' + v3_css() + EXTRA_CSS +
            '</style></head><body>' + BODY + '<script>' +
            JS.replace('__KEYS__', json.dumps(KEYS, ensure_ascii=False))
              .replace('__KNOB__', json.dumps(KNOB))
              .replace('__STRIP__', json.dumps(STRIP))
              .replace('__BX0__', str(BX0)).replace('__BY0__', str(BY0))
              .replace('__BW__', str(BW)).replace('__BH__', str(BH)) +
            '</script></body></html>')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write(html)
    print('wrote', OUT, len(html), 'chars')

if __name__ == '__main__':
    main()